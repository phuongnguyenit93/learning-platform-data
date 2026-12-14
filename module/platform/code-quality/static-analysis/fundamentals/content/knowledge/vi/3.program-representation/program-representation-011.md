# Duyệt cây, chọn mẫu nút và truy vấn cấu trúc mã ở mức khái niệm

Trong **biểu diễn chương trình**, mã nguồn Java không chỉ là một chuỗi ký tự: sau khi phân tích cú pháp, nó được biểu diễn thành các cấu trúc thể hiện câu lệnh, biểu thức và quan hệ lồng nhau. Nhờ đó, công cụ phân tích tĩnh có thể trả lời những câu hỏi như: “Những phương thức nào gọi `System.out.println`?”, “Trong nhánh `if` nào có phép so sánh với `null`?”, hay “Có lời gọi phương thức trên biến vừa được xác định là `null` không?”. Ba thao tác nền tảng là **duyệt cây** (*tree traversal*), **chọn các nút khớp mẫu** (*pattern matching*) và **truy vấn quan hệ cấu trúc mã** (*structural querying*).

Bài này thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, tập trung vào cách công cụ hiểu mã nguồn/bytecode, tìm mẫu lỗi và nguy cơ bảo mật, sau đó xuất cảnh báo có thể đọc và đánh giá. Mục tiêu ở đây là **nắm nguyên lý**, chưa phụ thuộc vào API của một thư viện Java cụ thể.

Sau bài học, bạn có thể:
- Phân biệt cây cú pháp trừu tượng (AST) với chuỗi văn bản, cây cú pháp cụ thể (CST) và các biểu diễn luồng điều khiển/dữ liệu.
- Giải thích duyệt tiền thứ tự, hậu thứ tự, và vì sao quy tắc có thể cần ngữ cảnh tổ tiên hoặc thông tin từ nút con.
- Viết mô tả mẫu cho lời gọi phương thức, biểu thức, câu lệnh và kết hợp các mẫu bằng quan hệ **cha–con**, **tổ tiên–hậu duệ**.
- Nhận ra lúc nào chỉ cần cấu trúc cú pháp, lúc nào phải tra cứu tên/kiểu hoặc phân tích luồng dữ liệu.
- Đánh giá phạm vi, false positive và false negative của một quy tắc phát hiện; hình dung cách báo cáo kết quả trong IDE, build và CI.

## 1. Từ văn bản Java đến cây biểu diễn

Xét một đoạn mã Java hợp lệ:

```java
class Invoice {
    static void print(String customer, int amount) {
        if (customer == null) {
            System.out.println(customer.length());
        }
        if (amount > 1000) {
            System.out.println("large order");
        }
    }
}
```

Một công cụ chỉ tìm chuỗi ký tự `println` sẽ nhận ra những dòng chứa từ đó, nhưng không biết chắc đây là một **lời gọi phương thức**, một lời gọi nào, hoặc có nằm trong nhánh `if` hay không. Parser có thể chuyển đoạn mã sang AST để biểu diễn quan hệ cấu trúc:

```text
CompilationUnit
└─ ClassDeclaration: Invoice
   └─ MethodDeclaration: print
      └─ Block
         ├─ IfStatement
         │  ├─ condition: BinaryExpression (==)
         │  │  ├─ left: NameExpression (customer)
         │  │  └─ right: NullLiteral
         │  └─ then: Block
         │     └─ ExpressionStatement
         │        └─ MethodInvocation: println
         │           ├─ receiver: System.out
         │           └─ argument[0]: MethodInvocation: length
         │              └─ receiver: customer
         └─ IfStatement
            ├─ condition: BinaryExpression (>)
            │  ├─ left: NameExpression (amount)
            │  └─ right: IntegerLiteral (1000)
            └─ then: Block
               └─ ExpressionStatement
                  └─ MethodInvocation: println
                     ├─ receiver: System.out
                     └─ argument[0]: StringLiteral ("large order")
```

Đây là **sơ đồ AST giản lược để học khái niệm**, không phải kết quả in ra nguyên văn từ một parser. Một thư viện có thể dùng tên `MethodCallExpr`, thư viện khác dùng `MethodInvocation`; nút `System.out` có thể được tách thành `FieldAccess` và `Name`. Điều quan trọng là mỗi nút có **loại**, **thuộc tính**, **các con** và **vị trí mã nguồn**.

