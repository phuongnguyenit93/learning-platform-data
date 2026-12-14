# Cú pháp ngôn ngữ, parser và lỗi phân tích cú pháp

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **cú pháp ngôn ngữ**, **ngữ pháp (grammar)**, **token**, **parser**, **cây phân tích cú pháp (parse tree)** và **cây cú pháp trừu tượng (AST)**.
- Mô tả cách mã nguồn Java đi từ chuỗi ký tự qua phân tích từ vựng, phân tích cú pháp đến cấu trúc chương trình phục vụ phân tích tĩnh.
- Phân biệt lỗi từ vựng, lỗi cú pháp, lỗi tên/kiểu, vi phạm quy ước và lỗi hành vi dù mã đã được phân tích cú pháp thành công.
- Đọc vị trí lỗi, tìm nguyên nhân gốc và nhận biết tình huống parser phục hồi sau lỗi để tiếp tục phân tích.
- Hiểu vì sao phân tích luồng điều khiển, luồng dữ liệu và các quy tắc phát hiện lỗi/bảo mật cần nhiều thông tin hơn một cây cú pháp.

Bài học thuộc chương **Biểu diễn chương trình** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, từ biểu diễn chương trình, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến đọc cảnh báo và tích hợp công cụ vào IDE, build, CI. Parser là một mắt xích nền tảng: trước khi tìm lỗi trong câu lệnh, công cụ cần hiểu câu lệnh đó có cấu trúc gì.

## 1. Cú pháp là gì, và tại sao phải phân tích cú pháp?

**Cú pháp (*syntax*)** là tập quy tắc xác định các chuỗi ký hiệu nào tạo thành cấu trúc hợp lệ của một ngôn ngữ lập trình. Cú pháp Java quy định cách khai báo biến, viết biểu thức, gọi phương thức, khai báo lớp, dùng dấu ngoặc, dấu chấm phẩy và nhiều cấu trúc khác.

Ví dụ, hai đoạn sau thể hiện hai tình trạng khác nhau (giả sử nằm trong một phương thức Java):

```java
int sum = left + right;   // Hợp lệ về cú pháp
int other = ;             // Sai: thiếu biểu thức sau dấu '='
```

Ở dòng thứ hai, parser gặp dấu `;` tại nơi ngữ pháp yêu cầu một biểu thức. Nếu có hoặc không có biến `left`, `right` thì điều đó không thay đổi kết luận rằng dòng đầu **có thể phân tích cú pháp**: việc kiểm tra biến đã được khai báo hay chưa là bước khác.

Ngữ pháp trả lời các câu hỏi kiểu **“cấu trúc này có được viết đúng dạng không?”**; nó chưa trả lời **“cấu trúc này có đúng ý nghĩa, đúng kiểu, đúng yêu cầu nghiệp vụ và an toàn khi chạy không?”**.

### Một bản đồ các giai đoạn

```text
Mã nguồn Java (ký tự)
        |
        v
Phân tích từ vựng / lexer
        |  tạo token: keyword, identifier, literal, operator, ...
        v
Phân tích cú pháp / parser
        |  kiểm tra các cấu trúc theo grammar
        v
Parse tree hoặc AST
        |
        +--> Phân giải tên và kiểm tra kiểu
        |         (symbol, type, method binding, ...)
        |
        +--> Các biểu diễn/phân tích tiếp theo
                  (CFG, luồng dữ liệu, diễn giải trừu tượng, ...)
                            |
                            v
                  Quy tắc phân tích tĩnh và cảnh báo
```

Sơ đồ này minh họa quan hệ khái niệm, **không bắt buộc mọi compiler hoặc công cụ đều triển khai thành các pha tách biệt**. Chúng có thể kết hợp các pha, dùng cấu trúc nội bộ khác nhau hoặc phân tích một phần mã chưa hoàn chỉnh.

## 2. Từ ký tự đến token: vai trò của lexer

