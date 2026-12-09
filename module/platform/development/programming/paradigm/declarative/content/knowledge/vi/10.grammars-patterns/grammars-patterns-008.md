# Parser generator: từ văn phạm đến bộ phân tích

Parser generator là công cụ nhận một mô tả văn phạm (grammar) và sinh ra mã nguồn của bộ phân tích cú pháp (parser). Thay vì tự viết từng nhánh điều kiện để nhận diện mọi cấu trúc đầu vào, người phát triển khai báo token, quy tắc cú pháp và cách kết hợp chúng. Công cụ phân tích grammar, tạo cấu trúc parser và báo lỗi khi grammar không phù hợp với thuật toán mà nó hỗ trợ.

Quy trình này phù hợp với những hệ thống phải đọc ngôn ngữ có cấu trúc: ngôn ngữ lập trình, biểu thức cấu hình, truy vấn, DSL nghiệp vụ, giao thức văn bản hoặc định dạng lệnh. Nó cũng là một ví dụ rõ về lập trình khai báo: grammar mô tả những chuỗi nào hợp lệ và cấu trúc của chúng; parser generator chuyển mô tả đó thành bộ máy nhận diện.

Bài viết đi từ grammar đến lexer, parser, parse tree và AST; giải thích các họ parser phổ biến; xây dựng ví dụ với ANTLR; rồi trình bày cách xử lý lỗi, kiểm thử và duy trì grammar khi ngôn ngữ phát triển.

## 1. Parser generator giải quyết vấn đề gì?

Giả sử ứng dụng cần đọc biểu thức:

~~~text
total = 2 + 3 * 4;
~~~

Ứng dụng phải nhận biết:

- total là tên biến.
- = là phép gán.
- 2, 3, 4 là số nguyên.
- + và * là toán tử.
- ; kết thúc câu lệnh.
- Phép nhân có độ ưu tiên cao hơn phép cộng.

Nếu viết parser thủ công, ta phải tự quản lý việc đọc ký tự, tạo token, xác định thứ tự toán tử, xử lý dấu ngoặc, phát hiện lỗi và xây dựng cấu trúc biểu thức. Khi ngôn ngữ có thêm câu lệnh, kiểu dữ liệu, hàm hoặc cú pháp lồng nhau, số nhánh xử lý có thể tăng nhanh.

Parser generator cho phép mô tả cấu trúc bằng grammar. Công cụ dùng grammar để sinh parser có thể nhận diện cấu trúc đầu vào theo các quy tắc đã khai báo.

~~~mermaid
flowchart TD
    G["Grammar: quy tắc cú pháp"] --> PG["Parser generator"]
    PG --> L["Mã lexer (nếu công cụ hỗ trợ)"]
    PG --> P["Mã parser"]
    S["Văn bản đầu vào"] --> L
    L --> T["Token stream"]
    T --> P
    P --> PT["Parse tree"]
    PT --> AST["AST / mô hình cú pháp"]
    AST --> A["Phân tích ngữ nghĩa hoặc thực thi"]
~~~

Điểm quan trọng là grammar đóng vai trò đặc tả. Parser được sinh ra là kết quả thực thi đặc tả đó.

## 2. Tách từ vựng và cú pháp

Quá trình phân tích một ngôn ngữ thường có hai tầng chính:

1. **Lexical analysis (phân tích từ vựng):** biến chuỗi ký tự thành các token.
2. **Syntax analysis (phân tích cú pháp):** kiểm tra chuỗi token có tuân theo grammar và tạo cấu trúc cú pháp hay không.

### 2.1. Token là gì?

Token là đơn vị từ vựng mà parser nhận diện. Một token thường có:

- Loại token (token type), chẳng hạn IDENTIFIER, INTEGER, PLUS.
- Nội dung gốc (lexeme), chẳng hạn total, 42, +.
- Vị trí nguồn như dòng, cột hoặc offset để báo lỗi.
- Có thể có giá trị đã chuyển đổi, chẳng hạn chuỗi 42 thành số nguyên 42.

Ví dụ với đầu vào:

~~~text
total = 2 + 3 * 4;
~~~

Lexer có thể tạo token stream:

| Lexeme | Token type |
|---|---|
| total | ID |
| = | ASSIGN |
| 2 | INT |
| + | ADD |
| 3 | INT |
| * | MUL |
| 4 | INT |
| ; | SEMI |

Khoảng trắng thường được bỏ qua hoặc chuyển vào một kênh phụ. Parser quan tâm đến chuỗi token theo thứ tự, không cần xử lý từng ký tự như lexer.

### 2.2. Lexer và parser có nhiệm vụ khác nhau

Lexer trả lời câu hỏi: “Đoạn ký tự này thuộc loại token nào?”

Parser trả lời câu hỏi: “Chuỗi token này có tạo thành một cấu trúc hợp lệ theo grammar không?”

Ví dụ:

- 123abc có thể bị lexer phân thành INT(123) và ID(abc) hoặc bị báo lỗi, tùy quy tắc từ vựng.
- 2 + * 3 có thể được lexer nhận diện thành các token hợp lệ, nhưng parser sẽ báo lỗi cú pháp vì toán tử + cần một biểu thức ở phía sau.
- 2 + 3 * 4 có thể được lexer và parser chấp nhận, đồng thời tạo cấu trúc thể hiện phép nhân nằm sâu hơn phép cộng.

Một số parser generator sinh cả lexer và parser từ cùng một grammar. Một số công cụ chỉ sinh parser và sử dụng lexer được viết riêng hoặc sinh bởi công cụ khác.

## 3. Grammar mô tả cấu trúc hợp lệ

Grammar là tập quy tắc xác định cách ghép các đơn vị ngôn ngữ thành cấu trúc lớn hơn. Với grammar phi ngữ cảnh (Context-Free Grammar - CFG), một quy tắc thường có dạng:

\[
A \rightarrow \alpha
\]

Trong đó A là nonterminal, còn \(\alpha\) là một chuỗi gồm terminal và/hoặc nonterminal.

### 3.1. Terminal và nonterminal

- **Terminal:** đơn vị cuối cùng xuất hiện trong chuỗi đầu vào, thường tương ứng token.
- **Nonterminal:** tên một cấu trúc cú pháp được định nghĩa bằng các quy tắc khác.

Ví dụ grammar số học:

~~~text
Expr   -> Expr "+" Term | Term
Term   -> Term "*" Atom | Atom
Atom   -> INT | "(" Expr ")"
~~~

Trong đó INT, +, *, (, ) là terminal; Expr, Term, Atom là nonterminal.

Grammar mô tả rằng biểu thức có thể là một phép cộng, một tích hoặc một atom. Tầng Term và Atom tạo cấu trúc để phép nhân có độ ưu tiên cao hơn phép cộng.

### 3.2. BNF và EBNF

BNF (Backus-Naur Form) biểu diễn grammar bằng các quy tắc sản xuất. EBNF (Extended BNF) bổ sung ký hiệu tiện lợi cho nhóm, lựa chọn và lặp.

Ví dụ EBNF:

~~~text
program     = { statement } ;
statement   = assignment | expression_statement ;
assignment  = identifier, "=", expression, ";" ;
expression_statement = expression, ";" ;
~~~

Một số ký hiệu EBNF thường gặp:

| Ký hiệu | Ý nghĩa thường dùng |
|---|---|
| A = B ; | Định nghĩa A bằng B |
| A \| B | Chọn A hoặc B |
| [ A ] | A có thể xuất hiện hoặc không |
| { A } | A lặp 0 hoặc nhiều lần |
| ( A ) | Nhóm biểu thức |

Cú pháp cụ thể khác nhau giữa các công cụ. Không nên sao chép ký hiệu EBNF vào file grammar của ANTLR, Bison hoặc JavaCC mà chưa kiểm tra dialect của công cụ.

### 3.3. Grammar là đặc tả, không phải thuật toán tuần tự

Khi viết:

~~~text
assignment -> ID "=" expression ";"
~~~

ta mô tả hình dạng của một câu lệnh gán. Ta không chỉ định từng bước đọc ký tự, tăng con trỏ hay gọi hàm nào. Parser generator quyết định cách biến quy tắc thành cấu trúc phân tích dựa trên thuật toán mà nó sử dụng.

Đây là tính khai báo của grammar: người viết mô tả ngôn ngữ được chấp nhận, còn công cụ sinh ra cơ chế nhận diện.

## 4. Từ grammar đến parser được sinh ra

Một quy trình phổ biến gồm các bước:

1. Viết grammar với token và quy tắc cú pháp.
2. Chạy parser generator.
3. Công cụ phân tích grammar, kiểm tra lỗi và cảnh báo xung đột.
4. Công cụ sinh mã lexer/parser hoặc bảng phân tích.
5. Biên dịch mã được sinh cùng thư viện runtime nếu cần.
6. Ứng dụng tạo lexer, token stream và parser.
7. Ứng dụng gọi quy tắc bắt đầu (start rule) để phân tích đầu vào.
8. Ứng dụng đọc parse tree, tạo AST hoặc thực hiện xử lý tiếp theo.

~~~mermaid
flowchart LR
    A["Viết grammar"] --> B["Chạy generator"]
    B --> C["Kiểm tra grammar"]
    C --> D["Sinh mã parser"]
    D --> E["Biên dịch cùng runtime"]
    E --> F["Nạp văn bản đầu vào"]
    F --> G["Lexer và token stream"]
    G --> H["Parser"]
    H --> I["Parse tree"]
    I --> J["AST / semantic analysis"]
~~~

### 4.1. Thời điểm sinh mã và thời điểm phân tích

Parser generator thường chạy trong quá trình phát triển hoặc build. Nó đọc grammar và tạo mã nguồn hoặc bảng phân tích. Parser được sinh ra mới chạy trong ứng dụng để xử lý đầu vào thực tế.

Hai thời điểm này cần được phân biệt:

- **Generation/build time:** kiểm tra grammar và sinh parser.
- **Runtime:** parser đọc văn bản, tạo cấu trúc và báo lỗi theo dữ liệu đầu vào.

Nếu grammar thay đổi nhưng ứng dụng vẫn dùng parser cũ, hành vi runtime không phản ánh đặc tả mới. Vì vậy, build phải bảo đảm mã parser được sinh từ đúng phiên bản grammar.

### 4.2. Những đầu ra có thể được tạo

Tùy công cụ và tùy chọn, generator có thể tạo:

- Mã lexer.
- Mã parser.
- Interface hoặc lớp visitor/listener.
- Bảng token và thông tin grammar.
- File mô tả trạng thái hoặc debug.

Một số công cụ tạo mã nguồn, một số tạo bảng hoặc máy trạng thái. Dù đầu ra khác nhau, mục tiêu chung là chuyển grammar thành parser có thể thực thi.

## 5. Các họ parser generator phổ biến

Parser generator có thể được phân loại theo chiến lược parsing và loại grammar mà công cụ hỗ trợ.

### 5.1. LL và parser top-down

LL là cách phân tích từ trái sang phải, tạo dẫn xuất trái nhất (Left-to-right, Leftmost derivation). Parser top-down bắt đầu từ start rule và dự đoán cấu trúc cần khớp.

Một số đặc điểm:

- Grammar thường cần được thiết kế để parser dự đoán được nhánh.
- Left recursion trực tiếp thường phải loại bỏ với các parser LL truyền thống.
- FIRST và FOLLOW sets giúp xác định token nào có thể bắt đầu một cấu trúc và khi nào một cấu trúc có thể kết thúc.
- Parser có thể dùng lookahead để chọn nhánh.

