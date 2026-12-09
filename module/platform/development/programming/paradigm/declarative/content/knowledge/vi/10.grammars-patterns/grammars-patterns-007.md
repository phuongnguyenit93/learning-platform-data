# Độ ưu tiên, tính kết hợp và cách xử lý văn phạm nhập nhằng

## 1. Vì sao một biểu thức có thể có nhiều cách hiểu?

Trong một ngôn ngữ khai báo hoặc DSL, người viết thường diễn đạt quy tắc bằng biểu thức ngắn như:

```text
a + b * c
```

Nếu không có quy ước, biểu thức có thể được hiểu theo hai cách:

```text
(a + b) * c
a + (b * c)
```

Hai cách hiểu tạo ra cây cú pháp và kết quả khác nhau. Parser cần biết cách nhóm toán hạng trước khi engine có thể kiểm tra kiểu, tối ưu hoặc thực thi biểu thức.

Ba khái niệm cần phân biệt:

- **Độ ưu tiên (precedence):** xác định toán tử nào gắn với toán hạng trước khi xét toán tử có cùng mức ưu tiên. Toán tử ưu tiên cao hơn thường được nhóm chặt hơn.
- **Tính kết hợp (associativity):** xác định cách nhóm một chuỗi toán tử cùng mức ưu tiên, chẳng hạn nhóm từ trái sang phải hay từ phải sang trái.
- **Văn phạm nhập nhằng (ambiguous grammar):** một chuỗi đầu vào hợp lệ có nhiều hơn một cây phân tích cú pháp theo cùng một văn phạm.

Độ ưu tiên và tính kết hợp là các quy tắc ngữ pháp hoặc quy ước của ngôn ngữ để chọn cách phân tích. Chúng thường được dùng để loại bỏ nhập nhằng trong biểu thức, nhưng không phải mọi dạng nhập nhằng đều chỉ liên quan đến toán tử.

## 2. Cây phân tích cú pháp cho thấy cách nhóm biểu thức

Parser thường tạo một cây cú pháp trừu tượng (abstract syntax tree, AST) hoặc một biểu diễn tương tự. Mỗi nút là toán tử, lời gọi hàm, biến, hằng hoặc cấu trúc ngôn ngữ; các nhánh con thể hiện toán hạng và thứ tự lồng nhau.

Với `a + b * c`, nếu phép nhân ưu tiên cao hơn phép cộng, AST có dạng:

```text
       +
      / \
     a   *
        / \
       b   c
```

Tức là `a + (b * c)`. Nếu cộng được nhóm trước, AST sẽ là:

```text
        *
       / \
      +   c
     / \
    a   b
```

Tức là `(a + b) * c`.

AST giúp các giai đoạn sau làm việc với cấu trúc đã xác định thay vì phải diễn giải lại chuỗi ký tự. Type checker có thể kiểm tra toán hạng; optimizer có thể biến đổi cây theo ngữ nghĩa; evaluator hoặc compiler có thể sinh kế hoạch thực thi.

## 3. Nhập nhằng hình thức trong văn phạm phi ngữ cảnh

Một văn phạm phi ngữ cảnh (context-free grammar, CFG) được gọi là nhập nhằng nếu tồn tại ít nhất một chuỗi mà văn phạm đó tạo ra được nhiều cây phân tích cú pháp khác nhau. Hai cây có thể dẫn đến hai cấu trúc hoặc ý nghĩa khác nhau.

Xét văn phạm biểu thức đơn giản:

```ebnf
Expr ::= Expr "+" Expr
       | Expr "*" Expr
       | IDENTIFIER
```

Chuỗi `a + b * c` có thể được phân tích thành:

```text
          Expr                  Expr
         / | \                 / | \
        Expr + Expr           Expr * Expr
         |    / | \          / | \    |
         a   Expr * Expr    Expr + Expr c
                  | |        |      |
                  b c        a      b
```

Văn phạm không nói phép nhân phải được nhóm trước phép cộng, nên parser không thể suy ra một cây duy nhất chỉ từ các luật này.

