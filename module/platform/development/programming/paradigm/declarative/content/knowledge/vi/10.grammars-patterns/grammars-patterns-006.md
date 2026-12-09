# Luật sinh và cây cú pháp của một ngôn ngữ

Một ngôn ngữ lập trình hoặc ngôn ngữ cấu hình cần có quy tắc xác định chuỗi ký tự nào được xem là một chương trình hợp lệ. Những quy tắc đó được mô tả bằng **văn phạm hình thức** (formal grammar). Văn phạm nêu các thành phần có thể xuất hiện và cách chúng kết hợp với nhau; bộ phân tích cú pháp (parser) dùng các quy tắc này để kiểm tra đầu vào và tạo cấu trúc biểu diễn chương trình.

Trong lập trình khai báo, văn phạm có vai trò đặc biệt rõ: người thiết kế ngôn ngữ định nghĩa những dạng biểu thức, truy vấn, quy tắc hoặc cấu hình được phép viết. Parser nhận dạng cấu trúc đó và chuyển nó thành cây cú pháp để các bước tiếp theo kiểm tra kiểu, ràng buộc, ý nghĩa và cách thực thi.

## 1. Văn phạm hình thức mô tả điều gì?

Một văn phạm hình thức có thể được mô tả bằng bộ bốn:

\[
G=(N,\Sigma,P,S)
\]

Trong đó:

- **N** (nonterminals): tập ký hiệu không kết thúc, đại diện cho các cấu trúc cần định nghĩa, chẳng hạn Expression, Statement hoặc Value.
- **Σ** (terminals): tập ký hiệu kết thúc, là những ký hiệu không được mở rộng thêm, chẳng hạn từ khóa, dấu ngoặc, toán tử hoặc token NUMBER.
- **P** (productions): tập luật sinh, cho biết một ký hiệu không kết thúc có thể được thay bằng cấu trúc nào.
- **S** (start symbol): ký hiệu bắt đầu, đại diện cho toàn bộ cấu trúc cần phân tích.

N và Σ không giao nhau. Một luật sinh trong văn phạm phi ngữ cảnh (context-free grammar, CFG) thường có dạng:

\[
A \rightarrow \alpha
\]

Ở đây A là một ký hiệu không kết thúc, còn α là chuỗi gồm ký hiệu kết thúc và không kết thúc, có thể rỗng.

Ví dụ:

~~~text
Expression -> Expression "+" Term
Expression -> Term
Term       -> Term "*" Factor
Term       -> Factor
Factor     -> NUMBER
Factor     -> IDENTIFIER
Factor     -> "(" Expression ")"
~~~

Các luật cho biết một Expression có thể là một phép cộng hoặc một Term; một Term có thể là phép nhân hoặc một Factor; một Factor có thể là số, định danh hoặc biểu thức trong ngoặc.

Văn phạm mô tả tập chuỗi hợp lệ. Nó không quy định parser phải đọc từ trái sang phải bằng đệ quy, dùng stack hay dùng thuật toán nào. Đó là lựa chọn ở bước triển khai parser.

## 2. Ký hiệu kết thúc và không kết thúc

Hai loại ký hiệu có vai trò khác nhau:

| Loại ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| Không kết thúc | Một cấu trúc có thể được mở rộng bằng luật sinh | Expression, Term, Statement |
| Kết thúc | Thành phần cuối cùng xuất hiện trong chuỗi đầu vào | +, *, (, ), NUMBER, IDENTIFIER |

Khi viết grammar, tên không kết thúc thường được đặt trong dấu ngoặc nhọn trong BNF, chẳng hạn <expression>. Các từ khóa và dấu câu được đặt trong dấu nháy hoặc được quy ước là token.

Một parser thường không nhận từng ký tự trực tiếp. Trước đó, bộ phân tích từ vựng (lexer) gom ký tự thành token:

~~~text
Tổng ký tự:  price >= 100 && active
Token:       IDENT  GE  NUMBER  AND_AND  IDENT
Giá trị:     price  >=  100     &&       active
~~~

Khi đó, grammar cú pháp có thể dùng các token như IDENT, NUMBER, GE và AND_AND làm ký hiệu kết thúc. Việc nhận diện chữ số, chuỗi, khoảng trắng, comment và định danh thường thuộc về lexer; cách các token kết hợp thành biểu thức thuộc về parser.

Tách lexer và parser giúp phân chia hai loại quy tắc:

- Quy tắc từ vựng: một định danh có dạng ký tự nào, số có dấu thập phân ra sao, chuỗi được escape thế nào.
- Quy tắc cú pháp: một phép so sánh cần một vế trái, toán tử và vế phải; một khai báo cần tên, dấu phân cách và giá trị.

Ranh giới cụ thể phụ thuộc thiết kế ngôn ngữ. Một số parser kết hợp cả hai giai đoạn, nhưng hai trách nhiệm vẫn nên được phân biệt khi mô tả ngôn ngữ.

