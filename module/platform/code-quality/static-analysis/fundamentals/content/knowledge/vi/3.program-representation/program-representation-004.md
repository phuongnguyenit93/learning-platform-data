# Nút biểu thức, câu lệnh, khai báo và quan hệ cha–con

Trong chương **Biểu diễn chương trình** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, ta cần hiểu cách một bộ phân tích tĩnh chuyển mã Java thành các đơn vị có cấu trúc để áp dụng quy tắc. Mục tiêu rộng hơn của mô-đun là nắm phân tích tĩnh mã nguồn và bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật; sau đó biết đánh giá cảnh báo, nhận diện *false positive* và đưa công cụ phân tích Java vào IDE, build, CI.

Bài này tập trung vào **nút biểu thức (expression)**, **nút câu lệnh (statement)**, **nút khai báo (declaration)** và **quan hệ cha–con** trong *cây cú pháp trừu tượng* (*Abstract Syntax Tree*, **AST**). Đó là lớp nền để viết và đọc các quy tắc dựa trên cấu trúc chương trình.

## 1. Vì sao phân tích tĩnh cần biểu diễn chương trình?

Máy có thể đọc mã nguồn như chuỗi ký tự, tách thành token hoặc phân tích thành cây. Nhưng muốn trả lời “lời gọi này nằm trong `if` nào?”, “biểu thức này là giá trị trả về hay một câu lệnh độc lập?”, “biến này được khai báo ở đâu?”, ta cần biểu diễn có cấu trúc.

Ví dụ:

```java
class MessageService {
    void send(boolean enabled) {
        if (enabled) {
            log("ready");
        }
    }

    void log(String message) {
        System.out.println(message);
    }
}
```

Ở dạng văn bản, `log("ready")` là một đoạn ký tự. Ở dạng AST, nó là **nút lời gọi phương thức**, được đặt dưới **nút câu lệnh biểu thức**, rồi nằm trong **khối `if`**, trong **thân phương thức `send`**, trong **khai báo lớp `MessageService`**. Quan hệ đó cho phép tạo cảnh báo có ngữ cảnh, ví dụ “các lời gọi `log(...)` trong một loại phương thức nhất định” hoặc “câu lệnh `if` thiếu khối ngoặc nhọn”.

| Biểu diễn | Nội dung chính | Giữ được gì? | Thường dùng cho |
|---|---|---|---|
| **Văn bản** | Dòng/ký tự | Khoảng trắng, dấu xuống dòng, comment | Kiểm tra format, tìm chuỗi |
| **Token** | Từ khóa, định danh, toán tử, literal | Các đơn vị từ vựng | Quy tắc token/style, tiền xử lý |
| **CST** (*Concrete Syntax Tree*) | Cấu trúc ngữ pháp gần mã gốc | Thường giữ dấu phân cách và nhiều chi tiết cú pháp | Parser, formatter, tái tạo mã nguồn |
| **AST** | Cấu trúc có ý nghĩa với ngôn ngữ | Khai báo, câu lệnh, biểu thức và quan hệ lồng nhau | Phát hiện mẫu mã, quy tắc cấu trúc, nền cho phân tích ngữ nghĩa |

AST được gọi là “trừu tượng” vì thường lược bớt chi tiết không cần cho quy tắc, như một số dấu ngoặc phân nhóm hoặc comment. **Cách giữ dấu ngoặc, comment, tên node và vị trí nguồn khác nhau theo parser**; không có một AST Java duy nhất cho mọi công cụ.

## 2. Ba nhóm nút cốt lõi

### 2.1. Nút khai báo (*declaration*)

Nút khai báo mô tả nơi một thực thể của chương trình được **giới thiệu/định nghĩa**: lớp, interface, record, phương thức, constructor, field, biến cục bộ, tham số, v.v.

```java
class Invoice {                       // khai báo lớp
    private int total;                // khai báo field

    int addTax(int tax) {             // khai báo phương thức và tham số
        int result = total + tax;     // khai báo biến cục bộ
        return result;
    }
}
```

