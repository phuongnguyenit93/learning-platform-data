# Từ vựng, phân tích cú pháp và cây cú pháp ở mức khái niệm

> **Chương:** Ngôn ngữ lập trình  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi nhìn vào đoạn mã `2 + 3 * 4`, con người thường đọc ngay thành “hai cộng ba nhân bốn”. Nhưng đối với một chương trình dịch hoặc thông dịch, đầu vào ban đầu chỉ là **một chuỗi ký tự**: `'2'`, dấu cách, `'+'`, `'3'`, `'*'`, `'4'`. Muốn xác định đây là biểu thức có nghĩa, hệ thống phải trả lời lần lượt:

1. **Những nhóm ký tự nào hợp thành đơn vị từ vựng?** Ví dụ `12` là **một** số nguyên, không phải hai số `1` và `2`.
2. **Những đơn vị nào có thể xuất hiện cạnh nhau theo quy tắc ngôn ngữ?** Ví dụ dấu `+` cần có biểu thức phù hợp ở hai phía nếu nó là phép cộng nhị phân.
3. **Các thành phần được nhóm vào nhau thế nào?** Phép nhân thường được nhóm trước phép cộng, nên `2 + 3 * 4` có dạng `2 + (3 * 4)`, không phải `(2 + 3) * 4`.
4. **Cấu trúc hợp lệ này có nghĩa gì?** Nếu `x` chưa được định nghĩa, `x + 1` có thể **đúng cú pháp nhưng sai về ngữ nghĩa** trong một ngôn ngữ yêu cầu tên phải được khai báo.

Ba tầng quan trọng nhất của bài này là **phân tích từ vựng** (*lexical analysis*) → **phân tích cú pháp** (*parsing*) → **cây cú pháp** (*syntax tree*). Ta sẽ học khái niệm, minh họa bằng một ngôn ngữ nhỏ, và thấy cách các kết quả ấy phục vụ bước kiểm tra ngữ nghĩa hoặc thực thi tiếp theo.

Sau bài này, bạn có thể:

1. Phân biệt **ký tự, chuỗi con nguồn (*lexeme*), token và loại token**.
2. Giải thích quy tắc nhận diện tên biến, số, toán tử, từ khóa, dấu phân cách, khoảng trắng và chú thích.
3. Hiểu vai trò của quy tắc **khớp dài nhất** (*maximal munch*) và vị trí dòng/cột khi báo lỗi.
4. Đọc được một **ngữ pháp phi ngữ cảnh** (*context-free grammar*) viết theo BNF hoặc EBNF cơ bản.
5. Phân biệt **cây phân tích cú pháp đầy đủ** (*parse tree/CST*) và **cây cú pháp trừu tượng** (*AST*).
6. Tự dựng cây cho biểu thức có **độ ưu tiên, tính kết hợp và dấu ngoặc**.
7. Theo dõi một **parser đệ quy đi xuống** (*recursive-descent parser*) dựa trên token.
8. Nhận diện lỗi từ vựng, lỗi cú pháp, lỗi ngữ nghĩa và lỗi khi thực thi ở những giai đoạn khác nhau.
9. Liên hệ với compiler, interpreter, công cụ phân tích mã, ngôn ngữ truy vấn và thiết kế bộ xử lý đầu vào an toàn.

## 1. Toàn cảnh: từ văn bản nguồn đến một chương trình có cấu trúc

Giả sử ta thiết kế một ngôn ngữ học tập cho phép khai báo biến nguyên bằng `let`, dùng các phép toán `+`, `-`, `*` và dấu ngoặc. Đầu vào:

~~~text
let x = 4;
let total = 2 + 3 * (x + 1);
~~~

Một luồng xử lý có thể được mô tả:

~~~text
VĂN BẢN NGUỒN
   "let x = 4; let total = 2 + 3 * (x + 1);"
                      |
                      v
        PHÂN TÍCH TỪ VỰNG (lexer/scanner)
                      |
                      v
    LET IDENT EQUAL INT SEMI LET IDENT EQUAL
    INT PLUS INT STAR LPAREN IDENT PLUS INT RPAREN SEMI EOF
                      |
                      v
             PHÂN TÍCH CÚ PHÁP (parser)
                      |
                      v
           CÂY CÚ PHÁP (parse tree / AST)
                      |
                      v
         KIỂM TRA NGỮ NGHĨA (nếu có)
         - tên x đã được khai báo?
         - phép toán có đúng kiểu?
                      |
                      v
       THỰC THI HOẶC BIÊN DỊCH SANG DẠNG KHÁC
                      |
                      v
                x = 4, total = 17
~~~

Phân chia thành **các giai đoạn** giúp mỗi bước có một hợp đồng:

| Giai đoạn | Nhận đầu vào | Tạo đầu ra | Câu hỏi chính |
|---|---|---|---|
| Đọc nguồn | Byte hoặc ký tự đã giải mã | Chuỗi ký tự | Nguồn dùng encoding gì? |
| Lexer | Chuỗi ký tự | Dãy token | Đơn vị từ vựng nào xuất hiện? |
| Parser | Dãy token | Cấu trúc cây | Dãy token có tuân ngữ pháp không? |
| Kiểm tra ngữ nghĩa | Cây + môi trường khai báo | Cây đã chú giải hoặc lỗi | Tên, kiểu, quy tắc phạm vi có hợp lệ? |
| Interpreter/compiler | Cây hoặc biểu diễn trung gian | Kết quả hoặc mã đích | Chương trình được tính hoặc chuyển đổi ra sao? |

Không phải mọi ngôn ngữ hay công cụ đều tổ chức thành đúng năm mô-đun độc lập. Một parser có thể kết hợp phân tích từ vựng; trình biên dịch có thể thực hiện nhiều lượt biến đổi trên AST hoặc biểu diễn trung gian. Bảng là **mô hình khái niệm** để phân biệt trách nhiệm, không phải tiêu chuẩn bắt buộc về kiến trúc.

## 2. Ký tự, lexeme và token: ba cấp độ khác nhau

Hãy xem nguồn:

~~~text
let count = 123 + value;
~~~

Các **ký tự** là từng đơn vị trong chuỗi nguồn: `l`, `e`, `t`, dấu cách, `c`, v.v.

**Lexeme** là đoạn văn bản gốc được nhận diện như một đơn vị, chẳng hạn:

- `let`
- `count`
- `=`
- `123`
- `+`
- `value`
- `;`

**Token** là thông tin trừu tượng mà lexer cung cấp cho parser. Một token thường có **loại** (*kind/type*), **lexeme** hoặc giá trị đã chuyển đổi, và **vị trí** trong nguồn.

| Lexeme | Loại token ví dụ | Giá trị/ý nghĩa |
|---|---|---|
| `let` | `LET` | Từ khóa khai báo |
| `count` | `IDENT` | Tên định danh |
| `=` | `EQUAL` | Dấu gán trong câu lệnh |
| `123` | `INT` | Giá trị nguyên 123 |
| `+` | `PLUS` | Toán tử cộng |
| `value` | `IDENT` | Tên định danh |
| `;` | `SEMI` | Dấu kết thúc câu lệnh |

**Không nhầm hai thông tin:** token `INT` chỉ **nhóm** “đây là số nguyên”, còn lexeme `"123"` hoặc giá trị số 123 cho biết **đó là số nào**. Hai chuỗi `123` và `456` cùng loại `INT` nhưng mang giá trị khác nhau.

### 2.1. Tại sao lexer không trả trực tiếp “mã đã có nghĩa”?

Lexical analysis thường chưa biết `count` có được khai báo không, `value` thuộc kiểu gì hoặc phép cộng có hợp lệ về kiểu không. Lexer chỉ xác định các **đơn vị ký hiệu** theo quy tắc từ vựng.

Ví dụ `let total = unknown + 1;` có thể được tách thành token hoàn toàn hợp lệ. Chỉ ở giai đoạn **ngữ nghĩa hoặc thực thi**, ta mới nhận ra `unknown` chưa được định nghĩa theo quy tắc ngôn ngữ đã chọn.

### 2.2. Vị trí nguồn và khoảng ký tự

Thông tin **dòng, cột, độ lệch ký tự** (*offset*) giúp chỉ ra lỗi:

~~~text
let result = 2 + * 3;
                 ^
Parser: cần một biểu thức sau dấu '+', nhưng gặp '*'
~~~

Một lexer hữu dụng trong công cụ thật thường lưu cả **vị trí bắt đầu** và **vị trí kết thúc** của token, có thể dưới dạng **khoảng nửa mở** `[start, end)`. Ví dụ token dài 3 ký tự bắt đầu ở offset 5 sẽ có khoảng `[5,8)`.

Ở mức nâng cao, cần phân biệt offset theo **byte UTF-8**, **code point Unicode**, **UTF-16 code unit** và **cột hiển thị** (tab, emoji, ký tự kết hợp). Chúng không luôn bằng nhau. Bài này chọn quy ước đơn giản: dòng/cột đếm theo các ký tự Python trong một văn bản đã giải mã; dấu xuống dòng `\\n` bắt đầu dòng mới.

## 3. Quy tắc từ vựng: tên, số, từ khóa, toán tử

Mỗi ngôn ngữ định nghĩa một **tập token** và quy tắc để nhận diện. Đối với ngôn ngữ học tập của bài này, ta chọn:

| Loại | Mẫu lexeme | Ví dụ |
|---|---|---|
| `LET` | Đúng chuỗi `let` | `let` |
| `IDENT` | Chữ ASCII hoặc `_` mở đầu, sau đó chữ/số/`_` | `x`, `count2`, `_temp` |
| `INT` | Một hoặc nhiều chữ số ASCII `0`–`9` | `0`, `42`, `007` |
| `EQUAL` | `=` | `=` |
| `PLUS` | `+` | `+` |
| `MINUS` | `-` | `-` |
| `STAR` | `*` | `*` |
| `LPAREN`, `RPAREN` | `(`, `)` | `(x)` |
| `SEMI` | `;` | `;` |
| `EOF` | Token kết thúc do lexer thêm | Không có ký tự nguồn tương ứng |

**Phạm vi có chủ đích:** tên định danh chỉ dùng ASCII; bài học không triển khai tên biến Unicode, số thực, chuỗi literal, so sánh `==`, chia, lệnh điều kiện hay hàm tự định nghĩa. Đó là lựa chọn để thấy rõ nguyên tắc, **không phải** nhận định rằng các ngôn ngữ lập trình thực chỉ hỗ trợ các token này.

### 3.1. Token đơn và token nhiều ký tự

Nhận diện một ký tự `+` khá đơn giản. Với toán tử nhiều ký tự như `>=`, `==`, `+=` ở các ngôn ngữ khác, lexer cần quyết định **bao nhiêu ký tự thuộc cùng một token**.

Ví dụ trong một ngôn ngữ có `>` và `>=`, nguồn `a >= b` phải được tách thành:

~~~text
IDENT("a") GE(">=") IDENT("b")
~~~

chứ không phải `GT(">")` rồi `EQUAL("=")`, nếu quy tắc ngôn ngữ chọn toán tử `>=` có nghĩa riêng.

### 3.2. Quy tắc khớp dài nhất (*maximal munch*)

Quy tắc phổ biến là khi có nhiều token hợp lệ bắt đầu ở cùng vị trí, lấy **lexeme dài nhất** theo tập quy tắc của ngôn ngữ, sau đó dùng thứ tự ưu tiên quy tắc nếu vẫn còn hòa.

Ví dụ với từ khóa `let` và định danh:

~~~text
let      → LET("let")
letter   → IDENT("letter")
let2     → IDENT("let2")
~~~

Không nên chia `letter` thành `LET("let")` và `IDENT("ter")`: từ vựng định danh cho phép nhận cả chuỗi `letter` dài hơn. Sau khi nhận trọn định danh, lexer mới xét **toàn bộ lexeme** có bằng một từ khóa dành riêng hay không.

**Lưu ý:** maximal munch là một quy tắc thiết kế phổ biến, không phải định luật chung cho mọi ngôn ngữ. Có ngôn ngữ dùng ngữ cảnh hoặc quy tắc chuyên biệt để phân tách ký hiệu.

### 3.3. Từ khóa so với định danh

`let` là **từ khóa dành riêng** (*reserved keyword*) trong ngôn ngữ này: không được dùng làm tên biến. `Let` hoặc `LET` là định danh vì ta chọn quy tắc **phân biệt chữ hoa–thường**.

Một ngôn ngữ khác có thể dùng **từ khóa theo ngữ cảnh** (*contextual keyword*): cùng lexeme được hiểu là từ khóa ở vị trí này nhưng là định danh ở vị trí khác. Khi đó lexer và parser phải phối hợp thêm.

### 3.4. Dấu trừ và số âm

Nguồn `-12` trong ngôn ngữ minh họa được nhận là:

~~~text
MINUS("-") INT("12")
~~~

Không phải một token `INT("-12")`. Bước **parser** sẽ ghép thành biểu thức **phủ định một ngôi**. Thiết kế này làm rõ `1-2` là phép trừ nhị phân, còn `-2` là dấu trừ một ngôi.

