# Cây cú pháp cụ thể và cây cú pháp trừu tượng (AST)

## 1. Vị trí của cây cú pháp trong phân tích tĩnh

Khi đọc chương trình Java, người lập trình nhận ra khai báo biến, biểu thức, lời gọi phương thức, điều kiện và vòng lặp. Công cụ phân tích tĩnh cũng cần nhận biết các cấu trúc ấy, nhưng phải chuyển văn bản thành một **biểu diễn có cấu trúc** để có thể tìm kiếm, kiểm tra và suy luận một cách nhất quán.

Hai biểu diễn quan trọng ở bước này là:

- **Cây cú pháp cụ thể (Concrete Syntax Tree, CST):** biểu diễn cấu trúc theo những thành phần cú pháp của ngôn ngữ và thường bám sát các quy tắc văn phạm. Tùy bộ phân tích, dấu câu, dấu ngoặc, từ khóa và thông tin token được giữ trong cây hoặc liên kết với cây.
- **Cây cú pháp trừu tượng (Abstract Syntax Tree, AST):** biểu diễn những cấu trúc lập trình có ý nghĩa như *khai báo biến*, *phép cộng*, *lời gọi phương thức* và *câu lệnh `if`*. Nó thường lược bỏ hoặc chuẩn hóa một phần chi tiết cú pháp không cần cho mục đích phân tích.

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, việc hiểu CST và AST là bước nối giữa **mã nguồn Java** với **đồ thị luồng điều khiển (CFG)**, **luồng dữ liệu**, **diễn giải trừu tượng** và các quy tắc phát hiện lỗi hoặc nguy cơ bảo mật. Một cây cú pháp cho biết *chương trình được viết thành những cấu trúc gì*; để xác định *đường nào có thể chạy* và *giá trị nào có thể đi tới điểm sử dụng*, công cụ thường phải xây thêm mô hình ngữ nghĩa hoặc đồ thị khác.

**Mục tiêu học tập:** sau bài này, bạn có thể phân biệt token, CST và AST; đọc cây biểu thức theo độ ưu tiên toán tử; chỉ ra vai trò của phân giải tên và kiểu; giải thích giới hạn của quy tắc chỉ dựa trên AST; và biết khi nào nên dùng công cụ phân tích mã nguồn hay bytecode Java.

## 2. Từ chuỗi ký tự đến cây

Xét một câu lệnh Java:

```java
int total = price + tax * 2;
```

Trước khi tạo cây, bộ phân tích thường có hai bước liên quan:

1. **Phân tích từ vựng (lexing/tokenization):** nhóm ký tự thành các token như `int` (từ khóa), `total` (định danh), `=` (toán tử), `price`, `+`, `tax`, `*`, `2` (số nguyên) và `;` (dấu kết thúc câu lệnh).
2. **Phân tích cú pháp (parsing):** kiểm tra các token phù hợp với văn phạm Java và tạo cấu trúc cây thể hiện quan hệ giữa chúng.

Khoảng trắng và chú thích có thể được coi là *trivia* hoặc được lưu qua cơ chế riêng, thay vì trở thành nút AST mang nghĩa thực thi. Việc giữ nguyên vị trí và văn bản nguồn rất quan trọng đối với công cụ hiển thị cảnh báo đúng dòng hoặc tự động sửa code.

Sơ đồ tổng thể:

```mermaid
flowchart TD
    A["Mã nguồn Java"] --> B["Bộ tách token (lexer)"]
    B --> C["Chuỗi token"]
    C --> D["Bộ phân tích cú pháp (parser)"]
    D --> E["CST / parse tree"]
    E --> F["AST (có thể được tạo hoặc chuẩn hóa)"]
    F --> G["Phân giải tên, kiểu và lời gọi"]
    G --> H["CFG, phân tích luồng dữ liệu, quy tắc kiểm tra"]
```

Đây là **mô hình khái niệm**, không phải bắt buộc mọi thư viện đều tạo một đối tượng CST rồi mới tạo AST. Có parser sinh AST trực tiếp trong lúc phân tích; có parser cung cấp CST và API để người dùng tự tạo AST; có công cụ kết hợp nhiều bước vào cùng một cấu trúc nội bộ.