**Lexer (scanner, bộ phân tích từ vựng)** đọc chuỗi ký tự và nhóm chúng thành các **token** mà parser sử dụng. Token thường có loại, văn bản gốc và thông tin vị trí trong tệp.

Xét dòng:

```java
int total = base + fee * 2;
```

Một cách biểu diễn token đơn giản:

| Thứ tự | Văn bản | Loại token minh họa |
|---|---|---|
| 1 | `int` | Từ khóa kiểu nguyên thủy |
| 2 | `total` | Định danh (*identifier*) |
| 3 | `=` | Toán tử gán |
| 4 | `base` | Định danh |
| 5 | `+` | Toán tử cộng |
| 6 | `fee` | Định danh |
| 7 | `*` | Toán tử nhân |
| 8 | `2` | Literal số nguyên |
| 9 | `;` | Dấu kết thúc câu lệnh |

Khoảng trắng trong ví dụ chủ yếu phân tách token; lexer thường bỏ qua nhiều khoảng trắng và chú thích khỏi luồng token mà parser xử lý, đồng thời có thể giữ thông tin vị trí/chú thích để công cụ sử dụng sau này. **Không được kết luận rằng xuống dòng luôn kết thúc một câu lệnh Java**: dấu `;` và các cấu trúc ngữ pháp mới quyết định việc đó.

Ví dụ lỗi ở giai đoạn từ vựng:

```java
String message = "Xin chào;
```

Literal chuỗi không được đóng dấu ngoặc kép. Công cụ có thể chẩn đoán **unclosed string literal** (literal chuỗi chưa kết thúc). Lỗi này xảy ra khi nhận diện token hoặc ngay ở ranh giới lexer/parser, tùy triển khai.

Lỗi từ vựng và lỗi cú pháp thường được gọi chung trong giao diện là **syntax errors**, nhưng về mặt kỹ thuật nên phân biệt:

- **Lỗi từ vựng:** ký tự/token không hợp lệ, literal chưa đóng hoặc không thể nhận diện token theo quy tắc từ vựng.
- **Lỗi cú pháp:** đã có token, nhưng thứ tự hoặc cách kết hợp token không phù hợp grammar.

## 3. Grammar mô tả cấu trúc chương trình

**Ngữ pháp hình thức (*formal grammar*)** mô tả cách tạo nên các cấu trúc hợp lệ từ những ký hiệu nhỏ hơn. Trong phần mô phỏng dưới đây:

- **Terminal** là ký hiệu cuối cùng xuất hiện trong luồng token, ví dụ `+`, `*`, `(`, `)`, `IDENT`, `INT`.
- **Nonterminal** là tên của một loại cấu trúc cần khai triển, ví dụ `Expr`, `Term`, `Factor`.
- **Production rule (quy tắc sinh)** mô tả cách một nonterminal có thể được thay bằng các thành phần khác.

Một ngữ pháp **rút gọn để giảng giải biểu thức số học**, không phải toàn bộ Java:

```text
Expr   -> Term ( "+" Term )*
Term   -> Factor ( "*" Factor )*
Factor -> IDENT | INT | "(" Expr ")"
```

Trong ký hiệu minh họa này, `|` nghĩa là chọn một trong các phương án, còn `*` ở **ngoài** dấu ngoặc kép nghĩa là lặp 0 hoặc nhiều lần. Token `"*"` **trong** dấu ngoặc kép là toán tử nhân thật trong mã nguồn.

Quy tắc cho thấy phép nhân được gom bên trong `Term`, còn phép cộng kết hợp các `Term`. Vì vậy biểu thức:

```java
base + fee * 2
```

được hiểu tương ứng với:

```text
       (+)
      /   \
    base   (*)
          /   \
        fee    2
```

Chứ không phải `(base + fee) * 2`. Cấu trúc phân tích thể hiện **độ ưu tiên toán tử**; các quy tắc khác còn xác định tính kết hợp (*associativity*) và việc đặt dấu ngoặc. Grammar Java thực tế lớn hơn nhiều: kiểu dữ liệu, generic, lời gọi phương thức, lambda, pattern, khai báo lớp, v.v.