Một văn phạm nhập nhằng có thể được xử lý theo nhiều cách:

- Thiết kế lại văn phạm để mỗi chuỗi có một cây phân tích.
- Thêm quy tắc độ ưu tiên và kết hợp trong công cụ sinh parser.
- Dùng quy tắc giải quyết nhập nhằng ở parser, nếu công cụ hỗ trợ.
- Giữ nhiều cách phân tích trong parse forest nếu ngôn ngữ hoặc ứng dụng thực sự cần xét nhiều cách hiểu.

Với DSL nghiệp vụ, thường nên chọn một cách hiểu duy nhất và báo lỗi khi biểu thức chưa đủ rõ. Giữ nhiều cây chỉ phù hợp khi sự nhập nhằng là một phần có chủ ý của bài toán, chẳng hạn xử lý ngôn ngữ tự nhiên hoặc phân tích cú pháp tổng quát.

## 4. Độ ưu tiên của toán tử

Độ ưu tiên quyết định cách nhóm các toán tử khác nhau khi không có dấu ngoặc. Ví dụ, trong phần lớn ngôn ngữ biểu thức số học:

```text
* và /   ưu tiên cao hơn + và -
```

Vì vậy:

```text
a + b * c
```

được hiểu là:

```text
a + (b * c)
```

Thứ tự ưu tiên thường được mô tả bằng các tầng. Bảng dưới đây là một quy ước minh họa phổ biến cho DSL biểu thức; không phải bảng chuẩn áp dụng cho mọi ngôn ngữ:

| Mức ưu tiên | Nhóm toán tử | Ví dụ |
| --- | --- | --- |
| Cao nhất | Dấu ngoặc, truy cập thành viên, gọi hàm | `(x + y)`, `user.name`, `f(x)` |
| Cao | Lũy thừa | `x ^ y` |
| Cao | Unary số học | `-x`, `+x` |
| Trung bình | Nhân, chia, chia lấy dư | `*`, `/`, `%` |
| Thấp hơn | Cộng, trừ | `+`, `-` |
| Thấp | So sánh | `<`, `<=`, `=`, `!=` |
| Thấp hơn | NOT logic | `NOT p` |
| Thấp hơn nữa | AND | `p AND q` |
| Thấp nhất | OR | `p OR q` |

Với bảng này, `a + b * c < d AND enabled OR fallback` được nhóm theo thứ tự:

```text
((a + (b * c)) < d AND enabled) OR fallback
```

Dấu ngoặc luôn là cách rõ ràng nhất để thể hiện ý định khi biểu thức phức tạp hoặc người đọc có thể không nhớ bảng ưu tiên của DSL.

### Độ ưu tiên là thuộc tính của ngôn ngữ

Không nên suy ra bảng ưu tiên từ toán học hoặc từ một ngôn ngữ quen thuộc. SQL, Java, JavaScript, shell, biểu thức chính quy và DSL tự thiết kế có thể dùng các bảng khác nhau. Ngay trong SQL, một số nhóm predicate hoặc toán tử đặc thù có thể có chi tiết khác nhau giữa các dialect.

Tài liệu ngôn ngữ nên công bố bảng ưu tiên và parser phải thực hiện đúng bảng đó. Nếu DSL mượn cú pháp từ một ngôn ngữ khác, cần nói rõ phần nào tương thích và phần nào khác.

## 5. Tính kết hợp: nhóm các toán tử cùng mức ưu tiên

Độ ưu tiên giải quyết trường hợp có nhiều loại toán tử. Tính kết hợp giải quyết chuỗi toán tử cùng mức.

### Kết hợp trái (left-associative)

Với toán tử kết hợp trái, chuỗi được nhóm từ trái sang phải:

```text
a - b - c
```

được hiểu là:

```text
(a - b) - c
```

AST:

```text
        -
       / \
      -   c
     / \
    a   b
```