### Văn phạm giải thích vì sao có những nút trung gian

Một văn phạm thu nhỏ để minh họa, **không phải văn phạm Java đầy đủ**, có thể viết như sau:

```text
declaration -> type identifier "=" expression ";"
expression  -> term (("+" | "-") term)*
term        -> primary (("*" | "/") primary)*
primary     -> identifier | integer | "(" expression ")"
```

Các quy tắc `expression`, `term` và `primary` giúp parser thể hiện độ ưu tiên của phép nhân so với phép cộng. Với mã ví dụ, `tax * 2` được nhóm thành một biểu thức con trước khi kết hợp với `price`.

## 3. CST: cây bám sát hình thức mã nguồn

Một **CST minh họa** cho câu lệnh trên có thể được phác họa như sau (tên nút khác nhau giữa các parser):

```text
LocalVariableDeclaration
├── Type
│   └── Keyword("int")
├── Identifier("total")
├── Token("=")
├── Expression
│   ├── Term
│   │   └── Identifier("price")
│   ├── Token("+")
│   └── Term
│       ├── Identifier("tax")
│       ├── Token("*")
│       └── IntegerLiteral("2")
└── Token(";")
```

Hình trên nhấn mạnh hai đặc điểm:

- **Các nút trung gian phản ánh quy tắc ngữ pháp** như `Expression` và `Term`. Chúng giúp lý giải chính xác cấu trúc cú pháp mà parser đã chấp nhận.
- **Các dấu cú pháp được nhận diện tường minh:** `=`, `+`, `*`, `;`. Với một cấu trúc CST đầy đủ hoặc cơ chế lưu token đi kèm, công cụ có thể xác định vị trí các thành phần để định dạng hay chỉnh sửa văn bản.

**CST không đồng nghĩa tuyệt đối với toàn bộ văn bản gốc.** Một số thư viện không đưa khoảng trắng hoặc chú thích vào cây, dù vẫn có thể truy xuất chúng từ bộ đệm nguồn hoặc bảng token. Khi cần tái tạo chính xác code gốc, hãy kiểm tra hợp đồng lưu giữ token, vị trí, comment và trivia của thư viện đang dùng.

### Trường hợp thường cần CST hoặc token gốc

- **Formatter và linter về định dạng:** xử lý dấu cách, xuống dòng, vị trí ngoặc hoặc dấu phẩy.
- **Công cụ sửa mã giữ nguyên phong cách:** thay một toán tử hoặc một nhánh mà hạn chế làm mất chú thích và định dạng lân cận.
- **IDE trong lúc người dùng đang gõ:** cần phân tích những đoạn mã chưa hoàn chỉnh, xác định vùng lỗi và cập nhật cây khi văn bản thay đổi.
- **Báo lỗi cú pháp:** chỉ ra token thừa, token thiếu hoặc cấu trúc không phù hợp văn phạm.

CST đặc biệt hữu ích với những công cụ cần quan tâm **mã được viết như thế nào**, bên cạnh ý nghĩa của cấu trúc đó.

## 4. AST: cây giữ lại cấu trúc có ý nghĩa

Với cùng câu lệnh `int total = price + tax * 2;`, một **AST minh họa** có thể có dạng:

```text
VariableDeclaration
├── type: int
├── name: total
└── initializer: Add
    ├── Name(price)
    └── Multiply
        ├── Name(tax)
        └── IntegerLiteral(2)
```

Cấu trúc trên tập trung vào một khai báo biến với biểu thức khởi tạo là **phép cộng** có toán hạng phải là **phép nhân**. AST thường cung cấp các nút hoặc thuộc tính như `VariableDeclaration`, `BinaryExpression`, `MethodInvocation`, `IfStatement`, `ReturnStatement` và `ClassDeclaration` thay vì chỉ có những nhóm văn phạm chung chung.

Khác biệt có thể nhìn nhanh trong bảng:

| Tiêu chí | CST | AST |
| --- | --- | --- |
| Mục tiêu chính | Diễn tả hình thức cú pháp đã được phân tích | Diễn tả cấu trúc lập trình có ý nghĩa |
| Chi tiết dấu câu | Thường biểu diễn trực tiếp hoặc qua token liên kết | Có thể lược bỏ hoặc giữ một phần, tùy thiết kế |
| Nút theo văn phạm | Thường có nhiều lớp nút trung gian | Thường cô đọng thành các loại biểu thức và câu lệnh |
| Định dạng/chú thích | Có thể thuận lợi hơn cho chỉnh sửa giữ nguyên nguồn nếu lưu token/trivia | Có thể mất chi tiết nếu không có vị trí, token hoặc cơ chế lưu nguồn riêng |
| Kiểm tra quy tắc về cấu trúc | Làm được nhưng thường phải đi qua nhiều nút ngữ pháp | Thường thuận tiện hơn cho `if`, phép gán, lời gọi và khai báo |
| Phân tích ngữ nghĩa | Cần bổ sung thông tin tên, kiểu, liên kết ký hiệu | Cũng **cần** bổ sung những thông tin đó; riêng AST chưa đủ |

### Độ ưu tiên toán tử làm thay đổi hình dạng AST

Hai câu lệnh sau có cấu trúc biểu thức khác nhau:

```java
int a = price + tax * 2;
int b = (price + tax) * 2;
```

```text
a: Add                    b: Multiply
   ├── Name(price)           ├── Add
   └── Multiply              │   ├── Name(price)
       ├── Name(tax)         │   └── Name(tax)
       └── Literal(2)        └── Literal(2)
```

Trong `a`, phép nhân diễn ra trước rồi mới cộng. Trong `b`, dấu ngoặc đổi nhóm thực hiện thành cộng trước rồi nhân. Một AST có thể vẫn chứa nút *enclosed/parenthesized expression* để giữ dấu ngoặc; sơ đồ đã lược bỏ nút đó nhằm nhấn mạnh **cấu trúc toán tử**. Các phân tích và phép biến đổi tuyệt đối không được tự ý bỏ dấu ngoặc nếu làm thay đổi cấu trúc hoặc ngữ nghĩa, đặc biệt với số thực, tràn số nguyên hay biểu thức có tác dụng phụ.

### Một AST chương trình Java có gì?

Ví dụ:

```java
class OrderService {
    int applyDiscount(int total, boolean vip) {
        if (vip) {
            return total - 10;
        }
        return total;
    }
}
```

Có thể nhận ra các loại nút chính:

```text
CompilationUnit
└── ClassDeclaration(OrderService)
    └── MethodDeclaration(applyDiscount)
        ├── ReturnType(int)
        ├── Parameter(total: int)
        ├── Parameter(vip: boolean)
        └── Block
            ├── IfStatement
            │   ├── condition: Name(vip)
            │   └── then: ReturnStatement
            │       └── Subtract(Name(total), IntegerLiteral(10))
            └── ReturnStatement(Name(total))
```

Cách tổ chức chính xác tùy thư viện. Chẳng hạn, biểu thức `total - 10` có thể là một nút `BinaryExpr` mang thuộc tính `operator = MINUS`, thay vì một lớp `Subtract` riêng. Khi dùng một thư viện AST, hãy đọc API của **loại nút thực tế** thay vì dựa vào tên trong sơ đồ khái niệm.

Các đặc điểm khác thường có trong AST Java là khai báo kiểu/generic, annotation, lambda, method reference, `try`/`catch`, biểu thức `switch` và cấu trúc lớp/record. Bộ parser phải hỗ trợ phiên bản cú pháp Java mà dự án đang sử dụng.

## 5. Cú pháp không phải ngữ nghĩa: từ AST đến bảng ký hiệu và kiểu

AST xác nhận hai biểu thức cùng có tên `value`, nhưng **chưa đủ để kết luận** hai lần dùng đó thuộc cùng một biến. Hãy xét:

```java
class Counter {
    private int value = 10;

    int calculate(int value) {
        return value + this.value;
    }
}
```

Trong `return value + this.value`, `value` đầu tiên chỉ đến **tham số phương thức**, còn `this.value` là **trường đối tượng**. Hai biểu thức khác nhau ở dạng cú pháp; để biết chính xác khai báo đích, công cụ cần **phân giải tên (name/symbol resolution)** và thông tin phạm vi.

Tiếp tục với lời gọi:

```java
String s = "hello";
int n = s.length();
```