Ví dụ grammar biểu thức không đệ quy trái:

~~~text
Expr     -> Term ExprTail
ExprTail -> ("+" | "-") Term ExprTail | epsilon
Term     -> Factor TermTail
TermTail -> ("*" | "/") Factor TermTail | epsilon
Factor   -> INT | ID | "(" Expr ")"
~~~

Grammar này biểu đạt phép nhân ở tầng Term và phép cộng ở tầng Expr. Nó phù hợp hơn với parser LL đơn giản vì không có dạng Expr -> Expr "+" Term.

### 5.2. LR và parser bottom-up

LR đọc đầu vào từ trái sang phải và xây dựng dẫn xuất phải nhất theo chiều ngược (Rightmost derivation in reverse). Parser bottom-up thường dùng thao tác shift và reduce:

- **Shift:** đưa token tiếp theo vào stack.
- **Reduce:** thay một chuỗi token/cấu trúc khớp vế phải của production bằng nonterminal ở vế trái.

Parser LR có thể xử lý nhiều grammar mà LL không xử lý trực tiếp được, bao gồm các dạng left recursion thường dùng trong biểu thức.

Các biến thể phổ biến:

- LR(1): dùng một token lookahead trong trạng thái phân tích.
- SLR: Simple LR, dùng FOLLOW sets để xây dựng hành động reduce.
- LALR(1): gộp một số trạng thái LR(1) có cùng lõi, thường tạo bảng nhỏ hơn.

Bison và Yacc là các công cụ tiêu biểu trong họ parser generator bottom-up; cấu hình mặc định và các tùy chọn cụ thể phụ thuộc phiên bản/công cụ.

### 5.3. PEG và ordered choice

Parsing Expression Grammar (PEG) dùng các biểu thức parsing với lựa chọn có thứ tự. Khác với lựa chọn trong CFG, thứ tự nhánh có ý nghĩa:

~~~text
A <- B / C
~~~

Parser thử B trước; nếu B thành công thì chọn B, nếu thất bại mới thử C theo quy tắc backtracking của PEG.

Vì lựa chọn có thứ tự, PEG tránh một số kiểu mơ hồ của CFG bằng cách định nghĩa nhánh được ưu tiên. Tuy nhiên, đổi thứ tự nhánh có thể đổi ngữ nghĩa parse. Người viết cần hiểu điều đó khi chỉnh grammar.

### 5.4. So sánh khái quát

| Họ parser | Hướng phân tích | Đặc điểm | Điều cần chú ý |
|---|---|---|---|
| LL | Top-down | Dự đoán từ start rule | Grammar và lookahead phải hỗ trợ quyết định nhánh |
| LR/LALR | Bottom-up | Shift/reduce theo trạng thái | Có thể xuất hiện shift/reduce hoặc reduce/reduce conflict |
| PEG | Top-down với ordered choice | Nhánh được thử theo thứ tự | Thứ tự lựa chọn ảnh hưởng cách parse |
| GLR/Earley | Có thể xử lý nhiều cấu trúc/grammar rộng hơn | Có thể giữ nhiều khả năng phân tích | Chi phí và cách biểu diễn kết quả phức tạp hơn |

Không có họ parser nào luôn tốt nhất. Lựa chọn phụ thuộc grammar, yêu cầu hiệu năng, khả năng báo lỗi, độ dễ bảo trì và hệ sinh thái ngôn ngữ.

## 6. Ví dụ hoàn chỉnh với ANTLR

ANTLR là parser generator hỗ trợ sinh lexer, parser và các API duyệt parse tree cho nhiều ngôn ngữ đích. Ví dụ dưới đây dùng grammar kết hợp lexer và parser trong một file.

Tên file là Expr.g4, trùng với tên grammar Expr.

~~~antlr
grammar Expr;

program
    : statement* EOF
    ;

statement
    : ID ASSIGN expr SEMI       # AssignmentStatement
    | expr SEMI                 # ExpressionStatement
    ;

expr
    : expr op=(MUL | DIV) expr  # MulDiv
    | expr op=(ADD | SUB) expr  # AddSub
    | INT                       # Int
    | ID                        # Id
    | LPAREN expr RPAREN        # Parens
    ;

ASSIGN : '=';
SEMI   : ';';
MUL    : '*';
DIV    : '/';
ADD    : '+';
SUB    : '-';
LPAREN : '(';
RPAREN : ')';

INT : [0-9]+;
ID  : [a-zA-Z_][a-zA-Z_0-9]*;

WS : [ \t\r\n]+ -> skip;
~~~

### 6.1. Đọc grammar

- program là start rule trong ví dụ. Nó nhận 0 hoặc nhiều statement rồi yêu cầu EOF để bảo đảm toàn bộ đầu vào đã được tiêu thụ.
- statement có hai dạng: phép gán hoặc biểu thức độc lập, cả hai kết thúc bằng dấu chấm phẩy.
- expr mô tả phép nhân/chia, phép cộng/trừ, số nguyên, định danh và biểu thức trong ngoặc.
- Các rule lexer viết bằng chữ hoa xác định token.
- WS bỏ qua khoảng trắng, tab và xuống dòng.

ANTLR 4 hỗ trợ direct left recursion trong parser rule. Hai alternative đệ quy trái của expr cho phép công cụ xử lý độ ưu tiên toán tử; alternative nhân/chia được đặt trước cộng/trừ để biểu đạt độ ưu tiên cao hơn. Với grammar phức tạp, cần kiểm tra tài liệu ANTLR và kết quả sinh parser thay vì dựa vào thứ tự một cách máy móc.

### 6.2. Sinh parser

Sau khi cài ANTLR tool và runtime phù hợp, có thể sinh parser Java cùng visitor:

~~~bash
antlr4 -Dlanguage=Java -visitor Expr.g4
~~~