| Biểu diễn | Thông tin trung tâm | Hữu ích khi |
| --- | --- | --- |
| **Chuỗi văn bản / token** | Ký tự, từ khóa, dấu câu, tên | Tìm kiếm nhanh, định dạng, kiểm tra quy tắc từ vựng |
| **CST / parse tree** | Cấu trúc ngữ pháp chi tiết; thường giữ dấu câu và token | Công cụ định dạng, biến đổi cần bảo toàn cấu trúc văn bản |
| **AST** | Lệnh, biểu thức, khai báo và quan hệ cú pháp có ý nghĩa | Linter, refactoring, chọn mẫu lời gọi, kiểm tra cấu trúc |
| **Bảng ký hiệu và thông tin kiểu** | Danh tính biến/phương thức/lớp, phạm vi, kiểu | Phân biệt các tên giống nhau nhưng trỏ đến thực thể khác |
| **CFG / đồ thị luồng dữ liệu** | Đường thực thi có thể đi qua và sự truyền giá trị | Nullness, taint analysis, diễn giải trừu tượng, lỗi liên nhánh |

Một AST thường bỏ bớt chi tiết cú pháp không cần thiết để hiểu chương trình, nhưng mức giữ dấu ngoặc, chú thích và vị trí thay đổi theo công cụ. Cây cũng không tự thể hiện **mọi đường thực thi**: từ `if` trong AST, ta thấy hai nhánh ở vị trí cú pháp; còn CFG cần mô hình hóa những đường chương trình có thể đi qua khi chạy.

### Đặc tính của một nút

Một nút AST có thể mang các thông tin sau:
- **Kind**: `IfStatement`, `BinaryExpression`, `MethodInvocation`, `VariableDeclaration`...
- **Thuộc tính**: toán tử `==`, tên gọi `println`, giá trị literal `1000`.
- **Vai trò của con**: `condition`, `thenBranch`, `receiver`, `argument[0]`, thay vì một danh sách con không nhãn.
- **Ngữ cảnh**: parent, các ancestor, phương thức/lớp bao quanh.
- **Vị trí**: file và khoảng dòng/cột để công cụ gắn cảnh báo, nếu thông tin nguồn còn sẵn.

Không nên nhầm **tên viết trong mã** với **định danh đã được phân giải**. Chuỗi `println` tự nó không chứng minh lời gọi hướng tới `java.io.PrintStream.println`; cần xem receiver, kiểu và kết quả phân giải phương thức.

## 2. Duyệt cây: thăm nút theo một thứ tự có chủ đích

**Duyệt cây** là đi qua các nút theo một quy tắc, thường bắt đầu từ gốc rồi thăm các con. Với AST có `N` nút, một lượt duyệt toàn cây thông thường cần thời gian cỡ **O(N)**, chưa tính các công việc bổ sung tại từng nút. Chi phí bộ nhớ phụ thuộc cách duyệt và độ sâu cây.

### Duyệt tiền thứ tự (preorder)

Ta xử lý **nút cha trước các nút con**:

```text
visit(node):
    process(node)
    for child in node.children:
        visit(child)
```

Preorder phù hợp khi cần biết ngữ cảnh bao quanh **trước khi** kiểm tra con. Ví dụ:
- Khi vào `MethodDeclaration`, nhớ tên phương thức hiện tại.
- Khi vào `IfStatement`, nhớ rằng các nút bên dưới thuộc một nhánh điều kiện.
- Khi gặp `MethodInvocation`, gắn cảnh báo kèm phương thức đang chứa nó.

### Duyệt hậu thứ tự (postorder)

Ta xử lý **các nút con trước nút cha**:

```text
visit(node):
    for child in node.children:
        visit(child)
    process(node)
```

Postorder hữu ích khi kết quả tại cha cần được **tổng hợp từ con**. Ví dụ, một quy tắc tính “biểu thức này có chứa lời gọi phương thức không?” có thể lấy kết quả từ từng biểu thức con rồi kết hợp tại biểu thức cha.