### Tại sao grammar cần chính xác?

Xét:

```java
if (first)
    if (second)
        actionA();
    else
        actionB();
```

Theo quy tắc Java, `else` gắn với `if` gần nhất chưa có `else`, tức là `if (second)`. **Thụt lề không thay đổi điều này**. Nếu người viết tưởng `else` thuộc `if (first)` thì chương trình vẫn hợp lệ về cú pháp nhưng có thể sai ý định. Dùng dấu ngoặc nhọn để biểu đạt ý định:

```java
if (first) {
    if (second) {
        actionA();
    } else {
        actionB();
    }
}
```

Đây là ví dụ **parser hiểu đúng cú pháp, nhưng người viết có thể hiểu nhầm cấu trúc**. Việc thêm ngoặc giúp việc đọc và phân tích nhất quán hơn.

## 4. Parser tạo parse tree hoặc AST như thế nào?

**Parser** tiêu thụ chuỗi token, kiểm tra chúng có tuân theo grammar hay không và xây dựng biểu diễn cấu trúc. Tùy kỹ thuật, parser có thể là:

- **Top-down**, chẳng hạn recursive descent hoặc LL: bắt đầu từ cấu trúc lớn, triển khai các quy tắc nhỏ hơn.
- **Bottom-up**, chẳng hạn LR: nhận diện và kết hợp các cấu trúc nhỏ thành cấu trúc lớn.
- **Các biến thể khác** như PEG, GLR hoặc parser tăng dần phục vụ IDE.

Tên thuật toán cho biết cách nhận dạng cấu trúc, **không tự quyết định chất lượng của cảnh báo phân tích tĩnh**. Một công cụ phân tích sâu còn cần thông tin tên, kiểu và các phép phân tích phía sau.

### Parse tree và AST có gì khác nhau?

**Parse tree (concrete syntax tree)** diễn đạt chi tiết việc mã nguồn khớp các quy tắc grammar, nên có thể chứa các node trung gian cho `Expr`/`Term`/`Factor` và dấu phân tách, dấu ngoặc.

**AST (abstract syntax tree, cây cú pháp trừu tượng)** giữ các cấu trúc có ý nghĩa cho những bước xử lý tiếp theo, thường lược bớt các node thuần ngữ pháp. AST thường là sản phẩm parser trực tiếp trả về hoặc được chuyển đổi từ parse tree.

Ví dụ với:

```java
int result = base + fee * 2;
```

AST ở mức khái niệm có thể trông như sau:

```text
VariableDeclaration
├── Type: int
├── Name: result
└── Initializer: BinaryExpr(+)
    ├── Name(base)
    └── BinaryExpr(*)
        ├── Name(fee)
        └── IntegerLiteral(2)
```

Tên node **phụ thuộc API parser**; sơ đồ không phải một chuẩn AST bắt buộc của Java. Tuy nhiên, mối quan hệ cha–con là thông tin cốt lõi: parser biết dấu `*` nằm trong toán hạng bên phải của phép `+`.

### Vì sao AST có giá trị cho phân tích tĩnh?

Một chương trình phát hiện lời gọi phương thức thực sự phải phân biệt:

```java
String note = "System.exit(0)"; // Chỉ là chuỗi ký tự
System.exit(0);                // Lời gọi phương thức
```

Tìm kiếm chuỗi văn bản `System.exit(0)` có thể đánh dấu cả hai dòng. AST giúp phân biệt **literal chuỗi** và **method invocation**. Tuy nhiên, để xác định chắc chắn lời gọi đang tham chiếu phương thức nào, công cụ còn có thể cần **phân giải tên/kiểu (name/type resolution)** vì các tên trong mã có thể được che khuất hoặc tham chiếu các thực thể khác.

AST trả lời tốt câu hỏi **“đây là loại cấu trúc gì?”**. Câu hỏi **“giá trị nào có thể chảy vào đây trên đường chạy nào?”** thuộc về phân tích luồng điều khiển và luồng dữ liệu ở các bước tiếp theo.