## 3. Luật sinh và quá trình dẫn xuất

**Luật sinh** (production rule) cho biết cách thay một ký hiệu không kết thúc bằng một chuỗi ký hiệu khác. Quá trình áp dụng luật sinh được gọi là **dẫn xuất** (derivation).

Ký hiệu:

- \(A \Rightarrow \alpha\): có thể thay A bằng α bằng một luật sinh.
- \(A \Rightarrow^* \beta\): có thể áp dụng không hoặc nhiều lần luật sinh để biến A thành β.
- \(A \Rightarrow^+ \beta\): cần ít nhất một lần áp dụng luật sinh.

Một chuỗi chỉ gồm ký hiệu kết thúc được sinh từ S là một câu (sentence) của ngôn ngữ. Tập tất cả các chuỗi như vậy là ngôn ngữ được văn phạm sinh ra:

\[
L(G)=\{w\in\Sigma^* \mid S\Rightarrow^*w\}
\]

Ví dụ, với grammar:

~~~text
Expression -> Expression "+" Term
Expression -> Term
Term       -> NUMBER
~~~

Ta có thể dẫn xuất chuỗi 12 + 30:

~~~text
Expression
=> Expression + Term
=> Term + Term
=> NUMBER + Term
=> NUMBER + NUMBER
~~~

Grammar kết thúc ở hai token NUMBER. Lexer đã nhận diện các lexeme 12 và 30, nên luồng token thực tế là NUMBER(12), dấu cộng và NUMBER(30). Lexer gắn giá trị hoặc đoạn văn bản nguồn vào token; grammar không có luật sinh thay token NUMBER thành các chữ số.

### 3.1. Dẫn xuất trái nhất và phải nhất

Trong một dạng câu còn chứa nhiều ký hiệu không kết thúc, ta có thể chọn mở rộng ký hiệu bên trái nhất hoặc bên phải nhất:

- **Dẫn xuất trái nhất** (leftmost derivation): luôn mở rộng ký hiệu không kết thúc nằm trái nhất.
- **Dẫn xuất phải nhất** (rightmost derivation): luôn mở rộng ký hiệu không kết thúc nằm phải nhất.

Hai cách có thể tạo cùng một chuỗi cuối nhưng khác thứ tự áp dụng luật. Chúng hữu ích khi nghiên cứu parser top-down và bottom-up.

Điều quan trọng là chuỗi cuối được sinh ra phải thuộc ngôn ngữ của grammar. Một dãy ký hiệu trung gian chưa phải chương trình hoàn chỉnh vì vẫn còn các ký hiệu không kết thúc cần mở rộng.

## 4. BNF và EBNF

BNF (Backus-Naur Form) là ký pháp phổ biến để ghi các luật sinh. Ví dụ:

~~~text
<assignment> ::= <identifier> "=" <expression>
<expression> ::= <number> | <identifier>
~~~

Ký hiệu ::= có nghĩa “được định nghĩa là”; dấu | biểu thị lựa chọn giữa các nhánh.

EBNF (Extended BNF) bổ sung ký hiệu rút gọn cho những cấu trúc thường gặp:

| Ký hiệu EBNF | Ý nghĩa |
|---|---|
| A = B, C ; | B rồi đến C |
| A = B \| C ; | B hoặc C |
| [ A ] | A là tùy chọn, xuất hiện 0 hoặc 1 lần |
| { A } | A có thể lặp 0 hoặc nhiều lần |
| ( A \| B ) | Nhóm lựa chọn A hoặc B |
| "while" | Ký hiệu kết thúc là từ khóa while |

Ví dụ danh sách số nguyên:

~~~text
IntegerList = Integer, { ",", Integer } ;
Integer     = Digit, { Digit } ;
Digit       = "0" | "1" | "2" | "3" | "4"
            | "5" | "6" | "7" | "8" | "9" ;
~~~

Grammar này mô tả danh sách có ít nhất một số nguyên, các số phân cách bằng dấu phẩy. Nó chấp nhận 7, 7,12 và 7,12,305; không chấp nhận chuỗi rỗng hoặc dấu phẩy ở cuối.

EBNF làm grammar ngắn và dễ đọc hơn, nhưng các dấu ngoặc vuông, ngoặc nhọn và dấu phẩy ở đây là ký hiệu siêu ngôn ngữ dùng để mô tả grammar. Chúng không nhất thiết là ký tự xuất hiện trong đầu vào.

## 5. Ví dụ grammar cho biểu thức số học

Biểu thức số học là ví dụ điển hình để thấy grammar mô tả được cấu trúc và độ ưu tiên toán tử.

Ta muốn ngôn ngữ hỗ trợ:

- Số và định danh.
- Phép cộng, trừ.
- Phép nhân, chia.
- Dấu ngoặc.
- Dấu trừ một ngôi.