Các ví dụ nút khai báo thường thấy: `ClassDeclaration`, `MethodDeclaration`, `FieldDeclaration`, `VariableDeclaration`, `Parameter`. Một số API dùng chung loại nút cho nhiều vị trí; ví dụ **`VariableTree`** của API cây cú pháp `javac` có thể xuất hiện ở field, biến cục bộ và tham số. Vì vậy, hãy xét cả **loại nút lẫn vị trí cha** để hiểu vai trò.

Trong `int result = total + tax;`, toàn bộ là khai báo biến và chứa một **biểu thức khởi tạo** `total + tax`. Tên `total` được *sử dụng* bên phải không phải là một khai báo mới; đó là một nút tham chiếu tên cần được giải quyết sang khai báo thích hợp khi phân tích ngữ nghĩa.

### 2.2. Nút câu lệnh (*statement*)

Câu lệnh thể hiện một bước hoặc cấu trúc điều khiển trong thân phương thức, constructor hay initializer. Ví dụ:

```java
if (amount > 0) {                    // câu lệnh if
    sum += amount;                   // câu lệnh biểu thức
} else {
    return;                          // câu lệnh return
}
```

Những dạng phổ biến: `if`, `for`, `while`, `switch`, `try`, `throw`, `return`, `break`, `continue`, **block** `{ ... }`, và **expression statement** (một biểu thức được dùng như câu lệnh). Một số nút như `switch` hoặc lambda có cách tổ chức khác tùy phiên bản Java, cú pháp đang dùng và parser.

Một **khối** (`Block`) là một nút câu lệnh chứa danh sách câu lệnh con theo thứ tự mã nguồn. Chẳng hạn thân của `if` có thể là một `Block` hoặc một câu lệnh đơn. Điều này quan trọng đối với quy tắc bắt buộc dùng `{}`.

### 2.3. Nút biểu thức (*expression*)

Biểu thức tạo hoặc tính một giá trị, bao gồm literal, tên biến, phép toán, lời gọi phương thức, truy cập field, tạo đối tượng, toán tử ba ngôi, lambda, v.v.

```java
int count = items.size() + 1;
//          ^^^^^^^^^^^^^^^^^  biểu thức cộng
//          ^^^^^^^^^^^^       biểu thức gọi phương thức

boolean valid = count > 0 && enabled;
//              ^^^^^^^^^^^^^^^^^^^^  biểu thức logic AND
```

Một biểu thức có thể nằm trong một biểu thức khác: `items.size()` là toán hạng bên trái của `+`; `count > 0` là toán hạng bên trái của `&&`. Những mối nối ấy chính là **cạnh cha–con** trong AST.

**Biểu thức không mặc nhiên là câu lệnh.** Chẳng hạn:

```java
repository.save(entity);            // lời gọi dưới ExpressionStatement
return repository.save(entity);     // lời gọi dưới ReturnStatement
var saved = repository.save(entity); // lời gọi dưới khai báo biến
```

Cả ba đều chứa nút *method invocation*, nhưng cha trực tiếp và ngữ cảnh sử dụng khác nhau. Ngược lại, không phải biểu thức Java nào cũng được đứng độc lập làm câu lệnh: Java chỉ cho phép những dạng *statement expression* nhất định (như phép gán, tăng/giảm, lời gọi phương thức, tạo đối tượng), chứ không cho phép câu lệnh độc lập `a + b;`.

### 2.4. Không phải mọi nút đều thuộc đúng một trong ba nhóm

Một AST còn có nút gốc `CompilationUnit` (tệp), `Package`, `Import`, `Type`, `Modifier`, annotation, nhãn, pattern hoặc các nút phụ thuộc ngữ pháp. Các thư viện có thể phân nhóm các nút khác nhau: chẳng hạn khai báo biến cục bộ được trình bày như một statement chứa variable declaration, hoặc bản thân variable declaration được dùng ở vị trí statement. **Phân loại ba nhóm là mô hình học tập, không phải toàn bộ hệ phân cấp lớp của mọi AST API.**

## 3. Đọc một AST: từ khai báo lớn đến biểu thức nhỏ

Xem chương trình:

```java
class OrderService {
    private int processed = 0;

    void process(String orderId) {
        if (orderId != null && !orderId.isBlank()) {
            processed++;
            audit(orderId);
        }
    }

    void audit(String id) { /* ví dụ */ }
}
```

Một biểu diễn AST **rút gọn để minh họa**:

```text
CompilationUnit
└── ClassDeclaration: OrderService
    ├── FieldDeclaration: processed
    │   └── Initializer: IntegerLiteral(0)
    ├── MethodDeclaration: process
    │   ├── Parameter: orderId (String)
    │   └── Block
    │       └── IfStatement
    │           ├── Condition: BinaryExpression (&&)
    │           │   ├── BinaryExpression (!=)
    │           │   │   ├── Name(orderId)
    │           │   │   └── NullLiteral
    │           │   └── UnaryExpression (!)
    │           │       └── MethodInvocation: orderId.isBlank()
    │           └── Then: Block
    │               ├── ExpressionStatement
    │               │   └── PostfixExpression: processed++
    │               └── ExpressionStatement
    │                   └── MethodInvocation: audit(orderId)
    └── MethodDeclaration: audit
        ├── Parameter: id (String)
        └── Block
```

Phần khai báo, biểu thức và thứ tự con có thể được thể hiện bằng tên node khác trong `javac`, JavaParser hoặc các parser khác. Sơ đồ lược bỏ modifier, kiểu trả về, tên phương thức như nút riêng, và chi tiết của `MethodInvocation` để dễ đọc; nó **không phải bản dump AST chính xác của một thư viện cụ thể**.

Từ cây trên, có thể kết luận ở mức cú pháp:

- `IfStatement` là con của `Block` trong `process`.
- `BinaryExpression (&&)` là con trong nhánh điều kiện của `IfStatement`.
- `MethodInvocation: audit(orderId)` nằm trong một `ExpressionStatement`; câu lệnh ấy nằm trong khối `then`.
- Hai lời gọi `orderId.isBlank()` và `audit(orderId)` đều là biểu thức lời gọi, nhưng vị trí cha, tác dụng trong AST và thời điểm có thể thực thi khác nhau.

Không thể chỉ dựa vào cây để kết luận `orderId.isBlank()` luôn được gọi: Java sử dụng **short-circuit** đối với `&&`, nên vế phải chỉ được đánh giá khi vế trái là `true`. Muốn mô hình hóa việc đó, bộ phân tích phải hiểu ngữ nghĩa toán tử và quan hệ luồng điều khiển.

## 4. Quan hệ cha–con và đường đi từ gốc

Trong AST dạng cây có gốc, **nút cha** chứa một hoặc nhiều **nút con** qua những vai trò như `condition`, `then`, `else`, `body`, `initializer`, `leftOperand`, `rightOperand` hoặc `arguments`. Mỗi nút con thông thường có một cha trực tiếp trong cây; các nút chung cha gọi là *siblings* (anh/chị/em cùng cấp).

Ví dụ với `return price * quantity + fee;`:

```text
ReturnStatement
└── BinaryExpression (+)
    ├── BinaryExpression (*)
    │   ├── Name(price)
    │   └── Name(quantity)
    └── Name(fee)
```

- Cha trực tiếp của `Name(price)` là `BinaryExpression (*)`; `ReturnStatement` là **tổ tiên** (*ancestor*), không phải cha trực tiếp.
- Các con `Name(price)` và `Name(quantity)` có quan hệ sibling trong phép nhân.
- Đường đi từ `Name(price)` lên gốc qua `(*) → (+) → return` giúp quy tắc biết tên này được dùng bên trong biểu thức trả về, nhưng không tự chứng minh biểu thức hợp lệ về kiểu.

Trong một AST có thứ tự, vị trí con còn mang ý nghĩa: đảo hai toán hạng của `a - b` thành `b - a` thay đổi kết quả; đổi thứ tự câu lệnh trong block có thể thay đổi hành vi. Khi so sánh subtree, cần kiểm tra cả **loại nút, vai trò con và thứ tự con** nếu quy tắc phụ thuộc chúng.

### 4.1. Cách nhận diện vị trí của cùng một biểu thức

| Mã Java | Biểu thức lời gọi | Cha trực tiếp thường gặp | Điều quy tắc có thể suy ra |
|---|---|---|---|
| `send();` | `send()` | `ExpressionStatement` | Lời gọi được viết thành câu lệnh riêng |
| `return send();` | `send()` | `ReturnStatement` | Giá trị lời gọi được trả về |
| `var x = send();` | `send()` | khai báo biến/initializer | Giá trị khởi tạo biến |
| `if (send()) { ... }` | `send()` | `IfStatement`/`ParenthesizedExpression` tùy parser | Giá trị dùng làm điều kiện |
| `print(send());` | `send()` | lời gọi ngoài `print(...)` | Giá trị dùng làm đối số cho lời gọi khác |