### Duyệt theo chiều rộng và Visitor

Duyệt **theo chiều rộng** (*breadth-first*) thăm các nút cùng độ sâu trước, thường dùng một hàng đợi; nó hữu ích khi muốn tìm nút ở mức lồng nhau gần gốc nhất. Với cây rất sâu, dùng đệ quy có nguy cơ vượt giới hạn ngăn xếp; vòng lặp với stack hoặc queue tường minh giúp chủ động quản lý bộ nhớ.

Nhiều thư viện AST cung cấp cơ chế **Visitor**: mỗi loại nút có callback riêng, chẳng hạn `visitIf`, `visitMethodInvocation`, `visitClassDeclaration`. Visitor không phải một thuật toán dò lỗi riêng; nó là cách **tổ chức thao tác duyệt** để tránh viết lặp code đi qua con của mọi nút. Một số API tự duyệt con, một số yêu cầu người dùng gọi tiếp; cần hiểu hợp đồng traversal của thư viện để không bỏ sót hoặc thăm trùng.

## 3. Chọn mẫu nút: từ một điều kiện đến một cấu trúc con

**Mẫu nút** là tập điều kiện xác định nút hoặc cây con mong muốn. Có nhiều mức:

| Mức | Ví dụ câu hỏi | Điều kiện tiêu biểu |
| --- | --- | --- |
| **Theo loại nút** | Những câu lệnh `if` nào tồn tại? | `node.kind == IfStatement` |
| **Theo thuộc tính** | Những phép so sánh với `null` nào tồn tại? | `BinaryExpression(operator ==, operand NullLiteral)` |
| **Theo hình dạng cây con** | Lời gọi `println` nào nhận một lời gọi `length()` làm đối số? | `MethodInvocation(println, argument[0] = MethodInvocation(length))` |
| **Theo ngữ cảnh cấu trúc** | Những lời gọi `println` nằm trong thân `if`? | `MethodInvocation` có tổ tiên thuộc loại `IfStatement` |
| **Có phân giải ngữ nghĩa** | Lời gọi nào thực sự ghi ra `System.out`? | Receiver được phân giải tới trường `java.lang.System.out` |
| **Có luồng dữ liệu** | Có thể gọi phương thức trên giá trị `null` không? | Kiểm tra điều kiện đường đi, định nghĩa–sử dụng, trạng thái biến |

### Mẫu 1: phát hiện lời gọi có tên `println`

Mẫu đơn giản:

```text
match(node) =
    node.kind == MethodInvocation
    AND node.methodName == "println"
```

Nó chọn được cả `System.out.println(...)` trong ví dụ, nhưng cũng chọn được `printer.println(...)` ở đối tượng khác. Nếu mục tiêu là chính sách “không ghi log trực tiếp ra standard output trong mã server”, việc so sánh **tên phương thức** là chưa đủ.

Nâng mẫu lên mức cấu trúc:

```text
match(node) =
    node.kind == MethodInvocation
    AND node.methodName == "println"
    AND structuralShape(node.receiver) == "System.out"
```

Mẫu này cụ thể hơn nhưng vẫn có thể bỏ sót alias:

```java
var output = System.out;
output.println("hello"); // Không có receiver viết trực tiếp là System.out
```

Với quy tắc nghiêm ngặt, có thể cần truy dấu `output` đến trường `java.lang.System.out` hoặc ít nhất phân giải ký hiệu của receiver. Đây là bước vượt lên khỏi **khớp cú pháp thuần túy**.

### Mẫu 2: tìm biểu thức so sánh với `null`

Có thể chọn các biểu thức tương ứng `customer == null` và `null == customer`:

```text
match(node) =
    node.kind == BinaryExpression
    AND node.operator == "=="
    AND (
        node.left.kind == NullLiteral
        OR node.right.kind == NullLiteral
    )
```

Mẫu cố ý xét **cả hai thứ tự toán hạng**. Nếu chỉ so khớp chuỗi `x == null`, nó sẽ bỏ sót `null == x`. Dù vậy, sự xuất hiện phép so sánh với `null` tự nó **không phải lỗi**; muốn phát hiện dereference nguy hiểm, cần xem điều kiện, nhánh tương ứng và trạng thái biến.

