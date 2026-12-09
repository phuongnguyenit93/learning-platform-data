# Token, bộ phân tích và cây cú pháp trừu tượng (AST)

Một DSL (Domain-Specific Language) cho phép người dùng mô tả một truy vấn, quy tắc hoặc trạng thái mong muốn bằng cú pháp ngắn gọn phù hợp với miền nghiệp vụ. Để máy có thể hiểu câu DSL, hệ thống cần biến chuỗi ký tự thành cấu trúc có ý nghĩa. Công việc này thường đi qua ba bước: lexer nhận diện token, parser kiểm tra cách các token kết hợp theo grammar, rồi tạo cây cú pháp trừu tượng (Abstract Syntax Tree - AST).

Ví dụ, một người dùng có thể viết:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

Chuỗi trên chứa tên field, số, chuỗi ký tự, toán tử và từ khóa. Lexer nhận diện từng đơn vị đó. Parser xác định AND kết hợp các biểu thức như thế nào, dấu ngoặc nhóm phần nào và toán tử so sánh áp dụng cho hai vế nào. AST lưu cấu trúc logic đã phân tích, để bước tiếp theo có thể kiểm tra kiểu, đánh giá điều kiện, sinh SQL hoặc biên dịch sang một biểu diễn khác.

Bài viết tập trung vào nền tảng triển khai DSL: thiết kế token và source span, viết grammar, chọn recursive descent hoặc Pratt parser, xây dựng AST, xử lý lỗi có vị trí, và kiểm thử các trường hợp cú pháp. Ta dùng một ngôn ngữ lọc đơn hàng nhỏ làm ví dụ xuyên suốt để thấy rõ ranh giới giữa văn bản, cú pháp và cấu trúc mà engine có thể xử lý.

## 1. Pipeline từ source đến AST

Một DSL thường bắt đầu từ source text và được chuyển thành các biểu diễn trung gian:

~~~mermaid
flowchart LR
    A["Source text"] --> B["Lexer / tokenizer"]
    B --> C["Token stream"]
    C --> D["Parser"]
    D --> E["AST"]
    E --> F["Semantic validation"]
    F --> G["Evaluation / compilation"]
~~~

Mỗi giai đoạn có trách nhiệm riêng:

| Giai đoạn | Đầu vào | Đầu ra | Trách nhiệm |
|---|---|---|---|
| Lexer | Chuỗi ký tự | Danh sách token | Nhận diện từ khóa, tên, literal, toán tử |
| Parser | Token stream | AST hoặc lỗi cú pháp | Kiểm tra grammar và cấu trúc biểu thức |
| Semantic validation | AST | AST đã kiểm tra hoặc lỗi ngữ nghĩa | Kiểm tra tên field, kiểu và quyền sử dụng |
| Evaluator/compiler | AST đã hợp lệ | Kết quả hoặc chương trình thực thi | Đánh giá hoặc chuyển sang backend |

Tách các giai đoạn giúp xác định lỗi nằm ở đâu. Ký tự không thuộc ngôn ngữ là lỗi lexical. Thiếu dấu ngoặc đóng là lỗi syntax. So sánh số với một object không hỗ trợ so sánh là lỗi semantic.

### 1.1. Lexer không hiểu ý nghĩa toàn câu

Lexer chỉ cần biết một đoạn ký tự tạo thành token nào. Nó không cần hiểu total >= 100000 có phải một điều kiện nghiệp vụ hợp lệ hay không.

### 1.2. Parser không cần truy vấn database

Parser xác định cấu trúc câu DSL. Nó không nên truy cập database để kiểm tra customer có tồn tại hay không. Những việc phụ thuộc dữ liệu runtime thuộc bước validation hoặc execution.

### 1.3. AST không phải kết quả thực thi

AST biểu diễn ý định đã được phân tích. Nó có thể được kiểm tra, tối ưu, giải thích, serialize hoặc chuyển thành SQL trước khi có bất kỳ dữ liệu đơn hàng nào được đọc.

## 2. Chọn một ngôn ngữ DSL nhỏ làm ví dụ

Ta xây dựng DSL cho điều kiện lọc đơn hàng. Phiên bản đầu hỗ trợ:

- identifier: total, status, priority;
- literal số, chuỗi, Boolean và null;
- phép so sánh ==, !=, >, >=, <, <=;
- toán tử logic and, or, not;
- dấu ngoặc tròn.

Ví dụ:

~~~text
total >= 100000 and status == "READY"
not (status == "CANCELLED" or priority < 2)
~~~

DSL này chưa cho phép gọi hàm, truy cập object lồng nhau, assignment hoặc vòng lặp. Giới hạn phạm vi cú pháp giúp lexer/parser nhỏ, dễ kiểm tra và dễ bảo đảm an toàn.

### 2.1. Viết ví dụ trước khi viết parser

Trước khi triển khai, hãy xác định các câu hợp lệ và không hợp lệ:

| Câu DSL | Kỳ vọng |
|---|---|
| total > 0 | Hợp lệ |
| status == "READY" | Hợp lệ |
| not priority < 2 | Hợp lệ |
| (total > 0) and (priority >= 3) | Hợp lệ |
| total >= | Lỗi thiếu biểu thức bên phải |
| and total > 0 | Lỗi thiếu biểu thức bên trái |
| total > 0 and | Lỗi thiếu biểu thức sau and |
| (total > 0 | Lỗi thiếu dấu ngoặc đóng |
| total < 1 < 2 | Lỗi nếu grammar không hỗ trợ chained comparison |

Những ví dụ này trở thành cơ sở để định nghĩa grammar và test parser.

## 3. Token là gì?

Token là đơn vị cú pháp nhỏ nhất mà parser cần nhận diện. Một token thường có:

- loại token (token type);
- lexeme: đoạn ký tự gốc tạo ra token;
- literal value đã chuyển đổi nếu token mang giá trị;
- vị trí bắt đầu và kết thúc trong source.

Với biểu thức:

~~~text
total >= 100000 and status == "READY"
~~~

Token stream có thể được biểu diễn như sau:

| Thứ tự | Token type | Lexeme | Literal |
|---:|---|---|---|
| 1 | IDENTIFIER | total | total |
| 2 | GREATER_EQUAL | >= | — |
| 3 | NUMBER | 100000 | BigDecimal(100000) |
| 4 | AND | and | — |
| 5 | IDENTIFIER | status | status |
| 6 | EQUAL_EQUAL | == | — |
| 7 | STRING | "READY" | READY |
| 8 | EOF | — | — |

EOF (end of file) là token kết thúc. Nó giúp parser báo lỗi rõ khi input kết thúc trước khi biểu thức hoàn chỉnh.

### 3.1. Token type và lexeme khác nhau

Hai token total và status đều có type IDENTIFIER nhưng lexeme khác nhau. Hai token số 100 và 200 có cùng type NUMBER nhưng literal value khác nhau.

Không nên dùng lexeme làm token type. Loại token xác định vai trò cú pháp; lexeme giữ nội dung cụ thể.

### 3.2. Token có thể lưu literal đã parse

Lexer có thể chuyển "READY" thành chuỗi READY và 100.25 thành BigDecimal. Parser không cần tự cắt dấu nháy hoặc phân tích lại số.

Tuy nhiên, nếu cần giữ nguyên cách viết để formatter hoặc diagnostic, hãy lưu cả lexeme gốc và literal value.

## 4. Source span và vị trí lỗi

Một compiler hoặc DSL tốt cần chỉ ra chính xác lỗi nằm ở đâu. Vì vậy token nên lưu source span:

~~~java
record SourcePosition(int offset, int line, int column) {
}

record SourceSpan(SourcePosition start, SourcePosition end) {
}

record Token(
        TokenType type,
        String lexeme,
        Object literal,
        SourceSpan span) {
}
~~~

start thường bao gồm ký tự đầu tiên của token; end thường là vị trí ngay sau ký tự cuối cùng. Quy ước nửa mở [start, end) giúp tính độ dài và trích source dễ hơn.

### 4.1. Vì sao cần cả offset, line và column?

- Offset dùng để trích đoạn source hoặc đánh dấu vùng lỗi.
- Line giúp hiển thị số dòng cho người dùng.
- Column giúp đặt dấu mũ dưới ký tự sai.

Ví dụ:

~~~text
total >= and status == "READY"
         ^
         expected expression
~~~

### 4.2. Unicode và column

Trong Java, index của String tính theo UTF-16 code unit. Một ký tự Unicode ngoài Basic Multilingual Plane có thể chiếm hai code unit. Nếu DSL cho phép Unicode trong identifier hoặc string, cần thống nhất column là UTF-16 unit, Unicode code point hay grapheme cluster. Diagnostic hiển thị trên editor phải dùng cùng quy ước hoặc chuyển đổi chính xác.

### 4.3. Span của node AST

Không chỉ token mới cần span. Mỗi node AST nên giữ source span của toàn biểu thức nó đại diện. Khi semantic validation phát hiện status > 10, hệ thống có thể đánh dấu đúng biểu thức so sánh thay vì chỉ báo lỗi ở cuối câu.

## 5. Thiết kế tập token

Với DSL ví dụ, ta có thể định nghĩa:

~~~java
enum TokenType {
    IDENTIFIER,
    NUMBER,
    STRING,
    TRUE,
    FALSE,
    NULL,
    AND,
    OR,
    NOT,
    EQUAL_EQUAL,
    BANG_EQUAL,
    GREATER,
    GREATER_EQUAL,
    LESS,
    LESS_EQUAL,
    LEFT_PAREN,
    RIGHT_PAREN,
    EOF
}
~~~

Tập token cần phản ánh grammar thật sự. Nếu DSL không có assignment, không nên thêm token = rồi để parser hoặc evaluator tự đoán ý nghĩa.

### 5.1. Keyword và identifier

and, or, not, true, false, null là keyword dành riêng. total, status, priority là identifier.

Lexer thường đọc một chuỗi ký tự có dạng identifier rồi tra bảng keyword:

~~~java
private static final Map<String, TokenType> KEYWORDS = Map.of(
        "and", TokenType.AND,
        "or", TokenType.OR,
        "not", TokenType.NOT,
        "true", TokenType.TRUE,
        "false", TokenType.FALSE,
        "null", TokenType.NULL
);
~~~

Nếu từ đọc được không nằm trong bảng, lexer phát token IDENTIFIER.

### 5.2. Phân biệt keyword và tên field

Nếu muốn field tên and, cần quy định cách escape hoặc namespace. Cách đơn giản nhất là dành riêng keyword và cấm dùng chúng làm identifier. Quy tắc này phải được ghi trong tài liệu DSL để người dùng không bất ngờ.

### 5.3. Phân biệt toán tử dài trước toán tử ngắn

Khi lexer gặp >, nó cần kiểm tra ký tự tiếp theo có phải = hay không để phân biệt > và >=. Đây là nguyên tắc maximal munch: chọn token hợp lệ dài nhất tại vị trí hiện tại.

Ví dụ:

~~~text
>=  -> GREATER_EQUAL
>   -> GREATER
==  -> EQUAL_EQUAL
=   -> lỗi nếu DSL không hỗ trợ assignment
~~~

## 6. Lexer hoạt động như thế nào?

Lexer duyệt source từ trái sang phải. Tại mỗi vị trí, nó:

1. bỏ qua khoảng trắng và comment;
2. ghi nhận vị trí bắt đầu token;
3. đọc ký tự đầu;
4. chọn nhánh nhận diện token;
5. đọc thêm ký tự nếu token cần nhiều ký tự;
6. tạo token với lexeme, literal và span;
7. tiếp tục cho đến hết source;
8. thêm EOF.

~~~mermaid
flowchart TD
    A["Start at current offset"] --> B["Skip whitespace/comments"]
    B --> C{"End of source?"}
    C -->|"Yes"| D["Emit EOF"]
    C -->|"No"| E["Read next character"]
    E --> F{"Character class"}
    F -->|"Letter / underscore"| G["Scan identifier or keyword"]
    F -->|"Digit"| H["Scan number"]
    F -->|"Quote"| I["Scan string"]
    F -->|"Operator / delimiter"| J["Scan punctuation"]
    F -->|"Other"| K["Lexical error"]
    G --> B
    H --> B
    I --> B
    J --> B
~~~

### 6.1. Lexer nên có trạng thái tối thiểu

Một lexer đơn giản thường giữ:

~~~java
final class Lexer {
    private final String source;
    private final List<Token> tokens = new ArrayList<>();
    private int start;
    private int current;
    private int line = 1;
    private int column = 1;
    private int startLine;
    private int startColumn;
}
~~~

- start là offset bắt đầu token hiện tại.
- current là offset tiếp theo cần đọc.
- line và column là vị trí hiện tại.
- startLine và startColumn lưu vị trí token bắt đầu.

Các helper như advance, peek, peekNext, match và isAtEnd giúp code nhận diện token dễ đọc hơn.

### 6.2. Đọc một ký tự

~~~java
private char advance() {
    char c = source.charAt(current++);
    if (c == '\n') {
        line++;
        column = 1;
    } else {
        column++;
    }
    return c;
}
~~~

Khi đọc một ký tự, lexer cập nhật vị trí. Với ứng dụng cần hỗ trợ CRLF hoặc Unicode column theo code point, hãy mở rộng cách cập nhật vị trí cho đúng quy ước đã chọn.

### 6.3. Nhìn trước mà không tiêu thụ

~~~java
private char peek() {
    return isAtEnd() ? '\0' : source.charAt(current);
}

private char peekNext() {
    return current + 1 >= source.length()
            ? '\0'
            : source.charAt(current + 1);
}
~~~

peek giúp quyết định một ký tự có mở đầu số thập phân hoặc toán tử hai ký tự hay không mà chưa thay đổi vị trí đọc.

## 7. Nhận diện identifier và keyword

Một grammar identifier đơn giản:

~~~text
IDENTIFIER := (LETTER | "_") (LETTER | DIGIT | "_")*
~~~

Ví dụ:

~~~text
total
customer_id
priority2
_internalCode
~~~

Lexer đọc liên tục cho đến khi ký tự không còn thuộc identifier:

~~~java
private void scanIdentifier() {
    while (isAlphaNumeric(peek())) {
        advance();
    }

    String text = source.substring(start, current);
    TokenType type = KEYWORDS.getOrDefault(
            text,
            TokenType.IDENTIFIER
    );
    addToken(type, text);
}
~~~

Nếu DSL phân biệt hoa thường, AND và and là hai lexeme khác nhau. Nếu không phân biệt, hãy chuẩn hóa keyword bằng locale ổn định như Locale.ROOT, không phụ thuộc locale của máy chạy.

## 8. Nhận diện số và chuỗi

### 8.1. Number literal

Một grammar số đơn giản:

~~~text
NUMBER := DIGIT+ ("." DIGIT+)?
~~~

Nó chấp nhận 10, 100000, 12.50; không chấp nhận .5, 5. hoặc exponent. DSL có thể mở rộng grammar sau khi đã xác định semantics số.

Với dữ liệu tiền tệ hoặc số thập phân chính xác, dùng BigDecimal thay vì double:

~~~java
private void scanNumber() {
    while (isDigit(peek())) {
        advance();
    }

    if (peek() == '.' && isDigit(peekNext())) {
        advance();
        while (isDigit(peek())) {
            advance();
        }
    }

    String lexeme = source.substring(start, current);
    BigDecimal value = new BigDecimal(lexeme);
    addToken(TokenType.NUMBER, value);
}
~~~

Hãy quy định rõ dấu thập phân và dấu phân nhóm. Không nên để dấu phẩy có lúc là decimal separator, có lúc là delimiter tùy locale.

### 8.2. String literal

Một chuỗi có thể dùng dấu nháy kép và hỗ trợ escape:

~~~text
STRING := '"' CHARACTER* '"'
Escape sequences:
\"  dấu nháy kép bên trong chuỗi
\\  ký tự backslash
\n  xuống dòng
\t  tab
~~~

Ví dụ:

~~~text
status == "READY"
message == "line 1\nline 2"
~~~

Lexer phải phát hiện chuỗi chưa đóng và escape không hợp lệ. Không nên tự động bỏ dấu backslash trước mọi ký tự vì có thể làm thay đổi dữ liệu.

### 8.3. Literal Boolean và null

Các từ true, false, null được nhận diện thành token riêng. Lexer không quyết định null có được so sánh với mọi field hay không; đó là việc của semantic validator.

## 9. Toán tử nhiều ký tự và maximal munch

Một số toán tử có chung tiền tố:

| Ký tự | Token |
|---|---|
| > | GREATER |
| >= | GREATER_EQUAL |
| < | LESS |
| <= | LESS_EQUAL |
| == | EQUAL_EQUAL |
| != | BANG_EQUAL |

Lexer nên kiểm tra dạng dài trước:

~~~java
case '>' -> addToken(match('=')
        ? TokenType.GREATER_EQUAL
        : TokenType.GREATER);
case '<' -> addToken(match('=')
        ? TokenType.LESS_EQUAL
        : TokenType.LESS);
case '=' -> {
    if (match('=')) {
        addToken(TokenType.EQUAL_EQUAL);
    } else {
        throw error("Expected '=='");
    }
}
case '!' -> {
    if (match('=')) {
        addToken(TokenType.BANG_EQUAL);
    } else {
        throw error("Expected '!='");
    }
}
~~~

Đoạn code là phần minh họa nhánh scanner. Hàm match phải tiêu thụ ký tự tiếp theo và cập nhật column như advance.

## 10. Grammar mô tả cú pháp hợp lệ

Grammar cho parser biết token nào có thể đứng ở đâu và cách kết hợp biểu thức.

Một EBNF đơn giản:

~~~text
expression  = orExpression ;
orExpression = andExpression, { OR, andExpression } ;
andExpression = unaryExpression, { AND, unaryExpression } ;
unaryExpression = NOT, unaryExpression | comparison ;
comparison = primary, [ comparisonOperator, primary ] ;
primary = IDENTIFIER
        | NUMBER
        | STRING
        | TRUE
        | FALSE
        | NULL
        | LEFT_PAREN, expression, RIGHT_PAREN ;
comparisonOperator = EQUAL_EQUAL
                   | BANG_EQUAL
                   | GREATER
                   | GREATER_EQUAL
                   | LESS
                   | LESS_EQUAL ;
~~~

Grammar này quy định:

- not có precedence cao hơn and;
- and có precedence cao hơn or;
- toán tử so sánh gắn chặt với hai primary;
- mỗi comparison chỉ có một toán tử, nên a < b < c không hợp lệ;
- dấu ngoặc cho phép thay đổi nhóm đánh giá.

### 10.1. Precedence và associativity

Precedence xác định toán tử nào gắn chặt hơn. Associativity xác định cách nhóm các toán tử cùng mức ưu tiên.

Với grammar trên:

~~~text
a or b and c
~~~

được hiểu là:

~~~text
a or (b and c)
~~~

Và:

~~~text
a and b and c
~~~

được nhóm trái:

~~~text
(a and b) and c
~~~

Với AND/OR Boolean thuần, luật kết hợp làm nhóm trái/phải tương đương về giá trị. Parser vẫn cần một quy ước duy nhất để tạo AST ổn định.

### 10.2. Grammar là hợp đồng của parser

Không nên chỉ viết ví dụ rồi triển khai parser bằng các điều kiện tùy ý. Grammar giúp review cú pháp, xác định ambiguity và tạo test cases. Khi grammar thay đổi, parser, tài liệu và test phải được cập nhật cùng nhau.

## 11. Parse tree và AST khác nhau thế nào?

Parse tree (concrete syntax tree) phản ánh cấu trúc grammar gần với source. AST giữ những thành phần có ý nghĩa cho xử lý tiếp theo và thường lược bỏ chi tiết cú pháp phụ.

Với:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

Parse tree có thể giữ các node grammar như orExpression, andExpression, primary, dấu ngoặc và các token trung gian. AST có thể rút gọn thành:

~~~text
Logical(AND)
├── Compare(GREATER_EQUAL)
│   ├── Identifier(total)
│   └── Number(100000)
└── Group
    └── Logical(OR)
        ├── Compare(EQUAL_EQUAL)
        │   ├── Identifier(status)
        │   └── String("READY")
        └── Compare(GREATER_EQUAL)
            ├── Identifier(priority)
            └── Number(4)
~~~

AST không nhất thiết giữ mọi dấu phẩy, khoảng trắng hoặc dấu ngoặc. Tuy nhiên, source span và thông tin cần cho formatter/debugger có thể được giữ trong node hoặc metadata.

### 11.1. Vì sao không dùng token stream làm representation thực thi?

Token stream vẫn chứa chuỗi tuần tự. Muốn biết and nối hai biểu thức nào, evaluator phải tự dựng lại cấu trúc mỗi lần. AST biểu diễn quan hệ cha-con trực tiếp, nên semantic checker và evaluator có thể duyệt cấu trúc dễ dàng.

### 11.2. Vì sao không giữ nguyên parse tree?

Parse tree thường có nhiều node chỉ phục vụ grammar. AST đơn giản hóa representation để các bước sau làm việc với khái niệm như comparison, logical expression và literal thay vì chi tiết cách grammar được viết.

## 12. Thiết kế node AST

Với Java 17 trở lên, sealed interface và record có thể mô hình hóa AST:

~~~java
sealed interface Expr
        permits IdentifierExpr, LiteralExpr, NotExpr,
                LogicalExpr, ComparisonExpr, GroupExpr {
    SourceSpan span();
}

record IdentifierExpr(String name, SourceSpan span)
        implements Expr {
}

record LiteralExpr(Object value, LiteralType type, SourceSpan span)
        implements Expr {
}

record NotExpr(Expr operand, SourceSpan span)
        implements Expr {
}

record LogicalExpr(
        Expr left,
        LogicalOperator operator,
        Expr right,
        SourceSpan span) implements Expr {
}

record ComparisonExpr(
        Expr left,
        ComparisonOperator operator,
        Expr right,
        SourceSpan span) implements Expr {
}

record GroupExpr(Expr inner, SourceSpan span)
        implements Expr {
}
~~~

Các enum đi kèm:

~~~java
enum LiteralType {
    NUMBER, STRING, BOOLEAN, NULL
}

enum LogicalOperator {
    AND, OR
}

enum ComparisonOperator {
    EQUAL, NOT_EQUAL, GREATER,
    GREATER_EQUAL, LESS, LESS_EQUAL
}
~~~

### 12.1. AST nên biểu đạt semantics, không phải cú pháp văn bản

Node ComparisonExpr lưu operator đã được phân loại. Evaluator không cần đọc lại lexeme >= để biết phải so sánh lớn hơn hoặc bằng.

### 12.2. Giữ source span trong AST

Khi node được tạo từ hai node con, span của node cha bắt đầu tại span đầu của node trái và kết thúc tại span cuối của node phải. Với GroupExpr, span có thể bao gồm cả hai dấu ngoặc.

### 12.3. Có nên lưu lexeme trong AST?

Nếu DSL cần formatter, refactoring hoặc round-trip source, có thể lưu token gốc, trivia hoặc concrete syntax tree riêng. Nếu chỉ cần đánh giá, AST gọn với literal đã parse thường đủ.

## 13. Recursive descent parser

Recursive descent là kỹ thuật viết một hàm cho mỗi nonterminal của grammar. Cách này phù hợp với DSL nhỏ, grammar dễ đọc và precedence được biểu diễn thành các tầng.

Một parser có thể giữ:

~~~java
final class Parser {
    private final List<Token> tokens;
    private int current = 0;
}
~~~

Các helper thường dùng:

- peek(): token hiện tại;
- previous(): token vừa tiêu thụ;
- advance(): tiêu thụ token và trả nó;
- check(type): kiểm tra token hiện tại;
- match(types...): nếu khớp thì tiêu thụ;
- consume(type, message): yêu cầu token cụ thể hoặc báo lỗi.

### 13.1. Parse entry point

~~~java
Expr parse() {
    Expr expression = parseOr();
    consume(TokenType.EOF, "Unexpected token after expression");
    return expression;
}
~~~

Yêu cầu EOF bảo đảm parser không âm thầm bỏ qua phần đuôi chưa được parse.

### 13.2. Parse OR

~~~java
Expr parseOr() {
    Expr expression = parseAnd();

    while (match(TokenType.OR)) {
        Expr right = parseAnd();
        expression = logical(expression, LogicalOperator.OR, right);
    }

    return expression;
}
~~~

Vòng lặp tạo nhóm trái. Hàm logical tạo node với span từ đầu biểu thức trái đến cuối biểu thức phải.

### 13.3. Parse AND

~~~java
Expr parseAnd() {
    Expr expression = parseUnary();

    while (match(TokenType.AND)) {
        Expr right = parseUnary();
        expression = logical(expression, LogicalOperator.AND, right);
    }

    return expression;
}
~~~

Do parseOr gọi parseAnd, AND có precedence cao hơn OR.

### 13.4. Parse NOT

~~~java
Expr parseUnary() {
    if (match(TokenType.NOT)) {
        Token operator = previous();
        Expr operand = parseUnary();
        return new NotExpr(
                operand,
                span(operator.span().start(), operand.span().end())
        );
    }

    return parseComparison();
}
~~~

Gọi đệ quy parseUnary cho phép not not total > 0. Nếu DSL không muốn hỗ trợ nhiều NOT liên tiếp, có thể giới hạn trong grammar và báo lỗi rõ.

### 13.5. Parse comparison

~~~java
Expr parseComparison() {
    Expr left = parsePrimary();

    if (match(
            TokenType.EQUAL_EQUAL,
            TokenType.BANG_EQUAL,
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL)) {
        Token operator = previous();
        Expr right = parsePrimary();

        if (isComparisonOperator(peek().type())) {
            throw error(peek(), "Chained comparisons are not supported");
        }

        return comparison(left, operator, right);
    }

    return left;
}
~~~

Grammar chỉ cho một comparison operator. Vì vậy total < priority < 10 bị từ chối thay vì tạo AST mơ hồ. Nếu muốn hỗ trợ chained comparison như toán học, hãy định nghĩa semantics tường minh, ví dụ a < b and b < c.

### 13.6. Parse primary

~~~java
Expr parsePrimary() {
    if (match(TokenType.IDENTIFIER)) {
        return identifier(previous());
    }
    if (match(TokenType.NUMBER, TokenType.STRING)) {
        return literal(previous());
    }
    if (match(TokenType.TRUE, TokenType.FALSE, TokenType.NULL)) {
        return literal(previous());
    }
    if (match(TokenType.LEFT_PAREN)) {
        Token open = previous();
        Expr inner = parseOr();
        Token close = consume(
                TokenType.RIGHT_PAREN,
                "Expected ')' after expression"
        );
        return new GroupExpr(
                inner,
                span(open.span().start(), close.span().end())
        );
    }

    throw error(peek(), "Expected expression");
}
~~~

Đây là skeleton của parser; các hàm identifier, literal, comparison, logical, span và error là helper tạo node hoặc diagnostic.

## 14. Pratt parser và precedence table

Recursive descent rất rõ với grammar nhỏ. Khi DSL có nhiều toán tử, precedence table và Pratt parser có thể giảm số tầng hàm.

Pratt parser dựa trên binding power:

| Operator | Left binding power | Right binding power | Associativity |
|---|---:|---:|---|
| OR | 10 | 11 | Trái |
| AND | 20 | 21 | Trái |
| Comparison | 30 | 31 | Không kết hợp; parser từ chối chuỗi comparison |
| Prefix NOT | — | 25 | Prefix |

Ý tưởng:

1. Parse một biểu thức prefix (literal, identifier, ngoặc hoặc unary).
2. Nhìn token tiếp theo.
3. Nếu token là infix operator có binding power đủ cao, tiêu thụ nó.
4. Parse vế phải theo right binding power.
5. Tạo node mới và tiếp tục.

### 14.1. Khi nào chọn recursive descent?

- Grammar nhỏ, ít tầng precedence.
- Muốn code parser phản ánh trực tiếp EBNF.
- Nhóm phát triển cần dễ đọc và dễ debug.

### 14.2. Khi nào chọn Pratt?

- DSL có nhiều toán tử.
- Muốn thêm toán tử mới bằng bảng precedence.
- Có prefix, infix hoặc postfix operator đa dạng.
- Cần kiểm soát associativity rõ ràng.

Không có kỹ thuật nào luôn tốt hơn. Chọn kỹ thuật mà nhóm có thể kiểm tra và duy trì.

## 15. AST của ví dụ hoàn chỉnh

Với source:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

Parser áp dụng precedence:

1. total >= 100000 tạo ComparisonExpr.
2. status == "READY" tạo ComparisonExpr.
3. priority >= 4 tạo ComparisonExpr.
4. Hai comparison sau được nối bằng OR.
5. Nhóm OR được đặt trong GroupExpr.
6. Comparison đầu và GroupExpr được nối bằng AND.

AST cuối:

~~~text
LogicalExpr(AND)
  left:
    ComparisonExpr(GREATER_EQUAL)
      IdentifierExpr("total")
      LiteralExpr(NUMBER, 100000)
  right:
    GroupExpr
      LogicalExpr(OR)
        left:
          ComparisonExpr(EQUAL)
            IdentifierExpr("status")
            LiteralExpr(STRING, "READY")
        right:
          ComparisonExpr(GREATER_EQUAL)
            IdentifierExpr("priority")
            LiteralExpr(NUMBER, 4)
~~~

AST này có thể được dùng bởi nhiều backend. Một evaluator có thể kiểm tra object Java; một compiler khác có thể tạo SQL WHERE; một công cụ khác có thể hiển thị cây trong editor.

## 16. Syntax error và semantic error

Hai nhóm lỗi nên được phân biệt:

| Nhóm | Ví dụ | Giai đoạn phát hiện |
|---|---|---|
| Lexical error | Ký tự không được hỗ trợ, string chưa đóng | Lexer |
| Syntax error | Thiếu toán hạng, ngoặc không cân bằng | Parser |
| Name error | Field statuz không tồn tại | Semantic validation |
| Type error | So sánh status > 10 | Semantic validation |
| Policy error | Field nhạy cảm không được phép truy vấn | Semantic validation/policy |
| Runtime error | Dữ liệu runtime không có giá trị cần thiết | Evaluator |

Parser không nên cố đoán type của field bằng tên. Nó chỉ biết identifier là một node. Bước semantic validation tra symbol table để biết field có tồn tại và có kiểu gì.

### 16.1. Diagnostic có cấu trúc

Thay vì chỉ ném một chuỗi exception, có thể định nghĩa:

~~~java
record Diagnostic(
        String code,
        String message,
        SourceSpan span,
        Severity severity) {
}

enum Severity {
    ERROR, WARNING, INFO
}
~~~

Code ổn định có thể dùng cho test và client; message dành cho người đọc; span giúp editor đánh dấu source.

### 16.2. Lỗi lexer

Ví dụ:

~~~text
status == "READY
          ^ string literal is not terminated
~~~

### 16.3. Lỗi parser

Ví dụ:

~~~text
total >= and status == "READY"
         ^ expected expression after comparison operator
~~~

### 16.4. Lỗi semantic

Ví dụ:

~~~text
status > 10
       ^ operator '>' is not supported for STRING and NUMBER
~~~

Semantic validator cần biết kiểu status là STRING và literal 10 là NUMBER.

## 17. Error recovery

Parser có thể dừng ở lỗi đầu tiên (fail-fast) hoặc cố phục hồi để báo nhiều lỗi trong một lần.

### 17.1. Fail-fast

Ưu điểm:

- code đơn giản;
- tránh tạo AST không đáng tin;
- phù hợp với DSL nhỏ dùng trong cấu hình hoặc request.

Nhược điểm là người dùng sửa từng lỗi một, phải chạy lại nhiều lần.

### 17.2. Panic-mode recovery

Trong editor hoặc công cụ lint, parser có thể bỏ qua token đến một điểm đồng bộ như:

- and hoặc or ở vị trí phù hợp;
- dấu ngoặc đóng;
- dấu chấm phẩy kết thúc statement;
- EOF.

Sau đó parser tiếp tục để tìm lỗi khác. Điểm đồng bộ cần được chọn theo grammar; bỏ qua tùy tiện có thể tạo thêm diagnostic sai.

### 17.3. Không che lỗi bằng AST giả

Nếu cần tạo error node để editor tiếp tục hiển thị, hãy đánh dấu node đó là invalid và ngăn evaluator chạy AST chưa hợp lệ. Recovery phục vụ trải nghiệm soạn thảo, không biến source sai thành chương trình an toàn để thực thi.

## 18. Semantic validation sau khi tạo AST

AST đúng cú pháp vẫn có thể vô nghĩa với domain. Ta cần symbol table hoặc registry mô tả các field DSL cho phép dùng.

Ví dụ:

~~~java
enum ValueType {
    NUMBER, STRING, BOOLEAN, NULL
}

record FieldDescriptor(
        String name,
        ValueType type,
        boolean nullable,
        boolean queryable) {
}
~~~

Registry:

~~~java
Map<String, FieldDescriptor> fields = Map.of(
        "total", new FieldDescriptor(
                "total", ValueType.NUMBER, false, true),
        "status", new FieldDescriptor(
                "status", ValueType.STRING, false, true),
        "priority", new FieldDescriptor(
                "priority", ValueType.NUMBER, false, true)
);
~~~

Validator duyệt AST để:

- kiểm tra identifier có trong registry;
- kiểm tra field được phép truy vấn;
- kiểm tra operator tương thích với kiểu hai vế;
- xác định nullability;
- xác nhận AND/OR nhận Boolean;
- từ chối literal hoặc biểu thức vượt giới hạn.

### 18.1. Type checking

Ví dụ hợp lệ:

~~~text
total >= 100000
status == "READY"
~~~

Ví dụ không hợp lệ:

~~~text
status > 10
total and priority
~~~

Biểu thức total and priority không hợp lệ nếu AND yêu cầu hai toán hạng Boolean.

### 18.2. Typed AST

Sau semantic validation, có thể tạo typed AST mà mỗi node biết kiểu kết quả. Ví dụ:

- total >= 100000 có type BOOLEAN;
- status == "READY" có type BOOLEAN;
- not (...) có type BOOLEAN.

Typed AST giúp evaluator không phải kiểm tra lại các lỗi kiểu cơ bản trong lúc chạy.

### 18.3. Phân biệt null semantics

DSL phải quyết định so sánh với null có được phép không và kết quả ra sao. Có thể dùng Boolean hai giá trị với quy tắc null riêng, hoặc dùng logic ba giá trị TRUE/FALSE/UNKNOWN. Không nên để semantics vô tình phụ thuộc vào cách Java xử lý null hoặc cách SQL xử lý NULL.

## 19. Từ AST đến evaluator

Evaluator duyệt AST và tính giá trị cho từng node. Nó cần một context chứa dữ liệu runtime:

~~~java
interface EvaluationContext {
    Object readField(String name);
}
~~~

Ví dụ switch pattern matching dưới đây cần Java 21 trở lên. Với Java 17, có thể dùng visitor hoặc chuỗi instanceof pattern matching:

~~~java
boolean evaluateBoolean(Expr expression, EvaluationContext context) {
    return switch (expression) {
        case LiteralExpr literal ->
                requireBoolean(literal.value());
        case IdentifierExpr identifier ->
                requireBoolean(context.readField(identifier.name()));
        case GroupExpr group ->
                evaluateBoolean(group.inner(), context);
        case NotExpr not ->
                !evaluateBoolean(not.operand(), context);
        case LogicalExpr logical ->
                evaluateLogical(logical, context);
        case ComparisonExpr comparison ->
                evaluateComparison(comparison, context);
    };
}
~~~

Đây là skeleton minh họa. Trong code thực tế, nên dùng kiểu kết quả có type rõ để tránh trả Object tùy tiện và xử lý đầy đủ diagnostic/runtime error.

### 19.1. Short-circuit trong evaluator

Với AND:

~~~java
boolean left = evaluateBoolean(node.left(), context);
if (!left) {
    return false;
}
return evaluateBoolean(node.right(), context);
~~~

Với OR, nếu vế trái true thì không cần đánh giá vế phải. Đây là semantics phải được quy định trong DSL; nó ảnh hưởng tới cách evaluator chạy.

### 19.2. Không thực thi source bằng eval

Không nối chuỗi DSL vào JavaScript, SQL hoặc ngôn ngữ host rồi gọi một hàm eval tổng quát. Hãy parse thành AST và chỉ hỗ trợ node, field, operator, function đã cho phép. Điều này giúp kiểm soát khả năng truy cập dữ liệu và tránh injection.

## 20. Từ AST sang SQL hoặc backend khác

Một lợi ích lớn của AST là có thể dùng chung cú pháp cho nhiều backend.

Ví dụ:

~~~text
total >= 100000 and status == "READY"
~~~

có thể được chuyển thành SQL:

~~~sql
total >= ? AND status = ?
~~~

Các giá trị 100000 và READY được truyền qua parameter binding, không nối trực tiếp vào SQL string.

### 20.1. Field mapping

Identifier status trong DSL có thể ánh xạ sang cột order_status. Registry nên định nghĩa mapping này; không ghép tên field do người dùng nhập vào SQL identifier mà không kiểm soát.

### 20.2. Operator mapping

AST ComparisonOperator có thể ánh xạ sang toán tử SQL tương ứng. Cần kiểm tra backend hỗ trợ operator đó và semantics NULL có phù hợp.

### 20.3. Không phải AST nào cũng dịch được sang mọi backend

Nếu DSL thêm function chỉ có evaluator Java hỗ trợ, SQL backend có thể không có tương đương. Compiler cần từ chối rõ hoặc dùng chiến lược fallback được kiểm soát; không âm thầm dịch thành biểu thức khác semantics.

## 21. Giới hạn parser và bảo vệ tài nguyên

DSL thường được người dùng hoặc dịch vụ khác gửi vào. Parser cần giới hạn tài nguyên để tránh input cố tình hoặc vô tình làm hệ thống quá tải.

Các giới hạn nên cân nhắc:

- độ dài source tối đa;
- số token tối đa;
- độ dài identifier/string tối đa;
- độ sâu ngoặc và AST tối đa;
- số node AST;
- thời gian parse;
- số lượng diagnostic;
- số phép toán evaluator được phép thực hiện.

Recursive descent dùng call stack. Input có hàng chục nghìn dấu ngoặc lồng nhau có thể gây stack overflow nếu không giới hạn độ sâu. Với grammar lớn hoặc input không tin cậy, hãy đặt giới hạn rõ và báo lỗi có kiểm soát.

## 22. Kiểm thử lexer và parser

Không nên chỉ kiểm tra một biểu thức mẫu. Mỗi lớp cần test riêng và test tích hợp.

### 22.1. Lexer tests

Kiểm tra:

- identifier và keyword;
- số nguyên và số thập phân;
- chuỗi và escape;
- toán tử một/ký tự nhiều ký tự;
- khoảng trắng và comment;
- EOF;
- source span;
- ký tự không hợp lệ;
- string chưa đóng.

### 22.2. Parser tests

Kiểm tra:

- precedence AND/OR/NOT;
- associativity;
- dấu ngoặc;
- biểu thức lồng nhau;
- chained comparison bị từ chối;
- token thừa sau biểu thức;
- thiếu toán hạng;
- ngoặc không cân bằng.

### 22.3. AST shape tests

Với input:

~~~text
a or b and c
~~~

AST phải có OR ở root, với vế phải là AND. Đây là test trực tiếp cho precedence.

### 22.4. Snapshot hoặc golden tests

Có thể serialize AST thành dạng text ổn định rồi so sánh với golden file. Cách này hữu ích khi grammar thay đổi, nhưng snapshot cần được review để tránh chỉ cập nhật expected output mà bỏ qua thay đổi semantics.

### 22.5. Fuzz và property tests

Sinh chuỗi ngẫu nhiên để kiểm tra parser:

- không treo;
- không vượt giới hạn tài nguyên;
- không ném exception ngoài dự kiến;
- mọi input hợp lệ đều tạo AST;
- mọi AST sinh ra có thể được pretty-print và parse lại nếu formatter hỗ trợ round-trip.

## 23. Ví dụ triển khai từ đầu đến cuối

Giả sử source:

~~~text
total >= 100000 and (status == "READY" or priority >= 4)
~~~

### Bước 1: Lexer

Lexer tạo token stream:

~~~text
IDENTIFIER(total)
GREATER_EQUAL
NUMBER(100000)
AND
LEFT_PAREN
IDENTIFIER(status)
EQUAL_EQUAL
STRING("READY")
OR
IDENTIFIER(priority)
GREATER_EQUAL
NUMBER(4)
RIGHT_PAREN
EOF
~~~

### Bước 2: Parser

Parser áp dụng grammar:

~~~text
expression
  -> orExpression
  -> andExpression
  -> comparison
  -> ...
~~~

Nó tạo AST với AND ở root và OR trong nhóm có ngoặc.

### Bước 3: Semantic validation

Registry xác nhận:

- total là NUMBER;
- status là STRING;
- priority là NUMBER;
- các field đều queryable;
- toán tử so sánh tương thích;
- hai vế của AND/OR là BOOLEAN.

### Bước 4: Execution

Evaluator nhận một order context và tính:

- total có lớn hơn hoặc bằng 100000 không;
- status có bằng READY không;
- priority có lớn hơn hoặc bằng 4 không;
- kết hợp các kết quả theo AND/OR.

### Bước 5: Diagnostic nếu sai

Nếu người dùng viết:

~~~text
total >= 100000 and statuz == "READY"
~~~

Parser vẫn có thể tạo AST vì statuz là identifier hợp lệ về cú pháp. Semantic validator báo field không tồn tại và đánh dấu source span của statuz. Đây là lý do không nên trộn name resolution vào lexer.

## 24. Các lỗi triển khai thường gặp

- **Lexer làm quá nhiều việc:** cố truy cập schema hoặc database trong lúc nhận diện token.
- **Parser phụ thuộc chuỗi gốc:** tự tìm substring thay vì dùng token stream.
- **Không định nghĩa grammar:** precedence và associativity trở thành hành vi tình cờ.
- **Không có EOF token:** parser có thể bỏ qua token thừa.
- **Không lưu source span:** diagnostic không thể chỉ đúng vị trí.
- **Dùng double cho decimal:** giá trị có thể sai lệch do binary floating point.
- **Không xử lý escape:** string literal bị cắt hoặc diễn giải sai.
- **Không áp dụng maximal munch:** >= bị tách thành hai token.
- **Để keyword trùng identifier:** cú pháp khó đoán và khó mở rộng.
- **AST phản ánh từng ký tự:** node chứa quá nhiều chi tiết cú pháp, khó xử lý.
- **Dùng AST chưa validate để chạy:** field sai hoặc operator không hợp kiểu lọt vào runtime.
- **Dùng eval tổng quát:** mở rộng khả năng thực thi ngoài DSL dự kiến.
- **Không giới hạn độ sâu:** input lồng sâu có thể làm tràn stack.
- **Không test lỗi:** người dùng chỉ nhận exception chung chung.
- **Không giữ semantics giữa backend:** evaluator Java và SQL có thể xử lý NULL khác nhau.

## 25. Quy trình xây dựng lexer, parser và AST

1. Chốt ví dụ DSL hợp lệ và không hợp lệ.
2. Viết lexical grammar cho identifier, literal, keyword và operator.
3. Định nghĩa token type, literal value và source span.
4. Viết EBNF với precedence và associativity rõ ràng.
5. Chọn recursive descent hoặc Pratt parser.
6. Thiết kế AST node theo khái niệm nghiệp vụ và toán tử.
7. Parse toàn bộ source và yêu cầu EOF.
8. Tạo diagnostic có code, message và span.
9. Semantic validation với symbol table và type registry.
10. Chỉ đưa typed/validated AST sang evaluator hoặc compiler.
11. Kiểm thử lexer, parser, AST, semantic rules và giới hạn tài nguyên.

~~~mermaid
flowchart TD
    A["Examples and language scope"] --> B["Lexical grammar"]
    B --> C["Token types and spans"]
    C --> D["Parser grammar / precedence"]
    D --> E["Parser implementation"]
    E --> F["AST node model"]
    F --> G["Semantic and type validation"]
    G --> H["Evaluator or compiler"]
    H --> I["Tests and diagnostics"]
~~~

## 26. Bài tập tự kiểm tra

### Bài 1: Tokenization

Cho biểu thức not (status == "READY" or priority >= 4). Hãy liệt kê token theo thứ tự, bao gồm EOF, và ghi literal value của token STRING và NUMBER.

### Bài 2: Grammar

Viết EBNF cho biểu thức có AND, OR, NOT, comparison và ngoặc. Giải thích precedence của từng nhóm.

### Bài 3: AST

Vẽ AST cho a or b and not c. Node nào nằm ở root? Vì sao?

### Bài 4: Recursive descent

Viết pseudocode cho parseOr và parseAnd. Giải thích vì sao parseOr gọi parseAnd để đảm bảo precedence.

### Bài 5: Source span

Với input có nhiều dòng và chuỗi Unicode, thiết kế cách lưu offset, line và column. Nêu vấn đề UTF-16 trong Java.

### Bài 6: Syntax và semantic

Giải thích vì sao unknownField > 10 có thể parse thành AST nhưng vẫn không hợp lệ. Bước nào nên phát hiện lỗi?

### Bài 7: Error recovery

Một editor cần báo nhiều lỗi trong cùng biểu thức. Hãy chọn synchronization token và giải thích vì sao không nên để evaluator chạy AST chứa error node.

### Bài 8: Backend

Hãy ánh xạ AST total >= 100000 and status == "READY" sang SQL parameterized query. Field mapping và value binding được quản lý ở đâu?

## 27. Ghi nhớ

Lexer chuyển source text thành token có loại, lexeme, literal value và source span. Parser dùng grammar để kiểm tra cách token kết hợp, precedence và associativity, rồi tạo AST biểu diễn cấu trúc có ý nghĩa. AST tách logic của DSL khỏi cách viết văn bản, nhờ đó có thể được semantic validator, evaluator hoặc compiler dùng chung.

Hãy giữ ranh giới rõ: lexer nhận diện ký tự, parser xử lý cú pháp, semantic validation kiểm tra tên và kiểu, evaluator/compiler thực thi hoặc chuyển đổi. Grammar rõ ràng, source span đầy đủ, diagnostic có cấu trúc và test cho cả input đúng lẫn sai là nền tảng để DSL dễ mở rộng mà vẫn có hành vi xác định.