AST cho biết có một lời gọi `length()` trên biểu thức `s`. Muốn biết nó gọi **phương thức nào**, bộ phân tích còn phải tra kiểu của `s`, phân giải thành viên, kiểu đối số và khả năng nạp chồng (*overload*). Với lời gọi ảo (*virtual dispatch*), việc xác định chính xác thân phương thức có thể được chạy còn phụ thuộc kiểu đối tượng khi thực thi.

Những lớp thông tin thường được xây trên hoặc liên kết với AST:

| Thông tin | Trả lời câu hỏi |
| --- | --- |
| Phạm vi và bảng ký hiệu (*scope/symbol table*) | Tên này tham chiếu đến tham số, biến cục bộ, trường hay lớp nào? |
| Kiểu đã phân giải (*resolved type*) | Biểu thức có kiểu gì, toán tử và lời gọi nào hợp lệ? |
| Khai báo đích (*symbol binding*) | Lần đọc biến hoặc lời gọi liên kết với khai báo cụ thể nào? |
| Quan hệ kế thừa/dispatch | Với một lời gọi, những cài đặt nào có thể được chọn khi chạy? |
| Vị trí nguồn (*source range*) | Nên hiển thị cảnh báo, gạch chân hay sửa đoạn văn bản nào? |

Nhiều công cụ gọi cấu trúc kết hợp AST và các liên kết ngữ nghĩa này là **AST có kiểu/AST đã phân giải**. Đây là nền tảng quan trọng của các quy tắc về type safety, API misuse và một phần phân tích bảo mật.

## 6. AST và các mô hình chương trình khác phối hợp ra sao?

AST mô tả **cấu trúc lồng nhau của chương trình**. Tuy nhiên, các bài toán phân tích tĩnh chuyên sâu thường cần biểu diễn bổ sung:

```mermaid
flowchart LR
    A["AST Java"] --> B["Kiểu + ký hiệu + liên kết lời gọi"]
    B --> C["CFG: các đường chuyển điều khiển"]
    C --> D["Data-flow / abstract interpretation"]
    D --> E["Cảnh báo lỗi, bảo mật"]
    B --> F["Call graph: quan hệ gọi phương thức"]
    F --> D
```

| Biểu diễn | Quan hệ chính | Phù hợp với câu hỏi |
| --- | --- | --- |
| CST | Nút văn phạm và token của mã nguồn | Mã có cú pháp gì, dấu câu ở đâu? |
| AST | Cấu trúc cú pháp có nghĩa và quan hệ cha–con | Đây là phép gán, lời gọi hay câu lệnh `if` nào? |
| CFG (*Control-Flow Graph*) | Cạnh giữa các khối có thể thực thi kế tiếp | Sau nhánh `if` có thể đến đâu? Vòng lặp quay lại chỗ nào? |
| DFG / phân tích luồng dữ liệu | Quan hệ định nghĩa–sử dụng và giá trị có thể truyền | Giá trị nào có thể đến phép đọc này? Biến còn có thể `null` không? |
| Call graph | Quan hệ có thể gọi giữa các phương thức | Dữ liệu có thể đi qua những lời gọi nào? |
| Bytecode JVM | Các lệnh thực thi ảo đã được biên dịch | Công cụ kiểm tra được gì khi không có mã nguồn? |

Ví dụ, với:

```java
static int nameLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

AST cho thấy một `IfStatement` và hai `ReturnStatement`, trong đó nhánh `if` so sánh `name` với `null`. **CFG** chỉ ra rằng đường đến `name.length()` phải đi qua nhánh `name != null` (vì nhánh `name == null` đã `return`). **Phân tích luồng dữ liệu** mới sử dụng thông tin về điều kiện đó để suy ra rằng lời gọi `length()` ở đường đi tiếp theo được bảo vệ.

Nếu chỉ dò sự xuất hiện của `.length()` trên một biến kiểu tham chiếu trong AST, công cụ có thể cảnh báo nhầm ở ví dụ này. Đây là một nguyên nhân gây **false positive** trong các quy tắc phân tích đơn giản.

### AST nguồn và bytecode không phải một dạng cây duy nhất

Java được biên dịch thành bytecode JVM. Từ mã nguồn `if` hoặc `while`, trình biên dịch thường sinh các lệnh nhảy và thao tác trên stack/biến cục bộ; thông tin về dấu ngoặc hoặc cách viết vòng lặp có thể không còn nguyên vẹn trong bytecode.

```java
static boolean positive(int x) {
    return x > 0;
}
```

Một trình biên dịch có thể tạo các lệnh so sánh, nhảy và trả về boolean (hoặc biểu diễn tương đương). Công cụ phân tích **bytecode** như SpotBugs xây các mô hình riêng từ lệnh JVM; công cụ phân tích **mã nguồn** như JavaParser hoặc các bộ phân tích ngữ nghĩa của IDE có thể thao tác trên AST. Không nên mặc định rằng có thể dựng ngược đúng cây AST gốc, chú thích hoặc định dạng từ tệp `.class`.

## 7. Cách viết một quy tắc kiểm tra trên AST

Một quy tắc dựa vào AST thường đi theo ba bước: **duyệt cây**, **nhận diện mẫu nút**, rồi **báo vị trí và thông điệp**. Ví dụ minh họa: tìm những câu lệnh `if` có điều kiện là hằng `true`.

```java
class Demo {
    static void send() {
        if (true) {
            System.out.println("Sent");
        }
    }
}
```

Giả mã dùng tên loại nút khái niệm:

```text
visit(node):
    if node.kind == IfStatement:
        condition = node.condition
        if condition.kind == BooleanLiteral
           and condition.value == true:
            report(condition.sourceRange,
                   "Điều kiện if luôn đúng")

    for each child in node.children:
        visit(child)
```

Quy tắc này chỉ nhận diện `if (true)` trực tiếp. Nếu gặp `if (2 > 1)`, AST biểu diễn `>` với hai toán hạng; muốn kết luận điều kiện luôn đúng phải **đánh giá hằng (constant evaluation)**. Nếu gặp `if (flag)`, muốn chứng minh luôn đúng cần dữ liệu về cách `flag` được gán và các đường đi tới điều kiện.

### Thực hành quan sát AST bằng JavaParser

Đoạn mã sau sử dụng **JavaParser**, một thư viện bên ngoài JDK, để phân tích mã nguồn và liệt kê các phép toán nhị phân. Cần thêm dependency `javaparser-core` tương thích với phiên bản Java đang dùng vào dự án trước khi chạy:

```java
import com.github.javaparser.StaticJavaParser;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.expr.BinaryExpr;