### Mẫu 3: biểu thức hằng số trong điều kiện

Chọn những `if` có điều kiện dạng `amount > 1000`:

```text
match(node) =
    node.kind == IfStatement
    AND node.condition.kind == BinaryExpression
    AND node.condition.operator == ">"
    AND node.condition.right.kind == IntegerLiteral
    AND node.condition.right.value == 1000
```

Mẫu này tìm đúng hình dạng cú pháp cụ thể; nó không đồng nghĩa “mọi nơi so sánh số tiền lớn hơn 1.000”. Nếu code viết `1000 < amount`, `amount > LIMIT` hay `amount >= 1001`, hình dạng khác dù ý nghĩa có thể tương đương trong một số ngữ cảnh. Để nhận diện những biến thể đó, quy tắc cần chuẩn hóa biểu thức, suy luận hằng số hoặc thêm các mẫu thay thế.

## 4. Truy vấn cấu trúc: nối các nút bằng quan hệ

**Chọn mẫu** thường hỏi “nút nào thỏa điều kiện?”. **Truy vấn cấu trúc** kết hợp thêm các quan hệ để trả lời “nút nào nằm ở đâu, liên quan với nút nào và trong phạm vi nào?”.

Những quan hệ thường gặp:

- `parent(a, b)`: `a` là cha trực tiếp của `b`.
- `ancestor(a, b)`: `a` là một tổ tiên của `b` qua một hoặc nhiều cấp.
- `childAt(a, role, b)`: `b` là con của `a` ở vai trò `role` (ví dụ `condition`, `argument[0]`).
- `enclosingMethod(n, m)`: lời gọi hoặc biểu thức `n` nằm trong khai báo phương thức `m`.
- `before(a, b)`: `a` xuất hiện trước `b` theo vị trí nguồn; **không tự có nghĩa** `a` được thực thi trước `b`.
- `resolvesTo(n, symbol)`: tên hoặc lời gọi `n` tham chiếu đến ký hiệu đã được phân giải.

Ví dụ truy vấn “tìm các lệnh gọi `println` nằm trong một nhánh `if`” bằng ngôn ngữ truy vấn khái niệm:

```text
SELECT call, enclosingIf
WHERE
    kind(call) == MethodInvocation
    AND name(call) == "println"
    AND kind(enclosingIf) == IfStatement
    AND ancestor(enclosingIf.thenBranch, call)
```

Đây là **giả mã mang tính khai báo**, không phải cú pháp SQL hoặc CodeQL có thể chạy trực tiếp. Truy vấn này tìm quan hệ **lồng nhau**. Nó không chứng minh điều kiện `if` có thể đúng lúc chạy, và cũng chưa biết đầu ra có phải `System.out` hay không.

### Cha–con khác với tổ tiên–hậu duệ

Với:

```java
if (ready) {
    try {
        System.out.println("ok");
    } finally {
        cleanup();
    }
}
```

Lời gọi `println` nằm bên dưới `IfStatement` nhưng **không phải con trực tiếp**: giữa chúng còn có `Block`, `TryStatement`, `ExpressionStatement`... Nếu truy vấn yêu cầu quan hệ cha–con trực tiếp, nó sẽ bỏ sót. Dùng quan hệ tổ tiên–hậu duệ khi cần xét **mọi mức lồng nhau**, và dùng quan hệ con theo vai trò khi hình dạng thật sự là yêu cầu của quy tắc.

### Thứ tự nguồn khác thứ tự điều khiển

Trong Java:

```java
if (flag) {
    use();
}
prepare();
```

`use()` được viết **trước** `prepare()`, nhưng không phải mọi lần chạy đều gọi `use()`. Thứ tự trên AST phục vụ phân tích cú pháp; muốn biết một lệnh có thể chạy trước hay sau lệnh khác, hoặc trạng thái biến khi đến một điểm, cần đến **CFG** và phân tích luồng dữ liệu.

## 5. Duyệt cây có truyền ngữ cảnh: ví dụ một quy tắc đơn giản

Một linter có thể phát hiện các lời gọi `System.out.println` **bên trong thân các phương thức** và báo vị trí nguồn. Giả mã minh họa:

```text
function scan(node, context):
    nextContext = context

    if kind(node) == MethodDeclaration:
        nextContext = context.withMethod(node.name)

    if kind(node) == MethodInvocation
       and node.name == "println"
       and syntacticReceiver(node) == "System.out":
        report(
            rule = "AvoidStdoutInApplicationCode",
            location = node.sourceRange,
            method = nextContext.methodName,
            message = "Consider a configured logger"
        )

    for child in children(node):
        scan(child, nextContext)
```

Đây là lượt duyệt **preorder có ngữ cảnh**: khi vào phương thức, cập nhật tên phương thức; khi gặp lời gọi, sử dụng ngữ cảnh đó để tạo cảnh báo. Bản thực thi thực tế nên biểu diễn ngữ cảnh theo *scope* rõ ràng để khi đi sang phương thức khác không bị rò rỉ giá trị từ nhánh trước.

Cần xác định trước **phạm vi quy tắc**: ví dụ một dự án dòng lệnh có thể cố ý dùng `System.out`, trong khi dự án dịch vụ yêu cầu logger có cấu hình. Quy tắc không nên tự động coi mọi `println` là lỗi nghiêm trọng. Nếu chỉ khớp cú pháp `System.out`, cần ghi rõ có thể bỏ sót alias và một số cách gọi tương đương.

Một kết quả cảnh báo dễ hành động nên bao gồm **rule ID**, file, dòng/cột, đoạn mã, mô tả nguy cơ và đề xuất ngắn. Có thể bổ sung độ tin cậy, đường đi giải thích và cách suppress kèm lý do khi quy tắc hỗ trợ.

## 6. Từ cấu trúc cú pháp đến ngữ nghĩa và luồng dữ liệu

AST trả lời tốt câu hỏi **“mã được viết theo cấu trúc nào?”**. Nó không tự trả lời đầy đủ **“giá trị nào có thể đến đây khi chương trình chạy?”**.

Trong ví dụ đầu bài:

```java
if (customer == null) {
    System.out.println(customer.length());
}
```

Từ AST, có thể tìm được ba mẫu:
1. `IfStatement` có điều kiện `customer == null`.
2. `MethodInvocation` tên `length` với receiver viết là `customer`.
3. Lời gọi `length` nằm bên trong nhánh `then` của `if` đó.

Sau bước tìm mẫu, một bộ phân tích nullness cần xác định hai vị trí `customer` có tham chiếu **cùng một biến** không, giá trị có bị gán lại không và nhánh có thể đến được không. Với ví dụ này, nếu vào nhánh `then`, tham số `customer` là `null` và gọi `customer.length()` sẽ ném `NullPointerException` (trừ khi đường thực thi bị cắt trước lời gọi; ở đây không có bước như vậy).

Với mã phức tạp hơn:

```java
if (customer == null) {
    customer = "guest";
}
System.out.println(customer.length());
```

Một quy tắc chỉ tìm “có so sánh `null` và có gọi `length` trên cùng tên” dễ **báo nhầm**. Phân tích luồng điều khiển và luồng dữ liệu cần xem phép gán `customer = "guest"` trên nhánh tương ứng để kết luận an toàn theo thông tin hiện có.

Trong các phân tích bảo mật, truy vấn AST có thể xác định **source** như `request.getParameter(...)` và **sink** như `Statement.executeQuery(...)`. Tuy nhiên, phát hiện nguy cơ **SQL injection** cần kiểm tra liệu dữ liệu không tin cậy thật sự truyền từ source đến sink qua các phép gán, lời gọi và nhánh khác nhau, đồng thời có được ràng buộc tham số/xử lý đúng cách hay chưa. Chỉ có hai lời gọi trong cùng một phương thức **không đủ** kết luận tồn tại đường taint.