## 5. Những lỗi cú pháp Java thường gặp

Các ví dụ dưới đây minh họa **đoạn mã bên trong thân phương thức**, trừ khi có chú thích khác. Dòng mã được xem độc lập để tránh lỗi từ đoạn mã xung quanh ảnh hưởng kết luận.

| Đoạn mã | Nhận xét | Nguyên nhân |
|---|---|---|
| `int x = ;` | Sai cú pháp | Sau `=` phải có một biểu thức khởi tạo. |
| `int x = 10` | Sai cú pháp nếu đây là một câu lệnh hoàn chỉnh | Thiếu dấu `;`. |
| `if (ready { work(); }` | Sai cú pháp | Thiếu dấu `)` sau biểu thức điều kiện. |
| `call(1, 2;` | Sai cú pháp | Thiếu dấu `)` đóng danh sách đối số. |
| `String s = "abc;` | Lỗi từ vựng | Literal chuỗi chưa đóng. |
| `int n = "abc";` | **Cú pháp hợp lệ**, sai kiểu | Biểu thức kiểu `String` không gán được cho `int`. |
| `int n = unknown + 1;` | **Cú pháp hợp lệ**, có thể sai tên | Nếu `unknown` không được khai báo/nhìn thấy thì bước phân giải tên báo lỗi. |
| `if (ready) ;` | **Cú pháp hợp lệ** | `;` là một câu lệnh rỗng, có thể là bug về hành vi. |

Điểm dễ gây nhầm lẫn là dấu chấm phẩy:

```java
if (hasPermission);
{
    grantAccess();
}
```

Đây **không phải lỗi parser**. Dấu `;` tạo câu lệnh rỗng làm thân của `if`; khối ngoặc nhọn tiếp theo độc lập và được chạy bất kể điều kiện `hasPermission`. Nếu đây là logic phân quyền thật, hệ quả nghiêm trọng dù mã đã qua lexer, parser và có thể qua compiler.

Cách viết đúng theo ý định “chỉ cấp quyền khi được phép”:

```java
if (hasPermission) {
    grantAccess();
}
```

Một linter có thể cảnh báo câu lệnh rỗng đáng ngờ; một bộ phân tích luồng điều khiển hoặc quy tắc bảo mật có thể kiểm tra thêm tác động. **Không phải mọi bug đều là syntax error.**

## 6. Cú pháp khác kiểm tra kiểu, liên kết tên và ngữ nghĩa

Compiler thường cần nhiều kiểm tra hơn việc parser chấp nhận token:

| Lớp kiểm tra | Câu hỏi | Ví dụ Java | Kết quả |
|---|---|---|---|
| Từ vựng | Có nhận diện được token hợp lệ không? | `String s = "abc;` | Literal chưa đóng |
| Cú pháp | Token có tạo thành câu lệnh hợp lệ không? | `int n = ;` | Không có biểu thức hợp lệ |
| Phân giải tên | Định danh này có trỏ tới khai báo hợp lệ không? | `int n = missing;` với `missing` chưa được khai báo | Không tìm thấy tên |
| Kiểu | Các phép toán, giá trị và lời gọi có tương thích kiểu không? | `int n = "5";` | Không thể gán `String` cho `int` |
| Hành vi/runtime | Với đầu vào và trạng thái có thể xảy ra, mã có làm đúng không? | `s.length()` khi `s == null` | Có thể ném `NullPointerException` |
| Quy ước/chất lượng | Có tuân theo chuẩn đã chọn không? | Tên biến sai quy ước nhóm | Có thể là vi phạm style dù chạy đúng |

**Lỗi biên dịch** là nhóm rộng hơn **lỗi phân tích cú pháp**: nó có thể xuất phát từ tên không tồn tại, kiểu không khớp, quyền truy cập không hợp lệ hoặc những ràng buộc khác của ngôn ngữ.

Ví dụ:

```java
static int total(String input) {
    return input.length();
}
```