class AstWalk {
    public static void main(String[] args) {
        String source = "class Calc { int run(int p, int t) { return p + t * 2; } }";
        CompilationUnit unit = StaticJavaParser.parse(source);

        unit.findAll(BinaryExpr.class).forEach(expr -> {
            System.out.println(expr.getOperator() + " -> " + expr);
        });
    }
}
```

Kết quả sẽ cho thấy **hai nút `BinaryExpr`**: một cho phép `+` ở ngoài, một cho phép `*` ở trong. Thứ tự dòng in phụ thuộc cơ chế duyệt của API; điều cốt yếu là cấu trúc bao lồng của biểu thức. Ví dụ này phân tích **cú pháp**, chưa cần biết kiểu thực tế hoặc khai báo của `p` và `t`.

Ở thư viện khác, API và cách giữ vị trí/chú thích khác nhau. Ví dụ:

- **JavaParser:** tiện cho duyệt/chuyển đổi AST của mã nguồn Java; muốn phân giải khai báo và kiểu cần cấu hình thêm cơ chế symbol solver thích hợp.
- **Eclipse JDT AST:** tích hợp với hệ sinh thái Eclipse; có API binding để tra thông tin ký hiệu/kiểu khi cấu hình môi trường phân tích phù hợp.
- **ANTLR:** sinh lexer và parser từ văn phạm; thường cung cấp parse tree theo quy tắc grammar; ứng dụng có thể tạo AST từ đó.
- **Tree-sitter:** tạo cây cú pháp hỗ trợ cập nhật tăng dần và xử lý văn bản đang chỉnh sửa; thường phù hợp với khả năng tô màu/công cụ biên tập, nhưng muốn suy luận ngữ nghĩa Java vẫn cần bước khác.

Không có công cụ nào tự động biến mọi rule cú pháp thành một kiểm chứng đúng trên mọi đường chạy.

## 8. Khi nào quy tắc AST dễ cho kết luận sai?

### Trường hợp 1: hai biểu thức nhìn giống nhau nhưng có tác dụng phụ

```java
if (nextValue() == nextValue()) {
    System.out.println("equal");
}
```

Hai lời gọi có cùng tên và cùng đối số, nhưng chúng **được thực hiện hai lần**. Nếu `nextValue()` thay đổi trạng thái hoặc đọc dữ liệu mới, kết quả có thể khác nhau. Quy tắc nào thấy hai nhánh AST có hình dạng giống nhau rồi tự động kết luận `x == x` luôn đúng sẽ sai ở đây. Phải xét loại biểu thức, tính thuần (*purity*), tác dụng phụ và ngữ nghĩa toán tử.

### Trường hợp 2: thay cú pháp ngắn hơn làm thay đổi hành vi

```java
Boolean enabled = null;
if (enabled == true) {
    System.out.println("enabled");
}
```

So sánh `enabled == true` sử dụng cơ chế mở hộp (*unboxing*) của `Boolean`; **nếu `enabled` là `null`, nó ném `NullPointerException`**. Rút gọn thành `if (enabled)` cũng thực hiện unboxing và vẫn ném ngoại lệ. Ngược lại, `if (Boolean.TRUE.equals(enabled))` an toàn khi `enabled == null` và trả `false`. Việc đề xuất tự động sửa phải kiểm tra cả **kiểu, khả năng `null` và ngữ nghĩa**; AST chỉ phản ánh cấu trúc viết.

### Trường hợp 3: tên phương thức giống nhau, API khác nhau

```java
String text = "abc";
int count = text.length();
```

Không thể chỉ dựa vào tên `length` để nói mọi lời gọi `length()` đều là `String.length()`. Phải phân giải **receiver type**, khai báo phương thức và các kiểu liên quan. Các quy tắc kiểm tra API nhạy cảm, ví dụ phát hiện một hàm thực thi SQL, càng cần phân giải chính xác để tránh gắn nhầm với phương thức tự định nghĩa có cùng tên.

### Trường hợp 4: một câu lệnh chỉ an toàn trên đường đi cụ thể

```java
static int size(String s) {
    if (s == null) {
        return 0;
    }
    return s.length();
}
```

Một bộ dò chỉ nhìn `MethodInvocation` có receiver kiểu tham chiếu có thể báo khả năng truy cập `null`. Cảnh báo chỉ chính xác nếu công cụ đã xét điều kiện nhánh và vẫn tìm thấy đường có thể gọi `s.length()` khi `s == null`.

**Nguyên tắc:** AST là đầu vào rất hữu ích cho quy tắc cú pháp, nhưng khi kết luận liên quan đến **giá trị khi chạy**, công cụ thường cần phân giải kiểu, luồng điều khiển, luồng dữ liệu và mô hình lời gọi.

## 9. Sửa mã tự động: giữ vị trí, dấu ngoặc và chú thích

Giả sử công cụ muốn thay điều kiện được viết thừa:

```java
// Kiểm tra trạng thái tài khoản
if (active == true) {
    notifyUser(); // Gửi thông báo
}
```

Một phép biến đổi đơn giản trên AST có thể tạo ra `if (active)` khi `active` có kiểu **nguyên thủy `boolean`**, vì hai biểu thức có cùng giá trị logic. Nếu `active` là `Boolean`, phép đổi đó vẫn giữ hành vi unboxing với `null`, nhưng việc suy luận và sửa lỗi khác liên quan đến kiểu phải xét kỹ. Một engine sửa mã đáng tin cậy cần:

1. Xác minh **điều kiện áp dụng** dựa trên cú pháp cùng kiểu/ngữ nghĩa cần thiết.
2. Lấy **vị trí nguồn** chính xác cho phạm vi cần thay.
3. Bảo toàn **comment**, cách xuống dòng và phần code không liên quan khi dựng bản sửa.
4. Giữ **độ ưu tiên toán tử** và dấu ngoặc để chương trình không đổi hành vi ngoài dự kiến.
5. Phân tích lại bản sửa để bảo đảm cú pháp hợp lệ, sau đó kiểm tra chức năng bằng bước phù hợp trong quy trình phát triển.

Ví dụ, muốn thay `a * (b + c)` bằng biểu thức khác, không được đơn thuần loại dấu ngoặc vì sẽ đổi thứ tự tính toán. AST cung cấp nhóm toán tử, còn thông tin token/CST hoặc công cụ in mã (*pretty printer*) giúp tạo bản vá đúng định dạng.

### Mã chưa hoàn chỉnh và phục hồi lỗi

Khi lập trình viên mới gõ `if (user != )`, chương trình chưa hợp lệ. Một parser chỉ chấp nhận mã hoàn chỉnh có thể trả lỗi; parser phục vụ IDE có thể tạo **nút lỗi**, **nút thiếu** hoặc cây từng phần để vẫn hỗ trợ gợi ý và đánh dấu vị trí. Khi đó, rule nên tránh suy diễn chắc chắn trên những nút chưa phân tích đầy đủ. Khả năng phục hồi lỗi phụ thuộc parser cụ thể, không phải tính chất mà mọi AST đều có.

## 10. Luyện tập nhận diện CST, AST và thông tin ngữ nghĩa

**Bài 1 — Độ ưu tiên toán tử**

```java
int result = 4 + 2 * 3;
```

Nút gốc của biểu thức khởi tạo là `Add` hay `Multiply`? Nếu thêm ngoặc thành `(4 + 2) * 3`, cây thay đổi ra sao?

**Bài 2 — Khác biệt CST/AST**

```java
int sum = (a + b);  // ghi chú
```

Trong công cụ cần giữ nguyên dấu ngoặc, dấu `;`, khoảng trắng và chú thích để tự động sửa mã, nên tra thêm CST/token/source hay chỉ dựa vào một AST đã lược bỏ mọi chi tiết?

**Bài 3 — Phân giải tên**

```java
class Example {
    int id;
    int read(int id) {
        return id + this.id;
    }
}
```

Hai `id` trong biểu thức `return` có tham chiếu cùng một khai báo không? Cần thông tin gì để khẳng định?

**Bài 4 — Từ AST đến CFG**

```java
static int safeLength(String s) {
    if (s == null) return 0;
    return s.length();
}
```

Vì sao quy tắc chỉ tìm lời gọi `s.length()` trong AST không đủ để báo lỗi truy cập `null` một cách chính xác?

<details>
<summary>Đáp án và giải thích</summary>

1. Gốc là `Add`, trong đó toán hạng phải là `Multiply(2, 3)`. Khi có `(4 + 2) * 3`, gốc là `Multiply` và toán hạng trái là `Add(4, 2)`.
2. Cần một cơ chế bảo toàn cú pháp nguồn như CST, token/trivia và source range hoặc một AST có hỗ trợ lexical preservation. AST đã mất toàn bộ các chi tiết đó không đủ để tái tạo chính xác văn bản ban đầu.
3. Không. `id` đứng riêng là tham số phương thức, `this.id` là trường đối tượng. Để giải thích có hệ thống cần phạm vi, khai báo đích và symbol binding.
4. Nhánh `s == null` trả về ngay. CFG cho thấy lời gọi ở đường còn lại chỉ đạt được khi `s != null`; phân tích theo đường đi có thể xác nhận điều này. AST riêng lẻ không mã hóa đầy đủ kết luận luồng dữ liệu đó.

</details>

## 11. Ghi nhớ khi đọc công cụ phân tích Java

**CST** giúp đọc và thao tác với hình thức cú pháp; **AST** cung cấp cấu trúc lập trình thuận tiện cho rule; **symbol/type resolution** xác định đối tượng và phương thức thực sự; **CFG và data-flow** giúp suy luận đường chạy và trạng thái giá trị. Khi đọc cảnh báo, cần xác định công cụ đã có những lớp thông tin nào: nó chỉ nhận dạng một mẫu biểu thức, hay đã chứng minh điều kiện trên các đường điều khiển khả dĩ?

Sự phân biệt này giúp đánh giá đúng chất lượng cảnh báo, nhận diện false positive và chọn giải pháp phù hợp khi tích hợp phân tích mã nguồn hoặc bytecode Java vào IDE, build và CI.