| Câu hỏi | Cơ chế tối thiểu thường cần |
| --- | --- |
| Có lời gọi `println` trong phương thức không? | Duyệt AST, chọn loại nút và tên lời gọi |
| Lời gọi đó hướng đến phương thức/lớp nào? | Phân giải ký hiệu và kiểu |
| Lời gọi có nằm trong nhánh `if` cụ thể không? | Quan hệ tổ tiên–hậu duệ và vai trò nhánh |
| Một biến có thể là `null` tại lời gọi không? | CFG, định nghĩa–sử dụng, phân tích nullness |
| Dữ liệu từ request có thể đi đến truy vấn SQL không? | Luồng dữ liệu liên thủ tục, taint source–sink, mô hình thư viện |
| Một điều kiện có luôn đúng trên mọi đường được xét không? | Suy luận đường đi, miền trừu tượng hoặc chứng minh thuộc tính trong phạm vi xác định |

## 7. Truy vấn cấu trúc khi phân tích bytecode Java

Không phải lúc nào công cụ cũng nhận được mã nguồn `.java`. Với file `.class`, công cụ có thể đọc **bảng hằng**, khai báo lớp/phương thức, mô tả kiểu (*descriptors*) và danh sách lệnh bytecode. Ví dụ, một lời gọi phương thức có thể được biểu diễn bởi opcode gọi hàm cùng tham chiếu tới owner, tên và descriptor.

Ở mức bytecode, công cụ có thể “duyệt cấu trúc lớp → phương thức → các instruction” để tìm những lệnh gọi đáng ngờ. Tuy nhiên, **chuỗi instruction bytecode không phải AST mã nguồn**: một biểu thức Java ban đầu có thể được biên dịch thành nhiều instruction; cấu trúc `if`, vòng lặp hoặc toán tử phức tạp không nhất thiết còn giữ nguyên hình dạng cây cú pháp như ở nguồn.

Chẳng hạn, quy tắc đọc AST có thể hỏi “biểu thức `new X(...)` nằm trong một `return` hay không?”. Khi chỉ có bytecode, công cụ thường phải dựa vào lệnh tạo đối tượng, luồng stack, local variables và CFG để tái dựng quan hệ tương đương. Những chi tiết nguồn như tên biến cục bộ, comment hoặc dòng lệnh có thể thiếu; thông tin vị trí có thể phụ thuộc các thuộc tính debug được giữ lại trong bytecode.

Bởi vậy, **“duyệt cây”** trong bài này chủ yếu nói đến **AST ở mức mã nguồn**. Một bộ phân tích bytecode vẫn có bước thăm cấu trúc và chọn mẫu, nhưng mô hình đối tượng và cách biểu diễn quan hệ khác. Trong hệ Java, các công cụ phân tích mã nguồn và công cụ phân tích bytecode có thể dùng quy tắc khác nhau để phát hiện cùng nhóm lỗi.

## 8. Độ chính xác và hiệu năng của các truy vấn

Một lượt duyệt cây đơn giản thường tuyến tính theo số nút. Nhưng một truy vấn có thể tốn hơn khi, tại **mỗi nút**, lại quét toàn bộ cây con để tìm tổ tiên hoặc hậu duệ, hoặc khi phải phân giải kiểu và theo dõi gọi hàm liên thủ tục.

Một số cách thiết kế thực tế:

- **Lọc sớm theo loại nút**: chỉ xét `MethodInvocation` nếu quy tắc quan tâm lời gọi.
- **Mang ngữ cảnh trong lượt duyệt**: lưu phương thức, lớp hoặc nhánh hiện tại thay vì tìm lại tổ tiên nhiều lần.
- **Lập chỉ mục**: ánh xạ các lời gọi theo tên, loại nút, symbol hoặc file để phục vụ nhiều truy vấn.
- **Đặt điều kiện chính xác**: phân biệt `descendant` với `direct child`, `name` với `resolved symbol`, `source order` với `control flow`.
- **Giới hạn phạm vi có chủ đích**: chọn mã nguồn ứng dụng, test, generated code hoặc dependency phù hợp với quy tắc; ghi rõ những phần không được phân tích.
- **Dùng bước phân tích sâu khi cần**: AST lọc ra ứng viên, sau đó chỉ thực hiện symbol resolution/luồng dữ liệu cho ứng viên đó.

Các tối ưu phải giữ đúng ý nghĩa truy vấn. Ví dụ, thay `ancestor` bằng `parent` để chạy nhanh có thể tạo **false negative** do bỏ qua cấu trúc lồng sâu. Ngược lại, bỏ điều kiện về receiver có thể tạo **false positive** vì khớp nhầm các phương thức cùng tên.