Không nên viết quy tắc dựa trên một kiểu cha duy nhất nếu AST API thêm node trung gian (như dấu ngoặc, biểu thức cast hoặc khai báo). Khi cần ngữ cảnh rộng, hãy đi lên **chuỗi tổ tiên**, đồng thời kiểm tra các nhánh liên quan.

### 4.2. Khối và câu lệnh đơn là hai cấu trúc khác nhau

```java
if (ready) submit();

if (ready) {
    submit();
}
```

Cả hai đều hợp lệ về cú pháp Java, nhưng ở ví dụ thứ nhất nút `then` thường là một `ExpressionStatement`, còn ví dụ thứ hai nút `then` là `Block` chứa `ExpressionStatement`. Quy tắc “câu lệnh `if` phải có `{}`” nên kiểm tra **loại nút con `then`**, không đếm dấu xuống dòng. Khi kiểm tra nhánh `else`, cần cân nhắc dạng `else if (...)`: một số chính sách style cho phép `else` chứa `IfStatement` trực tiếp.

## 5. Đi cây AST: duyệt xuống con và truy vết lên cha

Hai thao tác phổ biến khi xây quy tắc:

1. **Duyệt xuống** từ gốc để tìm node thuộc loại mong muốn: `Class` → `Method` → `Block` → `If` → `MethodInvocation`. Thường dùng *visitor* hoặc *tree scanner* để duyệt theo chiều sâu.
2. **Đi lên** từ node đã tìm đến cha hoặc tổ tiên: kiểm tra nó ở trong `return`, `if`, `try` hay `method` nào. Với một số thư viện, parent được lưu trực tiếp; với API khác, cần giữ **path/stack** trong quá trình duyệt.

Ví dụ bằng API cây cú pháp được cung cấp cùng JDK (`com.sun.source.tree`, `com.sun.source.util`). Chương trình nhận đường dẫn một tệp `.java`, in các lời gọi phương thức cùng loại nút cha trực tiếp và cảnh báo các nhánh `if` không dùng `Block`:

```java
import com.sun.source.tree.*;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class AstWalk {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java AstWalk <file.java>");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Chạy bằng JDK có javac");
        }

        try (StandardJavaFileManager files =
                 compiler.getStandardFileManager(null, null, null)) {
            var sources = files.getJavaFileObjectsFromStrings(List.of(args[0]));
            JavacTask task = (JavacTask) compiler.getTask(
                null, files, null, List.of("-proc:none"), null, sources);

            for (CompilationUnitTree unit : task.parse()) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void visitMethodInvocation(MethodInvocationTree call,
                                                      Void unused) {
                        TreePath parent = getCurrentPath().getParentPath();
                        String parentKind = parent == null
                            ? "ROOT"
                            : parent.getLeaf().getKind().name();
                        System.out.println("Call " + call.getMethodSelect()
                            + " | parent " + parentKind);
                        return super.visitMethodInvocation(call, unused);
                    }

                    @Override
                    public Void visitIf(IfTree node, Void unused) {
                        if (node.getThenStatement().getKind() != Tree.Kind.BLOCK) {
                            System.out.println("If thiếu block: "
                                + node.getCondition());
                        }
                        return super.visitIf(node, unused);
                    }
                }.scan(unit, null);
            }
        }
    }
}
```

Biên dịch và chạy trên **JDK 11+**:

```bash
javac AstWalk.java
java AstWalk Example.java
```

`task.parse()` tạo cây cú pháp; đoạn mã trên chỉ kiểm tra cấu trúc. Nó **chưa** gọi bước phân tích kiểu (`analyze()`), chưa xử lý chuẩn thông báo lỗi parser và không chứng minh phương thức gọi đến thực thể nào trong thư viện. `TreePathScanner` giữ đường đi đến node hiện tại, nên `getParentPath()` cho biết cha đúng theo cây của `javac`. Với `TreeScanner` thông thường, không nên giả định có sẵn đường đi cha.