Một grammar phân tầng có thể viết bằng EBNF:

~~~text
Expression = Term, { ("+" | "-"), Term } ;
Term       = Unary, { ("*" | "/"), Unary } ;
Unary      = [ "-" ], Primary ;
Primary    = NUMBER
           | IDENTIFIER
           | "(", Expression, ")" ;
~~~

Phân tầng có ý nghĩa:

- Expression xử lý cộng và trừ.
- Term xử lý nhân và chia.
- Unary xử lý dấu âm một ngôi.
- Primary xử lý số, định danh và biểu thức trong ngoặc.

Vì Term nằm bên trong Expression, toán tử nhân/chia được phân tích ở tầng sâu hơn và có độ ưu tiên cao hơn cộng/trừ. Dấu ngoặc cho phép một Expression trở thành Primary, nên có thể thay đổi thứ tự nhóm.

### 5.1. Đọc cấu trúc biểu thức

Với đầu vào:

~~~text
a + b * c
~~~

Grammar phân tích vế phải của phép cộng thành một Term; Term đó gồm b nhân c. Cấu trúc cây có thể biểu diễn:

~~~text
Expression
├── Term
│   └── Unary
│       └── Primary
│           └── IDENTIFIER(a)
├── +
└── Term
    ├── Unary
    │   └── Primary
    │       └── IDENTIFIER(b)
    ├── *
    └── Unary
        └── Primary
            └── IDENTIFIER(c)
~~~

Do đó, biểu thức được hiểu là:

\[
a + (b \times c)
\]

Nếu muốn tính (a+b)×c, người viết phải dùng dấu ngoặc:

~~~text
(a + b) * c
~~~

Grammar không chỉ kiểm tra dấu ngoặc có cân bằng hay không; nó còn xác định dấu ngoặc làm thay đổi cấu trúc nhóm như thế nào.

## 6. Cây cú pháp và cây phân tích

**Cây phân tích cú pháp** (parse tree hoặc concrete syntax tree, CST) biểu diễn quá trình cấu trúc đầu vào theo các luật sinh:

- Nút trong thường là ký hiệu không kết thúc.
- Nút lá là token hoặc ký hiệu kết thúc.
- Các nút con xuất hiện theo thứ tự của vế phải trong luật sinh được áp dụng.

Với biểu thức a + b * c, cây phân tích giữ lại các tầng Expression, Term, Unary, Primary và các dấu toán tử. Cây này cho biết vì sao chuỗi đầu vào hợp lệ theo grammar.

Cây phân tích hữu ích cho:

- Kiểm tra cấu trúc đầu vào.
- Báo lỗi tại vị trí cú pháp không hợp lệ.
- Giữ thông tin dấu ngoặc, dấu phân cách và từ khóa.
- Tái tạo hoặc định dạng lại văn bản nguồn.
- Hỗ trợ công cụ chỉnh sửa, refactor và phân tích mã.

Không phải mọi parser đều tạo CST đầy đủ. Một parser có thể xây trực tiếp một cấu trúc gọn hơn nếu ứng dụng không cần giữ toàn bộ chi tiết cú pháp.

## 7. Abstract Syntax Tree (AST)

**Cây cú pháp trừu tượng** (Abstract Syntax Tree, AST) giữ cấu trúc có ý nghĩa đối với chương trình, đồng thời bỏ bớt chi tiết cú pháp không cần cho các bước xử lý sau.

Với a + b * c, AST có thể là:

~~~text
Add
├── Name("a")
└── Multiply
    ├── Name("b")
    └── Name("c")
~~~

AST không cần giữ các nút trung gian như Expression, Term, Unary nếu chúng chỉ phục vụ grammar. Nó cũng thường không cần giữ dấu ngoặc vì cấu trúc cây đã thể hiện cách nhóm.

| Tiêu chí | Parse tree / CST | AST |
|---|---|---|
| Mục đích | Thể hiện cấu trúc cú pháp theo grammar | Thể hiện cấu trúc có ý nghĩa của chương trình |
| Nút trung gian | Thường giữ các nonterminal của grammar | Có thể được rút gọn |
| Dấu câu, ngoặc | Có thể được giữ lại | Thường được loại bỏ nếu không cần |
| Sử dụng | Phân tích cú pháp, formatter, công cụ nguồn | Kiểm tra ngữ nghĩa, tối ưu, biên dịch, thực thi |

Ví dụ, hai cách viết:

~~~text
a + (b * c)
a+b*c
~~~

có thể tạo AST giống nhau nếu grammar quy định cùng cách nhóm và dấu ngoặc không mang ý nghĩa bổ sung.

AST là điểm nối giữa cú pháp và các giai đoạn ngữ nghĩa. Từ AST, hệ thống có thể kiểm tra tên biến, kiểu dữ liệu, phạm vi, quyền truy cập và ràng buộc nghiệp vụ.