Tùy cấu hình, công cụ tạo các file như:

- ExprLexer.java
- ExprParser.java
- ExprVisitor.java
- ExprBaseVisitor.java
- File token và metadata phục vụ parser.

Tên và vị trí file phụ thuộc ngôn ngữ đích, tùy chọn generator và cấu trúc package. Phiên bản runtime nên tương thích với phiên bản tool đã dùng để sinh mã.

### 6.3. Dùng parser trong Java

Ví dụ khởi tạo lexer, token stream và parser:

~~~java
import org.antlr.v4.runtime.*;
import org.antlr.v4.runtime.tree.ParseTree;

public class ParseExpression {
    public static void main(String[] args) {
        String source = "total = 2 + 3 * 4;";

        CharStream input = CharStreams.fromString(source);
        ExprLexer lexer = new ExprLexer(input);
        CommonTokenStream tokens = new CommonTokenStream(lexer);
        ExprParser parser = new ExprParser(tokens);

        ParseTree tree = parser.program();
        System.out.println(tree.toStringTree(parser));
    }
}
~~~

Đoạn mã thực hiện các bước:

1. Chuyển chuỗi thành CharStream.
2. Lexer nhận ký tự và tạo token.
3. CommonTokenStream lưu/đệm token cho parser.
4. Parser gọi start rule program().
5. Parse tree được in ra để quan sát cấu trúc.

Ứng dụng thực tế nên cấu hình error listener và chính sách lỗi phù hợp. Ví dụ trên minh họa đường đi cơ bản; nó chưa đánh giá ý nghĩa của biến, kiểu dữ liệu hay giá trị biểu thức.

## 7. Parse tree và AST

Parser thường tạo parse tree (cây phân tích cú pháp) phản ánh các quy tắc grammar đã dùng để nhận diện đầu vào.

Với biểu thức:

~~~text
2 + 3 * 4
~~~

Parse tree khái niệm có thể có dạng:

~~~text
        expr (+)
       /   |    \
    expr   +    expr (*)
     |          /  |  \
     2        expr * expr
                |     |
                3     4
~~~

AST (Abstract Syntax Tree) thường lược bỏ chi tiết cú pháp không cần cho xử lý tiếp theo, chẳng hạn dấu ngoặc hoặc dấu chấm phẩy, và giữ cấu trúc có ý nghĩa cho ngôn ngữ.

AST khái niệm:

~~~text
Add
├── Integer(2)
└── Multiply
    ├── Integer(3)
    └── Integer(4)
~~~

Parse tree phục vụ kiểm tra cách grammar nhận diện chuỗi. AST thường phục vụ phân tích ngữ nghĩa, kiểm tra kiểu, tối ưu, biên dịch hoặc thực thi.

### 7.1. Không phải parser generator nào cũng tạo AST trực tiếp

Một số công cụ sinh parse tree hoặc các callback để người dùng tự xây AST. Một số công cụ cho phép gắn semantic action vào production. Cách tổ chức phụ thuộc generator.

Với ứng dụng có nhiều bước xử lý, việc tách AST khỏi parse tree thường giúp:

- Giữ mô hình ngữ nghĩa độc lập với chi tiết grammar.
- Thay đổi cú pháp mà ít ảnh hưởng các bước phía sau.
- Dễ viết unit test cho AST và semantic analysis.
- Dễ thực hiện visitor, interpreter hoặc code generator.

### 7.2. Visitor và listener

ANTLR có thể sinh visitor hoặc listener:

- **Visitor:** ứng dụng gọi các phương thức visit và quyết định thứ tự duyệt/cách kết hợp kết quả.
- **Listener:** parser walk cây và gọi callback khi đi vào hoặc đi ra khỏi rule.

Visitor phù hợp khi mỗi loại node cần trả về một kết quả, ví dụ giá trị biểu thức hoặc AST node. Listener hữu ích khi muốn phản ứng với sự kiện vào/ra rule và duy trì trạng thái duyệt.

Ví dụ một phần visitor đánh giá biểu thức số học:

~~~java
class EvalVisitor extends ExprBaseVisitor<Integer> {
    @Override
    public Integer visitInt(ExprParser.IntContext ctx) {
        return Integer.valueOf(ctx.INT().getText());
    }

    @Override
    public Integer visitParens(ExprParser.ParensContext ctx) {
        return visit(ctx.expr());
    }

    @Override
    public Integer visitMulDiv(ExprParser.MulDivContext ctx) {
        int left = visit(ctx.expr(0));
        int right = visit(ctx.expr(1));

        if (ctx.op.getType() == ExprParser.MUL) {
            return left * right;
        }
        return left / right;
    }

    @Override
    public Integer visitAddSub(ExprParser.AddSubContext ctx) {
        int left = visit(ctx.expr(0));
        int right = visit(ctx.expr(1));

        if (ctx.op.getType() == ExprParser.ADD) {
            return left + right;
        }
        return left - right;
    }
}
~~~

Visitor trên chỉ xử lý các dạng biểu thức số học đã khai báo. Nếu muốn xử lý ID, cần tra cứu biến từ môi trường; nếu muốn xử lý phép gán, cần định nghĩa visitor cho AssignmentStatement. Cũng cần xác định chính sách chia cho 0 và kiểu số phù hợp.

Ví dụ cho thấy parser chịu trách nhiệm cấu trúc; visitor thực hiện một cách diễn giải trên cấu trúc đó. Có thể viết visitor khác để tạo AST, kiểm tra kiểu hoặc sinh mã.

## 8. Độ ưu tiên và tính kết hợp của toán tử

Grammar phải mô tả rõ cách nhóm toán tử. Nếu không, biểu thức có thể được parse theo cấu trúc không như mong muốn hoặc grammar có thể bị mơ hồ.

### 8.1. Độ ưu tiên