Phép trừ thường được định nghĩa kết hợp trái về cú pháp. Điều này không có nghĩa phép trừ có tính kết hợp trong đại số: `(a - b) - c` nói chung khác `a - (b - c)`. Associativity ở đây là quy tắc nhóm cú pháp, không phải tính chất đại số của phép toán.

### Kết hợp phải (right-associative)

Với toán tử kết hợp phải, chuỗi được nhóm từ phải sang trái:

```text
a ^ b ^ c
```

được hiểu là:

```text
a ^ (b ^ c)
```

Điều này thường được dùng cho lũy thừa và phép gán trong nhiều ngôn ngữ. Ví dụ `a = b = c` thường được nhóm thành `a = (b = c)` nếu phép gán của ngôn ngữ có tính kết hợp phải.

### Toán tử không kết hợp (non-associative)

Một số ngôn ngữ không cho phép nối nhiều toán tử cùng nhóm mà không có dấu ngoặc. So sánh thường là ví dụ:

```text
a < b < c
```

Trong nhiều ngôn ngữ, biểu thức này bị từ chối hoặc không có nghĩa “a nhỏ hơn b và b nhỏ hơn c”. Muốn biểu đạt điều đó, viết rõ:

```text
(a < b) AND (b < c)
```

Một DSL có thể khai báo nhóm so sánh là non-associative để parser báo lỗi thay vì tự chọn một cách nhóm dễ gây hiểu nhầm.

## 6. Dấu ngoặc thay đổi cách nhóm và có thể làm rõ ý định

Dấu ngoặc thường có ưu tiên cao nhất: biểu thức bên trong được phân tích trước rồi trở thành một toán hạng của phần bên ngoài.

```text
a + b * c       => a + (b * c)
(a + b) * c     => (a + b) * c
a - (b - c)     => a - (b - c)
```

Dấu ngoặc không chỉ dành cho trường hợp người viết không nhớ bảng ưu tiên. Chúng còn giúp tài liệu hóa quy tắc nghiệp vụ, tránh nhầm lẫn khi có nhiều toán tử cùng cấp hoặc khi biểu thức được bảo trì bởi người khác.

Parser cần kiểm tra dấu ngoặc cân bằng và báo vị trí lỗi dễ hiểu khi thiếu `)` hoặc có dấu ngoặc thừa. Không nên để một lỗi cú pháp ở đầu biểu thức tạo ra thông báo khó hiểu ở cuối file.

## 7. Thiết kế văn phạm theo tầng ưu tiên

Một cách phổ biến để loại bỏ nhập nhằng trong biểu thức là tạo nonterminal riêng cho từng mức ưu tiên. Ví dụ EBNF sau mô tả biểu thức số học có cộng/trừ, nhân/chia, unary và lũy thừa:

```ebnf
Expr       ::= Add
Add        ::= Add ("+" | "-") Multiply
             | Multiply
Multiply   ::= Multiply ("*" | "/") Unary
             | Unary
Unary      ::= ("+" | "-") Unary
             | Power
Power      ::= Primary ["^" Unary]
Primary    ::= NUMBER
             | IDENTIFIER
             | "(" Expr ")"
```

Trong văn phạm này:

- `Add` là tầng cộng/trừ.
- `Multiply` là tầng nhân/chia, nên được nhóm chặt hơn `Add`.
- `Unary` xử lý dấu một ngôi.
- `Power` xử lý lũy thừa với vế phải có thể là biểu thức unary.
- `Primary` là số, tên hoặc biểu thức trong ngoặc.

Đệ quy trái trong `Add` và `Multiply` biểu diễn kết hợp trái. Cấu trúc `Power ::= Primary ["^" Unary]` cho phép vế phải tiếp tục chứa lũy thừa, nên `a ^ b ^ c` được nhóm phải. Cách đặt `Unary` và `Power` cũng xác định ý nghĩa của các biểu thức như `-2^2` và `2^-2`.

### Đệ quy trái và loại parser