## 8. Nhập nhằng trong văn phạm

Một grammar được gọi là **nhập nhằng** (ambiguous) nếu tồn tại ít nhất một chuỗi có nhiều hơn một cây phân tích cú pháp khác nhau (tương đương có nhiều dẫn xuất trái nhất hoặc phải nhất khác nhau).

Ví dụ grammar sau nhập nhằng:

~~~text
Expression -> Expression "+" Expression
Expression -> Expression "*" Expression
Expression -> IDENTIFIER
~~~

Với chuỗi:

~~~text
a + b * c
~~~

có thể tạo hai cách nhóm:

~~~text
Add
├── a
└── Multiply
    ├── b
    └── c
~~~

và:

~~~text
Multiply
├── Add
│   ├── a
│   └── b
└── c
~~~

Hai cây tương ứng với a+(b*c) và (a+b)*c. Nếu ngôn ngữ không định nghĩa cách ưu tiên, parser không thể suy ra ý định của người viết chỉ từ grammar này.

Nhập nhằng không nhất thiết làm cho mọi parser thất bại, nhưng nó khiến ngữ nghĩa của một chuỗi không được xác định duy nhất nếu không có quy tắc bổ sung.

### 8.1. Loại bỏ nhập nhằng bằng phân tầng grammar

Có thể tách các mức ưu tiên:

~~~text
Expression -> Expression "+" Term | Term
Term       -> Term "*" Factor | Factor
Factor     -> IDENTIFIER | "(" Expression ")"
~~~

Expression xử lý cộng; Term xử lý nhân; Factor là đơn vị cơ bản. Vì phép nhân nằm trong Term, nó được nhóm trước phép cộng.

### 8.2. Quy định tính kết hợp

Độ ưu tiên xác định toán tử nào được nhóm trước khi có nhiều loại toán tử. **Tính kết hợp** (associativity) xác định cách nhóm các toán tử cùng mức ưu tiên.

Với phép trừ:

~~~text
a - b - c
~~~

Nếu trừ kết hợp trái, cây là:

~~~text
Subtract
├── Subtract
│   ├── a
│   └── b
└── c
~~~

nghĩa là (a-b)-c. Nếu kết hợp phải, cây sẽ biểu diễn a-(b-c), thường cho kết quả khác.

Một grammar đệ quy trái như:

~~~text
Expression -> Expression "-" Term | Term
~~~

thể hiện cách nhóm trái tự nhiên. Với toán tử lũy thừa thường kết hợp phải, có thể dùng:

~~~text
Power -> Primary "^" Power | Primary
~~~

để nhóm a ^ b ^ c thành a^(b^c).

Độ ưu tiên và tính kết hợp phải được xem là một phần của đặc tả ngôn ngữ, không nên để phụ thuộc vào tình cờ của cách viết parser.

## 9. Đệ quy trái và parser đệ quy xuống

Grammar biểu thức thường dùng đệ quy trái để biểu diễn phép toán kết hợp trái:

~~~text
Expression -> Expression "+" Term | Term
~~~

Tuy nhiên, parser đệ quy xuống (recursive descent) đơn giản có thể gọi lại chính hàm parseExpression mà không tiêu thụ token nào trước, dẫn đến đệ quy vô hạn.

Để phù hợp với recursive descent, có thể loại bỏ đệ quy trái bằng cách chuyển sang dạng lặp:

~~~text
Expression -> Term ExpressionTail
ExpressionTail -> "+" Term ExpressionTail | "-" Term ExpressionTail | ε

Term -> Unary TermTail
TermTail -> "*" Unary TermTail | "/" Unary TermTail | ε

Unary -> "-" Primary | Primary
Primary -> NUMBER | IDENTIFIER | "(" Expression ")"
~~~

Trong đó ε là chuỗi rỗng. Khi triển khai, parser có thể đọc Term đầu tiên rồi lặp qua các cặp toán tử và Term tiếp theo.

Ví dụ mã giả:

~~~text
parseExpression():
    left = parseTerm()
    while nextToken is "+" or "-":
        operator = consume()
        right = parseTerm()
        left = BinaryExpression(operator, left, right)
    return left
~~~

Việc cập nhật left sau mỗi lần lặp tạo AST kết hợp trái. Grammar đã được biến đổi để thuận lợi cho parser, nhưng ngữ nghĩa kết hợp trái vẫn được giữ trong cách xây dựng AST.

Đệ quy trái không phải lỗi của mọi grammar. Parser bottom-up kiểu LR có thể xử lý nhiều grammar đệ quy trái một cách tự nhiên. Việc có cần loại bỏ hay không phụ thuộc thuật toán parser.

## 10. Parser top-down và bottom-up

Có nhiều cách phân tích cú pháp. Hai nhóm phổ biến:

### 10.1. Top-down parsing

Parser top-down bắt đầu từ ký hiệu gốc S và tìm cách mở rộng để khớp chuỗi token đầu vào.

Các cách triển khai thường gặp:

- Recursive descent: mỗi nonterminal thường tương ứng một hàm phân tích.
- LL parser: đọc token từ trái sang phải và xây dựng dẫn xuất trái nhất.

Ưu điểm là cấu trúc parser có thể gần với grammar và dễ viết thủ công cho ngôn ngữ nhỏ. Hạn chế là một số grammar cần loại bỏ đệ quy trái hoặc left factoring để tránh lựa chọn không rõ ràng.

### 10.2. Bottom-up parsing

Parser bottom-up bắt đầu từ token đầu vào và kết hợp các thành phần nhỏ thành cấu trúc lớn hơn, cho đến khi thu được ký hiệu bắt đầu.

LR parser là một nhóm parser bottom-up phổ biến. Chúng thường xử lý được grammar rộng hơn recursive descent dự đoán đơn giản và phù hợp với grammar có đệ quy trái.

| Tiêu chí | Top-down | Bottom-up |
|---|---|---|
| Hướng xây dựng | Từ cấu trúc lớn đến thành phần nhỏ | Từ token đến cấu trúc lớn |
| Ví dụ | Recursive descent, LL | Shift-reduce, LR |
| Đệ quy trái | Thường cần biến đổi với recursive descent đơn giản | Có thể xử lý tự nhiên trong nhiều LR parser |
| Độ phức tạp triển khai | Có thể đơn giản với grammar nhỏ | Thường phức tạp hơn nếu tự viết |
| Công cụ | Parser viết tay, generator LL | Parser generator LR và các biến thể |

Không có một thuật toán duy nhất phù hợp với mọi ngôn ngữ. Lựa chọn phụ thuộc grammar, yêu cầu thông báo lỗi, hiệu năng, khả năng mở rộng và hệ sinh thái công cụ.

## 11. Left factoring và lựa chọn nhánh

Một grammar top-down có thể gặp khó khăn khi nhiều nhánh bắt đầu bằng cùng một chuỗi.

Ví dụ:

~~~text
Statement -> "if" Expression "then" Statement "else" Statement
Statement -> "if" Expression "then" Statement
~~~

Sau khi đọc if Expression then Statement, parser chưa biết nhánh nào được chọn cho đến khi xem token tiếp theo. Có thể tách phần chung:

~~~text
Statement -> "if" Expression "then" Statement OptionalElse
OptionalElse -> "else" Statement | ε
~~~

Đây là một dạng left factoring: đưa phần tiền tố chung ra trước, phần khác biệt được xử lý ở phía sau. Trong grammar lớn, việc biến đổi cần được kiểm tra để bảo đảm tập chuỗi hợp lệ và ngữ nghĩa không đổi. Riêng ví dụ if/else vẫn có thể nhập nhằng vì OptionalElse có thể rỗng hoặc nhận else; left factoring chỉ tách tiền tố chung, không tự giải quyết quy tắc ghép else.

Nếu ngôn ngữ quy định else ghép với if gần nhất chưa có else, có thể mô tả bằng các nhóm câu lệnh đã ghép đủ và chưa ghép đủ:

~~~text
Statement  -> Matched | Unmatched
Matched    -> OTHER
            | "if" Expression "then" Matched "else" Matched
Unmatched  -> "if" Expression "then" Statement
            | "if" Expression "then" Matched "else" Unmatched
~~~

Grammar này phân biệt cấu trúc if đã có nhánh else với cấu trúc còn thiếu nhánh else. Một parser hoặc grammar generator cần được cấu hình theo đúng quy tắc của ngôn ngữ; không nên giả định việc tách tiền tố chung tự động giải quyết mọi trường hợp nhập nhằng.

## 12. Grammar cho một DSL khai báo

Giả sử cần thiết kế một ngôn ngữ cấu hình tài nguyên:

~~~text
resource "api" {
    replicas: 3;
    image: "service:v2";
    enabled: true;
}
~~~

Ta có thể mô tả cú pháp bằng EBNF:

~~~text
Document      = { ResourceDeclaration } ;
ResourceDeclaration
              = "resource", STRING, "{",
                { Attribute }, "}" ;
Attribute     = IDENTIFIER, ":", Value, ";" ;
Value         = STRING | INTEGER | BOOLEAN | List ;
List          = "[", [ Value, { ",", Value } ], "]" ;
BOOLEAN       = "true" | "false" ;
~~~

Grammar này định nghĩa:

- Một tài liệu gồm không hoặc nhiều khai báo resource.
- Mỗi resource có từ khóa, tên chuỗi và một khối thuộc tính.
- Mỗi thuộc tính có tên, dấu hai chấm, giá trị và dấu chấm phẩy.
- Giá trị có thể là chuỗi, số nguyên, Boolean hoặc danh sách.