Với:

~~~text
2 + 3 * 4
~~~

Ta thường muốn hiểu:

\[
2 + (3 \times 4) = 14
\]

chứ không phải:

\[
(2 + 3) \times 4 = 20
\]

Grammar có thể biểu đạt điều này bằng các tầng nonterminal:

~~~text
Expr   -> Expr ("+" | "-") Term | Term
Term   -> Term ("*" | "/") Factor | Factor
Factor -> INT | ID | "(" Expr ")"
~~~

Hoặc dùng precedence declaration/tính năng precedence của parser generator.

### 8.2. Tính kết hợp

Với phép trừ:

~~~text
10 - 3 - 2
~~~

Nếu kết hợp trái:

\[
(10 - 3) - 2 = 5
\]

Nếu kết hợp phải:

\[
10 - (3 - 2) = 9
\]

Grammar cần biểu đạt rõ tính kết hợp mong muốn. Với ANTLR direct left recursion, cấu trúc left-recursive thông thường tạo cách nhóm trái cho toán tử ở alternative tương ứng. Với Bison/Yacc, có thể khai báo %left, %right hoặc %nonassoc để xác định associativity và xử lý xung đột precedence.

### 8.3. Precedence declaration trong Bison

Một đoạn grammar Bison minh họa:

~~~bison
%left '+' '-'
%left '*' '/'

%%
expr:
      expr '+' expr
    | expr '-' expr
    | expr '*' expr
    | expr '/' expr
    | '(' expr ')'
    | NUMBER
    ;
~~~

Các khai báo precedence theo thứ tự từ thấp đến cao. Nhóm * và / được khai báo sau nên có độ ưu tiên cao hơn + và -; %left chỉ định kết hợp trái. Đây là fragment minh họa phần grammar, chưa phải một file Bison hoàn chỉnh vì chưa khai báo lexer, kiểu semantic value và start rule.

## 9. Ambiguity và conflict

Grammar mơ hồ (ambiguous grammar) nếu có một chuỗi đầu vào có nhiều hơn một parse tree hoặc nhiều dẫn xuất trái nhất tương ứng theo định nghĩa grammar.

Ví dụ grammar:

~~~text
Expr -> Expr "+" Expr
      | Expr "*" Expr
      | INT
~~~

Với 2 + 3 * 4, nếu không có quy tắc precedence, grammar có thể cho phép nhiều cách nhóm:

- 2 + (3 * 4)
- (2 + 3) * 4

### 9.1. Parser conflict

Một parser generator có thể báo conflict khi bảng phân tích hoặc chiến lược quyết định của nó không chọn được một hành động duy nhất theo grammar và thuật toán.

Hai conflict thường gặp trong parser LR:

- **Shift/reduce conflict:** parser có thể shift token tiếp theo hoặc reduce phần đã đọc.
- **Reduce/reduce conflict:** có nhiều production có thể được reduce tại cùng trạng thái.

Conflict không phải lúc nào cũng có nghĩa grammar sai, nhưng cần được giải thích. Một số generator có quy tắc mặc định để chọn hành động; dựa vào mặc định mà không hiểu ngữ nghĩa có thể làm parser chấp nhận cấu trúc ngoài ý muốn.

### 9.2. Cách xử lý ambiguity và conflict

Có thể:

1. Viết lại grammar để biểu đạt precedence và associativity.
2. Tách nonterminal theo tầng ưu tiên.
3. Dùng precedence declaration nếu generator hỗ trợ.
4. Dùng lookahead hoặc predicate có kiểm soát nếu công cụ cho phép.
5. Chọn một parser strategy phù hợp với ngôn ngữ.
6. Thêm test cho chuỗi gây conflict và kiểm tra parse tree.

Không nên chỉ tắt warning. Mỗi conflict cần được hiểu và có chủ đích.

## 10. Left recursion và cách chuyển đổi grammar

Left recursion xảy ra khi một nonterminal có thể dẫn xuất ra chính nó ở vị trí đầu tiên:

~~~text
Expr -> Expr "+" Term | Term
~~~

Grammar này tự nhiên cho phép biểu diễn phép cộng theo kết hợp trái và phù hợp với nhiều parser bottom-up. Tuy nhiên, parser LL truyền thống không thể xử lý trực tiếp left recursion theo cách top-down đơn giản vì có thể gọi lặp vô hạn.

### 10.1. Loại bỏ left recursion trực tiếp

Dạng tổng quát:

~~~text
A -> A alpha | beta
~~~

có thể chuyển thành:

~~~text
A  -> beta A'
A' -> alpha A' | epsilon
~~~

Ví dụ:

~~~text
Expr -> Expr "+" Term | Term
~~~

Chuyển thành:

~~~text
Expr     -> Term ExprTail
ExprTail -> "+" Term ExprTail | epsilon
~~~

Về ngôn ngữ được sinh ra, hai grammar có thể tương đương. Tuy nhiên, parse tree sẽ có hình dạng khác; nếu ứng dụng phụ thuộc cấu trúc tree, cần điều chỉnh bước tạo AST.

### 10.2. Left recursion gián tiếp

Left recursion có thể đi qua nhiều nonterminal:

~~~text
A -> B alpha
B -> A beta | gamma
~~~

Đây là trường hợp gián tiếp. Cách chuyển đổi thường phức tạp hơn việc xử lý một production đơn. Một số generator hỗ trợ một số dạng left recursion; số khác yêu cầu grammar phải được viết lại.

Hãy kiểm tra tài liệu generator và thông báo lỗi cụ thể. Không được giả định mọi parser generator đều hỗ trợ cùng một dạng recursion.

## 11. Lexical rules: xác định token chính xác

Grammar parser chỉ làm việc tốt khi tầng lexer xác định token nhất quán.

### 11.1. Longest match và thứ tự rule