Đây là phương thức hợp lệ về cú pháp và kiểu. Tuy nhiên, nếu `input` có thể là `null` thì tồn tại nguy cơ `NullPointerException`. Để phát hiện nguy cơ này, một quy tắc phân tích tĩnh cần thông tin hợp đồng đầu vào và các giá trị có thể xuất hiện; riêng parser không thể kết luận.

Đồng thời phải phân biệt **ngữ nghĩa do Java định nghĩa** với **ý định nghiệp vụ**. Ví dụ một câu lệnh `if` có dấu `;` vẫn có ngữ nghĩa xác định trong Java, dù khác với ý muốn của lập trình viên.

## 7. Parser báo lỗi ở đâu và tại sao có lỗi dây chuyền?

Xem đoạn Java cố ý sai:

```java
static void demo(boolean enabled) {
    if (enabled {
        System.out.println("OK");
    }
}
```

Parser đọc `if` và dấu `(` rồi mong đợi một biểu thức và dấu `)` đóng điều kiện. Khi gặp dấu `{`, nó có thể thông báo dạng **“expected ')'”** hoặc một chẩn đoán khác tùy trình biên dịch và phiên bản. **Vị trí được đánh dấu có thể là nơi parser phát hiện bất thường, không nhất thiết là ký tự đầu tiên cần sửa**.

Một lỗi thiếu dấu đóng gần đầu tệp có thể khiến phần phía sau bị diễn giải sai cấu trúc, làm xuất hiện nhiều lỗi thứ cấp. Ví dụ, khi thiếu dấu `}` của phương thức, parser có thể hiểu các khai báo sau đó là đang nằm trong phương thức; nó báo thêm những lỗi không độc lập với lỗi đầu tiên.

Quy trình đọc lỗi hữu ích:

1. **Xem lỗi đầu tiên theo vị trí trong tệp.** Đọc luôn vài dòng trước/sau, không chỉ đúng dòng có dấu mũ.
2. **Đối chiếu dấu phân cách:** `( )`, `{ }`, `[ ]`, dấu nháy chuỗi và dấu `;`.
3. **Tìm token bị thiếu hoặc dư** và đối chiếu cấu trúc đang viết (khai báo, biểu thức, lời gọi, khối...).
4. **Sửa một nguyên nhân gốc**, phân tích cú pháp lại rồi xem còn lỗi nào độc lập.
5. **Khi không còn lỗi cú pháp**, mới đánh giá chắc chắn các cảnh báo phía sau về tên, kiểu, luồng điều khiển và luồng dữ liệu.

Không nên mặc định mọi cảnh báo sau lỗi đầu tiên đều giả: có thể còn nhiều lỗi độc lập. Nhưng khi parse tree/AST chưa hoàn chỉnh, **độ tin cậy của một số phân tích phía sau giảm xuống**.

## 8. Phục hồi lỗi: vì sao IDE vẫn hiển thị cây mã khi bạn đang gõ dở?

Trong lúc gõ, mã thường tạm thời chưa hợp lệ:

```java
int amount =
```

Nếu parser dừng hẳn ở lỗi đầu tiên, IDE khó cung cấp tô màu cấu trúc, điều hướng mã, gợi ý hoàn thành và cảnh báo ở các phần còn lại của tệp. Vì vậy, nhiều parser phục vụ công cụ phát triển có cơ chế **error recovery (phục hồi sau lỗi)**:

- **Bỏ qua token đến điểm đồng bộ** như `;` hoặc `}` khi việc tiếp tục phân tích ngay không an toàn (*panic mode*).
- **Giả định thêm hoặc bỏ một token** để tái tạo cấu trúc tạm thời, ví dụ giả định thiếu dấu `)`.
- **Tạo node lỗi/node còn thiếu** trong cây để lưu vị trí không hợp lệ, giúp IDE tiếp tục hiểu các cấu trúc khác.
- **Phân tích tăng dần (*incremental parsing*)** để chỉ tính lại vùng mã thay đổi khi người dùng gõ.