Một lexer khác có thể nhận số âm theo quy tắc riêng. Khi thiết kế ngôn ngữ, lựa chọn này ảnh hưởng tới cách phân tích `1-2`, `x*-3` và cách xử lý khoảng trắng; không được tùy tiện đổi quy tắc giữa lexer và parser.

## 4. Khoảng trắng, chú thích và lỗi từ vựng

Trong ngôn ngữ ví dụ:

- Dấu cách, tab và xuống dòng **phân cách token nhưng không tự tạo token có ý nghĩa cú pháp**.
- Chú thích bắt đầu bằng `#` và kéo dài đến trước dấu xuống dòng.
- Lexer bỏ qua khoảng trắng và chú thích khi tạo dãy token cho parser.

Hai nguồn:

~~~text
let x = 3 + 4;
~~~

và:

~~~text
# Một phép tính đơn giản
let    x = 3
  + 4;      # tiếp tục cùng biểu thức
~~~

tạo cùng chuỗi token có ý nghĩa trong **ngôn ngữ của bài**, vì xuống dòng không kết thúc câu lệnh; dấu `;` mới đóng câu lệnh.

### 4.1. Khi nào khoảng trắng quan trọng?

Không phải ngôn ngữ nào cũng bỏ qua mọi xuống dòng/indentation. Trong Python, **thụt lề** tham gia xác định khối lệnh; trong một số ngôn ngữ, xuống dòng có thể kết thúc câu lệnh. Do đó lexer có thể phải sinh token như `NEWLINE`, `INDENT`, `DEDENT`, hoặc parser tham gia xử lý khoảng trắng.

Ngoài ra, nếu xóa khoảng trắng **giữa hai định danh** mà không giữ ranh giới từ vựng, `a b` sẽ trở thành `ab`: bản thân việc phân cách ký hiệu đã thay đổi. “Bỏ qua khoảng trắng” có nghĩa bỏ qua **sau khi đã dùng nó để nhận diện ranh giới**, không phải nối mọi đoạn chữ lại.

### 4.2. Lỗi từ vựng

Nếu lexer chưa được thiết kế để nhận ký tự `@`, nguồn:

~~~text
let x = 3 @ 4;
~~~

gây **lỗi từ vựng** tại `@`: không có quy tắc token nào khớp. Ngược lại, `let x = 3 + * 4;` chỉ dùng token đã biết, nên lexer có thể thành công; **parser** mới phát hiện chuỗi không đúng cấu trúc.

### 4.3. Một lexer còn cần quyết định gì?

Một thiết kế thực tế thường phải làm rõ:

1. **Mã hóa ký tự:** UTF-8, Unicode normalization, ký tự không hợp lệ.
2. **Literal:** số ở cơ số nào, số thực có dấu mũ, chuỗi có escape.
3. **Chú thích:** một dòng hay nhiều dòng, có lồng nhau không.
4. **Dấu phân cách:** khoảng trắng có ý nghĩa không.
5. **Báo lỗi:** dừng ngay hoặc thử phục hồi.
6. **Giới hạn tài nguyên:** độ dài token, kích thước tệp nguồn.

Không nên dùng một biểu thức chính quy vội vàng rồi cho rằng đã mô tả chính xác mọi cú pháp của một ngôn ngữ công nghiệp.

## 5. Từ dãy token đến ngữ pháp

Lexer cho biết **các ký hiệu là gì**, parser cho biết **các ký hiệu có tạo thành cấu trúc hợp lệ không**. Quy tắc cấu trúc được mô tả bằng một **ngữ pháp** (*grammar*).

Trong **ngữ pháp phi ngữ cảnh** (*context-free grammar, CFG*), một luật có dạng:

\[
A\longrightarrow\alpha,
\]

với \(A\) là **ký hiệu không kết thúc** (*nonterminal*), còn \(\alpha\) là một dãy các ký hiệu kết thúc hoặc không kết thúc, có thể rỗng nếu ngữ pháp cho phép.

Ví dụ:

~~~text
Expression → Number
Expression → "(" Expression ")"
~~~

`Expression` là nonterminal; `Number`, `"("`, `")"` là các ký hiệu mà parser nhận được từ lexer. Ngữ pháp này tạo được `7`, `(7)`, `((7))`, nhưng chưa tạo được phép cộng.

### 5.1. BNF và EBNF

**BNF** mô tả luật sinh bằng ký hiệu như `::=` và `|`; **EBNF** thường bổ sung ký hiệu rút gọn như:

- `{ X }`: lặp lại X **0 hoặc nhiều lần**.
- `[ X ]`: X **không bắt buộc**, xuất hiện 0 hoặc 1 lần.
- `( A | B )`: chọn một trong các khả năng.

Ví dụ:

~~~ebnf
expression = term, { ("+" | "-"), term } ;
~~~

có nghĩa **một term** theo sau bởi **0 hoặc nhiều** cặp “phép cộng/trừ + một term”. Dấu `;` ngoài cùng ở đây là **ký pháp kết thúc quy tắc EBNF** trong cách viết này, không phải token dấu chấm phẩy của ngôn ngữ học tập.

**Cảnh báo:** không có một biến thể ký hiệu EBNF duy nhất được dùng trong mọi sách/công cụ. Trong bài, dấu `"` bao quanh token **nguyên văn**, ngoặc nhọn là **phép lặp của EBNF**, không phải dấu ngoặc xuất hiện trong mã nguồn.

## 6. Ngữ pháp hoàn chỉnh cho ngôn ngữ mini

Ta định nghĩa một ngôn ngữ nhỏ chỉ gồm khai báo biến với `let`, số nguyên, phép cộng/trừ/nhân, phủ định một ngôi và dấu ngoặc.

~~~ebnf
program      = { statement }, EOF ;
statement    = "let", IDENT, "=", expression, ";" ;
expression   = term, { ("+" | "-"), term } ;
term         = unary, { "*", unary } ;
unary        = "-", unary | primary ;
primary      = INT | IDENT | "(", expression, ")" ;
~~~

Trong quy ước trên:

- `"let"`, `"="`, `";"`, `"+"`, `"-"`, `"*"`, `"("`, `")"` là **terminal**, về mặt triển khai tương ứng với các token `LET`, `EQUAL`, `SEMI`, v.v.
- `INT`, `IDENT` là những **loại token** do lexer cung cấp.
- `program`, `statement`, `expression`, `term`, `unary`, `primary` là **nonterminal**.
- `EOF` là dấu kết thúc token stream, do lexer thêm; nó không phải lexeme được nhập.

### 6.1. Đọc ngữ pháp theo thứ tự

Một `program` gồm **không hoặc nhiều** `statement`, rồi phải đến `EOF`. Mỗi `statement` có dạng:

~~~text
let <tên biến> = <biểu thức> ;
~~~

Một `expression` gồm các `term` được nối bằng `+` hoặc `-`.

Một `term` gồm các `unary` được nối bằng `*`.

Một `unary` là dấu `-` đặt trước `unary` khác, hoặc một `primary`.

Một `primary` là số nguyên, tên biến, hoặc biểu thức được bao bằng cặp ngoặc.

### 6.2. Ví dụ hợp lệ và không hợp lệ

| Mã nguồn | Kết quả cú pháp theo ngữ pháp |
|---|---|
| `let x = 4;` | Hợp lệ |
| `let y = x + 2 * 3;` | Hợp lệ về cú pháp; cần kiểm tra x về ngữ nghĩa |
| `let y = -(x + 2);` | Hợp lệ |
| `let x = - - 3;` | Hợp lệ: phủ định lồng nhau |
| `let x = (2 + 3) * 4;` | Hợp lệ |
| `let x = 2 + ;` | Sai: thiếu toán hạng sau `+` |
| `x = 2;` | Sai: `statement` phải bắt đầu bằng `let` |
| `let = 3;` | Sai: thiếu `IDENT` |
| `let x = 2` | Sai: thiếu `;` |
| `let x = 2 / 3;` | Sai trong ngôn ngữ này: chưa có token `/` |
| `let x = 3; let y = x * 2;` | Hợp lệ |

Ở bảng này, **“hợp lệ về cú pháp” không bảo đảm chạy thành công**. Ví dụ `let y = unknown + 1;` có dạng câu lệnh hợp lệ, nhưng môi trường ngữ nghĩa có thể từ chối tên `unknown`.

## 7. Cây phân tích cú pháp đầy đủ (*parse tree*)

Parser dùng các luật ngữ pháp để xác định token stream có thể được **sinh từ ký hiệu bắt đầu** (*start symbol*) hay không. Nếu có, ta có thể biểu diễn quá trình kết hợp bằng một **cây phân tích cú pháp**.

Xét biểu thức `2 + 3 * 4`, giả sử đặt `expression` làm ký hiệu bắt đầu của phân tích biểu thức:

~~~text
expression
├── term
│   └── unary
│       └── primary
│           └── INT("2")
├── "+"
└── term
    ├── unary
    │   └── primary
    │       └── INT("3")
    ├── "*"
    └── unary
        └── primary
            └── INT("4")
~~~

Sơ đồ hiển thị **những nonterminal đã mở rộng** cùng các terminal chính. Trong một cây phân tích đầy đủ đúng theo một dạng EBNF đã triển khai, còn có thể biểu diễn **nút lặp**, các sản phẩm rỗng và thông tin vị trí; cách vẽ phụ thuộc vào công cụ parser và cách biến EBNF thành CFG.

### 7.1. Lá là token, nút trong là cấu trúc

Một parse tree thường giữ nhiều chi tiết cú pháp:

- Nonterminal `expression`, `term`, `primary`.
- Toán tử và dấu phân cách.
- Vị trí xuất hiện của terminal.
- Dấu ngoặc `(`, `)` ở nơi được nhập.

Điều này có ích cho **trình soạn thảo, formatter, công cụ refactor và thông báo lỗi** vì chúng có thể cần giữ lại hình thức nguồn.

### 7.2. Cây là sự biểu diễn của cấu trúc, không phải lệnh thực thi

Ở giai đoạn này, cây mô tả phép cộng có một toán hạng là phép nhân. **Việc xây cây** chưa nhất thiết tính ra kết quả `14`. Một interpreter có thể **duyệt AST** để tính; compiler có thể dịch cây sang dạng khác trước khi sinh mã máy.

## 8. Cây cú pháp trừu tượng (*AST*) và sự khác biệt với parse tree

**Abstract syntax tree (AST)** giữ **những thành phần có ý nghĩa cấu trúc** và thường bỏ bớt các nút trung gian chỉ nhằm phục vụ ngữ pháp.

Với `2 + 3 * 4`, AST có thể là:

~~~text
        Binary("+")
        /         \
  Number(2)     Binary("*")
                /         \
           Number(3)    Number(4)
~~~

Một dạng biểu diễn ngắn:

~~~text
Add(
    Number(2),
    Multiply(Number(3), Number(4))
)
~~~

### 8.1. Cây cú pháp đầy đủ và AST khác gì?

| Khía cạnh | Parse tree / CST | AST |
|---|---|---|
| Mục đích | Thể hiện cấu trúc theo ngữ pháp bề mặt | Thể hiện cấu trúc ý nghĩa để xử lý tiếp |
| Nút nonterminal `term`, `primary` | Thường có | Thường loại bỏ nếu không mang ý nghĩa riêng |
| Dấu ngoặc | Có thể giữ nguyên | Thường được phản ánh qua cách nhóm cây, không cần nút ngoặc |
| Khoảng trắng/chú thích | CST *lossless* có thể giữ | AST tối giản thường bỏ qua |
| Chỉnh sửa/formatter | Rất hữu ích khi cần giữ nguồn | Cần thêm thông tin nếu muốn giữ định dạng |
| Kiểm tra ngữ nghĩa, tối ưu, thực thi | Có thể dùng nhưng thường nhiều chi tiết hơn | Thường thuận tiện hơn |

Đừng hiểu “AST luôn xóa mọi chú thích”: một công cụ có thể gắn **vị trí nguồn**, **chú thích**, **token dẫn/trailing trivia**, hoặc metadata khác vào AST. Sự khác biệt là **mục tiêu trừu tượng hóa**, không phải một tập trường bắt buộc áp dụng cho mọi triển khai.

### 8.2. Cùng AST với các hình thức nguồn khác nhau

Ví dụ:

~~~text
2 + 3 * 4
2+(3*4)
2  +  ( 3 * 4 )
~~~

Nếu bỏ qua khoảng trắng và dấu ngoặc chỉ dùng để diễn đạt **cùng cách nhóm**, cả ba có thể tạo cùng cấu trúc AST:

~~~text
Add(2, Multiply(3, 4))
~~~

Ngược lại, `(2 + 3) * 4` phải cho AST khác:

~~~text
Multiply(Add(2, 3), 4)
~~~

**Không được bỏ ngoặc trước khi phân tích tác động của nó.** Lexer/parser dùng dấu ngoặc để quyết định cách nhóm; AST có thể không giữ nút ngoặc riêng **sau khi** cấu trúc nhóm đã được xác lập.

## 9. Ngữ pháp mơ hồ, độ ưu tiên và tính kết hợp

Một ngữ pháp **mơ hồ** (*ambiguous*) khi tồn tại ít nhất một chuỗi terminal hợp lệ có **nhiều hơn một cây phân tích** theo chính ngữ pháp ấy.