Nhiều lexer áp dụng nguyên tắc lấy đoạn khớp dài nhất (maximal munch). Khi hai rule khớp cùng độ dài, thứ tự rule hoặc độ ưu tiên của công cụ có thể quyết định token.

Ví dụ ngôn ngữ có keyword if và identifier ifCount. Nếu if là keyword và ifCount là identifier, lexer cần nhận diện token đúng. Với lexer dùng longest match, ifCount thường được nhận là một identifier dài hơn keyword if. Với trường hợp chuỗi đúng bằng if, cần quy tắc keyword ưu tiên hơn identifier hoặc xử lý keyword sau khi nhận identifier.

### 11.2. Comment và khoảng trắng

Comment có thể:

- Bị bỏ qua hoàn toàn.
- Được giữ trong hidden channel để phục vụ formatter hoặc công cụ IDE.
- Được giữ trong token stream nếu ứng dụng cần tái tạo văn bản.

Khoảng trắng cũng có thể được bỏ qua hoặc giữ lại tùy mục đích. Một formatter hoặc refactoring tool thường cần thông tin nguồn phong phú hơn một compiler chỉ cần cấu trúc cú pháp.

### 11.3. Vị trí nguồn

Lexer nên giữ line, column hoặc offset cho token. Parser dùng thông tin đó để chỉ ra lỗi gần đúng vị trí người dùng cần sửa.

Nếu token chỉ chứa loại và giá trị mà không giữ vị trí, việc tạo diagnostic, highlight hoặc mapping AST về source code sẽ khó hơn.

## 12. Lỗi cú pháp và phục hồi

Một parser thực tế cần xử lý đầu vào không hợp lệ. Lỗi có thể đến từ:

- Ký tự không thuộc bất kỳ token nào.
- Token không hợp lệ tại vị trí hiện tại.
- Thiếu dấu đóng ngoặc hoặc dấu kết thúc câu lệnh.
- Token thừa sau khi một cấu trúc đã hoàn thành.
- Cấu trúc lồng nhau sai thứ tự.

### 12.1. Fail-fast và error recovery

**Fail-fast** dừng phân tích ở lỗi đầu tiên. Cách này đơn giản và phù hợp với một số giao thức hoặc định dạng cấu hình cần từ chối toàn bộ tài liệu.

**Error recovery** cố gắng đồng bộ tại một token mốc để tiếp tục phân tích phần còn lại. Ví dụ, trong ngôn ngữ câu lệnh kết thúc bằng dấu chấm phẩy, parser có thể bỏ qua token đến dấu chấm phẩy tiếp theo rồi tiếp tục.

Phục hồi giúp IDE hoặc compiler hiển thị nhiều lỗi trong một lần chạy, nhưng cây parse sau phục hồi có thể chứa node lỗi hoặc cấu trúc giả định. Không nên thực thi AST có lỗi nếu chính sách ngôn ngữ không cho phép.

### 12.2. Diagnostic tốt

Thông báo lỗi nên cung cấp:

- Vị trí lỗi.
- Token thực tế gặp phải.
- Những token hoặc cấu trúc được mong đợi nếu có thể xác định.
- Ngữ cảnh cú pháp gần vị trí lỗi.
- Gợi ý sửa nếu có căn cứ.

Thông báo “syntax error” chung chung thường khó giúp người dùng. Tuy nhiên, không nên đưa ra gợi ý quá tự tin nếu parser không có đủ thông tin để suy ra ý định.

### 12.3. Error production

Một số grammar có thể khai báo cấu trúc phục hồi riêng, chẳng hạn một node lỗi cho câu lệnh bị sai nhưng vẫn đồng bộ ở dấu kết thúc. Cách viết phụ thuộc generator; error production cần được kiểm thử vì có thể làm grammar chấp nhận đầu vào lỗi theo cách ngoài ý muốn.

## 13. Semantic analysis nằm sau parsing

Parser xác nhận cấu trúc cú pháp, không nhất thiết xác nhận ý nghĩa chương trình.

Ví dụ:

~~~text
unknownValue + 1;
~~~

Chuỗi này có thể hợp lệ về cú pháp vì unknownValue là ID và phép cộng nhận hai biểu thức. Nhưng nếu biến chưa được khai báo, chương trình có thể sai về ngữ nghĩa.

Các bước sau parsing có thể gồm:

1. Tạo AST.
2. Xây symbol table và scope.
3. Kiểm tra biến/hàm đã khai báo.
4. Kiểm tra kiểu dữ liệu.
5. Kiểm tra số lượng và kiểu tham số.
6. Kiểm tra quy tắc nghiệp vụ hoặc quyền truy cập.
7. Sinh bytecode, mã máy, truy vấn hoặc kế hoạch thực thi.

Tách cú pháp khỏi ngữ nghĩa giúp grammar tập trung mô tả cấu trúc và giúp các quy tắc nghiệp vụ được kiểm tra ở lớp phù hợp.

## 14. Semantic action trong grammar

Một số parser generator cho phép nhúng mã xử lý vào production, ví dụ tính giá trị ngay khi reduce hoặc xây node AST.

Ưu điểm:

- Có thể triển khai nhanh cho grammar nhỏ.
- Dễ truyền giá trị giữa các production.
- Có thể tạo kết quả ngay trong quá trình parse.

Hạn chế:

- Grammar bị gắn chặt với ngôn ngữ đích.
- Mã xử lý làm đặc tả cú pháp khó đọc.
- Khó tái sử dụng cùng grammar cho nhiều mục tiêu như AST, formatter và interpreter.
- Tác dụng phụ trong action có thể làm việc phục hồi lỗi hoặc backtracking khó dự đoán.

Với ứng dụng lớn, thường nên giữ grammar tập trung vào cú pháp và đặt logic tạo AST/kiểm tra ngữ nghĩa trong visitor, listener hoặc lớp riêng. Semantic action vẫn có thể phù hợp khi generator và mục tiêu dự án yêu cầu.