Các kỹ thuật này là **khả năng có thể có**, không đảm bảo tất cả parser đều hỗ trợ cùng cách. Cây phục hồi là bản biểu diễn **xấp xỉ để tiếp tục làm việc**, không chứng minh mã nguồn đã hợp lệ.

Vì vậy công cụ phân tích tĩnh tích hợp IDE có thể đưa ra cảnh báo ngay khi mã chưa biên dịch được. Khi đánh giá cảnh báo ấy, cần kiểm tra xem nó dựa trên AST hoàn chỉnh hay một phần cây được khôi phục. Sau khi sửa lỗi cú pháp, nên chạy lại kiểm tra để bỏ các kết quả phát sinh từ việc parser phải đoán cấu trúc.

### Phân tích cú pháp thành công khác với tạo được bytecode

Với Java:

- **Phân tích mã nguồn** cần parser hiểu các cấu trúc Java; một số công cụ có thể xử lý phần mã lỗi nhờ cơ chế phục hồi.
- **Biên dịch** còn cần các bước như giải tên, kiểm tra kiểu và sinh mã; parser thành công chưa đảm bảo tạo được tệp `.class`.
- **Phân tích bytecode** làm việc trên dạng biểu diễn đã biên dịch; việc đọc cấu trúc tệp class và xác minh bytecode **không phải** phân tích cú pháp mã nguồn Java. Một tệp nguồn chưa biên dịch được thường không có bytecode mới tương ứng để phân tích.

Khi chạy công cụ trên build/CI, nên bảo đảm các artifact `.class` thực sự được sinh từ đúng phiên bản mã đang đánh giá. Phân tích một tệp class cũ có thể cho kết quả hợp lệ về mặt kỹ thuật nhưng không phản ánh thay đổi nguồn mới nhất.

## 9. Từ AST đến cảnh báo phân tích tĩnh

Giả sử ta muốn tìm truy cập `null`:

```java
static int sizeOf(String text) {
    if (text == null) {
        return text.length();
    }
    return text.length();
}
```

Các lớp biểu diễn/phân tích đóng góp khác nhau:

1. **Lexer** tách `if`, `(`, `text`, `==`, `null`, `)`, các dấu ngoặc và token của lời gọi `length()`.
2. **Parser/AST** biết có `if`, điều kiện so sánh bằng `null` và lời gọi `text.length()` nằm trong nhánh đúng.
3. **Phân giải tên/kiểu** xác định `text` trong điều kiện và trong lời gọi là cùng tham số `String`; kiểm tra lời gọi phương thức hợp lệ về kiểu.
4. **Luồng điều khiển (CFG)** thể hiện đường đi vào nhánh `if` khi điều kiện đúng.
5. **Luồng dữ liệu/diễn giải trừu tượng** có thể xác định trong nhánh đó `text` chắc chắn bằng `null`, dẫn tới nguy cơ `NullPointerException` khi gọi `length()`.
6. **Quy tắc phân tích** phát hành cảnh báo tại vị trí truy cập nguy hiểm và kèm bằng chứng đường đi.

Nhờ AST, quy tắc tránh nhầm lời gọi thật với chữ xuất hiện trong comment hoặc string. Nhưng **AST một mình không chứng minh được giá trị runtime**. Muốn xét các đường đi, giá trị đầu vào, ràng buộc thư viện hoặc đường dữ liệu không tin cậy đi tới SQL, công cụ phải phân tích thêm.

Đối với cảnh báo bảo mật, một công cụ có thể lần theo **source** (nguồn dữ liệu chưa tin cậy) đến **sink** (điểm sử dụng nhạy cảm) dựa trên các cấu trúc cú pháp đã được nhận diện và các quan hệ dữ liệu. Parser cung cấp nền để xác định chính xác “đâu là lời gọi”, còn phân tích luồng dữ liệu mới giúp xác định “dữ liệu nào đi tới lời gọi”.

## 10. Thực hành đọc và phân loại các trường hợp