Ví dụ một ngữ pháp biểu thức quá đơn giản:

~~~bnf
E ::= E "+" E
    | E "*" E
    | "(" E ")"
    | INT
~~~

Với `2 + 3 * 4`, có hai cách nhóm:

~~~text
Cách 1:                    Cách 2:

      +                           *
     / \                         / \
    2   *                       +   4
       / \                     / \
      3   4                   2   3

Giá trị: 2 + (3*4) = 14      Giá trị: (2+3)*4 = 20
~~~

Nếu ngôn ngữ muốn toán tử `*` có ưu tiên cao hơn `+`, parser phải có cách chọn cấu trúc thứ nhất. **Không thể chỉ dựa vào vị trí xuất hiện của ký tự** để hiểu đúng cấu trúc nếu ngữ pháp chưa mô tả quy tắc nhóm.

### 9.1. Độ ưu tiên (*precedence*)

Trong ngôn ngữ mini:

| Mức ưu tiên | Cấu trúc | Ví dụ | Cách nhóm |
|---|---|---|---|
| Cao nhất trong nhóm phép toán | Dấu ngoặc | `(2+3)*4` | `(2+3)*4` |
| Cao | Phủ định một ngôi | `-2*3` | `(-2)*3` |
| Trung | Nhân | `2+3*4` | `2+(3*4)` |
| Thấp | Cộng/trừ nhị phân | `8-3+1` | `(8-3)+1` |

Điều này được mã hóa bằng các nonterminal **`expression → term → unary → primary`**:

- `expression` kết hợp các **term** bằng cộng/trừ.
- Mỗi `term` tự hoàn tất các phép nhân trước khi trở thành toán hạng của cộng/trừ.
- `unary` cho phép dấu trừ một ngôi bó chặt với toán hạng của nó.
- `primary` buộc cặp ngoặc chứa **một expression hoàn chỉnh**.

**Lưu ý:** các ngôn ngữ thật có thể đặt dấu trừ một ngôi tương quan với lũy thừa hoặc toán tử khác theo quy tắc riêng; bảng này **chỉ là đặc tả của ngôn ngữ học tập**.

### 9.2. Tính kết hợp (*associativity*)

Nếu các phép cộng/trừ có cùng mức ưu tiên, ta còn phải xác định cách nhóm:

~~~text
10 - 3 - 2
~~~

**Kết hợp trái** (*left-associative*):

\[
(10-3)-2=5.
\]

**Kết hợp phải** (*right-associative*):

\[
10-(3-2)=9.
\]

Ngôn ngữ mini chọn phép `+`, `-`, `*` **kết hợp trái**, ví dụ:

~~~text
20 - 4 - 3  → (20 - 4) - 3
2 * 3 * 4   → (2 * 3) * 4
~~~

Đối với số nguyên không tràn, phép cộng/nhân có tính kết hợp về giá trị toán học, nhưng không phải mọi toán tử đều vậy. Với số thực dấu phẩy động, thậm chí việc nhóm phép cộng có thể ảnh hưởng kết quả do làm tròn, nên **cây nhóm** vẫn có ý nghĩa ngay cả khi phép toán thường được xem là kết hợp trên số thực lý tưởng.

### 9.3. Dấu trừ một ngôi kết hợp theo cách đệ quy

Quy tắc:

~~~ebnf
unary = "-", unary | primary ;
~~~

cho phép:

~~~text
-5       → Negate(Number(5))
--5      → Negate(Negate(Number(5)))
-(2+3)   → Negate(Add(Number(2), Number(3)))
~~~

Trong quy ước bài này, `-2*3` được nhóm thành `(-2)*3`; cú pháp phủ định không “nuốt” toán tử nhân ở ngoài cặp `unary`.

### 9.4. Quy tắc ưu tiên không phải phép tối ưu

Một compiler không được tự ý đổi `2 + 3 * 4` thành `(2 + 3) * 4` để thuận tiện cài đặt. Parser phải xây đúng **ý nghĩa cú pháp đã định nghĩa** trước khi bước tối ưu hóa, nếu có, thực hiện những biến đổi được chứng minh là bảo toàn ngữ nghĩa tương ứng.

## 10. Xây lexer nhỏ bằng Python: từ ký tự sang token

Để biến khái niệm thành cụ thể, dưới đây là lexer Python 3 cho **đúng tập từ vựng đã mô tả**. Lexer đi từ trái sang phải, nhận **chuỗi số**, **định danh** hoặc **một trong các dấu đơn**, bỏ khoảng trắng và chú thích, rồi thêm `EOF`.

Các đoạn mã từ mục 10 đến mục 13 được thiết kế để có thể **ghép theo đúng thứ tự** vào một tệp Python 3.10+ minh họa. Bài học **không chạy mã để báo cáo kết quả**; những biểu thức `assert` nêu các kỳ vọng có thể kiểm tra.

~~~python
from dataclasses import dataclass


class LexicalError(SyntaxError):
    pass


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    column: int


SINGLE = {
    "=": "EQUAL",
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "(": "LPAREN",
    ")": "RPAREN",
    ";": "SEMI",
}


def is_ident_start(ch: str) -> bool:
    return (
        "A" <= ch <= "Z"
        or "a" <= ch <= "z"
        or ch == "_"
    )


def is_ident_part(ch: str) -> bool:
    return is_ident_start(ch) or "0" <= ch <= "9"


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    column = 1

    while i < len(source):
        ch = source[i]

        # Khoảng trắng: trong ngôn ngữ này chúng không là token.
        if ch in " \t\r":
            i += 1
            column += 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            column = 1
            continue

        # Chú thích kéo dài tới trước dấu xuống dòng.
        if ch == "#":
            while i < len(source) and source[i] != "\n":
                i += 1
                column += 1
            continue

        start = i
        start_column = column

        if "0" <= ch <= "9":
            while i < len(source) and "0" <= source[i] <= "9":
                i += 1
                column += 1
            tokens.append(
                Token("INT", source[start:i], line, start_column)
            )
            continue

        if is_ident_start(ch):
            while i < len(source) and is_ident_part(source[i]):
                i += 1
                column += 1
            word = source[start:i]
            kind = "LET" if word == "let" else "IDENT"
            tokens.append(Token(kind, word, line, start_column))
            continue

        if ch in SINGLE:
            tokens.append(
                Token(SINGLE[ch], ch, line, start_column)
            )
            i += 1
            column += 1
            continue

        raise LexicalError(
            f"Unknown character {ch!r} at {line}:{column}"
        )

    tokens.append(Token("EOF", "", line, column))
    return tokens
~~~

### 10.1. Truy vết một ví dụ

~~~python
sample = "let letter = -12 + 3; # ghi chú"
tokens = tokenize(sample)

assert [(t.kind, t.lexeme) for t in tokens] == [
    ("LET", "let"),
    ("IDENT", "letter"),
    ("EQUAL", "="),
    ("MINUS", "-"),
    ("INT", "12"),
    ("PLUS", "+"),
    ("INT", "3"),
    ("SEMI", ";"),
    ("EOF", ""),
]
~~~

Điểm đáng quan sát:

1. `let` được nhận là `LET`.
2. `letter` được nhận **trọn vẹn** là `IDENT`, không bị chia thành từ khóa.
3. `-12` được tách thành `MINUS` và `INT`.
4. Nội dung sau `#` không tạo token.
5. Token `EOF` đánh dấu **đã hết nguồn**, giúp parser biết khi nào phải dừng.

### 10.2. Những giới hạn có chủ đích của lexer

- Lexer chỉ hỗ trợ chữ ASCII cho định danh, không hỗ trợ Unicode identifier.
- Chỉ chấp nhận số nguyên thập phân gồm các chữ số ASCII, không có số thực, `0x`, dấu gạch dưới trong literal hay hậu tố kiểu.
- Nguồn `007` được nhận là `INT("007")`, và bước chuyển sang `int` sẽ cho **7** theo Python; ngôn ngữ mini cho phép cách viết này.
- Nguồn `12abc` được tách thành `INT("12")`, `IDENT("abc")` rồi thường bị parser từ chối tùy vị trí; ta **chưa** đặt quy tắc lexer cấm số đứng sát chữ.
- Tab được tăng cột **một đơn vị ký tự**, không quy đổi theo độ rộng hiển thị; `\\r\\n` được bỏ như `\\r` rồi xử lý `\\n`.
- Lexer báo lỗi ở ký tự đầu tiên không thuộc token nào, chưa cố thu thập nhiều lỗi từ vựng trong một lượt.

Những điểm này là phần **đặc tả triển khai minh họa**, không nên lầm với hành vi bắt buộc của Python hay của compiler công nghiệp.

## 11. Định nghĩa AST bằng các kiểu nút có cấu trúc

Ta dùng các lớp `dataclass` để mô hình hóa những thành phần có ý nghĩa:

- `IntLiteral`: số nguyên.
- `Identifier`: tham chiếu tới tên biến.
- `Negate`: phủ định một biểu thức.
- `Binary`: phép toán nhị phân với hai biểu thức con.
- `Let`: một câu lệnh khai báo biến.
- `Program`: tập câu lệnh theo thứ tự.

~~~python
@dataclass(frozen=True)
class IntLiteral:
    value: int


@dataclass(frozen=True)
class Identifier:
    name: str


@dataclass(frozen=True)
class Negate:
    operand: "Expr"


@dataclass(frozen=True)
class Binary:
    operator: str
    left: "Expr"
    right: "Expr"


Expr = IntLiteral | Identifier | Negate | Binary


@dataclass(frozen=True)
class Let:
    name: str
    expression: Expr


@dataclass(frozen=True)
class Program:
    statements: tuple[Let, ...]
~~~

Các kiểu này **không chứa token dấu ngoặc hoặc dấu `;`** vì sau khi xác định cách nhóm và ranh giới câu lệnh, ta không cần các dấu ấy để tính kết quả. Nhưng chúng **không tự kiểm tra toàn bộ bất biến của AST** nếu ai đó tạo trực tiếp một `Binary` với toán tử lạ; parser là một đường tạo AST đã được ràng buộc theo ngữ pháp.

### 11.1. Một biểu thức được biểu diễn bằng đối tượng

~~~python
example_ast = Binary(
    "+",
    IntLiteral(2),
    Binary("*", IntLiteral(3), IntLiteral(4)),
)
~~~

Đây là cấu trúc dữ liệu, **không phải chuỗi nguồn**. Ta có thể duyệt cây để kiểm tra tính chất, tính giá trị, chuyển đổi hoặc sinh mã. AST chính là **cầu nối** giữa dạng văn bản người lập trình viết và một dạng cấu trúc chương trình máy dễ xử lý.

### 11.2. AST khác cây dữ liệu tùy ý như thế nào?

Về mặt lưu trữ, AST cũng là **cây có nút và cạnh**, nhưng mỗi loại nút có **ý nghĩa ngữ pháp cụ thể**:

- `Binary("+", L, R)` có đúng **hai** biểu thức con.
- `Negate(E)` có đúng **một** biểu thức con.
- `Let(name,E)` gắn **tên khai báo** với **biểu thức tạo giá trị**.

Những ràng buộc cấu trúc giúp các giai đoạn sau không phải tự đoán liệu các dấu `(`, `)`, toán tử và toán hạng ghép lại có tạo cú pháp hợp lệ hay không.

## 12. Parser đệ quy đi xuống: mỗi nonterminal một hàm

**Recursive descent** là phương pháp cài parser bằng các hàm tương ứng với từng nonterminal. Với ngữ pháp mini đã được tổ chức theo mức ưu tiên, parser có thể nhìn **token hiện tại** để quyết định bước tiếp theo.