## 15. Các parser generator tiêu biểu

| Công cụ | Hệ sinh thái / cách tiếp cận | Trường hợp thường gặp |
|---|---|---|
| ANTLR | Sinh lexer, parser và visitor/listener; hỗ trợ nhiều target language | DSL, ngôn ngữ cấu hình, parser ứng dụng |
| GNU Bison | Parser generator họ LR; thường kết hợp lexer như Flex | Compiler, công cụ dòng lệnh, ngôn ngữ C/C++ |
| Yacc | Parser generator truyền thống kiểu LALR | Hệ thống Unix và ngôn ngữ C |
| JavaCC | Parser generator cho Java, grammar theo phong cách top-down | Parser Java và DSL |
| PEG generators | Sinh parser từ Parsing Expression Grammar | DSL, parser có ordered choice |

Tên công cụ không tự quyết định chất lượng parser. Cần đánh giá:

- Grammar hiện tại có biểu đạt được không?
- Có cần sinh lexer hay chỉ parser?
- Có hỗ trợ ngôn ngữ triển khai mong muốn không?
- Có visitor/listener hoặc API tạo AST phù hợp không?
- Diagnostic và error recovery có đủ tốt không?
- Runtime có kích thước và hiệu năng phù hợp không?
- Cách build và versioning có dễ tích hợp không?

## 16. Kiểm thử grammar và parser

Grammar là một phần của hợp đồng ngôn ngữ. Thay đổi grammar có thể làm thay đổi chuỗi được chấp nhận, parse tree, precedence hoặc diagnostic. Vì vậy, cần kiểm thử độc lập.

### 16.1. Kiểm thử đầu vào hợp lệ

Tạo test cho:

- Mỗi production quan trọng.
- Mỗi nhánh lựa chọn.
- Cấu trúc lồng nhau.
- Biểu thức có nhiều toán tử.
- Biểu thức có dấu ngoặc.
- Chuỗi rỗng hoặc danh sách rỗng nếu grammar cho phép.
- Token ở ranh giới như keyword và identifier.

### 16.2. Kiểm thử đầu vào không hợp lệ

Tạo test cho:

- Thiếu token bắt buộc.
- Token sai vị trí.
- Thiếu dấu đóng ngoặc.
- Ký tự không được lexer nhận diện.
- Câu lệnh bị cắt giữa chừng.
- Token thừa sau cấu trúc hoàn chỉnh.

Kiểm tra parser từ chối hoặc phục hồi đúng theo chính sách. Nếu parser có error recovery, test phải xác nhận cả vị trí lỗi và trạng thái cây sau phục hồi.

### 16.3. Kiểm thử precedence và associativity

Với grammar biểu thức, cần test các chuỗi:

~~~text
2 + 3 * 4
10 - 3 - 2
(2 + 3) * 4
8 / 2 * 2
~~~

Không chỉ kiểm tra parse thành công; cần xác nhận AST có hình dạng mong muốn hoặc kết quả đánh giá đúng. Ví dụ, nếu phép trừ kết hợp trái thì 10 - 3 - 2 phải được hiểu là (10 - 3) - 2.

### 16.4. Golden tests cho parse tree hoặc AST

Có thể lưu kết quả AST kỳ vọng cho một số đầu vào đại diện. Khi grammar thay đổi, test so sánh cây mới với cây kỳ vọng để phát hiện thay đổi cấu trúc ngoài dự kiến.

Nếu AST là hợp đồng ổn định cho các bước sau, golden test nên tập trung vào AST thay vì parse tree chi tiết, vì parse tree thường thay đổi khi grammar được refactor.

### 16.5. Property-based và fuzz testing

Với ngôn ngữ phức tạp, có thể sinh ngẫu nhiên chuỗi token hoặc AST hợp lệ rồi chuyển thành văn bản, parse lại và so sánh cấu trúc. Fuzz testing có thể tìm trường hợp parser crash, vòng lặp hoặc sử dụng bộ nhớ bất thường.

Các test này bổ sung cho bộ test ví dụ, không thay thế việc xác định ngữ nghĩa grammar.

## 17. Hiệu năng và giới hạn

Hiệu năng parser phụ thuộc:

- Thuật toán parsing và grammar.
- Lookahead, backtracking hoặc số trạng thái.
- Độ dài đầu vào và độ sâu cấu trúc lồng nhau.
- Chi phí tạo token, parse tree và AST.
- Cách xử lý comment, whitespace và vị trí nguồn.
- Error recovery và diagnostic.

Một số nguyên tắc:

- Tránh grammar có backtracking quá lớn nếu parser strategy bị ảnh hưởng.
- Đặt precedence rõ ràng để giảm ambiguity.
- Tránh semantic action có tác dụng phụ khi parser có thể thử lại nhánh.
- Đặt giới hạn độ sâu hoặc kích thước đầu vào nếu xử lý dữ liệu không tin cậy.
- Đo trên corpus đại diện thay vì chỉ dùng biểu thức ngắn.

Không nên khẳng định một họ parser luôn có độ phức tạp tốt nhất cho mọi grammar. LL/LR/PEG/GLR có giả định và chi phí khác nhau; grammar và cấu hình cụ thể quyết định kết quả.

## 18. Duy trì grammar khi ngôn ngữ thay đổi

Khi thêm cú pháp mới, cần xem xét ảnh hưởng tới:

- Token hiện có và thứ tự nhận diện.
- Các production cũ.
- Ambiguity hoặc conflict mới.
- Precedence và associativity.
- AST và visitor/listener được sinh ra.
- Diagnostic và error recovery.
- Các client hoặc tài liệu đang dựa vào grammar cũ.

### 18.1. Versioning