Văn phạm trên phù hợp với parser kiểu LR hoặc công cụ hỗ trợ đệ quy trái. Recursive descent thuần thường không thể gọi trực tiếp luật đệ quy trái như `Add ::= Add ...`, vì parser sẽ lặp vô hạn trước khi tiêu thụ token.

Với recursive descent, có thể viết lại thành dạng lặp hoặc đệ quy phải rồi xây AST theo hướng trái. Ví dụ:

```ebnf
Add        ::= Multiply { ("+" | "-") Multiply }
Multiply   ::= Unary { ("*" | "/") Unary }
```

Parser đọc toán hạng đầu tiên, sau đó lặp qua các cặp toán tử và toán hạng tiếp theo. Khi tạo node, nó gắn cây hiện tại ở bên trái và toán hạng mới ở bên phải, từ đó vẫn tạo kết quả kết hợp trái.

## 8. Ví dụ parse biểu thức với vòng lặp kết hợp trái

Một hàm parse cộng/trừ có thể có dạng:

```text
parseAdd():
    node = parseMultiply()

    while next token is "+" or "-":
        operator = consume()
        right = parseMultiply()
        node = BinaryExpression(node, operator, right)

    return node
```

Với `a - b - c`, parser tạo lần lượt:

```text
node ban đầu: a
sau lần lặp 1: (a - b)
sau lần lặp 2: ((a - b) - c)
```

Điểm quan trọng là mỗi lần lặp, `node` cũ được dùng làm vế trái của node mới. Nếu thay bằng cách tích lũy toán hạng rồi gắn từ phải sang trái, AST sẽ thể hiện kết hợp phải.

## 9. Bảng ưu tiên cho biểu thức Boolean

Trong nhiều DSL truy vấn hoặc rule engine, các toán tử Boolean thường có thứ tự:

```text
NOT  >  AND  >  OR
```

Ví dụ:

```text
isAdmin OR isOwner AND isActive
```

được hiểu là:

```text
isAdmin OR (isOwner AND isActive)
```

Nếu ý định là người dùng phải đang hoạt động và là admin hoặc owner, biểu thức cần viết:

```text
(isAdmin OR isOwner) AND isActive
```

Trong SQL, các predicate so sánh như `=`, `<`, `IN`, `BETWEEN`, `LIKE` và `IS NULL` được nhóm trước `NOT`; `NOT` ưu tiên hơn `AND`, còn `AND` ưu tiên hơn `OR`. Vì thế `NOT salary > 50000` được hiểu như `NOT (salary > 50000)`. Bảng đầy đủ có chi tiết khác nhau giữa các dialect và có thêm toán tử đặc thù, nên cần đọc grammar/tài liệu của hệ quản trị đích. Khi viết rule nghiệp vụ, dấu ngoặc giúp thể hiện điều kiện một cách chắc chắn.

### Liên hệ với logic ba giá trị

Nếu DSL dùng logic ba giá trị như SQL, độ ưu tiên chỉ xác định cấu trúc cây; nó không thay đổi bảng chân trị. Ví dụ:

```sql
NOT active OR blocked AND verified
```

được nhóm theo cú pháp thành:

```text
(NOT active) OR (blocked AND verified)
```

Sau khi parser tạo AST, evaluator mới tính `TRUE`, `FALSE` hoặc `UNKNOWN` theo quy tắc logic ba giá trị. Cần tách hai câu hỏi: parser nhóm biểu thức thế nào và evaluator tính giá trị logic ra sao.

## 10. Nhập nhằng dangling else

Không phải mọi nhập nhằng đều đến từ toán tử. Một ví dụ kinh điển là dangling else:

```text
if (A)
    if (B)
        doX();
    else
        doY();
```

`else` thuộc `if (B)` hay `if (A)`? Nếu văn phạm không quy định, cùng chuỗi có thể có hai cây phân tích.

Một quy ước phổ biến là `else` gắn với `if` gần nhất chưa có `else` tương ứng. Ngôn ngữ có thể mã hóa quy ước này trong grammar bằng cách phân biệt câu lệnh đã ghép đủ nhánh (matched statement) và câu lệnh còn mở (open statement).