Parser có thể chuyển tài liệu thành AST:

~~~text
Document
└── ResourceDeclaration(name="api")
    ├── Attribute(name="replicas", value=Integer(3))
    ├── Attribute(name="image", value=String("service:v2"))
    └── Attribute(name="enabled", value=Boolean(true))
~~~

AST này có thể được đưa vào bước kiểm tra ngữ nghĩa và tạo mô hình desired state. Grammar chỉ xác nhận cấu trúc. Các quy tắc như replicas phải lớn hơn 0, image phải có định dạng hợp lệ hoặc tên thuộc tính phải duy nhất cần được kiểm tra ở bước ngữ nghĩa.

## 13. Cú pháp hợp lệ chưa chắc có ý nghĩa hợp lệ

Phân tích cú pháp trả lời câu hỏi “chuỗi này có đúng cấu trúc theo grammar không?”. Nó không tự trả lời mọi câu hỏi về ý nghĩa.

Ví dụ cấu hình:

~~~text
resource "api" {
    replicas: -3;
    replicas: 5;
    enabled: "yes";
}
~~~

Giả sử grammar cho phép INTEGER âm và cho phép nhiều Attribute trong một khối, chuỗi trên có thể hợp lệ về cú pháp. Nhưng về ngữ nghĩa, hệ thống có thể từ chối vì:

- replicas phải là số nguyên dương.
- Một resource không được khai báo cùng thuộc tính nhiều lần.
- enabled phải là Boolean, không phải chuỗi.

Các bước xử lý thường gồm:

1. **Lexing:** chuyển ký tự thành token.
2. **Parsing:** kiểm tra cấu trúc và tạo CST hoặc AST.
3. **Semantic analysis:** kiểm tra kiểu, tên, phạm vi, tham chiếu, tính duy nhất và quy tắc miền.
4. **Validation / constraint checking:** kiểm tra các điều kiện nghiệp vụ hoặc bất biến.
5. **Planning / execution:** tạo kế hoạch hoặc chuyển mô hình thành hành động.

Sự phân tách này giúp thông báo lỗi chính xác. “Thiếu dấu chấm phẩy” là lỗi cú pháp; “replicas phải lớn hơn 0” là lỗi ngữ nghĩa hoặc validation.

## 14. Grammar, AST và thực thi khai báo

Trong một ngôn ngữ khai báo, chương trình thường mô tả kết quả mong muốn, truy vấn hoặc quan hệ cần thỏa mãn. Grammar quy định hình thức được phép viết; AST giữ cấu trúc cần thiết để diễn giải ý nghĩa.

Ví dụ:

~~~text
select name
from customers
where active = true
order by name
~~~

Parser nhận dạng các thành phần SELECT, FROM, WHERE và ORDER BY. AST có thể biểu diễn:

~~~text
Query
├── Select([Column("name")])
├── From(Table("customers"))
├── Where(Equal(Column("active"), Boolean(true)))
└── OrderBy([Ascending(Column("name"))])
~~~

Từ AST, query planner có thể:

- Kiểm tra bảng và cột tồn tại.
- Xác định kiểu của các biểu thức.
- Kiểm tra quyền truy cập.
- Xây dựng logical plan.
- Tối ưu thứ tự phép lọc, nối và chiếu.
- Chuyển logical plan thành physical plan phù hợp với engine.

Grammar không quyết định index scan hay hash join. Nó cung cấp cấu trúc có nghĩa để các bước sau lập kế hoạch và thực thi.

Đây là mối liên hệ giữa văn phạm và lập trình khai báo: người dùng viết một mô tả có cấu trúc; hệ thống phân tích mô tả thành mô hình; engine quyết định cách thực hiện để đạt kết quả theo ngữ nghĩa.

## 15. Grammar CFG và PEG

CFG và PEG đều được dùng để mô tả cú pháp nhưng có ngữ nghĩa lựa chọn khác nhau.

- **CFG (Context-Free Grammar):** các nhánh thay thế thường được xem là những khả năng ngang nhau. Một chuỗi có thể có nhiều cây phân tích nếu grammar nhập nhằng.
- **PEG (Parsing Expression Grammar):** dùng lựa chọn có thứ tự (ordered choice). Parser thử nhánh theo thứ tự; khi một nhánh thành công, các nhánh sau không được xét theo cùng cách lựa chọn đó.

Ví dụ với PEG:

~~~text
Value <- Number / Identifier
~~~

Dấu / biểu thị lựa chọn có thứ tự. Thứ tự nhánh có thể ảnh hưởng kết quả phân tích, đặc biệt khi một nhánh là tiền tố của nhánh khác.

PEG thường được dùng trong parser top-down kiểu packrat. Nó tránh một số dạng nhập nhằng bằng cách quy định thứ tự thử nhánh, nhưng điều đó không có nghĩa thứ tự tùy ý luôn đúng với ý định ngôn ngữ.