**Giả thiết chung:** các snippet nằm trong một phương thức Java; biến/phương thức được nhắc đến đã được khai báo đúng kiểu trừ khi bài nêu khác. Hãy quyết định parser có chấp nhận được snippet không và nếu không thì lỗi nằm ở đâu.

**A.**

```java
int score = ;
```

**B.**

```java
int score = "100";
```

**C.**

```java
int score = base + bonus * 2;
```

**D.**

```java
if (authorized);
    saveRecord();
```

**E.**

```java
String label = "done;
```

**F.**

```java
int score = unknownScore + 1;
```

Ở tình huống F, giả sử `unknownScore` không được khai báo trong bất kỳ phạm vi nhìn thấy nào.

**Đáp án và giải thích:**

| Tình huống | Parser chấp nhận? | Kết luận |
|---|---|---|
| A | Không | Lỗi cú pháp: thiếu biểu thức sau `=`. |
| B | Có | Lỗi kiểu khi biên dịch: không gán `String` cho `int`. |
| C | Có | Cú pháp hợp lệ; AST nhóm `bonus * 2` trước khi cộng với `base`. |
| D | Có | Dấu `;` là thân rỗng của `if`; `saveRecord()` chạy độc lập với điều kiện, có thể là bug. |
| E | Không tạo được token chuỗi hợp lệ | Literal chuỗi chưa đóng, lỗi từ vựng. |
| F | Có | Lỗi phân giải tên: `unknownScore` không tồn tại trong phạm vi giả thiết. |

### Bài tập sửa lỗi và xem lại hành vi

Sửa tình huống A thành:

```java
int score = 0;
```

Lỗi cú pháp biến mất, nhưng **0 có phải giá trị khởi tạo đúng với yêu cầu nghiệp vụ không?** Parser không có dữ liệu để trả lời. Nếu `score` phải lấy từ một phép tính, “thêm 0 để qua trình biên dịch” có thể che mất vấn đề logic. Sửa cú pháp là điều kiện cần để tiếp tục phân tích; chưa đủ để xác nhận chương trình đúng.

Sửa tình huống D thành:

```java
if (authorized) {
    saveRecord();
}
```

Bản sửa thứ hai **không làm cú pháp hợp lệ hơn** vì mã gốc cũng hợp lệ; nó sửa mối quan hệ điều kiện–hành động và giảm rủi ro vận hành sai.

## 11. Checklist khi gặp lỗi phân tích cú pháp trong dự án Java

Trước khi kết luận một cảnh báo phân tích tĩnh là lỗi ứng dụng, hãy kiểm tra:

1. **Nguồn có được parse hoàn chỉnh không?** Nếu không, tìm lỗi lexical/syntax trước.
2. **Chẩn đoán bắt đầu từ token nào?** Đọc cả cấu trúc chứa token đó và dấu đóng bị thiếu ở phía trước.
3. **Có lỗi dây chuyền do một ngoặc, dấu nháy hoặc `;` không?** Sửa lỗi gốc và chạy lại.
4. **Sau khi parse được, có lỗi tên hoặc kiểu độc lập không?** Xem chẩn đoán compiler hoặc bước semantic analysis.
5. **Nếu mã biên dịch thành công, cảnh báo đang dựa trên AST hay còn cần CFG/dataflow?** Đọc đường đi và giả định của quy tắc.
6. **Trong IDE, build và CI, các công cụ có đang phân tích cùng phiên bản mã/bytecode không?** Tránh dựa trên artifact cũ hoặc cây phục hồi.

**Ghi nhớ:** *lexer* nhận diện token, *parser* nhận diện cấu trúc, *AST* biểu diễn cấu trúc để các bước khác làm việc. Một mã nguồn **đúng cú pháp** vẫn có thể sai kiểu, sai luồng điều khiển, sai nghiệp vụ hoặc có lỗ hổng; một lỗi **cú pháp** có thể làm các phân tích tiếp theo thiếu dữ liệu. Nắm chắc ranh giới giữa các giai đoạn giúp đọc cảnh báo chính xác và đưa phân tích tĩnh Java vào quy trình phát triển hiệu quả.