Một cách khác là yêu cầu dấu ngoặc hoặc từ khóa kết thúc rõ ràng:

```text
if A then {
    if B then {
        doX();
    } else {
        doY();
    }
}
```

Với DSL cấu hình hoặc rule engine, cú pháp khối rõ ràng thường giúp giảm nhập nhằng và cải thiện thông báo lỗi.

## 11. Nhập nhằng do tên, lời gọi hàm và cú pháp rút gọn

Một DSL có thể nhập nhằng khi cùng một token được dùng cho nhiều vai trò. Ví dụ, `name(x)` có thể là lời gọi hàm hoặc một cấu trúc truy cập đặc biệt; `A.B` có thể là tên trường, tên module hoặc phép nối chuỗi tùy ngôn ngữ.

Một số nguyên tắc giảm nhập nhằng:

- Dành từ khóa riêng cho cấu trúc điều khiển và toán tử đặc biệt.
- Quy định rõ lexer xử lý tên, số, chuỗi và từ khóa.
- Dùng dấu phân cách hoặc dấu ngoặc cho cấu trúc lồng nhau.
- Tránh hai cú pháp có cùng tiền tố nhưng không có quy tắc phân biệt rõ.
- Xác định thứ tự ưu tiên giữa lời gọi hàm, truy cập thuộc tính, chỉ số và toán tử.
- Khi cú pháp có thể hiểu theo nhiều cách, báo lỗi yêu cầu người viết làm rõ thay vì tự đoán nếu việc đoán có thể thay đổi ý nghĩa nghiệp vụ.

## 12. Precedence climbing và Pratt parser

Văn phạm phân tầng là cách rõ ràng để biểu diễn ưu tiên trong grammar. Với ngôn ngữ có nhiều toán tử hoặc cho phép mở rộng DSL, có thể dùng precedence climbing hoặc Pratt parser để giảm số hàm parse.

### Precedence climbing

Ý tưởng là parser nhận một mức ưu tiên tối thiểu. Nó đọc toán hạng đầu tiên, rồi tiếp tục nhận toán tử nếu toán tử tiếp theo có độ ưu tiên đủ cao. Với toán tử kết hợp trái, ngưỡng ưu tiên cho vế phải được nâng lên để toán tử cùng mức không bị hút vào vế phải. Với kết hợp phải, ngưỡng được chọn khác để cho phép toán tử cùng mức đi vào vế phải.

Pseudocode minh họa:

```text
parseExpression(minPrecedence):
    left = parsePrefix()

    while next token is an infix operator
          and precedence(next token) >= minPrecedence:
        op = consume()
        nextMin = precedence(op) + 1   // left-associative
        right = parseExpression(nextMin)
        left = BinaryExpression(left, op, right)

    return left
```

Với toán tử kết hợp phải, `nextMin` thường bằng `precedence(op)` thay vì cộng 1. Với toán tử non-associative, parser cần thêm kiểm tra để từ chối một toán tử cùng nhóm xuất hiện liên tiếp nếu ngôn ngữ không cho phép.

### Pratt parser

Pratt parser gán binding power cho toán tử và dùng hai dạng xử lý:

- **Prefix parselet:** xử lý token đứng trước biểu thức, như số âm, `NOT`, dấu ngoặc hoặc literal.
- **Infix/postfix parselet:** xử lý token xuất hiện sau biểu thức, như cộng, gọi hàm, truy cập thuộc tính hoặc chỉ số.

Parser tiếp tục đọc khi binding power của token kế tiếp đủ mạnh so với ngưỡng hiện tại. Cách này thuận tiện khi DSL có nhiều toán tử và cú pháp mở rộng theo plugin.

Pratt parser không tự giải quyết ý nghĩa nghiệp vụ. Nó chỉ giúp xây AST theo binding power; type checking và semantic validation vẫn là bước riêng.

## 13. Shunting-yard: chuyển biểu thức trung tố sang hậu tố