Khi chọn ký pháp grammar hoặc parser generator, cần hiểu rõ semantics của lựa chọn, lookahead, ưu tiên và backtracking.

## 16. Xử lý lỗi cú pháp và phục hồi

Một parser thực tế cần xử lý đầu vào không hợp lệ. Chỉ dừng ngay ở lỗi đầu tiên có thể làm trải nghiệm chỉnh sửa khó chịu, nhất là trong IDE hoặc công cụ cấu hình.

Các chiến lược phổ biến:

- **Panic-mode recovery:** bỏ qua token cho đến một điểm đồng bộ như dấu chấm phẩy hoặc dấu ngoặc đóng.
- **Phrase-level recovery:** chèn, xóa hoặc thay token giả định để tiếp tục phân tích.
- **Error productions:** bổ sung một số dạng lỗi có chủ đích vào grammar để tạo thông báo cụ thể.
- **Incremental parsing:** phân tích lại phần bị thay đổi khi người dùng chỉnh sửa tài liệu.

Ví dụ, nếu một thuộc tính thiếu dấu chấm phẩy, parser có thể báo lỗi tại cuối dòng và tiếp tục ở thuộc tính tiếp theo. Việc phục hồi phải tránh tạo AST sai lệch khiến lỗi dây chuyền khó hiểu.

Thông báo lỗi tốt nên chỉ ra:

1. Vị trí token hoặc đoạn đầu vào có vấn đề.
2. Token parser đang mong đợi.
3. Ngữ cảnh cấu trúc đang được phân tích.
4. Gợi ý sửa nếu có thể xác định chắc chắn.

## 17. Kiểm thử văn phạm và parser

Grammar là một phần của đặc tả ngôn ngữ nên cần được kiểm thử.

### 17.1. Bộ ví dụ hợp lệ và không hợp lệ

Với grammar biểu thức, có thể kiểm tra:

| Đầu vào | Kỳ vọng |
|---|---|
| 42 | Hợp lệ |
| a + b * c | Hợp lệ, nhân có ưu tiên cao hơn cộng |
| (a + b) * c | Hợp lệ |
| a - b - c | Hợp lệ, trừ kết hợp trái |
| a + | Không hợp lệ |
| * a b | Không hợp lệ |
| (a + b | Không hợp lệ vì thiếu ngoặc đóng |

### 17.2. Kiểm thử AST

Không chỉ kiểm tra parser chấp nhận chuỗi. Cần xác minh cấu trúc AST đúng:

- a + b * c tạo Add(a, Multiply(b,c)).
- (a + b) * c tạo Multiply(Add(a,b),c).
- a - b - c tạo Subtract(Subtract(a,b),c) nếu trừ kết hợp trái.

Kiểm thử AST giúp phát hiện lỗi độ ưu tiên và tính kết hợp mà kiểm tra “parse thành công” không thể phát hiện.

### 17.3. Kiểm thử thuộc tính và round-trip

Một số thuộc tính có thể kiểm tra:

- Parse rồi pretty-print, sau đó parse lại phải tạo AST tương đương.
- Sinh AST hợp lệ, in thành văn bản rồi parse lại không làm thay đổi cấu trúc có ý nghĩa.
- Chuỗi có dấu ngoặc cân bằng và token đúng loại phải được xử lý theo grammar.
- Thêm token không hợp lệ ở cuối không được âm thầm chấp nhận nếu grammar yêu cầu kết thúc đầu vào.

### 17.4. Fuzzing và kiểm thử lỗi

Fuzzing tạo nhiều chuỗi ngẫu nhiên hoặc gần hợp lệ để tìm lỗi parser như vòng lặp vô hạn, tràn stack, tiêu thụ bộ nhớ quá mức hoặc thông báo lỗi không ổn định.

Với DSL nhận đầu vào từ bên ngoài, nên đặt giới hạn kích thước, độ sâu lồng nhau và thời gian phân tích. Grammar hợp lệ về mặt hình thức vẫn có thể cho phép cấu trúc quá sâu hoặc quá lớn gây ảnh hưởng tài nguyên.

## 18. Thay đổi grammar và tương thích ngược

Khi một ngôn ngữ được sử dụng lâu dài, grammar sẽ phát triển. Thêm từ khóa, toán tử hoặc cú pháp mới có thể khiến tài liệu cũ được phân tích theo cách khác.

Ví dụ, nếu where trước đây là một IDENTIFIER hợp lệ nhưng phiên bản mới biến nó thành từ khóa, một chương trình cũ dùng tên biến where có thể không còn parse như trước.

Khi thay đổi grammar, nên:

- Định nghĩa rõ phiên bản ngôn ngữ hoặc schema.
- Kiểm tra các chương trình hợp lệ trong phiên bản trước.
- Tránh thêm cú pháp làm thay đổi cách nhóm các biểu thức cũ.
- Có thông báo hoặc công cụ chuyển đổi khi loại bỏ cú pháp cũ.
- Kiểm thử parser cũ và mới trên cùng bộ dữ liệu.

Grammar cũng có thể được dùng để sinh tài liệu cú pháp, tô màu cú pháp, parser và bộ kiểm tra. Giữ một nguồn đặc tả thống nhất giúp các công cụ không diễn giải ngôn ngữ theo những quy tắc khác nhau.

## 19. Những lỗi thiết kế grammar thường gặp

**Trộn lẫn quy tắc từ vựng và cú pháp.** Nếu grammar không xác định token, parser có thể khó phân biệt định danh, số, chuỗi và từ khóa.

**Không xác định độ ưu tiên toán tử.** Một biểu thức có thể có nhiều AST và dẫn đến kết quả khác nhau.

**Bỏ qua tính kết hợp.** a-b-c có thể được nhóm trái hoặc phải, làm thay đổi kết quả.

**Đưa đệ quy trái vào parser recursive descent đơn giản.** Hàm parse có thể gọi lại chính nó mà không tiêu thụ token. Cần biến đổi grammar hoặc dùng parser hỗ trợ đệ quy trái.

**Dùng lựa chọn nhánh không rõ ràng.** Nhiều nhánh có chung tiền tố khiến parser khó quyết định; có thể cần left factoring hoặc lookahead.

**Nhầm cú pháp với ngữ nghĩa.** Grammar có thể chấp nhận cấu trúc nhưng chương trình vẫn sai kiểu, sai phạm vi hoặc vi phạm quy tắc nghiệp vụ.

**Không kiểm tra AST.** Parser có thể chấp nhận đầu vào nhưng tạo cấu trúc nhóm sai.

**Không định nghĩa cách xử lý lỗi.** Một lỗi nhỏ có thể làm parser dừng hoàn toàn hoặc tạo hàng loạt lỗi dây chuyền.

**Thay đổi grammar mà không kiểm tra tương thích.** Cú pháp mới có thể làm chương trình cũ đổi cách phân tích.

## 20. Quy trình thiết kế grammar cho một ngôn ngữ nhỏ

Có thể đi theo các bước:

1. **Liệt kê cấu trúc người dùng cần viết.** Ví dụ khai báo, biểu thức, điều kiện, danh sách và khối cấu hình.
2. **Xác định token.** Phân biệt từ khóa, định danh, số, chuỗi, toán tử và dấu phân cách.
3. **Chọn ký pháp.** Dùng BNF hoặc EBNF để ghi các luật sinh.
4. **Xác định độ ưu tiên và tính kết hợp.** Đặc biệt với biểu thức và toán tử.
5. **Kiểm tra nhập nhằng.** Tìm chuỗi có thể tạo nhiều cây phân tích.
6. **Chọn loại parser.** Recursive descent, LL, LR, PEG hoặc công cụ phù hợp.
7. **Thiết kế CST/AST.** Quyết định chi tiết cú pháp nào cần giữ và cấu trúc nào phục vụ ngữ nghĩa.
8. **Tách validation ngữ nghĩa.** Kiểm tra kiểu, tên, tham chiếu, giới hạn và bất biến.
9. **Xây bộ kiểm thử.** Có ví dụ hợp lệ, không hợp lệ, biên và kiểm tra AST.
10. **Quản lý phiên bản grammar.** Giữ tương thích và tài liệu thay đổi.

## 21. Kết luận

Văn phạm hình thức mô tả tập chuỗi hợp lệ của một ngôn ngữ thông qua ký hiệu kết thúc, ký hiệu không kết thúc và luật sinh. Quá trình dẫn xuất cho biết cách một cấu trúc lớn được tạo từ các thành phần nhỏ. BNF và EBNF giúp ghi các quy tắc một cách ngắn gọn; cây phân tích thể hiện cấu trúc theo grammar, còn AST giữ phần cấu trúc có ý nghĩa cho các bước xử lý tiếp theo.

Độ ưu tiên, tính kết hợp và tính nhập nhằng cần được quy định rõ để cùng một đầu vào không bị hiểu theo nhiều cách ngoài ý muốn. Parser top-down và bottom-up có các yêu cầu khác nhau đối với grammar; grammar cũng cần được kiểm thử cùng AST, lỗi cú pháp và khả năng tương thích phiên bản.

Trong lập trình khai báo, grammar là hợp đồng cú pháp giữa người viết mô tả và engine tiếp nhận mô tả đó. Khi cú pháp được xác định rõ và chuyển thành AST đáng tin cậy, các bước phân tích ngữ nghĩa, kiểm tra ràng buộc, tối ưu và thực thi có thể làm việc trên cùng một cấu trúc nhất quán.