Các quy tắc production thường phải bổ sung vị trí dòng/cột, kiểm soát tệp thiếu hoặc lỗi cú pháp, xử lý cấu hình rule và nguồn được sinh tự động. Ví dụ chỉ minh họa **một thao tác AST cụ thể có thể thực hiện được**.

## 6. Các quy tắc thực tế dựa trên node và quan hệ cha–con

### 6.1. Phát hiện lời gọi bị cấm ở đúng vị trí

Giả sử nhóm muốn nhắc khi code dùng `System.out.println` trong phương thức nghiệp vụ:

```java
// System.out.println("for debugging"); // comment
String template = "System.out.println(x)"; // chuỗi
System.out.println("real output");       // lời gọi thật
```

Tìm chuỗi ký tự báo cả ba. AST chỉ tạo **nút lời gọi** cho dòng cuối (giả sử các dòng nằm trong ngữ cảnh Java hợp lệ), giúp giảm cảnh báo sai từ comment/literal. Tuy nhiên, chỉ nhìn tên node `println` vẫn có thể nhầm API của một đối tượng tự định nghĩa với `java.io.PrintStream.println`; để định danh chính xác lời gọi cần **phân giải ký hiệu và kiểu**, không chỉ đi cây.

### 6.2. Quy tắc dựa trên vị trí tổ tiên

Giả sử kiểm tra lời gọi `openResource()` có nằm bên trong `try` hay không. Một rule AST có thể đi lên đến `TryStatement`; tuy nhiên sự tồn tại của `try` **không đảm bảo tài nguyên được đóng**. Cần phân biệt `try-with-resources` với `try` thông thường và, nếu mục tiêu là chứng minh đóng tài nguyên trên mọi đường chạy, cần phân tích luồng dữ liệu/tài nguyên.

### 6.3. Quy tắc kiểm tra khối `catch` rỗng

```java
try {
    process();
} catch (RuntimeException ignored) {
    // bỏ qua
}
```

Với AST, có thể tìm `CatchClause` rồi lấy `Block` và đếm các statement con. Comment thường không được tính là statement, nên khối này rỗng về mặt câu lệnh. Đây là **dấu hiệu** cho reviewer, không tự động chứng minh lỗi: có hệ thống chủ ý bỏ qua một loại ngoại lệ trong phạm vi hẹp. Quy tắc cần có chính sách ngoại lệ rõ ràng để tránh *false positive*.

## 7. Phân biệt quan hệ cây với quan hệ ngữ nghĩa và luồng chạy

Một nhầm lẫn thường gặp là coi cạnh cha–con trong AST là mọi mối quan hệ chương trình. Thực tế, các mô hình khác trả lời câu hỏi khác:

| Quan hệ | Ví dụ | Đọc từ đâu? |
|---|---|---|
| **Cha–con cú pháp** | `return` chứa biểu thức `foo()` | AST |
| **Tham chiếu tới khai báo** | `value` trong `return value` trỏ tới biến cục bộ hay field nào? | Bảng ký hiệu/name resolution |
| **Kiểu biểu thức** | `value` là `String` hay `int`? | Type attribution / semantic model |
| **Lời gọi** | `service.run()` có thể thực thi phương thức nào? | Call graph, phân giải kiểu/dispatch |
| **Luồng điều khiển** | Từ `if` có thể sang nhánh nào, lệnh nào nối tiếp? | Control Flow Graph (**CFG**) |
| **Luồng dữ liệu** | Giá trị `input` đi qua gán và lời gọi nào trước khi đến `executeQuery`? | Data Flow Graph, taint analysis |

Ví dụ:

```java
class Demo {
    private String value = "field";

    String read() {
        String value = "local";
        return value;
    }
}
```

`Name(value)` trong `return value` là **con cú pháp** của `ReturnStatement`, nhưng nó tham chiếu đến **biến cục bộ** được khai báo ở câu lệnh trước, không phải field cùng tên. AST đơn thuần không có cạnh cha–con từ `Name(value)` sang khai báo biến; liên kết đó là **quan hệ ký hiệu** phải được công cụ phân giải theo phạm vi.

Tương tự:

```java
if (user != null) {
    user.send();
}
afterward();
```