Một cách tiếp cận khác là thuật toán shunting-yard của Dijkstra. Nó dùng stack toán tử để chuyển biểu thức trung tố (infix) thành hậu tố (postfix), hoặc xây trực tiếp cây biểu thức.

Ví dụ:

```text
Infix:   a + b * c
Postfix: a b c * +
```

Toán tử nhân được đưa ra trước toán tử cộng vì có ưu tiên cao hơn. Khi hai toán tử có cùng ưu tiên, thuật toán dùng associativity để quyết định có pop toán tử trên stack hay không.

Shunting-yard phù hợp với bộ tính biểu thức số học hoặc rule DSL gọn. Với ngôn ngữ có cấu trúc câu lệnh, kiểu dữ liệu phức tạp và cú pháp lồng nhau phong phú, parser theo grammar hoặc Pratt thường dễ mở rộng hơn.

## 14. Unary và binary operator có thể dùng chung ký hiệu

Dấu `-` có thể là toán tử trừ hai ngôi hoặc dấu âm một ngôi:

```text
a - b
-a
a * -b
```

Lexer thường chỉ tạo token `MINUS`; parser xác định vai trò dựa vào vị trí cú pháp. Ở vị trí bắt đầu biểu thức hoặc sau một toán tử mở đầu, `-` có thể là prefix unary. Sau một biểu thức hoàn chỉnh, nó có thể là infix binary.

Ví dụ:

```text
a * -b
```

được phân tích thành phép nhân giữa `a` và biểu thức unary `-b`.

Độ ưu tiên giữa unary minus và lũy thừa cũng cần được định nghĩa. Nếu lũy thừa ưu tiên hơn dấu âm:

```text
-2^2  =>  -(2^2)
```

Nếu dấu âm ưu tiên cao hơn:

```text
(-2)^2
```

Hai cách hiểu cho kết quả khác nhau. Parser và tài liệu phải thống nhất quy tắc; ví dụ kiểm thử cần bao gồm cả `-2^2`, `(-2)^2` và `2^-2` nếu ngôn ngữ hỗ trợ lũy thừa.

## 15. So sánh cú pháp, cấu trúc AST và thứ tự đánh giá

Ba khái niệm này có liên quan nhưng không đồng nhất:

- **Cú pháp/parse:** xác định biểu thức được nhóm thành cây nào.
- **Cấu trúc AST:** ghi lại toán tử và quan hệ giữa toán hạng sau khi parse.
- **Thứ tự đánh giá (evaluation order):** quy định khi chạy, toán hạng hoặc lời gọi nào được đánh giá trước, có thể có short-circuit hay không.

Ví dụ, AST của `A AND B` có thể có `A` là con trái và `B` là con phải. Nhưng việc evaluator có luôn tính `A` trước rồi mới tính `B`, có bỏ qua `B` khi `A` false hay không, là quy tắc ngữ nghĩa riêng của ngôn ngữ.

Tương tự, tính kết hợp cú pháp của phép cộng không có nghĩa evaluator được tự do đổi thứ tự tính trong mọi trường hợp. Nếu biểu thức có tác dụng phụ, ném lỗi hoặc dùng số học dấu phẩy động, việc đổi thứ tự có thể thay đổi hành vi quan sát được.

Với DSL khai báo, nên hạn chế side effect trong biểu thức để engine có thêm quyền tối ưu mà không làm thay đổi kết quả. Nếu ngôn ngữ cho phép side effect, cần định nghĩa rõ thứ tự đánh giá và những phép biến đổi nào bị cấm.

## 16. Quy tắc độ ưu tiên trong parser generator

Một số công cụ sinh parser cho phép khai báo độ ưu tiên và tính kết hợp trực tiếp thay vì viết nhiều tầng grammar.

Ví dụ theo phong cách yacc/Bison:

```yacc
%left '+' '-'
%left '*' '/'
%right '^'
%right UMINUS

%%
expr:
      expr '+' expr
    | expr '-' expr
    | expr '*' expr
    | expr '/' expr
    | expr '^' expr
    | '-' expr %prec UMINUS
    | '(' expr ')'
    | NUMBER
    ;
```