### Các nguồn sai lệch thường gặp

| Dạng sai lệch | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Khớp tên thay vì ký hiệu** | `println` của một đối tượng không phải `System.out` | Phân giải receiver, kiểu hoặc symbol khi quy tắc yêu cầu |
| **Bỏ sót hình dạng tương đương** | Tìm `x == null` nhưng không xét `null == x` | Mở rộng mẫu/chuẩn hóa biểu thức |
| **Nhầm quan hệ trực tiếp và gián tiếp** | `println` ở sâu trong `try` dưới `if` | Chọn đúng quan hệ ancestor/descendant |
| **Không xét ngữ cảnh hợp lệ** | Cảnh báo `System.out` trong công cụ CLI dự định in ra stdout | Lọc scope/mã test hoặc cấu hình rule theo dự án |
| **Xem cú pháp như bằng chứng runtime** | Hai lời gọi source/sink nằm cùng file | Dùng thêm CFG và phân tích luồng dữ liệu |
| **Bỏ qua code được sinh/biến đổi** | Annotation processor tạo mã sau một bước build | Ghi rõ phân tích trước/sau generation, chọn đúng đầu vào |

Một kết quả phân tích tốt không chỉ nói *tìm thấy mẫu nào* mà còn nói **mẫu đó đủ chứng cứ cho kết luận gì**. Với quy tắc chỉ dựa trên cú pháp, nên mô tả đây là mẫu đáng rà soát. Với cảnh báo nullness hoặc bảo mật, cố gắng kèm đường đi, nguồn dữ liệu và giả định để người đọc phân loại false positive chính xác hơn.

## 9. Tự luyện tập với một truy vấn mới

Xét mã:

```java
class Report {
    void show(int total, java.io.PrintStream output) {
        if (total > 1000) {
            output.println("high");
        }
        System.out.println("done");
    }
}
```

**Câu 1.** Mẫu `MethodInvocation` với tên `println` tìm được bao nhiêu nút? Có đủ để kết luận tất cả đều ghi vào `System.out` không?

**Câu 2.** Truy vấn “tìm lời gọi `println` có tổ tiên `IfStatement`” trả lời nào? Nếu đổi thành “`IfStatement` là cha trực tiếp của lời gọi”, có còn chính xác không?

**Câu 3.** Viết điều kiện khái niệm để chọn phép so sánh `total > 1000` trong AST. Cần làm gì nếu muốn bắt cả `1000 < total`?

**Câu 4.** Để biết biến `total` có thể âm khi tới điều kiện so sánh, chỉ duyệt AST có đủ không? Vì sao?

**Gợi ý đáp án:**
1. Tìm được **hai** lời gọi có tên `println`. Chỉ lời gọi thứ hai viết receiver trực tiếp là `System.out`; lời gọi `output.println` có receiver là tham số, có thể trỏ tới nhiều `PrintStream` khác nhau.
2. Trả về `output.println("high")` vì nó nằm trong nhánh `if`. Quan hệ cha trực tiếp không đúng: giữa `IfStatement` và lời gọi còn các nút `Block`/`ExpressionStatement`.
3. Chọn `BinaryExpression(operator = '>', left = Name(total), right = IntegerLiteral(1000))` nằm trong `condition` của `IfStatement`. Bổ sung mẫu đảo toán hạng với toán tử `<` hoặc thực hiện bước chuẩn hóa an toàn.
4. **Chưa đủ.** Cần xác định nguồn và miền giá trị có thể của tham số hoặc các lần gán, rồi dùng phân tích luồng dữ liệu/miền trừu tượng và thông tin về đường thực thi.

**Ghi nhớ:** AST là bản đồ cấu trúc mã, traversal giúp đi qua bản đồ, pattern matching chọn điểm đáng quan tâm, còn structural query nối các điểm bằng quan hệ cú pháp và ngữ cảnh. Để kết luận về **danh tính phương thức**, **giá trị runtime** hay **nguy cơ bảo mật**, thường cần nâng cấp bằng phân giải ký hiệu, CFG và luồng dữ liệu; ranh giới ấy giúp viết quy tắc chính xác và đánh giá cảnh báo có cơ sở.