Trong AST, hai phần `if` và `afterward()` có thể là các câu lệnh cùng cấp trong block. Trong CFG, đường chạy từ điều kiện `if` tách thành hai nhánh, rồi hội tụ trước `afterward()`. Các cạnh điều khiển này **khác** cạnh cha–con, dù CFG được xây nhờ thông tin từ AST hoặc bytecode.

Khi muốn cảnh báo `NullPointerException` hay SQL injection, cây chỉ là điểm khởi đầu để xác định biểu thức, nơi khai báo và lời gọi. Chứng minh “có thể `null` trên đường này” hay “dữ liệu không tin cậy đi đến JDBC” thường cần **ngữ nghĩa, CFG, phân tích luồng dữ liệu và đôi khi diễn giải trừu tượng**, không chỉ phép đếm nút.

## 8. AST của mã nguồn và biểu diễn khi phân tích bytecode

- **Phân tích nguồn `.java`:** lexer/parser dựng AST từ cú pháp Java. Nút khai báo, câu lệnh, biểu thức gần với mã người viết, hỗ trợ gắn cảnh báo theo dòng, cột và đề xuất sửa mã. Thông tin kiểu có thể yêu cầu đúng phiên bản JDK, classpath và dependencies.
- **Phân tích bytecode `.class` hoặc `.jar`:** đầu vào là các lệnh JVM, thao tác operand stack, nhảy nhánh và lời gọi đã biên dịch. Công cụ có thể xây CFG hoặc **biểu diễn trung gian (IR)** để suy luận. Bytecode không lưu nguyên vẹn AST nguồn, comment hay cấu trúc `if`/`for` chính xác như người viết; decompiler có thể dựng lại *một* cấu trúc tương đương nhưng không đảm bảo khôi phục đúng cú pháp gốc.

Vì thế, **không đồng nhất** nút AST của Java source với một lệnh bytecode. Một biểu thức Java có thể tạo nhiều lệnh JVM; một lệnh bytecode cũng không nhất thiết tương ứng với một node AST độc lập. Dẫu vậy, cả hai hướng có thể hỗ trợ phân tích luồng điều khiển, luồng dữ liệu và phát hiện lỗi.

## 9. Các bẫy khi viết và đọc quy tắc AST

1. **Nhầm cha trực tiếp với tổ tiên:** một lời gọi có thể nằm dưới `UnaryExpression`, `BinaryExpression` hoặc lời gọi khác trước khi đi đến `IfStatement`. Hãy truy vết đúng đường đi.
2. **Nhầm hình dạng cú pháp với hành vi:** cùng kiểu node `MethodInvocation` không có nghĩa cùng phương thức được gọi; cần thông tin kiểu/ký hiệu để xác định API.
3. **Bỏ qua các cấu trúc trung gian:** ngoặc tròn, cast, annotation, các dạng switch hoặc lambda có thể thêm lớp node tùy parser và phiên bản Java.
4. **Giả định comment luôn là nút AST:** nhiều parser lược bỏ comment khỏi AST chính. Nếu rule đòi chính xác whitespace/comment, dùng API có lưu lexical trivia hoặc CST/token thích hợp.
5. **Nhầm danh sách con với thứ tự thực thi:** `&&`, `||`, `?:`, `try/finally`, `throw`, `return` và vòng lặp yêu cầu quy tắc thực thi riêng, không chỉ duyệt node từ trái sang phải.
6. **Không xét mã chưa hoàn chỉnh hoặc sinh tự động:** IDE có thể phân tích tệp đang gõ dở; annotation processor và code generation có thể tạo thêm cấu trúc ở các giai đoạn khác. Cần hiểu pipeline của công cụ.
7. **Báo sai vì tiêu chí quá rộng:** thấy một `catch` rỗng hoặc `if` không có block có thể là vi phạm style, nhưng chưa chắc là lỗi chức năng. Cần mô tả chính xác quy tắc và cách xử lý ngoại lệ.

## 10. Đưa kiến thức AST vào IDE, build và CI

Với một rule Java mới, có thể dùng quy trình sau:

1. **Viết tiêu chí trên mã mẫu:** xác định node cần phát hiện, vai trò con và tổ tiên phải khớp; chuẩn bị ví dụ nên/cần không nên cảnh báo.
2. **Chọn lớp thông tin:** nếu chỉ là hình dạng `if`/`catch`, AST thường đủ; nếu cần biết overload, kiểu, `null` hoặc nguồn dữ liệu, bổ sung semantic model, CFG/taint theo yêu cầu.
3. **Gắn vị trí:** dùng vùng nguồn (*source span*) của node phù hợp để cảnh báo chỉ vào đúng biểu thức/câu lệnh; tránh báo chung toàn phương thức nếu có vị trí chính xác.
4. **Tích hợp:** cho rule chạy trong IDE để phản hồi sớm và cấu hình tương thích ở build/CI để kết quả tái lập; bảo đảm JDK, classpath, parser version và ruleset phù hợp với dự án.
5. **Triage cảnh báo:** đọc thông điệp, dòng/cột, cây bao quanh và điều kiện rule; xác nhận lỗi thực, sửa nguyên nhân rồi chạy lại. Nếu là *false positive*, ghi lý do và dùng suppression có phạm vi hẹp khi thật sự cần.

Không phải mọi công cụ cung cấp quyền truy cập trực tiếp cùng một API AST. Checkstyle, PMD, Error Prone hoặc javac có cơ chế riêng; hãy tra tài liệu API của phiên bản đang dùng trước khi chuyển mã từ ví dụ sang quy tắc production.

## 11. Bài tập tự kiểm tra

Đọc đoạn mã:

```java
class Report {
    int total(int price, int quantity) {
        int amount = price * quantity;
        if (amount > 100) {
            return discount(amount);
        }
        return amount;
    }

    int discount(int value) { return value - 10; }
}
```

**Câu hỏi 1.** `price * quantity` là khai báo, câu lệnh hay biểu thức? Nó nằm trong nút nào?

**Câu hỏi 2.** Cha trực tiếp thường gặp của lời gọi `discount(amount)` là loại node nào? Nó nằm trong những tổ tiên nào?

**Câu hỏi 3.** `return amount;` và `return discount(amount);` có cùng loại nút gốc câu lệnh hay không? Biểu thức con khác nhau thế nào?

**Câu hỏi 4.** Nếu muốn kết luận `discount(amount)` gọi đúng phương thức `Report.discount(int)`, chỉ nhìn quan hệ cha–con có đủ không?

**Câu hỏi 5.** Muốn xác định mọi đường chạy của `total(...)` đều trả về giá trị, vì sao chỉ duyệt `ReturnStatement` là chưa đủ?

### Gợi ý đáp án

1. `price * quantity` là **biểu thức nhân**; nó nằm trong biểu thức khởi tạo của **khai báo biến cục bộ** `amount`.
2. Với nhiều AST, `discount(amount)` là biểu thức con của **`ReturnStatement`** (có thể có node trung gian theo parser). Các tổ tiên bao gồm block `then`, `IfStatement`, thân phương thức `total`, khai báo lớp `Report` và gốc tệp.
3. Cả hai là **`ReturnStatement`**; cái đầu trong nhánh `if` chứa **lời gọi phương thức**, cái sau chứa **biểu thức tham chiếu tên** `amount`.
4. **Chưa đủ**. Phải phân giải tên/ký hiệu và kiểu để xác định chính xác phương thức được gọi, nhất là trong chương trình có overload, kế thừa hoặc tên trùng.
5. AST cho biết **có** những câu lệnh `return`, nhưng không tự chứng minh mọi đường chạy đều đến một `return`. Cần xét các nhánh, ngoại lệ, vòng lặp hoặc kết thúc phương thức bằng **phân tích luồng điều khiển**; ví dụ `total` đã có `return` sau khối `if`, nhưng vẫn có thể thoát bằng ngoại lệ nếu lời gọi lỗi.

**Điểm cần nhớ:** biểu thức tính giá trị; câu lệnh tổ chức thao tác và điều khiển; khai báo giới thiệu thực thể; quan hệ cha–con mô tả **cấu trúc lồng nhau** của mã. AST cho biết *mã được viết thế nào và node nằm ở đâu*; để biết *tham chiếu chỉ đến ai, điều gì có thể chạy, và dữ liệu có thể đi đến đâu*, cần bổ sung các quan hệ ngữ nghĩa và mô hình phân tích phù hợp.