Trong nhiều parser generator kiểu yacc, các khai báo precedence được đọc theo thứ tự từ thấp đến cao; `%left` và `%right` xác định tính kết hợp; `%prec` gán mức ưu tiên cho một production cụ thể như unary minus.

Cú pháp và quy tắc chi tiết tùy công cụ. Cần kiểm tra tài liệu của parser generator đang dùng, đặc biệt khi có token giả như `UMINUS` hoặc khi một production có nhiều terminal.

Ưu điểm là grammar nguồn gọn hơn. Nhược điểm là một phần ngữ nghĩa ưu tiên nằm ngoài cấu trúc production, nên người đọc grammar có thể khó thấy ngay cách nhóm biểu thức. Với DSL nhỏ, grammar phân tầng thường dễ đọc; với grammar lớn, precedence declaration có thể tiện hơn.

## 17. Khi nào nên giữ nhập nhằng thay vì loại bỏ ngay?

Trong phần lớn DSL thực thi quy tắc, một biểu thức cần một cách hiểu duy nhất. Tuy nhiên, có lĩnh vực cần giữ nhiều phân tích:

- Phân tích ngôn ngữ tự nhiên, nơi một câu có thể có nhiều cấu trúc.
- Công cụ refactoring hoặc IDE muốn hiển thị nhiều cách sửa có thể.
- Ngôn ngữ truy vấn có thể dùng metadata hoặc kiểu để phân giải một số cú pháp.
- Hệ thống sinh mã cần giữ nhiều phương án cho đến khi có thêm thông tin ngữ nghĩa.

Parser tổng quát như Earley hoặc GLR có thể tạo parse forest chứa nhiều cách phân tích mà không phải chọn ngay một cây. Giai đoạn sau có thể dùng kiểu, symbol table hoặc ngữ cảnh để loại cách hiểu không hợp lệ.

Chiến lược này làm hệ thống phức tạp hơn: số cách phân tích có thể tăng nhanh, thông báo lỗi khó hơn và các giai đoạn sau phải xử lý nhiều nhánh. Chỉ nên giữ nhập nhằng nếu ứng dụng thật sự cần nó.

## 18. Kiểm thử độ ưu tiên và tính kết hợp

Parser cần bộ kiểm thử có chủ đích. Không chỉ kiểm tra rằng biểu thức parse thành công; cần kiểm tra AST có đúng cấu trúc và evaluator cho kết quả theo ngữ nghĩa đã công bố.

Một bộ ca cơ bản:

| Biểu thức | Cấu trúc mong đợi |
| --- | --- |
| `a + b * c` | `a + (b * c)` |
| `(a + b) * c` | `(a + b) * c` |
| `a - b - c` | `(a - b) - c` |
| `a ^ b ^ c` | `a ^ (b ^ c)` nếu `^` kết hợp phải |
| `a AND b OR c` | `(a AND b) OR c` |
| `a OR b AND c` | `a OR (b AND c)` |
| `a < b < c` | Báo lỗi nếu comparison non-associative |
| `-2^2` | Theo quy tắc unary/power đã công bố |
| `a + (b * c` | Lỗi thiếu dấu ngoặc đóng |

### Kiểm thử cây AST

Có thể parse biểu thức rồi so sánh cây với một AST kỳ vọng. Cách này phát hiện lỗi parser ngay cả khi một số biểu thức tình cờ cho cùng kết quả với dữ liệu thử.

### Kiểm thử bảng ưu tiên

Tạo cặp toán tử ở mọi mức ưu tiên và kiểm tra cách nhóm. Kiểm tra cả toán tử có cùng mức nhưng khác associativity, như left, right và non-associative.

### Kiểm thử property-based và fuzzing

Sinh biểu thức ngẫu nhiên có dấu ngoặc, unary, binary và lời gọi hàm. Kiểm tra parser không crash, không tiêu thụ token sai, và AST tuân thủ các quy tắc precedence. Nếu có pretty-printer, có thể kiểm tra parse-print-parse giữ nguyên cấu trúc AST trong phạm vi cú pháp hỗ trợ.