~~~python
class ParseError(SyntaxError):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.position = 0

    def current(self) -> Token:
        return self.tokens[self.position]

    def take(self, expected: str) -> Token:
        token = self.current()
        if token.kind != expected:
            raise ParseError(
                f"Expected {expected}, got {token.kind} "
                f"at {token.line}:{token.column}"
            )
        self.position += 1
        return token

    def parse_program(self) -> Program:
        statements = []
        while self.current().kind != "EOF":
            statements.append(self.parse_statement())
        self.take("EOF")
        return Program(tuple(statements))

    def parse_statement(self) -> Let:
        self.take("LET")
        name = self.take("IDENT").lexeme
        self.take("EQUAL")
        expression = self.parse_expression()
        self.take("SEMI")
        return Let(name, expression)

    def parse_expression(self) -> Expr:
        node = self.parse_term()
        while self.current().kind in ("PLUS", "MINUS"):
            operator = self.current().lexeme
            self.position += 1
            right = self.parse_term()
            node = Binary(operator, node, right)
        return node

    def parse_term(self) -> Expr:
        node = self.parse_unary()
        while self.current().kind == "STAR":
            self.take("STAR")
            right = self.parse_unary()
            node = Binary("*", node, right)
        return node

    def parse_unary(self) -> Expr:
        if self.current().kind == "MINUS":
            self.take("MINUS")
            return Negate(self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        token = self.current()

        if token.kind == "INT":
            self.take("INT")
            return IntLiteral(int(token.lexeme))

        if token.kind == "IDENT":
            self.take("IDENT")
            return Identifier(token.lexeme)

        if token.kind == "LPAREN":
            self.take("LPAREN")
            node = self.parse_expression()
            self.take("RPAREN")
            return node

        raise ParseError(
            f"Expected expression, got {token.kind} "
            f"at {token.line}:{token.column}"
        )
~~~

### 12.1. Các hàm bám sát ngữ pháp như thế nào?

| Quy tắc | Hàm | Cách thực hiện |
|---|---|---|
| `program = { statement } EOF` | `parse_program` | Lặp đến EOF |
| `statement = let IDENT = expression ;` | `parse_statement` | Lần lượt `take` token bắt buộc |
| `expression = term {(+|- ) term}` | `parse_expression` | Dùng vòng `while`, gộp cây từ trái |
| `term = unary { * unary }` | `parse_term` | Dùng vòng `while` cho phép nhân |
| `unary = - unary | primary` | `parse_unary` | Dùng đệ quy cho dấu trừ một ngôi |
| `primary = INT | IDENT | (expression)` | `parse_primary` | Chọn theo loại token đầu |

Chức năng `take(expected)` vừa **kiểm tra** vừa **tiêu thụ token**. Nếu gặp loại khác loại mong đợi, nó phát sinh `ParseError` cùng dòng/cột token hiện tại.

### 12.2. Vì sao `parse_term` thể hiện ưu tiên của phép nhân?

Khi `parse_expression` bắt đầu, nó gọi `parse_term()` để **hoàn thành toàn bộ phép nhân** trước. Chỉ sau khi `parse_term` trả cây, vòng lặp cộng/trừ mới kết hợp cây ấy với các term tiếp theo.

Đối với `2 + 3 * 4`:

1. `parse_term()` đầu trả `IntLiteral(2)`.
2. `parse_expression` thấy `+`, tiếp tục gọi `parse_term()` cho phần bên phải.
3. `parse_term` dựng `Binary("*", 3, 4)`.
4. `parse_expression` dựng `Binary("+", 2, Binary("*",3,4))`.

Vậy chính **cấu trúc hàm parser và ngữ pháp** thực hiện quy tắc ưu tiên, không phải phép tính sau này tự sửa cây sai.

### 12.3. Vì sao vòng `while` cho kết hợp trái?

Với `10 - 3 - 2`, `parse_expression`:

~~~text
Khởi đầu:
    node = Number(10)

Gặp "- 3":
    node = Binary("-", Number(10), Number(3))

Gặp "- 2":
    node = Binary("-", node trước, Number(2))

Kết quả:
          "-"
         /   \
        "-"   2
       /   \
      10    3
~~~

AST là `(10-3)-2`, đúng quy ước kết hợp trái. Nếu vô tình tạo cây từ phải sang trái, phép trừ có thể cho kết quả khác.

### 12.4. Dấu ngoặc và phủ định một ngôi

Với `-(2 + 3) * 4`, parser sẽ:

1. Gặp `-` ở `parse_unary`: tạo `Negate(...)`.
2. Bên trong gặp `(`: phân tích một **expression** đầy đủ `2+3` đến `)`.
3. Quay lên `parse_term`, gặp `*`, gộp với `4`.

AST tương đương:

~~~text
Multiply(
    Negate(Add(Number(2), Number(3))),
    Number(4)
)
~~~

Giá trị tương ứng là **−20**, không phải `-(2+3*4) = -14`.

## 13. Diễn giải AST: một interpreter tối giản

Parser đã xây cấu trúc; muốn tính kết quả, ta định nghĩa **ngữ nghĩa** của các loại nút:

- `IntLiteral(n)`: có giá trị n.
- `Identifier(name)`: đọc giá trị của tên trong môi trường.
- `Negate(expr)`: lấy đối của giá trị biểu thức con.
- `Binary`: tính hai biểu thức con rồi áp dụng toán tử.
- `Let(name, expr)`: gán giá trị biểu thức vào môi trường dưới tên mới.

Đây là **quy ước riêng của interpreter học tập**. Nó chọn chỉ cho khai báo tên một lần, thực thi các câu lệnh theo thứ tự và dùng kiểu `int` không giới hạn độ rộng theo mô hình số nguyên Python.

~~~python
def evaluate(expr: Expr, environment: dict[str, int]) -> int:
    if isinstance(expr, IntLiteral):
        return expr.value

    if isinstance(expr, Identifier):
        if expr.name not in environment:
            raise NameError(f"Undefined variable: {expr.name}")
        return environment[expr.name]

    if isinstance(expr, Negate):
        return -evaluate(expr.operand, environment)

    if isinstance(expr, Binary):
        left = evaluate(expr.left, environment)
        right = evaluate(expr.right, environment)

        if expr.operator == "+":
            return left + right
        if expr.operator == "-":
            return left - right
        if expr.operator == "*":
            return left * right
        raise ValueError(f"Unknown operator: {expr.operator}")

    raise TypeError(f"Unknown expression node: {type(expr).__name__}")


def execute(program: Program) -> dict[str, int]:
    environment: dict[str, int] = {}
    for statement in program.statements:
        if statement.name in environment:
            raise NameError(f"Duplicate declaration: {statement.name}")
        value = evaluate(statement.expression, environment)
        environment[statement.name] = value
    return environment


source = """
let x = 4;
let total = 2 + 3 * (x + 1);
"""
tokens = tokenize(source)
program = Parser(tokens).parse_program()
result = execute(program)
assert result == {"x": 4, "total": 17}
~~~

### 13.1. Chức năng của từng lớp trong ví dụ

~~~text
source: "let total = 2 + 3 * (x + 1);"
                    |
                    v
lexer: LET IDENT EQUAL INT PLUS INT STAR LPAREN
       IDENT PLUS INT RPAREN SEMI
                    |
                    v
parser: Let("total", Binary("+", 2, Binary("*",3,...)))
                    |
                    v
evaluator: tra tên x, tính x+1, nhân 3, cộng 2
                    |
                    v
giá trị total = 17 (với x đã có giá trị 4)
~~~

Parser không cần **thực hiện phép nhân** để xác định nút `Binary("*",...)`. Evaluator không cần **quét lại văn bản** để tìm dấu ngoặc: AST đã mã hóa cấu trúc nhóm.

### 13.2. Tại sao `let y = x + 1;` vẫn được parse?

Trong ngữ pháp, `x` là `IDENT` và `IDENT` được phép làm `primary`. Parser **không cần biết** `x` đã được khai báo chưa. Interpreter mới gặp `Identifier("x")` và kiểm tra trong `environment`.

Một compiler khác có thể chạy **bộ phân tích tên** (*name resolution*) trước khi thực thi, phát hiện `x` chưa khai báo và báo lỗi tĩnh. Cả hai cách đều có thể dùng cùng lexer/parser về mặt khái niệm.

### 13.3. Thay đổi chính sách ngữ nghĩa không nhất thiết đổi lexer

Nếu muốn cho phép `let x = 1; let x = 2;` nghĩa là cập nhật lại tên, có thể sửa quy tắc ở evaluator để cho phép ghi đè. Lexer và parser vẫn nhận đúng các token/cấu trúc cũ.

Nếu muốn hỗ trợ **một cú pháp mới**, ví dụ `x = x + 1;` không có `let`, phải bổ sung **ngữ pháp câu lệnh** và xử lý AST tương ứng. Đây là hai kiểu thay đổi khác nhau: **thay ngữ nghĩa** với một cấu trúc có sẵn, hoặc **mở rộng cú pháp**.

## 14. Ba loại lỗi thường gặp: từ vựng, cú pháp và ngữ nghĩa

Một thông báo “SyntaxError” của ngôn ngữ lập trình thực có thể bao gồm nhiều lỗi ở ranh giới lexer/parser. Trong việc học cấu trúc, ta chủ động phân loại theo **tầng phát hiện**.

| Mã nguồn minh họa | Lỗi | Tầng chủ yếu phát hiện | Vì sao |
|---|---|---|---|
| `let x = 2 @ 3;` | Từ vựng | Lexer | Ký tự `@` chưa được định nghĩa thành token |
| `let x = 2 + ;` | Cú pháp | Parser | Sau `+` phải là một `term` |
| `let x = (2 + 3;` | Cú pháp | Parser | Thiếu dấu `)` |
| `let = 3;` | Cú pháp | Parser | Thiếu tên `IDENT` |
| `let x = 2; let x = 3;` | Ngữ nghĩa | Phân tích tên hoặc evaluator | Chính sách bài học cấm khai báo trùng |
| `let y = x + 1;` | Ngữ nghĩa | Phân tích tên hoặc evaluator | Tên `x` chưa được định nghĩa |
| `let x = 2 * 3;` | Hợp lệ | Các tầng tương ứng | Có token, cấu trúc và ý nghĩa xác định |

### 14.1. Lỗi từ vựng: không nhận diện được lexeme

Ví dụ `@` không có quy tắc token trong lexer mini. Lexer có thể dừng và báo:

~~~text
LexicalError: Unknown character '@' at 1:11
~~~

Nếu mở rộng ngôn ngữ để có phép toán `@`, ta cần cập nhật **tập token**, sau đó cập nhật **ngữ pháp** và **ngữ nghĩa** tương ứng. Chỉ cho lexer nhận `@` mà parser không có quy tắc dùng token ấy thì lỗi sẽ chuyển từ lexical sang syntactic, chứ chưa tạo ra phép toán hợp lệ.

### 14.2. Lỗi cú pháp: token hợp lệ nhưng sai cấu trúc

Với:

~~~text
let x = 2 + ;
~~~

Lexer có thể trả toàn token hợp lệ. Nhưng sau dấu `+`, `parse_expression` sẽ gọi `parse_term`, dẫn tới `parse_primary`. Token hiện tại là `SEMI`, trong khi `primary` phải bắt đầu bằng `INT`, `IDENT` hoặc `LPAREN`. Parser vì thế phát hiện lỗi.

### 14.3. Lỗi ngữ nghĩa: cây có cấu trúc nhưng thiếu ý nghĩa hợp lệ

~~~text
let total = missing + 1;
~~~

AST có thể được tạo thành công:

~~~text
Let(
  "total",
  Binary("+", Identifier("missing"), IntLiteral(1))
)
~~~

Tuy nhiên, `missing` chưa có giá trị trong môi trường. Theo cách cài interpreter ở mục 13, chương trình phát sinh `NameError`. Một compiler có phân tích ngữ nghĩa tĩnh có thể báo lỗi này **trước khi chạy**.

### 14.4. Lỗi khi thực thi hoặc tài nguyên

Ngay cả chương trình đúng cú pháp và tên biến hợp lệ cũng có thể gặp sự cố **khi thực thi**, chẳng hạn:

- Vượt giới hạn stack khi biểu thức lồng quá sâu được xử lý đệ quy.
- Hết bộ nhớ khi tạo AST cực lớn.
- Tràn số nguyên trong ngôn ngữ dùng kiểu số nguyên cố định (khác với giả định số nguyên Python trong bài).
- Lỗi chia cho 0 nếu một phiên bản ngôn ngữ mở rộng thêm phép chia.
- Lỗi I/O nếu ngôn ngữ mở rộng thêm lệnh đọc tệp hoặc gọi mạng.

**Không đồng nhất các tầng:** lexer nhận biết ký tự, parser nhận biết cấu trúc, phân tích ngữ nghĩa kiểm tra những ràng buộc bổ sung, và runtime chịu các điều kiện khi chương trình thực sự vận hành.

## 15. Tại sao ngữ pháp chưa diễn đạt được mọi quy tắc ngôn ngữ?

Một ngữ pháp phi ngữ cảnh làm tốt việc mô tả **hình dạng câu lệnh** và **cách lồng biểu thức**, nhưng một số tính chất cần thêm thông tin.

Ví dụ:

~~~text
let x = 10;
let y = x + 1;
~~~

Để biết `x` có hợp lệ ở câu thứ hai, cần biết **các khai báo trước đó**. Ngữ pháp chỉ biết `x` là `IDENT`; không mang theo danh sách tên đã được khai báo.

### 15.1. Bảng ký hiệu (*symbol table*)

Một compiler/interpreter có thể quản lý **bảng ký hiệu** để lưu:

| Tên | Thông tin ví dụ | Vai trò |
|---|---|---|
| `x` | Biến nguyên, đã khai báo | Cho phép tra cứu `x` |
| `total` | Biến nguyên, đã khai báo | Chống khai báo trùng theo quy tắc |
| `foo` | Hàm nhận hai đối số | Kiểm tra lời gọi hàm |

Trong interpreter mini, `environment: dict[str,int]` vừa lưu **tên** vừa lưu **giá trị**. Trong compiler thực tế, bảng ký hiệu có thể chứa cả **kiểu**, **phạm vi**, **khả năng thay đổi**, **liên kết tới khai báo**, thông tin bộ nhớ hoặc những metadata khác.

### 15.2. Kiểu dữ liệu và phép toán

Giả sử ngôn ngữ mở rộng có `STRING` và phép cộng chuỗi. Parser vẫn có thể chấp nhận:

~~~text
"abc" + 3
~~~

vì cấu trúc là “biểu thức cộng biểu thức”. Nhưng nó có đúng kiểu hay không phụ thuộc quy tắc: có ngôn ngữ cấm, có ngôn ngữ tự chuyển kiểu, có ngôn ngữ định nghĩa phép nối chuỗi riêng.

**Cú pháp quyết định các thành phần có được ghép về mặt hình dạng; ngữ nghĩa quyết định phép ghép đó có nghĩa gì và có hợp lệ không.**

### 15.3. Phạm vi tên (*scope*) và ràng buộc ngữ cảnh

Trong các ngôn ngữ có hàm hoặc khối lệnh, cùng tên `x` có thể tham chiếu những khai báo khác nhau tùy **phạm vi**. Một cây AST thường giữ các nút `Identifier("x")`; bước **name resolution** ánh xạ mỗi lần sử dụng tên tới khai báo thích hợp.

Ngôn ngữ mini hiện chỉ có **một phạm vi toàn chương trình** và **không cho khai báo trùng**. Đây là đơn giản hóa để phân biệt parser và ngữ nghĩa; không đại diện cho mọi cơ chế lexical scope, dynamic scope hay closure.

### 15.4. Cây đúng cú pháp không có nghĩa mọi giá trị đã được biết

Một compiler có thể xây AST từ `let y = x + 1;` mà chưa có giá trị cụ thể của `x`, nhưng vẫn biết `x` được khai báo là số nguyên. Điều này cho phép **kiểm tra tên/kiểu tĩnh** mà không tính `y` ngay. Vì vậy cần phân biệt:

- **Phân tích cú pháp**: xây cấu trúc biểu thức.
- **Giải tên/kiểm tra kiểu**: xác định biểu thức có hợp lệ theo ràng buộc.
- **Đánh giá biểu thức**: tính giá trị tại thời điểm chạy nếu cần.

## 16. Đệ quy trái và lý do chọn ngữ pháp thích hợp cho parser

Một ngữ pháp biểu thức có thể được viết như:

~~~bnf
Expression ::= Expression "+" Term
             | Term
~~~

Nó diễn tả cấu trúc cộng kết hợp trái trong một số bối cảnh, nhưng **không phù hợp để triển khai trực tiếp bằng recursive descent ngây thơ**:

~~~python
def parse_expression_bad():
    # Ý tưởng sai: gọi lại chính nó mà chưa tiêu thụ token nào.
    left = parse_expression_bad()
    # ... rồi mới mong gặp dấu '+'
~~~

Lời gọi đệ quy xảy ra **trước khi tiêu thụ token**, dẫn tới đệ quy không dừng hoặc tràn stack. Vấn đề này gọi là **đệ quy trái** (*left recursion*).

### 16.1. Biến đổi về dạng lặp

Với toán tử cộng kết hợp trái, ta có thể dùng:

~~~ebnf
expression = term, { "+", term } ;
~~~

Hàm tương ứng:

~~~python
def parse_addition_conceptually():
    node = parse_term()
    while current_token_is_plus():
        consume_plus()
        right = parse_term()
        node = Binary("+", node, right)
    return node
~~~

Đây là **mã giả Python minh họa**, không chạy độc lập vì các hàm `parse_term`, `current_token_is_plus`, `consume_plus` chưa được định nghĩa trong block này. Bản triển khai hoạt động thật nằm ở `Parser.parse_expression` mục 12.

Vòng lặp vừa tránh đệ quy trái trực tiếp, vừa gộp biểu thức theo **kết hợp trái** bằng cách để cây đã có trở thành nhánh trái của nút mới.

### 16.2. Không phải parser nào cũng cấm ngữ pháp đệ quy trái

Một số kỹ thuật parser, như các họ **LR**, có thể xử lý đệ quy trái rất tự nhiên. Một số biến thể **packrat/PEG** cũng có cơ chế hỗ trợ đệ quy trái theo thiết kế cụ thể. Vì vậy phát biểu chính xác là:

> **Đệ quy trái trực tiếp là vấn đề đối với recursive descent kiểu ngây thơ không có cơ chế xử lý đệ quy trái**, không phải ngữ pháp đệ quy trái là vô nghĩa hoặc tất cả parser đều không dùng được.

### 16.3. Lookahead và lựa chọn luật

Parser `parse_primary` chỉ cần nhìn token hiện tại:

- `INT`: đọc số nguyên.
- `IDENT`: đọc tham chiếu tên.
- `LPAREN`: đọc biểu thức trong ngoặc.
- Loại khác: báo lỗi.

Những tập token bắt đầu các nhánh này **không giao nhau**, giúp chọn luật đơn giản. Trong một ngôn ngữ có nhiều câu lệnh cùng bắt đầu bằng `IDENT` (ví dụ gọi hàm, gán biến hoặc khai báo có cú pháp gần nhau), parser có thể cần **nhìn trước nhiều token, backtracking, hoặc thuật toán khác**.

## 17. Chi phí của lexer, parser và AST

Gọi:

- \(L\) là số ký tự trong nguồn đã giải mã.
- \(T\) là số token do lexer tạo (tính cả EOF nếu cần).
- \(N\) là số nút AST được tạo.
- \(d\) là độ sâu lồng lớn nhất của biểu thức.

Với lexer ở mục 10, mỗi ký tự được duyệt theo chiều tiến và không quay lui trên nguồn. Bỏ qua chi phí tạo chuỗi con, chuyển chuỗi số rất dài thành số nguyên và những chi phí phân bổ đặc thù của runtime, số bước **quét ký tự** là:

\[
\boxed{O(L).}
\]

Vì mỗi token tiêu thụ ít nhất một ký tự nguồn trừ EOF, \(T\le L+1\). Một parser đệ quy đi xuống theo ngữ pháp không nhập nhằng của bài, không backtrack, tiêu thụ token theo chiều tiến; số thao tác cấu trúc đơn giản có thể được chặn bởi:

\[
\boxed{O(T).}
\]

Độ lớn AST là \(N=O(T)\); mỗi toán tử, literal hoặc khai báo tạo một số hữu hạn nút. Nếu đi qua toàn bộ AST một lần để tính kết quả, chi phí theo **số nút được thăm** là \(O(N)\) với giả định phép toán số nguyên và tra cứu biến có chi phí hằng số.

### 17.1. Ngăn xếp đệ quy và biểu thức lồng sâu

Với biểu thức:

~~~text
((((((1))))))
~~~

parser phải gọi `parse_expression` thông qua `parse_primary` nhiều tầng. Một chuỗi phủ định:

~~~text
---------1
~~~

cũng tạo chuỗi gọi `parse_unary` lồng nhau. Chi phí stack có thể tăng theo độ sâu \(d\); ở Python, đầu vào đủ sâu có thể gây `RecursionError`. **Độ phức tạp tuyến tính theo tổng kích thước không đồng nghĩa bộ nhớ ngăn xếp luôn hằng số.**

### 17.2. Chi phí số nguyên lớn

Các phép `+` và `*` trên số nguyên Python độ chính xác tùy ý **không luôn là O(1) theo kích thước bit**. Nếu biểu thức tạo số có hàng triệu chữ số, chi phí chuyển literal, nhân và lưu giá trị có thể lớn hơn phân tích theo số token. Kết luận \(O(T)\) cho việc đánh giá cần hiểu là **mô hình phép toán cơ bản chi phí đơn vị**, không phải bảo đảm thời gian thực trong mọi đầu vào.

### 17.3. Bảng tóm tắt mô hình chi phí

| Bước | Đại lượng chính | Kết luận trong mô hình đơn giản | Giới hạn |
|---|---|---|---|
| Lexer | L ký tự | Quét tiến: \(O(L)\) | Chi phí copy lexeme và chuyển số |
| Parser | T token | \(O(T)\) | Phụ thuộc ngữ pháp/thuật toán, không phải mọi parser |
| Xây AST | N nút | \(O(N)\) lưu nút, với \(N=O(T)\) | Metadata và cách cấp phát |
| Đánh giá AST | N nút | \(O(N)\) số lượt duyệt | Phép toán lớn và lookup môi trường |
| Stack parser/evaluator | Độ sâu d | Có thể \(O(d)\) | Giới hạn đệ quy của runtime |

**Không áp dụng máy móc:** parser cho một ngữ pháp khác có thể cần backtracking, lookahead nhiều token hoặc xử lý nhập nhằng, có chi phí khác. Cần phân tích **thuật toán parser được chọn**, không chỉ đếm token.

## 18. Dữ liệu vị trí nguồn và thông báo lỗi hữu ích

Với parser dùng trong trình soạn thảo hoặc compiler, thông báo “Expected expression” chưa đủ nếu không biết **ở đâu** và **người lập trình có thể sửa gì**.

Một thông báo tốt thường có:

1. **Vị trí** dòng/cột hoặc khoảng nguồn của token gây lỗi.
2. **Loại cấu trúc đang được phân tích** (biểu thức, câu lệnh, danh sách tham số).
3. **Điều mong đợi** và **điều thực tế nhận được**.
4. **Gợi ý có căn cứ**, không tự ý phỏng đoán nhiều đến mức gây hiểu sai.

Ví dụ:

~~~text
2 | let answer = (2 + 3;
                        ^
Syntax error at 2:20: expected ')', found ';'
~~~

Vị trí chỉ mang tính minh họa; việc đếm cột trong hiện thực cụ thể phụ thuộc quy ước code point/byte và tab. Parser trong mục 12 sẽ báo **loại token và dòng/cột**, nhưng chưa triển khai trích dòng nguồn và vẽ dấu `^`.

### 18.1. Gắn khoảng nguồn vào AST

Một AST sử dụng cho IDE có thể gắn:

~~~text
Binary(
  op="+",
  left=IntLiteral(2, span=[12,13)),
  right=IntLiteral(3, span=[16,17)),
  span=[12,17)
)
~~~

Trong ví dụ này, `span` là khoảng offset **nửa mở** theo một quy ước đã thống nhất. Thông tin ấy cho phép công cụ tìm vùng cần gạch chân, đổi tên hoặc tạo cảnh báo mà không cần tìm lại ký tự bằng các biểu thức chính quy mơ hồ.

### 18.2. Khôi phục lỗi (*error recovery*)

Parser minh họa **dừng ở lỗi đầu tiên**. Compiler hoặc IDE thực tế thường muốn báo nhiều lỗi trong một lượt. Một chiến lược đơn giản:

~~~text
Gặp lỗi trong một statement
    → bỏ qua token cho tới ';' hoặc EOF
    → tiếp tục phân tích statement tiếp theo
~~~

Cách này được gọi là một dạng **panic-mode recovery**, dùng dấu `;` làm điểm đồng bộ. Nó cần được hiện thực cẩn thận:

- Không được vô tình bỏ qua quá nhiều mã hợp lệ.
- Cần bảo đảm sau lỗi luôn **tiến thêm token** để tránh vòng lặp vô hạn.
- Các lỗi sau có thể là **lỗi dây chuyền** do một lỗi trước, không phải vấn đề độc lập.
- Việc trả về AST bị thiếu/chưa hoàn chỉnh cần được đánh dấu rõ cho những bước sau.

Một công cụ soạn thảo có thể chọn ưu tiên **khôi phục cấu trúc tốt** hơn là từ chối ngay tại lỗi đầu tiên. Nhưng điều đó không có nghĩa chấp nhận chương trình lỗi như chương trình hợp lệ để thực thi.

## 19. Một AST có thể được duyệt theo nhiều mục đích

AST là cấu trúc dữ liệu, vì vậy không chỉ evaluator mới dùng được. Ta có thể viết những **phép duyệt cây** để phân tích mã, tìm các biến được sử dụng, đếm phép toán, chuyển sang biểu diễn khác hoặc kiểm tra quy tắc.

### 19.1. Đếm số nút toán tử nhị phân

~~~python
def count_binary_operators(expr: Expr) -> int:
    if isinstance(expr, (IntLiteral, Identifier)):
        return 0
    if isinstance(expr, Negate):
        return count_binary_operators(expr.operand)
    if isinstance(expr, Binary):
        return (
            1
            + count_binary_operators(expr.left)
            + count_binary_operators(expr.right)
        )
    raise TypeError("unknown expression node")


ast = Binary(
    "+",
    IntLiteral(2),
    Binary("*", IntLiteral(3), IntLiteral(4)),
)
assert count_binary_operators(ast) == 2
~~~

Hàm này **không cần biết giá trị biểu thức bằng bao nhiêu**. Nó chỉ quan sát **loại nút và cấu trúc con**, phù hợp với công cụ phân tích mã tĩnh.

### 19.2. Chuyển AST thành ký pháp hậu tố

Biểu thức `2 + 3 * 4` có ký pháp hậu tố (*postfix notation*):

~~~text
2 3 4 * +
~~~

Từ AST, duyệt **trái → phải → toán tử** với các nút nhị phân:

~~~python
def to_postfix(expr: Expr) -> list[str]:
    if isinstance(expr, IntLiteral):
        return [str(expr.value)]
    if isinstance(expr, Identifier):
        return [expr.name]
    if isinstance(expr, Negate):
        return to_postfix(expr.operand) + ["NEG"]
    if isinstance(expr, Binary):
        return (
            to_postfix(expr.left)
            + to_postfix(expr.right)
            + [expr.operator]
        )
    raise TypeError("unknown expression node")


assert to_postfix(ast) == ["2", "3", "4", "*", "+"]
~~~

Ký pháp hậu tố hữu ích khi giải thích **máy ngăn xếp** hoặc một dạng mã trung gian. Nếu có toán tử phủ định, ví dụ này dùng ký hiệu riêng `NEG` để phân biệt phủ định một ngôi với phép trừ nhị phân.

### 19.3. Tìm các tên biến xuất hiện trong biểu thức

~~~python
def referenced_names(expr: Expr) -> set[str]:
    if isinstance(expr, IntLiteral):
        return set()
    if isinstance(expr, Identifier):
        return {expr.name}
    if isinstance(expr, Negate):
        return referenced_names(expr.operand)
    if isinstance(expr, Binary):
        return referenced_names(expr.left) | referenced_names(expr.right)
    raise TypeError("unknown expression node")


example = Binary("*", Identifier("x"), Identifier("y"))
assert referenced_names(example) == {"x", "y"}
~~~

Một công cụ có thể dùng tập tên này để **phát hiện tham chiếu chưa khai báo** hoặc xây thông tin phụ thuộc. Tuy nhiên, để giải tên chính xác trong ngôn ngữ có **nhiều phạm vi và shadowing**, chỉ có một `set[str]` là chưa đủ; cần gắn mỗi tham chiếu với đúng khai báo tương ứng.

### 19.4. Tính chất cấu trúc của phép duyệt

Ba hàm trên đều có cùng khuôn mẫu:

1. Trường hợp **lá**: số nguyên hoặc tên.
2. Trường hợp **một con**: phủ định.
3. Trường hợp **hai con**: toán tử nhị phân.
4. Kết hợp kết quả các cây con theo mục đích riêng.

Đây là tư duy **đệ quy cấu trúc** (*structural recursion*): hình dạng dữ liệu quyết định cách viết thuật toán. Cũng là mối liên hệ giữa **ngữ pháp ngôn ngữ** và **cấu trúc dữ liệu cây**.

## 20. Parse tree, AST và các hướng tiếp cận parser khác

Trong một compiler, parser có thể được viết bằng tay hoặc tạo tự động từ ngữ pháp. Mỗi phương pháp có các ưu/nhược khác nhau:

| Hướng tiếp cận | Ý tưởng | Khi nào hữu ích |
|---|---|---|
| **Recursive descent** | Một hàm cho mỗi nonterminal, tiêu thụ token trực tiếp | Ngữ pháp vừa phải, muốn thông báo lỗi tùy biến và kiểm soát rõ |
| **LL/predictive parsing** | Xây phân tích từ trái sang phải, suy diễn trái nhất với lookahead theo quy tắc phù hợp | Ngữ pháp có thể tổ chức thành dạng dự đoán |
| **LR parsing** | Xây cây từ những thành phần đã đọc, dựa trên trạng thái parser | Ngữ pháp nhiều cấu trúc, có thể xử lý đệ quy trái |
| **Pratt parsing** | Phân tích biểu thức theo mức ràng buộc (*binding power*) của toán tử | Ngôn ngữ có nhiều toán tử, độ ưu tiên/kết hợp phong phú |
| **PEG/packrat** | Dùng quy tắc lựa chọn có thứ tự, có thể memoize kết quả phân tích | Cú pháp và kiến trúc parser theo kiểu PEG |

Đây là **giới thiệu mức khái niệm**, không phải danh sách đầy đủ hay bảng khẳng định một thuật toán luôn nhanh hơn thuật toán khác.

### 20.1. Parser viết tay và parser generator

Với parser viết tay, bạn trực tiếp quyết định:

- Cách đọc token và ghi vị trí nguồn.
- Cách báo lỗi.
- Nơi tạo AST.
- Cách xử lý các cấu trúc đặc biệt.

Một **parser generator** nhận ngữ pháp hoặc mô tả hình thức, rồi sinh mã parser theo một thuật toán được hỗ trợ. Nó giúp quản lý những ngữ pháp lớn và có thể phát hiện **xung đột hoặc nhập nhằng** trong phạm vi phân tích của công cụ, nhưng người thiết kế vẫn phải:

- Chọn quy tắc ngôn ngữ chính xác.
- Xác định ưu tiên/kết hợp toán tử.
- Xây dựng AST và quy tắc ngữ nghĩa.
- Viết kiểm thử và xử lý thông báo lỗi.

**Có công cụ sinh parser không có nghĩa ngôn ngữ đã được đặc tả đúng.**

### 20.2. Sự khác nhau giữa CFG và PEG

Trong ngữ pháp phi ngữ cảnh thông thường, phép chọn `A | B` diễn tả các khả năng thay thế về mặt sinh chuỗi; khi nhiều luật cùng tạo một chuỗi, có thể xuất hiện **nhập nhằng**.

Trong nhiều dạng **PEG**, lựa chọn được định nghĩa **có thứ tự**: thử nhánh trước; nếu nó thành công theo ngữ nghĩa PEG, nhánh sau không được chọn. Vì vậy, không nên lấy cùng ký hiệu `|` ở hai hệ ngữ pháp rồi tự cho rằng ngữ nghĩa lựa chọn giống nhau.

### 20.3. Phân tích biểu thức và phần còn lại của ngôn ngữ

Một parser biểu thức tốt chưa phải parser cho cả một ngôn ngữ lập trình. Các tính năng như khai báo hàm, khối lệnh, generic types, lambda, toán tử theo ngữ cảnh, cú pháp mẫu hoặc tiền xử lý có thể tạo thêm các bài toán thiết kế khó hơn. Nên **mở rộng ngôn ngữ từng tính năng**, kèm theo cập nhật bộ token, ngữ pháp, AST, ngữ nghĩa và kiểm thử.

## 21. Từ cây cú pháp tới compiler và runtime

Một mô hình phổ biến:

~~~text
MÃ NGUỒN
    |
    v
Lexer → Parser → AST
                    |
                    v
        Kiểm tra tên, kiểu, ràng buộc
                    |
                    v
          Biểu diễn trung gian (IR)
                    |
                    v
       Tối ưu / Biến đổi bảo toàn ngữ nghĩa
                    |
                    v
       Bytecode hoặc mã máy / dạng đích
                    |
                    v
         Runtime / Hệ điều hành / CPU
~~~

**Interpreter** có thể duyệt AST trực tiếp như mục 13, hoặc thực thi bytecode đã được biên dịch. **Compiler** có thể tạo mã máy, bytecode, WebAssembly, SQL hoặc một biểu diễn khác, tùy mục tiêu. Ranh giới “biên dịch” và “thông dịch” có thể kết hợp trong một hệ thống (ví dụ có JIT), nên không nên xem chúng là hai thế giới hoàn toàn tách biệt.

### 21.1. Tối ưu AST: ví dụ gấp hằng số

Một cây:

~~~text
Binary("+", Number(2), Binary("*", Number(3), Number(4)))
~~~

có thể được biến đổi thành:

~~~text
Number(14)
~~~

nếu mọi toán hạng là literal và ngữ nghĩa phép toán trên các literal **được bảo toàn**. Kỹ thuật này gọi là **constant folding**.

Nhưng trong ngôn ngữ khác, việc rút gọn:

~~~text
x * 0 → 0
~~~

**không luôn hợp lệ** nếu đánh giá `x` có tác dụng phụ, phát sinh ngoại lệ, không kết thúc, hoặc phép nhân có hành vi đặc biệt với kiểu số. Một tối ưu phải bảo toàn **hành vi quan sát được theo ngữ nghĩa ngôn ngữ**, không chỉ thay biểu thức bằng một đẳng thức số học trong trường hợp lý tưởng.

### 21.2. AST không phải là mã máy

AST là **cấu trúc trừu tượng**. Máy tính không tự hiểu nút `Binary("+", ...)` chỉ vì nó được lưu trong RAM. Một interpreter phải đọc nút và thực hiện phép cộng; một compiler phải chuyển ý nghĩa của nút thành những thao tác trong hệ đích.

Liên hệ với các khái niệm nền tảng:

- **Thuật toán:** cách biến đổi AST hoặc đánh giá nó.
- **Cấu trúc dữ liệu:** AST là một cây chứa nút có loại và con.
- **Logic và tính đúng:** ngữ pháp, bất biến AST và phép biến đổi có nghĩa.
- **Độ phức tạp:** kích thước nguồn, số token, số nút, độ sâu cây.
- **Hệ điều hành/runtime:** cách mã đã dịch được nạp, cấp phát và tương tác với tài nguyên.

### 21.3. Compiler front end và back end

Một cách chia thường gặp:

- **Front end**: đọc nguồn, tách token, parse, kiểm tra tên/kiểu, tạo cấu trúc trung gian.
- **Middle end**: thực hiện các biến đổi và tối ưu trên dạng trung gian.
- **Back end**: ánh xạ sang kiến trúc máy hoặc đích cụ thể, lựa chọn lệnh, bố trí tài nguyên và sinh mã.

Không phải công cụ nào cũng có các tầng y hệt nhau. Điều quan trọng đối với bài này là **đầu ra của lexer và parser có hợp đồng rõ ràng**, để các bước sau có thể xử lý cấu trúc chứ không phải đoán ý nghĩa trực tiếp từ chuỗi ký tự.

## 22. Ứng dụng ngoài mã nguồn: truy vấn, cấu hình và ngôn ngữ miền cụ thể

Các ý tưởng **token, grammar, AST** xuất hiện trong nhiều hệ thống không được gọi là “compiler ngôn ngữ lập trình”.

### 22.1. Truy vấn cơ sở dữ liệu

Ví dụ truy vấn SQL:

~~~sql
SELECT name
FROM products
WHERE price_cents >= 10000
ORDER BY name;
~~~

Hệ quản trị phải nhận diện từ khóa, tên bảng/trường, phép so sánh, số literal và cấu trúc `SELECT ... FROM ... WHERE ... ORDER BY ...`. Một cây biểu diễn truy vấn có thể giúp **kiểm tra ngữ nghĩa**, **rút ra điều kiện lọc** và **lập kế hoạch thực thi**.

Nhưng parser SQL không tự bảo đảm bảng `products` có tồn tại, người dùng có quyền đọc, hoặc chỉ mục phù hợp được sử dụng. Những điều ấy thuộc **kiểm tra tên/quyền** và **tối ưu thực thi** trên trạng thái cơ sở dữ liệu.

### 22.2. JSON và cấu trúc dữ liệu phân cấp

Văn bản JSON:

~~~json
{
  "product": "BOOK-001",
  "quantity": 3,
  "tags": ["new", "sale"]
}
~~~

có **cú pháp** cho object, array, chuỗi, số, Boolean và null. Parser JSON biến văn bản thành **cấu trúc dữ liệu lồng nhau**. Sau khi parse thành công, ứng dụng vẫn phải kiểm tra **schema/miền**: `quantity` có phải số nguyên dương không, `product` có tồn tại không.

Một JSON hợp lệ về cú pháp **không đương nhiên hợp lệ với API nghiệp vụ**.

### 22.3. Ngôn ngữ miền cụ thể (*DSL*)

Một hệ thống có thể hỗ trợ cú pháp lọc đơn giản:

~~~text
price >= 10000 AND stock > 0
~~~

Thay vì cho người dùng gửi mã Python tùy ý để lọc dữ liệu, hệ thống có thể định nghĩa một **DSL có những loại token và phép toán được cho phép**, parse thành AST, kiểm tra tên trường, kiểu và quyền truy cập rồi đánh giá theo logic riêng.

Một AST DSL có thể dùng:

~~~text
And(
    GreaterOrEqual(Field("price"), Number(10000)),
    GreaterThan(Field("stock"), Number(0))
)
~~~

Đây là sơ đồ khái niệm cho **một DSL khác**, không phải ngữ pháp `let` đã xây trong mục 6. Nếu muốn hiện thực nó, phải xây dựng bộ token/ngữ pháp/ngữ nghĩa tương ứng.

### 22.4. Biên dịch một câu lệnh và giao tiếp hệ thống

Trong một ứng dụng thật, AST có thể được dùng để tạo truy vấn tham số hóa, biểu thức lọc, kế hoạch tính toán hoặc code cho môi trường đích. Cấu trúc AST giúp **xác định ranh giới giữa dữ liệu và thao tác**, nhưng không tự cấp quyền hoặc tự làm các thành phần an toàn; cần kiểm tra ngữ nghĩa, ràng buộc và quyền hạn ở những điểm nối thích hợp.

## 23. Phân tích cú pháp và an toàn dữ liệu đầu vào

Việc xây parser không chỉ phục vụ compiler. Khi một hệ thống nhận **chuỗi do người dùng cung cấp**, cần phân biệt rõ **dữ liệu** và **cú pháp điều khiển**.

### 23.1. Không dùng `eval` để thay thế parser tùy ý

Không nên biến một biểu thức không tin cậy thành mã Python để thực thi bằng `eval` hoặc `exec` rồi coi đó là cách “parse nhanh”. Các cơ chế này có thể tạo ra năng lực thực thi **vượt xa ngôn ngữ mini** nếu không được kiểm soát theo mô hình an toàn thích hợp.

Trong ví dụ của bài, evaluator chỉ hỗ trợ:

~~~text
IntLiteral
Identifier
Negate
Binary("+", "-", "*")
~~~

Nó không có nút gọi hàm tùy ý, truy cập thuộc tính, import, mở tệp hoặc gọi shell. Đây là **giới hạn phạm vi thực thi**, giúp mô tả chính xác ngôn ngữ nhận vào.

**Dù vậy, parser giới hạn phép toán không đồng nghĩa hệ thống đã an toàn trước mọi đầu vào:** chuỗi cực dài, số nguyên nhiều chữ số, biểu thức lồng sâu hay số phép nhân lớn vẫn có thể gây tiêu hao tài nguyên.

### 23.2. Tránh ghép chuỗi để tạo SQL

Một truy vấn tạo bằng cách nối **dữ liệu người dùng** vào **cú pháp SQL** có thể mở đường cho SQL injection nếu dữ liệu bị diễn giải như một phần câu lệnh.

Thay vì tạo truy vấn bằng nối chuỗi tự do, ứng dụng nên dùng **truy vấn tham số hóa** và cơ chế binding của driver phù hợp. Cơ chế đó để CSDL phân biệt **cấu trúc truy vấn** với **giá trị đầu vào**.

Ý tưởng này tương đồng với việc parser dùng AST: cấu trúc được xác định theo một **ngữ pháp có kiểm soát**, còn giá trị không tự được đối xử như cú pháp điều khiển. Tuy nhiên, parameter binding không thể tự thay thế **kiểm soát quyền**, giới hạn tài nguyên và logic nghiệp vụ.

### 23.3. Giới hạn tài nguyên cho parser

Với nguồn không tin cậy, thiết kế hệ thống nên xét:

- Giới hạn **kích thước nguồn**, số token và độ dài literal.
- Giới hạn **độ sâu ngoặc và AST**.
- Ngân sách thời gian và bộ nhớ khi parse/đánh giá.
- Giới hạn độ lớn số nguyên và phép nhân/lặp nếu có.
- Quy tắc Unicode, chuẩn hóa ký tự và xử lý lỗi không nhất quán.
- Phân quyền với các thao tác truy cập tài nguyên bên ngoài.

Trong Python, `RecursionError` do cây quá sâu là một triệu chứng dễ thấy. Tăng vô hạn giới hạn đệ quy **không phải giải pháp tổng quát**; có thể cần parser/evaluator lặp, hạn mức rõ ràng hoặc cách xử lý lỗi từ chối an toàn.

### 23.4. Cấu trúc đúng không đồng nghĩa hành vi được phép

Giả sử người dùng gửi một biểu thức hợp lệ theo ngữ pháp lọc:

~~~text
salary > 100000
~~~

Chỉ vì parser tạo được AST không có nghĩa người dùng có quyền truy vấn trường `salary`. **Authorization** và **schema validation** vẫn là nghĩa vụ riêng. Đây là liên hệ giữa **ngôn ngữ lập trình, hợp đồng dữ liệu và an toàn hệ thống**.

## 24. Những nhầm lẫn phổ biến

| Nhầm lẫn | Vì sao chưa đúng | Cách hiểu đúng |
|---|---|---|
| “Lexer hiểu ý nghĩa chương trình.” | Lexer thường chỉ nhận diện token theo mẫu | Ngữ nghĩa tên/kiểu thuộc tầng khác |
| “Token và lexeme là một.” | Lexeme là đoạn nguồn, token là đơn vị có loại/giá trị/vị trí | `INT("123")` có loại `INT`, lexeme `"123"` |
| “Mỗi chữ số là một token.” | Số `123` thường là một literal | Lexer nhận toàn dãy chữ số |
| “Mỗi định danh bắt đầu bằng `let` phải tách từ khóa.” | `letter` là một lexeme dài hơn | Nhận định danh trọn vẹn rồi kiểm tra từ khóa |
| “Dấu trừ trong `-3` luôn thuộc token số.” | Tùy quy tắc từ vựng | Trong bài: `MINUS`, `INT`; parser tạo `Negate` |
| “Parser phải tính ngay giá trị biểu thức.” | Parser chỉ cần xây cấu trúc | Evaluator/compiler xử lý tiếp |
| “Đúng cú pháp là chạy đúng.” | Tên có thể chưa khai báo hoặc sai kiểu | Cần kiểm tra ngữ nghĩa và điều kiện runtime |
| “Parse tree giống hệt AST.” | Parse tree có nhiều chi tiết ngữ pháp; AST trừu tượng hóa | Chọn cây theo mục tiêu sử dụng |
| “Ngoặc luôn phải là nút AST.” | Ngoặc có thể chỉ để định hình cách nhóm | AST giữ cấu trúc nhóm, không nhất thiết giữ ký tự ngoặc |
| “Thứ tự token đã quyết định duy nhất AST.” | Ngữ pháp có thể mơ hồ | Cần định nghĩa ưu tiên, kết hợp hoặc quy tắc chọn |
| “Toán tử ở trước phải tính trước.” | Vị trí xuất hiện khác quan hệ ưu tiên | `2+3*4` nhóm thành `2+(3*4)` |
| “Mọi toán tử cùng ưu tiên đều kết hợp trái.” | Kết hợp là quy tắc của ngôn ngữ | Phải quy định cho từng nhóm toán tử |
| “CFG kiểm tra được mọi quan hệ tên/kiểu.” | Nhiều tính chất cần môi trường khai báo | Symbol table và semantic analysis |
| “Đệ quy trái là ngữ pháp sai.” | Nó có thể hợp lệ với parser LR | Vấn đề của recursive descent ngây thơ |
| “Một parser được sinh tự động luôn đúng.” | Ngữ pháp đầu vào có thể sai hoặc mơ hồ | Kiểm thử và xác minh đặc tả |
| “Có AST thì an toàn khi thực thi mọi đầu vào.” | AST vẫn có thể yêu cầu tác vụ nguy hiểm hoặc tiêu hao tài nguyên | Giới hạn loại nút, quyền và tài nguyên |
| “`eval` là parser tiện lợi cho mọi DSL.” | Nó có thể thực thi ngôn ngữ rộng hơn ý định | Xây cú pháp và evaluator giới hạn rõ |
| “Parser tuyến tính nghĩa là toàn compiler tuyến tính.” | Kiểm tra ngữ nghĩa, tối ưu và sinh mã có chi phí riêng | Phân tích từng giai đoạn và mô hình số học |
| “Thông báo lỗi không cần vị trí nguồn.” | Khó định vị mã sai hoặc hỗ trợ IDE | Giữ source spans và dòng/cột |

## 25. Quy trình thiết kế một ngôn ngữ nhỏ có thể kiểm thử

Nếu bạn cần xây một ngôn ngữ cấu hình, biểu thức số học hay bộ lọc dữ liệu, có thể bắt đầu theo các bước:

**Bước 1 — Phát biểu mục đích.** Ngôn ngữ được dùng để tính biểu thức, cấu hình hệ thống hay lọc dữ liệu? Đầu vào đến từ lập trình viên tin cậy hay người dùng bên ngoài?

**Bước 2 — Liệt kê ví dụ hợp lệ và không hợp lệ.** Bao gồm trường hợp rỗng, dấu ngoặc, toán tử, từ khóa, tên dài, số lớn và ký tự lạ.

**Bước 3 — Định nghĩa từ vựng.** Viết quy tắc token cho từ khóa, định danh, literal, toán tử, khoảng trắng và chú thích. Quyết định maximal munch, phân biệt hoa–thường và phạm vi Unicode.

**Bước 4 — Viết ngữ pháp.** Chọn ký hiệu bắt đầu, định nghĩa câu lệnh/biểu thức, mức ưu tiên, tính kết hợp và dấu phân cách. Tự kiểm tra một số chuỗi có khả năng nhập nhằng.

**Bước 5 — Chọn cấu trúc AST.** Mỗi loại nút phải có vai trò rõ ràng. Phân biệt những ký hiệu bề mặt có thể bỏ và thông tin cần giữ cho ngữ nghĩa hoặc công cụ.

**Bước 6 — Cài lexer và parser.** Dùng parser đệ quy đi xuống khi ngữ pháp phù hợp; nếu có đệ quy trái hoặc nhiều nhánh khó phân biệt, thiết kế lại ngữ pháp hoặc chọn thuật toán parser khác.

**Bước 7 — Định nghĩa ngữ nghĩa.** Quy định tên biến, kiểu, cách tính, thứ tự đánh giá, lỗi, overflow và trạng thái môi trường. Chỉ sau bước này mới có thể khẳng định **một AST cụ thể mang nghĩa gì**.

**Bước 8 — Viết kiểm thử theo từng tầng.** Test token độc lập, AST độc lập, kiểm tra ngữ nghĩa độc lập và cả đường **source → result**.

**Bước 9 — Thiết kế thông báo lỗi.** Ghi vị trí token, ngữ cảnh, thông tin cần thiết để người học/người dùng sửa nguồn.

**Bước 10 — Giới hạn tài nguyên và quyền.** Nhất là với đầu vào không tin cậy: kích thước, độ sâu, số bước, khả năng I/O và các thao tác được phép.

### 25.1. Bảng kiểm thử nhanh cho ngôn ngữ `let`

| Đầu vào | Lexer | Parser | Kết quả ngữ nghĩa theo ví dụ |
|---|---|---|---|
| `""` | Đạt, chỉ EOF | Đạt, chương trình rỗng | Trả môi trường rỗng |
| `"let x=0;"` | Đạt | Đạt | `x=0` |
| `"let x=2+3*4;"` | Đạt | Đạt | `x=14` |
| `"let x=(2+3)*4;"` | Đạt | Đạt | `x=20` |
| `"let x=10-3-2;"` | Đạt | Đạt | `x=5` |
| `"let x=-(-3);"` | Đạt | Đạt | `x=3` |
| `"let x = 2 + ;"` | Đạt | Không đạt | Không đánh giá |
| `"let x = 2 @ 3;"` | Không đạt | Không chạy | Không đánh giá |
| `"let x = missing;"` | Đạt | Đạt | Tên chưa định nghĩa |
| `"let x=1;let x=2;"` | Đạt | Đạt | Tên bị khai báo trùng |
| `"let x=2"` | Đạt | Không đạt | Thiếu dấu `;` |
| `"let x=007;"` | Đạt | Đạt | `x=7` theo quy tắc bài |

Các giá trị trong bảng là **kỳ vọng thiết kế từ mã minh họa**, chưa phải kết quả chạy một vòng kiểm thử tự động trong quá trình biên soạn.

### 25.2. Kiểm tra các bất biến của từng giai đoạn

**Lexer:**

- Token có thứ tự theo vị trí xuất hiện.
- Mỗi token thường có lexeme thuộc mẫu của loại token tương ứng.
- Token `EOF` chỉ xuất hiện một lần ở cuối.
- Khoảng trắng và chú thích được xử lý đúng theo đặc tả.

**Parser:**

- Nếu báo thành công, toàn bộ chương trình đã được tiêu thụ tới EOF.
- Cây tạo thành chỉ chứa những loại nút và cấu trúc hợp lệ của ngữ pháp.
- Phép nhân nhóm trước cộng/trừ; các toán tử nhị phân cùng mức kết hợp trái.
- Dấu ngoặc thay đổi cấu trúc đúng như người viết yêu cầu.

**Evaluator:**

- Mỗi tên phải có giá trị trong môi trường trước khi dùng.
- Mỗi khai báo chỉ thực hiện một lần theo chính sách bài.
- Phép toán trả kết quả theo cây, không phân tích lại văn bản.
- Chỉ những toán tử `+`, `-`, `*` đã định nghĩa được đánh giá.

Các **bất biến cục bộ** này giúp giới hạn nơi cần tìm lỗi: nếu token sai, sửa lexer; nếu token đúng nhưng cây nhóm sai, sửa parser/ngữ pháp; nếu cây đúng nhưng giá trị sai, sửa ngữ nghĩa hoặc evaluator.

## 26. Bài tập vận dụng

Các bài tập dùng **ngôn ngữ mini** của mục 6, không phải cú pháp Python đầy đủ. Khi cần tính toán, giả sử các câu lệnh chạy theo thứ tự và mọi biến được khai báo trước khi dùng.

**Bài 1 — Phân biệt ba khái niệm.** Trong nguồn `let price = 1200;`, ký tự, lexeme và token khác nhau thế nào? Hãy liệt kê toàn bộ loại token, kể cả EOF.

**Bài 2 — Từ khóa dài nhất.** Lexer phải tách `letter`, `let2` và `let` thành loại token nào? Vì sao không tách `letter` thành `LET` và phần còn lại?

**Bài 3 — Số âm.** Trong ngôn ngữ bài học, `let x=-42;` có các token gì? AST của phần `-42` ra sao?

**Bài 4 — Bỏ khoảng trắng.** Hai nguồn `let x=2+3;` và `let   x = 2 + 3 ;` có cùng dãy token có ý nghĩa không? Còn `a b` và `ab` có giống nhau không?

**Bài 5 — Chú thích.** Viết dãy token của `let x = 2; # test`. Phần `# test` có được truyền tới parser trong hiện thực bài không?

**Bài 6 — Ngữ pháp EBNF.** Diễn giải ý nghĩa của `{ statement }` trong `program`, và ý nghĩa của `{ ("+"|"-"), term }` trong `expression`.

**Bài 7 — Ưu tiên.** Vẽ AST của `2 + 3 * 4` và tính kết quả; so sánh với `(2 + 3) * 4`.

**Bài 8 — Tính kết hợp.** Xây AST bằng ký pháp hàm cho `10 - 3 - 2`. Nếu kết hợp phải thay vì trái, kết quả sẽ khác thế nào?

**Bài 9 — Phủ định.** Xây AST của `-(2 + 3) * 4` và tính giá trị.

**Bài 10 — Dấu trừ liên tiếp.** `let x = --5;` có đúng ngữ pháp không? Vì sao? Giá trị là bao nhiêu?

**Bài 11 — Parse tree và AST.** Nêu hai chi tiết parse tree thường giữ lại mà AST tối giản có thể bỏ đi. Vì sao công cụ formatter có thể cần CST hoặc AST giữ trivia?

**Bài 12 — Ngữ pháp mơ hồ.** Với `E ::= E + E | E * E | INT`, nêu hai cách nhóm biểu thức `2+3*4` và giá trị của từng cách.

**Bài 13 — Lỗi từ vựng.** Nguồn `let x = 7 @ 2;` bị lỗi ở tầng nào? Nếu thêm token `AT` nhưng không thêm quy tắc ngữ pháp, lỗi chuyển sang đâu?

**Bài 14 — Lỗi cú pháp.** Vì sao `let x = 2 + ;` không hợp lệ, dù tất cả ký hiệu đều có loại token?

**Bài 15 — Lỗi ngữ nghĩa.** `let y = x + 1;` có thể được parse không? Khi nào nó chạy được? Nêu tình huống tương ứng.

**Bài 16 — Khai báo trùng.** `let x=1; let x=2;` bị từ chối ở lexer, parser hay evaluator minh họa? Muốn cho phép gán lại, cần thay đổi giai đoạn nào?

**Bài 17 — Recursive descent.** Vì sao viết `Expression → Expression "+" Term | Term` rồi gọi `parse_expression` ngay đầu hàm có thể gây lặp vô hạn? Viết dạng EBNF phù hợp hơn.

**Bài 18 — Mã lexer.** Theo quy tắc identifier chỉ ASCII, `let a2 = 10;` có hợp lệ không? `let tên = 10;` sẽ gặp vấn đề nào với lexer minh họa?

**Bài 19 — Dấu ngoặc thiếu.** Trong `let x = (2 + 3;`, parser sẽ chờ token gì sau khi đọc biểu thức trong ngoặc? Token thật gặp là gì?

**Bài 20 — Truy vết toàn luồng.** Với:

~~~text
let x = 4;
let total = 2 + 3 * (x + 1);
~~~

hãy mô tả loại token chính, AST của câu lệnh thứ hai và giá trị cuối của `total`.

**Bài 21 — Duyệt AST.** `count_binary_operators` trả gì cho biểu thức `1 + 2 * 3 - 4`? Hãy nhóm theo ưu tiên/kết hợp của bài.

**Bài 22 — Hậu tố.** Chuyển `(2 + 3) * 4` thành ký pháp hậu tố. Dạng hậu tố của `2 + 3 * 4` khác ở đâu?

**Bài 23 — Chi phí.** Với nguồn dài L ký tự sinh T token, vì sao lexer quét tiến có thể đạt O(L) bước và parser dự đoán đơn giản có thể đạt O(T)? Những giả định nào làm kết luận về thời gian thực không còn chính xác?

**Bài 24 — An toàn.** Vì sao không dùng `eval` Python để xử lý tùy ý một DSL do người dùng nhập? AST giới hạn loại nút giúp ích thế nào, và còn cần giới hạn tài nguyên gì?

**Bài 25 — Ngôn ngữ mở rộng.** Muốn thêm phép chia `/` cùng ưu tiên với `*`, cần sửa những tầng nào? Những quyết định ngữ nghĩa nào bắt buộc phải nêu?

### Gợi ý đáp án và lập luận

1. **Ký tự** là từng chữ/dấu; **lexeme** là `let`, `price`, `=`, `1200`, `;`; các token lần lượt là **LET, IDENT, EQUAL, INT, SEMI, EOF**. `INT` là loại, `1200` là lexeme.
2. `letter` và `let2` là **IDENT**, còn `let` là **LET**. Lexer nhận lexeme định danh dài nhất trước khi so sánh **toàn bộ** lexeme với từ khóa dành riêng.
3. **LET, IDENT, EQUAL, MINUS, INT, SEMI, EOF**. AST biểu thức là `Negate(IntLiteral(42))`; dấu trừ **không** thuộc lexeme `INT`.
4. Hai câu khai báo tạo **cùng dãy loại/giá trị token** theo quy tắc bỏ khoảng trắng. `a b` là **hai IDENT**, `ab` là **một IDENT**, nên không giống nhau.
5. Dãy token chính là **LET, IDENT, EQUAL, INT, SEMI, EOF**. Chú thích sau `#` được lexer bỏ, không truyền tới parser minh họa.
6. `{ statement }` nghĩa là **0 hoặc nhiều câu lệnh**. `{ ("+"|"-"), term }` nghĩa là **0 hoặc nhiều cặp** gồm phép cộng/trừ và một `term`.
7. `2+3*4` có AST `Binary("+", IntLiteral(2), Binary("*", IntLiteral(3), IntLiteral(4)))`, kết quả **14**. `(2+3)*4` tạo cây tương đương `Multiply(Add(2,3),4)`, kết quả **20**.
8. AST là `Binary("-", Binary("-", IntLiteral(10), IntLiteral(3)), IntLiteral(2))`; kết hợp trái cho **5**, kết hợp phải `10-(3-2)` cho **9**.
9. AST tương đương `Multiply(Negate(Add(2,3)),4)`; giá trị **−20**.
10. **Đúng**, vì `unary → "-" unary` có thể dùng nhiều lần. AST `Negate(Negate(IntLiteral(5)))`; giá trị **5**.
11. Parse tree thường giữ các nút `term/primary` và token ngoặc/dấu phân cách. Formatter cần khoảng trắng/chú thích và vị trí nguồn để tái tạo đúng hình thức hoặc giữ ý định trình bày.
12. `2+(3*4)` cho **14**, `(2+3)*4` cho **20**. Ngữ pháp ban đầu chưa ấn định mức ưu tiên.
13. Gặp `@` chưa có token nên **lexer** báo lỗi. Nếu thêm `AT` mà không có luật dùng token, lexer qua nhưng **parser** báo cấu trúc không hợp lệ.
14. Sau `+` cần `term`, mà `term` phải bắt đầu bằng `unary`/ `primary` thích hợp; token `SEMI` không đáp ứng.
15. **Có thể parse**, vì `x` là IDENT hợp lệ. Nó chạy được nếu có **khai báo x trước** và môi trường chứa x, ví dụ `let x=4; let y=x+1;`.
16. Lexer/parser **thành công**; `execute` từ chối do **chính sách khai báo trùng**. Muốn cho phép ghi đè cho cùng cú pháp, sửa ngữ nghĩa/evaluator; nếu muốn thêm câu gán không có `let`, phải sửa cả ngữ pháp và AST.
17. Nó tự gọi lại **trước khi tiêu thụ token**, dẫn đến đệ quy không tiến triển. Dạng phù hợp cho cộng kết hợp trái là `expression = term, { "+", term } ;`, sau đó dùng vòng lặp gộp cây từ trái.
18. `a2` hợp lệ: chữ bắt đầu, chữ số được phép theo sau. Ký tự `ê` trong `tên` không thuộc bộ ký tự identifier ASCII và không là token đơn, nên lexer minh họa báo **LexicalError**.
19. Sau khi parse `2+3`, parser cần **RPAREN**, nhưng gặp **SEMI**. Vị trí lỗi nằm ở dấu `;`, không phải vì số 3 sai.
20. Có `LET/IDENT/EQUAL/INT/SEMI` cho câu đầu; câu sau có các token toán tử và ngoặc. AST câu thứ hai là `Let("total", Binary("+", IntLiteral(2), Binary("*", IntLiteral(3), Binary("+", Identifier("x"), IntLiteral(1)))))`; với **x=4**, total bằng **17**.
21. Biểu thức nhóm thành `(1+(2*3))-4`; có các toán tử **`+`, `*`, `-`**, nên hàm đếm trả **3**.
22. `(2+3)*4` → **`2 3 + 4 *`**; `2+3*4` → **`2 3 4 * +`**. Sự khác nhau phản ánh **cấu trúc AST**.
23. Lexer duyệt các ký tự theo chiều tiến, parser tiêu thụ token mà không backtrack với ngữ pháp bài. Chi phí chuyển literal thành số nguyên lớn, cấp phát/chép chuỗi, số học đa độ chính xác và độ sâu đệ quy có thể làm thời gian/bộ nhớ thực khác mô hình bước đơn vị.
24. `eval` có thể cho phép nhiều thao tác của Python ngoài DSL mong muốn. Parser riêng chỉ tạo **nút AST thuộc tập cho phép**, evaluator chỉ thực thi các nút ấy. Vẫn cần giới hạn **độ dài nguồn, số token, độ sâu, độ lớn số và thời gian đánh giá**, cùng kiểm soát quyền nếu có I/O.
25. Bổ sung token `SLASH` và nhận `/` trong lexer; cập nhật `term` để cho phép `*` và `/`; mở rộng nút/toán tử mà parser tạo và evaluator xử lý. Cần nêu **chia nguyên hay chia thực, chia cho 0, làm tròn/tràn số, thứ tự đánh giá và miền kiểu dữ liệu**.

## 27. Checklist tự đánh giá

- [ ] Tôi phân biệt được **ký tự**, **lexeme**, **token**, loại token và giá trị token.
- [ ] Tôi hiểu lexer xử lý **khoảng trắng, chú thích, định danh, từ khóa, literal và toán tử** theo đặc tả cụ thể.
- [ ] Tôi giải thích được quy tắc **khớp dài nhất** và vì sao `letter` không bị chia thành `let` + `ter`.
- [ ] Tôi biết dấu trừ một ngôi có thể là **một token riêng** rồi được parser gắn vào AST.
- [ ] Tôi phân biệt **terminal** và **nonterminal** trong ngữ pháp.
- [ ] Tôi đọc được quy tắc EBNF có **`{}`**, **`[]`** và **`|`**.
- [ ] Tôi mô tả được cú pháp của ngôn ngữ `let` bằng các tầng `statement`, `expression`, `term`, `unary`, `primary`.
- [ ] Tôi dựng đúng AST cho phép cộng/nhân/trừ và dấu ngoặc.
- [ ] Tôi phân biệt **độ ưu tiên** với **tính kết hợp** của toán tử.
- [ ] Tôi biết ngữ pháp **mơ hồ** là gì và cho được phản ví dụ.
- [ ] Tôi phân biệt parse tree/CST và AST theo mức độ giữ chi tiết nguồn.
- [ ] Tôi hiểu parser recursive descent tiêu thụ token và tạo nút AST như thế nào.
- [ ] Tôi biết vì sao **đệ quy trái trực tiếp** gây vấn đề với recursive descent ngây thơ.
- [ ] Tôi tách được lỗi **từ vựng**, **cú pháp**, **ngữ nghĩa** và **thực thi**.
- [ ] Tôi hiểu vai trò của môi trường tên và **symbol table**.
- [ ] Tôi biết một AST có thể dùng để **đánh giá, duyệt, phân tích, tối ưu và sinh mã**.
- [ ] Tôi biết biểu thức đúng cú pháp có thể **sai kiểu hoặc dùng tên chưa khai báo**.
- [ ] Tôi phân tích được chi phí lexer/parser theo số ký tự, token và độ sâu biểu thức dưới các giả định rõ ràng.
- [ ] Tôi hiểu vai trò của **vị trí nguồn, lỗi có ngữ cảnh và phục hồi lỗi**.
- [ ] Tôi biết tại sao một DSL không nên tự động thực thi bằng `eval` trên đầu vào không tin cậy.
- [ ] Tôi liên hệ được lexer/parser/AST với compiler, interpreter, SQL, JSON và công cụ phát triển phần mềm.

**Điểm cốt lõi:** **phân tích từ vựng** biến ký tự nguồn thành các token có loại và vị trí; **phân tích cú pháp** kiểm tra token theo ngữ pháp và xác định cách các thành phần được nhóm lại; **cây cú pháp** lưu cấu trúc đó để các bước kiểm tra ngữ nghĩa, thông dịch, biên dịch hoặc phân tích mã có thể làm việc trên dữ liệu có hình dạng rõ ràng. Hiểu ba tầng này giúp giải thích vì sao `2+3*4` khác `(2+3)*4`, vì sao một chương trình có thể đúng cú pháp nhưng sai ý nghĩa, và vì sao việc thiết kế một ngôn ngữ tin cậy phải đi từ **quy tắc token → ngữ pháp → AST → hợp đồng ngữ nghĩa**, không chỉ từ việc xử lý một chuỗi văn bản.