Nếu grammar là hợp đồng của DSL hoặc cấu hình được lưu lâu dài, thay đổi có thể ảnh hưởng file cũ. Hãy xác định:

- Thay đổi nào tương thích ngược?
- Cú pháp nào bị loại bỏ?
- Có cần version field trong tài liệu đầu vào không?
- Có cần migration hoặc parser cho phiên bản cũ không?
- Parser và grammar version nào đã tạo ra AST hoặc artifact?

### 18.2. Generated code trong build

Nên để build tái tạo parser từ grammar theo quy trình xác định:

- Pin phiên bản generator và runtime.
- Lưu grammar trong source control.
- Tự động sinh mã trong build hoặc kiểm tra mã sinh có đồng bộ.
- Không chỉnh tay file generated vì lần sinh tiếp theo sẽ ghi đè.
- Kiểm thử parser sau mỗi thay đổi grammar.

Nếu repository lưu cả generated code, cần có quy ước rõ khi nào phải commit mã sinh và cách phát hiện khác biệt với output của generator.

## 19. Khi nào nên dùng parser generator?

Parser generator phù hợp khi:

- Ngôn ngữ có cấu trúc lồng nhau hoặc nhiều quy tắc.
- Grammar cần được đọc, review và quản lý như đặc tả.
- Cần parser ổn định cho DSL, cấu hình hoặc ngôn ngữ truy vấn.
- Cần nhiều parser target hoặc API duyệt cây.
- Cần báo lỗi cú pháp có vị trí và phục hồi.
- Grammar sẽ được mở rộng theo thời gian.

Parser thủ công có thể hợp lý khi:

- Định dạng rất nhỏ và tuyến tính.
- Cú pháp chỉ gồm một vài token đơn giản.
- Không cần parse tree hay cấu trúc lồng nhau.
- Chi phí thêm toolchain và runtime lớn hơn lợi ích.

Không nên chọn parser generator chỉ vì nó phổ biến. Hãy đánh giá độ phức tạp ngôn ngữ, khả năng bảo trì, diagnostic và tích hợp build.

## 20. Quy trình thực hành từ grammar đến parser

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. Viết ví dụ đầu vào hợp lệ và không hợp lệ trước khi viết grammar.
2. Xác định token, keyword, literal, identifier, comment và whitespace.
3. Chọn start rule và các nonterminal đại diện cho cấu trúc lớn.
4. Viết grammar theo notation mà generator hỗ trợ.
5. Chạy generator và đọc toàn bộ warning/conflict.
6. Sửa ambiguity, precedence, associativity và recursion.
7. Sinh parser, biên dịch cùng runtime.
8. Parse bộ ví dụ và kiểm tra parse tree.
9. Tạo AST hoặc visitor/listener cho xử lý tiếp theo.
10. Kiểm tra ngữ nghĩa độc lập với cú pháp.
11. Viết test hợp lệ, không hợp lệ, precedence và regression.
12. Tích hợp generation vào build và quản lý phiên bản grammar.

~~~mermaid
flowchart TD
    A["Ví dụ ngôn ngữ"] --> B["Thiết kế token và grammar"]
    B --> C["Chọn parser generator"]
    C --> D["Sinh lexer/parser"]
    D --> E{"Grammar có warning/conflict?"}
    E -->|Có| F["Sửa grammar và kiểm tra lại"]
    F --> D
    E -->|Không| G["Parse test corpus"]
    G --> H["Xây AST và semantic checks"]
    H --> I["Regression và tích hợp build"]
~~~

## 21. Bài tập tự kiểm tra

### Bài 1: Nhận diện token

Cho đầu vào count = 12 + value;. Hãy liệt kê lexeme, token type và vị trí tương đối của từng token. Xác định phần nào thuộc nhiệm vụ lexer và phần nào thuộc parser.

### Bài 2: Viết grammar

Viết grammar đơn giản cho câu lệnh gán có dạng identifier = integer;. Mở rộng để vế phải có phép cộng hai biểu thức.

### Bài 3: Precedence

Với biểu thức 2 + 3 * 4, vẽ AST mong muốn. Viết grammar có tầng Expr, Term và Factor để phép nhân có độ ưu tiên cao hơn phép cộng.

### Bài 4: Left recursion

Cho rule Expr -> Expr "+" Term | Term. Giải thích vì sao parser LL truyền thống gặp vấn đề và chuyển rule sang dạng không đệ quy trái.

### Bài 5: Ambiguity

Cho grammar Expr -> Expr "+" Expr | Expr "*" Expr | INT. Chỉ ra hai cách parse có thể có cho 2 + 3 * 4. Đề xuất cách làm rõ precedence.

### Bài 6: Parse tree và AST

Giải thích vì sao parse tree có thể chứa node cho dấu ngoặc hoặc dấu chấm phẩy trong khi AST có thể lược bỏ chúng. Nêu một trường hợp ứng dụng cần giữ thông tin nguồn.

### Bài 7: Kiểm thử parser

Đề xuất ít nhất năm test hợp lệ, năm test không hợp lệ và hai test precedence cho một DSL cấu hình nhỏ. Xác định test nào cần so sánh AST thay vì chỉ kiểm tra parse thành công.

## 22. Ghi nhớ

Parser generator chuyển grammar thành parser. Lexer nhận diện token từ ký tự; parser kiểm tra thứ tự token và tạo parse tree; ứng dụng có thể chuyển parse tree thành AST rồi thực hiện semantic analysis hoặc diễn giải chương trình.

Grammar là đặc tả khai báo của cú pháp. Chất lượng parser phụ thuộc cách mô hình hóa terminal/nonterminal, lựa chọn parser strategy, xử lý precedence, associativity, ambiguity và lỗi. Khi grammar thay đổi, cần sinh lại parser, kiểm thử AST/diagnostic và bảo đảm build sử dụng đúng phiên bản grammar cùng generator runtime.