### Kiểm thử lỗi

Thử biểu thức thiếu toán hạng, toán tử liên tiếp, dấu ngoặc không cân bằng, chuỗi literal chưa đóng và chuỗi toán tử non-associative. Thông báo lỗi nên chỉ ra vị trí và token gây lỗi, đồng thời tránh báo lỗi dây chuyền gây nhiễu.

## 19. Tài liệu hóa grammar để người dùng không phải đoán

Một DSL tốt nên công bố:

1. Danh sách token và quy tắc từ vựng.
2. Bảng độ ưu tiên theo thứ tự cao đến thấp.
3. Tính kết hợp của từng nhóm toán tử.
4. Nhóm toán tử không kết hợp và cách viết thay thế.
5. Quy tắc dấu ngoặc, lời gọi hàm, truy cập thuộc tính và chỉ số.
6. Quy tắc unary/binary cho các ký hiệu dùng chung.
7. Ví dụ AST hoặc ví dụ biểu thức đã được nhóm.
8. Quy tắc thứ tự đánh giá và short-circuit nếu có.
9. Khác biệt với SQL hoặc ngôn ngữ quen thuộc nếu DSL mượn cú pháp.
10. Thông báo lỗi dự kiến cho những biểu thức nhập nhằng hoặc không hợp lệ.

Đặc biệt, không nên chỉ ghi “tuân theo độ ưu tiên thông thường”. “Thông thường” có thể khác nhau giữa người dùng đến từ Java, SQL, Python hoặc shell. Hãy công bố bảng cụ thể.

## 20. Quy trình xử lý biểu thức trong một DSL

Một pipeline parser có thể được tổ chức như sau:

1. **Lexing:** chuyển chuỗi ký tự thành token, nhận diện identifier, literal, từ khóa và toán tử.
2. **Parsing:** áp dụng grammar và quy tắc precedence/associativity để tạo AST.
3. **Disambiguation:** nếu còn nhiều cách phân tích, áp dụng quy tắc ngôn ngữ hoặc ngữ cảnh được phép.
4. **Name resolution:** xác định biến, hàm, trường và phạm vi tên.
5. **Type checking:** kiểm tra toán hạng, kiểu kết quả và phép chuyển đổi.
6. **Semantic validation:** kiểm tra quy tắc nghiệp vụ và các điều kiện ngoài cú pháp.
7. **Lowering/IR:** chuyển AST thành biểu diễn trung gian phục vụ tối ưu hoặc thực thi.
8. **Evaluation/planning:** thực thi biểu thức hoặc tạo kế hoạch phù hợp với engine.

Độ ưu tiên và tính kết hợp thuộc giai đoạn parsing. Kiểm tra kiểu và ngữ nghĩa diễn ra sau khi cấu trúc đã rõ. Không nên dùng type checker để âm thầm sửa một grammar nhập nhằng trừ khi ngôn ngữ chủ ý định nghĩa disambiguation theo kiểu.

## Kết luận

Độ ưu tiên quyết định toán tử nào được nhóm trước; tính kết hợp quyết định cách nhóm các toán tử cùng mức; văn phạm nhập nhằng là văn phạm cho phép một chuỗi có nhiều cây phân tích. Grammar phân tầng, quy tắc precedence của parser generator, precedence climbing, Pratt parser và shunting-yard là các kỹ thuật phổ biến để xây dựng cấu trúc biểu thức rõ ràng.

Với DSL khai báo, hãy công bố bảng ưu tiên cụ thể, chọn associativity có chủ ý, từ chối các chuỗi non-associative dễ gây hiểu nhầm và kiểm thử AST chứ không chỉ kiểm tra kết quả cuối. Khi cú pháp rõ ràng, các bước phân tích kiểu, tối ưu và thực thi phía sau mới có nền tảng ổn định để bảo toàn ý nghĩa của đặc tả.
