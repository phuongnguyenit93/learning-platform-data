# Mẫu cú pháp đáng ngờ và mẫu cần thông tin kiểu

Trong chương **Luật và mẫu lỗi**, một bộ phân tích tĩnh có thể bắt đầu từ việc nhận ra **hình dạng đáng ngờ của mã nguồn**: dấu chấm phẩy thừa sau `if`, khối `catch` rỗng, phép tự gán, hoặc so sánh bằng `==` tại nơi lập trình viên có thể muốn so sánh nội dung. Nhưng không phải mẫu nào cũng được xác định đúng chỉ bằng token hay cấu trúc cú pháp. Nhiều quy tắc phải biết **biểu thức có kiểu gì, tên đang trỏ đến khai báo nào, lời gọi phương thức được phân giải đến overload nào**.

Bài học này thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, tập trung vào cách công cụ phân tích tĩnh mã nguồn/bytecode Java triển khai quy tắc, đọc cảnh báo, hạn chế false positive và đưa kiểm tra vào IDE, build, CI. Chủ đề trực tiếp là **“Mẫu cú pháp đáng ngờ và mẫu cần thông tin kiểu”**: phân loại chính xác cái gì chỉ cần AST, cái gì phải có type/symbol resolution và cái gì còn cần CFG, data-flow, alias hoặc hợp đồng thư viện.

Sau bài, bạn có thể:
- Phân biệt quy tắc dựa trên **token/text**, **AST thuần cú pháp**, **AST có thông tin kiểu/ký hiệu**, và **phân tích hành vi/luồng dữ liệu**.
- Giải thích vì sao một mẫu cú pháp có thể đáng nghi nhưng **không tự chứng minh** chương trình có lỗi.
- Phân tích các ví dụ Java như `if (ready);`, `String == String`, `List<Integer>.remove(1)`, `a + b` và lời gọi `Optional.get()`.
- Biết khi nào phải phân giải kiểu tĩnh, overload, trường bị shadow, generics và lời gọi động trước khi kết luận.
- Thiết kế một quy tắc với điều kiện phát hiện, ngoại lệ hợp lý, ca kiểm thử dương/âm và báo cáo dễ hành động.
- Triage cảnh báo theo **khả năng xảy ra lỗi**, ngữ nghĩa chương trình và giới hạn của công cụ.

## 1. Bug pattern là gì?

**Bug pattern** là một cấu trúc hoặc quan hệ trong mã thường liên quan đến lỗi lập trình. Một **rule** (*luật phát hiện*) là tập tiêu chí mà công cụ sử dụng để nhận ra cấu trúc hoặc quan hệ ấy và đưa ra cảnh báo.

Ví dụ:

```java
static void notifyUser(boolean enabled) {
    if (enabled);                // Dấu ; là một câu lệnh rỗng
    {
        System.out.println("Notification sent");
    }
}
```

Nếu `enabled == false`, chương trình vẫn in thông báo, vì thân `if` chỉ là một **empty statement** (`;`). Khối `{ ... }` phía sau là một **block độc lập**, chạy sau câu `if`. Đây là một mẫu cú pháp đáng nghi: dấu chấm phẩy ngay sau điều kiện có thể là lỗi gõ phím.

Một công cụ có thể báo: “Câu `if` có thân rỗng; kiểm tra dấu chấm phẩy thừa.” Tuy nhiên, lập trình viên đôi khi chủ động dùng thân rỗng trong những cấu trúc hợp lệ. **Rule phát hiện một nguy cơ**; nó không thể suy ý định con người chỉ từ dấu `;`.

### Mức độ thông tin cần cho quy tắc

| Mức phân tích | Đầu vào cần thiết | Trả lời được câu gì? | Ví dụ |
| --- | --- | --- | --- |
| **Text/token** | Ký tự, chuỗi token | Có một chuỗi/mẫu từ khóa nào xuất hiện không? | Tìm một chú thích `TODO` |
| **Syntax / AST** | Cây cú pháp đã parse | Câu `if` có thân là `EmptyStatement` không? | Cảnh báo `if (enabled);` |
| **Symbol/type-aware** | AST + binding của tên, kiểu biểu thức, chữ ký lời gọi | Toán hạng của `==` có phải cả hai là `String` không? | Cảnh báo so sánh identity khi có thể muốn so nội dung |
| **Flow/data-flow aware** | CFG, def–use, trạng thái ở từng điểm | Một receiver có thể `null` **trên đường này** không? | Cảnh báo NPE sau các nhánh |
| **Interprocedural/heap/security aware** | Đường gọi, alias, model API, source–sink | Dữ liệu từ HTTP có thể đi tới SQL sink không? | Cảnh báo SQL injection có xét luồng dữ liệu |

Đây là các **tầng năng lực**, không nhất thiết là năm engine riêng biệt. Một rule có thể kết hợp nhiều tầng; một công cụ có thể giải một số kiểu dữ liệu mà không làm phân tích toàn chương trình.

## 2. Vì sao chỉ tìm chuỗi ký tự là chưa đủ?

Xét:

```java
static void example() {
    String documentation = "if (ready);"; // Đây chỉ là chuỗi ký tự
    // if (ready);                        // Đây chỉ là chú thích
    System.out.println(documentation);
}
```

Một bộ kiểm tra đơn giản tìm chuỗi `if (...) ;` bằng regex có thể báo ở **string literal** hoặc **comment** dù không có câu `if` nào trong chương trình. Regex không tự biết ngữ pháp Java, escape, text block, comment và ranh giới câu lệnh.

**Parser** xây AST để phân biệt những thực thể này. Ở ví dụ đầu bài, cây cú pháp có thể được hình dung:

```text
MethodDeclaration: notifyUser
  Parameter: boolean enabled
  Block
    IfStatement
      Condition: enabled
      Then: EmptyStatement
    Block
      ExpressionStatement
        MethodInvocation: System.out.println(...)
```

Với AST, rule không cần đoán dấu `;` thuộc điều kiện nào: nó kiểm tra nút `IfStatement.thenStatement` có đúng loại `EmptyStatement` không.

Giả mã:

```text
visit(IfStatement node):
    if node.thenStatement is EmptyStatement:
        report(
            location = node.thenStatement.location,
            message = "if has an empty body; review the semicolon"
        )
```

**Đây là pseudocode của rule**, không phải API chính xác của PMD, Error Prone hay một parser cụ thể. Mỗi framework có cấu trúc node, visitor và cách lấy vị trí nguồn riêng.

### Token, AST và ngữ nghĩa là ba thứ khác nhau

Một quy tắc AST có thể biết **hình dạng lệnh** nhưng chưa biết người viết muốn hành vi nào. Một quy tắc có semantic information biết **kiểu/ký hiệu** nhưng vẫn chưa chứng minh **mọi đường chạy** của chương trình.

Ví dụ `a == b` là một nút so sánh bằng trong AST. Chỉ có thêm type information mới biết `a` và `b` là số nguyên, `String`, enum, đối tượng tùy chỉnh hay giá trị nguyên thủy khác; ý nghĩa và mức độ đáng nghi của phép so sánh sẽ thay đổi.

## 3. Những mẫu đáng ngờ thường chỉ cần cú pháp

### 3.1. Dấu chấm phẩy sau `if`

```java
static void charge(boolean authorized) {
    if (authorized);
    {
        System.out.println("Charge started");
    }
}
```

Phân tích cú pháp:

1. `if (authorized)` có thân là một lệnh rỗng.
2. Khối nằm sau là câu lệnh tiếp theo trong phương thức.
3. Việc in thông báo không phụ thuộc vào `authorized`.

Sửa nếu **ý định** là chỉ thực thi khi được phép:

```java
static void charge(boolean authorized) {
    if (authorized) {
        System.out.println("Charge started");
    }
}
```

**Không nên tự động bỏ dấu `;` trong mọi trường hợp.** Chẳng hạn `while (condition);` có thể là chủ ý đợi một điều kiện trong mã minh họa, dù busy-wait còn có rủi ro hiệu năng/visibility. Một rule tốt nên mô tả **tác dụng thực tế của mẫu**, không chỉ “ký tự này sai”.

### 3.2. Khối `catch` rỗng

```java
try {
    processMessage();
} catch (Exception ignored) {
}
```

Rule ở mức AST có thể phát hiện `CatchClause` với `Block` rỗng. Nhưng không thể khẳng định mọi `catch` rỗng là bug. Có trường hợp **bỏ qua exception có chủ đích**, song phải có lập luận rõ về loại exception và ảnh hưởng.

Những câu hỏi nên đặt:
- Exception nào bị bắt? Có chứa `InterruptedException` hoặc nhóm lỗi không nên âm thầm nuốt không?
- Hành vi retry, cancellation, rollback và logging có bị phá không?
- Có comment/hợp đồng hoặc nhánh xử lý khác giải thích việc bỏ qua không?

Nếu cần phân biệt `Exception`, `InterruptedException`, checked exception và các kiểu con, rule đã **bắt đầu cần thông tin kiểu**. Phần “có khối rỗng” là syntactic; phần “nuốt mất exception cần xử lý” là semantic.

### 3.3. Điều kiện `if` chứa phép gán

Java cho phép một biểu thức gán kiểu `boolean` làm điều kiện:

```java
static boolean decide(boolean enabled) {
    if (enabled = true) {  // Gán true, không phải so sánh
        return true;
    }
    return false;
}
```

Phép gán `enabled = true` có giá trị là `true`, nên nhánh đúng luôn được chọn. AST có thể thấy toán tử **assignment** trong điều kiện.

Sửa nếu người viết định kiểm tra biến:

```java
if (enabled) {
    return true;
}
```

Nhưng phép gán có thể có chủ đích, ví dụ:

```java
boolean result;
if ((result = isReady())) {
    System.out.println("Ready");
}
```

Rule “mọi phép gán trong điều kiện đều sai” sẽ có false positive. Có thể giới hạn vào các mẫu **dễ gây nhầm** như gán literal `true`/`false` trong `if`, hoặc chỉ cảnh báo theo mức gợi ý. Phân tích kiểu cũng hữu ích để xác định biểu thức gán hợp lệ ra sao, nhưng chính mẫu toán tử trong AST đã đủ để nêu nghi vấn ban đầu.

### 3.4. Tự gán một tên biến

```java
static int keep(int number) {
    number = number;
    return number;
}
```

Lệnh tự gán này không làm thay đổi giá trị biến cục bộ. Nút AST `Assignment` có hai vế cùng identifier giúp tạo **ứng viên quy tắc**.

Tuy nhiên, so sánh **tên dưới dạng chuỗi** không phải luôn đủ. Xét constructor:

```java
final class Account {
    private String id;

    Account(String id) {
        id = id;          // Hai identifier cùng chỉ tham số id
    }
}
```

Đây là lỗi phổ biến do tham số **che tên** field; field `this.id` chưa được gán và vẫn giữ giá trị mặc định `null`. Sửa bằng:

```java
Account(String id) {
    this.id = id;
}
```

Để phân biệt `id` là tham số hay field, công cụ cần **symbol resolution**. Ngay cả một mẫu trông “chỉ cú pháp” cũng có thể cần thông tin ký hiệu để giải thích nguyên nhân và tạo quick fix an toàn.

## 4. Khi nào bắt buộc phải biết kiểu?

Java quyết định nhiều thao tác từ **kiểu tĩnh** tại thời điểm biên dịch:

- `+` có thể là cộng số hoặc nối chuỗi.
- `==` so giá trị số/boolean primitive, nhưng so **reference identity** khi toán hạng là tham chiếu.
- Một lời gọi trùng tên như `remove(1)` có thể chọn overload dựa trên kiểu đối số.
- Một tên `get`, `equals` hoặc `close` không tự xác định semantics nếu chưa biết lớp và chữ ký.
- Generic types, boxing/unboxing, varargs và method references ảnh hưởng phương thức được chọn.
- Tên field cùng chữ có thể thuộc hai symbol khác nhau, kể cả trong kế thừa hoặc shadowing.

**Type-aware rule** dùng kiểu đã được compiler/front-end tính, thường kèm **symbol binding** để xác định khai báo đích. “Biết kiểu” không chỉ là nhìn từ khóa `String` trong source: `var`, generic inference, cast, method return type và imported classes có thể làm kiểu không lộ trực tiếp trong văn bản.

### Ví dụ với `var`

```java
var name = new String("Ada");
var other = new String("Ada");

boolean same = name == other;
```

Không có chữ `String` ở dòng khai báo biến, nhưng compiler suy ra kiểu của cả `name` và `other` là `String`. Một rule tìm text `String a == String b` sẽ bỏ sót; một rule có semantic model vẫn nhận diện được hai toán hạng cùng kiểu `java.lang.String`.

## 5. Mẫu kinh điển: `==` trên `String`

```java
String first = new String("ok");
String second = new String("ok");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Với kiểu tham chiếu:
- `==` kiểm tra hai biểu thức có cùng **giá trị tham chiếu** hay không (kể cả trường hợp cả hai `null`).
- `String.equals(...)` so **nội dung chuỗi** theo hợp đồng của `String`.

Nếu bài toán nghiệp vụ là “hai chuỗi có cùng nội dung không?”, `==` thường là bug pattern đáng cảnh báo.

### Một quy tắc có nhận biết kiểu

Giả mã:

```text
visit(BinaryExpression node):
    if node.operator in {EQUALS, NOT_EQUALS}:
        leftType  := resolvedType(node.left)
        rightType := resolvedType(node.right)

        if isJavaLangString(leftType)
           and isJavaLangString(rightType)
           and not comparesToNull(node):
               report(
                   "String references are compared by identity; " +
                   "check whether content equality is intended"
               )
```

Ở đây `resolvedType` và `isJavaLangString` là thao tác **khái niệm**, không phải API chính xác của framework nào.

Rule trên có thể chọn khuyến nghị:

```java
String expected = "READY";
String actual = input();

boolean equalContent = expected.equals(actual); // An toàn nếu actual null
```

Nếu cả hai toán hạng có thể null và mục tiêu là **nội dung bằng nhau, kể cả cùng null**, có thể dùng:

```java
boolean equalContentOrBothNull =
        java.util.Objects.equals(first, second);
```

### Vì sao không báo mọi `==` trên tham chiếu?

- `name == null` là cách kiểm tra null hợp lệ; không thay bằng `name.equals(null)`.
- So sánh identity có thể là ý định: cache, intern pool, sentinel object hoặc kiểm tra cùng instance.
- Với `enum`, `==` thường đúng mục đích vì các hằng enum có danh tính duy nhất trong phạm vi lớp được nạp.
- Với hai kiểu primitive tương ứng, `==` kiểm tra giá trị primitive, không phải reference identity.
- String literal được Java intern có thể làm một số phép `==` cho kết quả `true`, nhưng điều đó **không** biến `==` thành phép so nội dung tổng quát.

Vì thế rule nên ghi **“có khả năng nhầm identity với content equality”**, không ghi **“mọi `==` trên String là lỗi đã chứng minh”**.

## 6. Mẫu cần phân giải overload: `List<Integer>.remove(1)`

Java có hai overload thường được dùng qua interface `List`:

```java
E remove(int index);
boolean remove(Object value);
```

Xét:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

numbers.remove(1);                   // Xóa phần tử tại chỉ số 1: giá trị 2
System.out.println(numbers);         // [1, 3]

numbers.remove(Integer.valueOf(1));  // Xóa phần tử có giá trị 1
System.out.println(numbers);         // [3]
```

Vì literal `1` có kiểu `int`, lời gọi `remove(1)` chọn overload `remove(int index)`. Trong khi đó `Integer.valueOf(1)` là đối tượng `Integer` và lời gọi `remove(Integer.valueOf(1))` chọn `remove(Object)` theo quy tắc giải overload của Java.

Đây là mẫu **dễ mắc lỗi nghiệp vụ**: người viết có thể tưởng đang xóa số 1, nhưng thật ra xóa **phần tử ở vị trí 1**.

### Vì sao rule cần kiểu và chữ ký?

Một AST thuần cú pháp chỉ thấy:

```text
MethodInvocation
  receiver: numbers
  methodName: remove
  argument: 1
```

Chỉ nhìn tên `remove` không thể biết phương thức được gọi thuộc `List`, một class tự định nghĩa hay một thư viện khác. Type/symbol resolver cung cấp thêm:

```text
Receiver static type: java.util.List<java.lang.Integer>
Argument type: int
Resolved declaration: java.util.List.remove(int)
Return type after generic substitution: java.lang.Integer
```

Một rule chuyên biệt có thể cảnh báo khi:
1. Receiver là `List<Integer>` (hoặc một trường hợp tương thích đủ rõ).
2. Lời gọi được phân giải đến `remove(int)`.
3. Mã có dấu hiệu người viết muốn xóa **giá trị** thay vì chỉ số, hoặc rule chỉ cảnh báo ở mức lưu ý.

**Không thể suy ý định tuyệt đối.** `numbers.remove(1)` hoàn toàn đúng nếu người viết thật sự muốn xóa phần tử thứ hai. Một thông báo tốt nêu rõ **overload nào được chọn** và cách gọi phương thức còn lại, thay vì khẳng định đây là bug chắc chắn.

### Generics và boxing khiến phân tích bằng regex dễ sai

```java
List<String> names = new ArrayList<>(List.of("A", "B"));
names.remove(1); // Xóa theo chỉ số 1; có thể hoàn toàn chủ ý
```

Mẫu `remove(1)` xuất hiện với cả `List<String>`. Nếu rule nhắm lỗi “tưởng `Integer` là giá trị cần xóa”, việc xác định **generic element type** giúp lọc đáng kể những cảnh báo không phù hợp.

Ở bytecode, generic type argument có thể bị **type erasure** và không nhất thiết còn đủ dưới dạng runtime type; analyzer đọc bytecode có thể dùng generic signature metadata khi có, nhưng không nên giả định nó luôn đầy đủ hoặc tin tuyệt đối trong mọi hoàn cảnh.

## 7. Cùng toán tử `+`, hai ý nghĩa khác nhau

```java
int a = 2;
int b = 3;
int numeric = a + b;             // 5

String left = "2";
String right = "3";
String combined = left + right; // "23"

String mixed = "Sum=" + a + b;  // "Sum=23"
String grouped = "Sum=" + (a + b); // "Sum=5"
```

Một rule muốn phát hiện **nối chuỗi bị nhầm với cộng số** phải biết:
- Kiểu các toán hạng và toán tử được compiler chọn.
- Cây kết hợp biểu thức theo thứ tự phép toán và ngoặc.
- Vị trí String conversion bắt đầu.
- Ý định của mã: đây có thể là format có chủ đích.

Không thể chỉ tìm `a + b` và kết luận có lỗi. AST cho phép phân biệt nhóm toán tử; semantic type cho biết phép toán ở từng node có kiểu `int` hay `String`.

Ví dụ `"Sum=" + a + b` được kết hợp từ trái sang phải, thành `("Sum=" + a) + b`; sau phép nối đầu tiên, phép toán tiếp theo tiếp tục nối chuỗi. Đây là vấn đề vừa có **cấu trúc cú pháp**, vừa có **ngữ nghĩa kiểu**.

### Kiểu số còn quyết định tràn và chia số nguyên

```java
int total = 5;
int count = 2;
double averageWrong = total / count;     // 2.0 (chia int trước khi gán)
double averageRight = (double) total / count; // 2.5
```

Kiểu vế nhận `double` không tự làm phép chia `int / int` thành phép chia thực. Muốn cảnh báo mất phần thập phân, analyzer phải biết kiểu từng toán hạng, phép chuyển kiểu và ngữ cảnh; tuy nhiên kết quả `2.0` có thể là điều lập trình viên mong muốn. **Cảnh báo nên mô tả phép chuyển kiểu thực tế**, thay vì suy ý định vô điều kiện.

## 8. Cùng tên `equals`, semantics còn tùy kiểu và hợp đồng

Không nên áp một quy tắc “dùng `equals` thay `==`” cho mọi đối tượng. Chẳng hạn `BigDecimal`:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));      // false: khác scale
System.out.println(x.compareTo(y) == 0); // true: cùng giá trị số
```

Đối với `BigDecimal`, `equals` xét cả giá trị và scale, còn `compareTo` so theo thứ tự giá trị số. Nếu nghiệp vụ cần so số học, `compareTo(...) == 0` có thể phù hợp; nếu scale có ý nghĩa, `equals` có thể đúng.

Một rule muốn cảnh báo `BigDecimal.equals` phải biết lời gọi thực sự nhận receiver `BigDecimal`, hiểu hợp đồng API và **không được** tự áp chung cho các class `equals` khác.

Ví dụ `Optional`:

```java
Optional<String> result = findUserName();
String name = result.get();
```

Nếu `result` là `Optional.empty()`, `get()` ném `NoSuchElementException`. Nhưng chỉ từ **kiểu `Optional<String>` và tên `get`**, chưa thể biết đường gọi có lỗi hay không; cần biết trạng thái runtime trừu tượng hoặc đường điều khiển.

```java
if (result.isPresent()) {
    String name = result.get(); // Trên đường này, Optional có giá trị
}
```

Nếu `result` vẫn là cùng object, không bị gán lại hay thay đổi theo mô hình, điều kiện `isPresent()` bảo vệ `get()`. Một rule chỉ dựa vào cú pháp “có `Optional.get()`” dễ báo thừa. Rule muốn phân loại **possible exception** chính xác hơn phải dùng **CFG/data-flow**.

## 9. Type-aware vẫn chưa đủ cho nullness

Công cụ biết receiver có kiểu `String` **không đồng nghĩa** biết nó khác `null`. Cả hai phương thức dưới đây đều gọi `String.length()`, nhưng đường đi khác nhau:

```java
static int unsafeLength(String value) {
    return value.length(); // Có nguy cơ NPE nếu caller truyền null
}

static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length(); // Không có NPE do receiver null
}
```

**Type-aware rule** có thể nhận ra `length()` thuộc `String`. Muốn quyết định nguy cơ NPE, analyzer cần thêm:
- Giá trị nullness ban đầu của tham số theo hợp đồng/annotation/caller.
- Điều kiện `value == null` và đường `return`.
- State ở đúng vị trí dereference.
- Các phép gán, alias hoặc side effect có thể thay giá trị trước lời gọi.

Một miền trừu tượng nullness đơn giản có `NULL`, `NON_NULL`, `MAYBE_NULL`. Trên đường đến `safeLength` gọi `length()`, sau guard, giá trị được lọc thành `NON_NULL`. Ngược lại, trong `unsafeLength`, nếu không có hợp đồng non-null, kết luận thường là **có thể null**.

Đây là ranh giới quan trọng của bài học: **mẫu cần thông tin kiểu** khác với **mẫu cần thông tin luồng dữ liệu**. Càng nhiều quan hệ chương trình cần để đưa ra kết luận, quy tắc càng vượt ra ngoài một pattern AST đơn giản.

## 10. Một tên phương thức chưa đủ để xác định hành vi

Xét hai phương thức cùng tên:

```java
final class Cache {
    void clear() {
        // Xóa cache nội bộ
    }
}

final class SecurityContext {
    void clear() {
        // Xóa trạng thái xác thực trong ví dụ này
    }
}
```

Với AST, cả hai lời gọi `cache.clear()` và `context.clear()` có `methodName == "clear"`. Nhưng rule quan tâm tới một API cụ thể phải dựa trên **declaring type** và chữ ký/overload tương ứng. Chỉ cảnh báo mọi `clear()` sẽ dẫn đến nhiều false positive.

### Phân giải overload và dispatch là hai vấn đề

Ở Java, compiler chọn **chữ ký overload** dựa trên kiểu tĩnh và các quy tắc áp dụng (widening, boxing/unboxing, varargs, generic inference). Nhưng với **phương thức instance có thể override**, implementation runtime còn phụ thuộc **kiểu động của receiver**.

```java
interface Processor {
    String process(String input);
}

final class TrimProcessor implements Processor {
    @Override
    public String process(String input) {
        return input.trim();
    }
}

static String run(Processor processor, String input) {
    return processor.process(input);
}
```

Với kiểu tĩnh `Processor`, symbol resolver nhận diện lời gọi thuộc hợp đồng `Processor.process(String)`. Nhưng biết implementation nào chạy ở runtime có thể cần **call-graph/points-to analysis**. Nếu `processor` có thể null hoặc `input` có thể null, muốn kiểm tra NPE còn phải xét nullness và đường đi.

Không nên nhầm:
- **Overload resolution**: chọn phương thức theo chữ ký tại compile time.
- **Virtual dispatch**: chọn implementation tương ứng kiểu động tại runtime.
- **Type inference**: suy kiểu của biểu thức trong hệ kiểu Java.
- **Value/data-flow analysis**: suy giá trị có thể có tại một điểm chương trình.

Một rule dùng thông tin kiểu có thể quyết định chính xác **API được tham chiếu**, nhưng không nhất thiết biết mọi hành vi bên trong lời gọi.

## 11. Shadowing, field hiding và qualified names

Mẫu text giống nhau có thể tương ứng **symbol khác nhau**:

```java
class Base {
    int count = 1;
}

class Derived extends Base {
    int count = 2;

    void printCounts() {
        System.out.println(this.count);  // Derived.count
        System.out.println(super.count); // Base.count
    }
}
```

`this.count` và `super.count` dùng tên `count` nhưng đọc **hai field khác nhau** trên cùng object khi lớp con che field lớp cha. Một analyzer chỉ dùng chuỗi `"count"` có thể gộp các field sai.

Tương tự, một biến cục bộ hoặc tham số có thể che field. Rule kiểm tra tự gán, field chưa được khởi tạo, hoặc lệnh ghi–đọc heap phải dùng **khai báo đã được phân giải**, không chỉ token name.

Với lời gọi như `System.out.println`, chỉ thấy văn bản `System` không đủ để khẳng định đó là `java.lang.System` nếu trong phạm vi có một class khác trùng tên. Một rule quan tâm đến console output nên kiểm tra **symbol owner thực** của lời gọi.

## 12. Từ mã nguồn sang bytecode: rule nào còn nhìn thấy?

Một số công cụ hoạt động trên **source AST**, một số đọc **bytecode** sau biên dịch, và một số kết hợp nhiều biểu diễn.

| Ví dụ | Ở mã nguồn | Ở bytecode | Điều cần chú ý |
| --- | --- | --- | --- |
| `if (enabled);` | AST biểu diễn then-statement rỗng | Có thể không còn dấu `;` như một thực thể cú pháp riêng | Rule thuần cú pháp thường phù hợp source |
| `a + b` | Biểu thức với kiểu và cấu trúc | Toán tử số thành instruction phù hợp; nối chuỗi có thể được hạ thành cơ chế runtime | Cần ánh xạ đúng biểu thức và loại toán tử |
| `String.equals` | Lời gọi có symbol resolution | Có lời gọi với method reference/chữ ký | Cần xác định owner và các đích thực thi liên quan |
| `List<Integer>.remove(1)` | Có thể dùng generic type argument và overload | Lời gọi đã chọn chữ ký; generic thông tin có thể bị erasure | Bytecode biết overload được gọi nhưng không luôn biết ý định/generic element |
| `obj.field` | Field access AST | `getfield`/`putfield` hoặc truy cập static tương ứng | Cần field identity và kiểu receiver |
| Null dereference | Có thể biểu diễn qua đường AST/CFG | Có thể xây CFG bytecode và theo dõi stack | Cần nullness và model exception, không chỉ một instruction |

Ví dụ, dấu `;` rỗng là **thực thể cú pháp**, có thể biến mất khi compiler tạo bytecode vì không có hiệu ứng runtime. Một analyzer chỉ nhìn bytecode khó tái tạo chính xác ý định source ban đầu trong trường hợp này.

Ngược lại, bytecode có thể cung cấp bằng chứng chắc về **phương thức overload đã được chọn** khi biên dịch, dù biểu diễn source `var` hoặc generic phức tạp. Nhưng mã được sinh, compiler transformation và tối ưu hóa có thể làm mối liên hệ với vị trí source phức tạp hơn. Cần có source mapping, debug information hoặc trình phân tích biết cả hai lớp biểu diễn nếu muốn báo lỗi tại dòng người viết có thể sửa.

## 13. Khi nào chuyển từ pattern sang CFG/data-flow?

Một quy tắc về cú pháp/kiểu thường có thể trả lời **“mẫu nào hiện diện?”**; một quy tắc hành vi phải trả lời **“mẫu ấy có thể dẫn tới điều gì trên đường chạy?”**.

Ví dụ bảo mật:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + raw + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Đọc kết quả
    }
}
```

Một rule chỉ tìm `executeQuery(...)` sẽ báo cả SQL **cố định** lẫn SQL ghép từ request. Biết `statement` là `java.sql.Statement` giúp nhận diện đúng API, nhưng **chưa đủ** để chứng minh đầu vào không tin cậy chảy tới sink.

Rule phân tích bảo mật cần:
1. **Source model:** dữ liệu `request.getParameter(...)` có thể do người dùng điều khiển.
2. **Taint propagation:** giá trị `raw` chảy qua biểu thức nối chuỗi vào `sql`.
3. **Sink model:** `Statement.executeQuery(String)` nhận cấu trúc SQL.
4. **Luồng điều khiển và gọi hàm:** đường source–sink có khả thi không?
5. **Sanitization/parameterization:** giá trị được truyền an toàn qua placeholder hay bị ghép vào cú pháp SQL?

Sửa khi `raw` là **tham số giá trị** của truy vấn:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, raw);
    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả
    }
}
```

Đây là ví dụ phân biệt **API call pattern** và **data-flow bug pattern**. Không phải mọi `executeQuery` đều là SQL injection, và không phải mọi đoạn nối chuỗi đều tạo lỗ hổng; phải đặt mẫu trong **ngữ cảnh dữ liệu và sink**.

### Tên kiểu không thay thế điều kiện đường đi

Một method `get(int index)` trên `List` có thể ném `IndexOutOfBoundsException`. Type-aware analyzer biết API và hợp đồng; muốn xác định khả năng lỗi phải biết `index` và `size()` tại điểm gọi. Điều đó cần **range analysis**, điều kiện nhánh hoặc một dạng diễn giải trừu tượng.

## 14. Rule pipeline: từ mã nguồn đến cảnh báo có thể hành động

Một pipeline khái niệm:

```mermaid
flowchart TD
    A[Java source / class files] --> B[Parse AST hoặc decode bytecode]
    B --> C[Resolve symbol, type và chữ ký]
    C --> D[Chọn mẫu ứng viên]
    D --> E{Cần phân tích sâu?}
    E -->|Không| F[Tạo phát hiện dựa trên cấu trúc]
    E -->|Có| G[CFG / data-flow / alias / model API]
    G --> H[Kiểm tra điều kiện và đường đi]
    H --> F
    F --> I[Lọc ngoại lệ và giảm trùng lặp]
    I --> J[Report: vị trí, nguyên nhân, bằng chứng, gợi ý]
```

Công cụ thực tế có thể dựng symbol table trước một số thao tác AST, phân tích CFG theo nhu cầu hoặc chia nhiều pass khác nhau. Sơ đồ chỉ nêu **mối phụ thuộc thông tin**.

### Bốn câu hỏi khi thiết kế rule

1. **Mẫu nào?** Nút AST, toán tử, lời gọi, kiểu hoặc quan hệ dữ liệu cần nhận diện.
2. **Vì sao đáng nghi?** Hành vi Java thực tế và lỗi lập trình thường gặp.
3. **Khi nào không báo?** Các trường hợp hợp lệ có ý nghĩa khác: kiểm tra `null`, so identity có chủ đích, guard đã chứng minh an toàn, API không liên quan.
4. **Bằng chứng và cách sửa?** Một cảnh báo phải đưa người đọc từ dòng mã đến **nguyên nhân**, không chỉ nói “bad style”.

Ví dụ tài liệu rule `JAVA_STRING_REFERENCE_COMPARE`, mã minh họa tự đặt:

```text
Title:
  Reference equality used between Strings

Match:
  Binary operation == or !=
  Both operands resolved as java.lang.String
  Exclude comparison against null
  Skip selected contexts when identity semantics are explicit

Report:
  Explain == compares references, not contents
  Show operands and source location

Suggested review:
  Use .equals / Objects.equals if content equality was intended
  Keep == if same-instance comparison is intentional

Limitations:
  Cannot infer programmer intent from this rule alone
```

Tên rule trên **chỉ là ví dụ trong bài**, không phải khẳng định đó là rule ID chính thức của một công cụ.

## 15. Thiết kế ca kiểm thử cho rule: positive, negative và borderline

Một rule cần test **nó báo ở đâu** và **nó không được báo ở đâu**. Với rule `String == String`:

| Trường hợp | Ví dụ | Kỳ vọng của rule minh họa | Lý do |
| --- | --- | --- | --- |
| **Positive** | `String a, b; boolean x = a == b;` | Có cảnh báo | Có thể nhầm reference/content equality |
| **Negative** | `boolean x = a == null;` | Không cảnh báo | So sánh null bằng `==` là đúng |
| **Negative** | `int a, b; boolean x = a == b;` | Không cảnh báo | So sánh giá trị primitive |
| **Negative** | `DayOfWeek a, b; boolean x = a == b;` | Không cảnh báo | Identity là cách so sánh enum phù hợp |
| **Borderline** | `String a = interned1, b = interned2; a == b` | Xét chính sách | So identity có thể là chủ đích |
| **Borderline** | `String a, b; a != b` | Thường cảnh báo cùng logic | Cũng là reference identity, không phải so nội dung |

**Positive test** xác nhận engine nhận ra đúng mẫu đã thiết kế. **Negative test** giúp tránh rule quá rộng. **Borderline test** ép người thiết kế quyết định giữa mức độ bao phủ và false positives.

### Test riêng cho phân giải kiểu

```java
var left = new String("A");
var right = new String("A");

boolean suspicious = left == right; // Kỳ vọng cảnh báo dù khai báo dùng var
```

Nếu rule chỉ tìm chữ `String` ở vị trí khai báo, test này sẽ lộ ra việc thiếu type resolution.

### Test riêng cho symbol binding

```java
final class User {
    String name;

    User(String name) {
        name = name;        // Kỳ vọng rule self-assignment nhận đúng tham số
    }
}
```

Một rule tốt có thể gợi ý `this.name = name` **chỉ khi ngữ cảnh chứng minh có field phù hợp**, không tự sửa bất cứ `x = x` nào thành `this.x = x`.

### Test sửa lỗi có làm đổi hành vi?

Quick fix là phép biến đổi mã nguồn. Nó cần tiêu chí chặt hơn phát hiện:
- Chỉ sửa khi ngữ nghĩa thay thế đúng mục tiêu.
- Giữ đúng thứ tự đánh giá và side effect của hai toán hạng.
- Xem nullness: `a.equals(b)` có thể NPE nếu `a` null.
- Kiểm tra import, generic, overload và biên dịch sau sửa.
- Không đổi so sánh identity vốn có chủ đích.

Ví dụ, với `String a, b` có thể null, đổi `a == b` thành `a.equals(b)` **không bảo toàn hành vi** khi `a == null`. Nếu muốn so nội dung và coi hai giá trị cùng null là bằng nhau, `Objects.equals(a,b)` thường thích hợp hơn. Nhưng đó cũng là **thay đổi semantics identity thành content**, nên không nên áp tự động khi chưa có căn cứ về ý định.

## 16. Những nguồn false positive phổ biến

| Nguồn | Ví dụ | Cách triage |
| --- | --- | --- |
| **Rule cú pháp quá rộng** | Mọi `catch` rỗng bị coi là bug | Xem loại exception, hợp đồng và chủ ý bỏ qua |
| **Không phân giải đúng kiểu** | Coi mọi `remove(1)` là xoá một `Integer` theo index có lỗi | Xem receiver, generic type và overload thực |
| **Không phân biệt identity với equality có chủ đích** | `String == String` để kiểm tra pooling | Xem contract, comment và tính đúng đắn |
| **Thiếu CFG/path information** | Báo NPE sau `if (x == null) return;` | Lần theo nhánh và biến có bị gán lại không |
| **Mô hình alias/heap quá thô** | Gộp trạng thái của hai field khác nhau | Kiểm tra đường ghi/đọc và đối tượng trỏ tới |
| **Thiếu library/framework model** | Cho rằng API nullable dù contract bảo đảm non-null | Kiểm tra phiên bản, annotation và đường gọi |
| **Sinh mã hoặc biến đổi bytecode** | Report trên mã generated khó sửa trực tiếp | Xem nguồn sinh và cấu hình analyzer |

Công cụ có thể phát ra cảnh báo **đúng với mô hình thô nhưng không xảy ra trong chương trình**. Khi đó gọi là false positive trong phạm vi ứng dụng đã xác minh. Ngược lại, một rule quá hẹp có thể bỏ sót lỗi: regex không thấy `var`, analyzer không mô hình callback framework hoặc rule chỉ xem một loại lời gọi mà bỏ overload khác.

**Không đồng nhất “không có cảnh báo” với “chứng minh an toàn”.** Phạm vi kiểm tra, bộ rule được bật và độ sâu phân tích đều giới hạn kết quả.

## 17. Ưu tiên cảnh báo: độ nghiêm trọng khác độ tin cậy

Một thông báo “có thể gặp SQL injection” và “câu `if` có thân rỗng” có thể có **mức độ tác động** và **độ chắc chắn** khác nhau.

- **Severity / impact:** nếu vấn đề thực sự xảy ra, ảnh hưởng tới tính đúng, dữ liệu, bảo mật hoặc hệ thống đến đâu?
- **Confidence:** bằng chứng rule có đủ mạnh để tin rằng mẫu là lỗi thật không?
- **Reachability:** điểm mã bị báo có được thực thi từ những entrypoint liên quan không?
- **Actionability:** người viết có biết cần đổi gì và kiểm chứng thế nào không?
- **Cost:** chi phí sửa hoặc kiểm tra, rủi ro sửa làm thay đổi hành vi.

Ví dụ `if (authorized);` thường có **bằng chứng cú pháp rõ ràng** về thân rỗng; nhưng để kết luận đó là một bug nghiệp vụ cần biết ý định. Một cảnh báo SQL injection có mức ảnh hưởng bảo mật cao, nhưng nếu chỉ được sinh từ mẫu `executeQuery` mà không thấy source–sink, **độ tin cậy về lỗ hổng cụ thể có thể thấp**.

Tốt nhất, thông báo cần tách:

```text
Rule: Empty body after if
Location: Payment.java:42
Observed syntax: IfStatement then = EmptyStatement
Possible consequence: following block executes unconditionally
Action: inspect/modify the if body if this was unintentional
Confidence: high about syntax; not a proof of programmer intent
```

Dòng vị trí và tên file **là ví dụ minh họa**, không phải phát hiện thật của một dự án được quét.

## 18. Đưa rule vào IDE, build và CI Java

Các công cụ như PMD, Error Prone, SpotBugs và các bộ phân tích mã nguồn/bytecode chuyên biệt có phạm vi và thiết kế rule khác nhau. Không nên mặc định tất cả đều dùng cùng AST, đều hiểu đầy đủ generic/flow sensitivity hoặc đều có khả năng sinh quick fix an toàn.

**Trong IDE**, ưu tiên các rule:
- Đưa ra cảnh báo nhanh trên file đang sửa.
- Có độ tin cậy đủ cao cho lỗi rõ ràng như `if` rỗng hoặc import/symbol bất thường.
- Giải thích nhanh ngữ nghĩa Java, cung cấp jump-to-definition để kiểm tra kiểu/overload.
- Chỉ tự sửa những trường hợp không làm đổi hành vi ngoài ý định.

**Trong build**, ưu tiên tính nhất quán:
- Dùng một tập rule và phiên bản analyzer được kiểm soát.
- Chạy sau khi dependency, annotation processor và generated source được xử lý phù hợp với tool.
- Định nghĩa mức độ cảnh báo gây fail build; không mặc định mọi gợi ý style phải chặn build.
- Lưu rõ Java source level, classpath và các cấu hình type resolution. Phân tích thiếu dependency có thể nhận dạng sai symbol hoặc bỏ qua rule.

**Trong CI**, ưu tiên tính khả thi khi áp dụng:
- Báo lỗi mới trên phần thay đổi, có baseline hợp lý cho backlog cũ.
- Giữ kết quả và metadata để người review truy vết (vị trí, ID rule, severity, message, phiên bản).
- Phân loại true positive, false positive có bằng chứng và chưa đủ thông tin.
- Đo tác động thay đổi rule/config: bao nhiêu cảnh báo mới, số vấn đề được xác nhận, số suppression.
- Dùng unit/integration test hoặc fuzzing cho những cảnh báo **phụ thuộc hành vi runtime**.

### Một quy trình triage 7 bước

1. **Đọc câu hỏi của rule.** Rule đang phát hiện cú pháp lạ hay kết luận khả năng lỗi runtime?
2. **Xác minh node và symbol.** Toán tử, kiểu tĩnh, phương thức overload hoặc field nào đã được chọn?
3. **Đọc CFG/đường dữ liệu nếu cần.** Có guard, return, exception, alias hoặc điều kiện đường đi loại trừ lỗi không?
4. **Đối chiếu contract.** Đây là so identity có chủ đích, một overload hợp lệ, hay truy cập API trái hợp đồng?
5. **Tạo ví dụ nhỏ hoặc test biên.** Xác minh semantics Java tại trường hợp được cảnh báo.
6. **Chọn hành động.** Sửa lỗi, nâng độ chính xác rule/model, điều chỉnh mức ưu tiên, hoặc suppress cục bộ nếu có lý do.
7. **Lưu quyết định.** Ghi rule ID, lý do, bản build và ca kiểm thử hồi quy nếu đã sửa bug.

Cách làm này vừa tránh sửa code vì một lời nhắc thiếu căn cứ, vừa không bỏ qua một cảnh báo bảo mật có đường chạy khả thi.

## 19. Tự kiểm tra: từ hình dạng mã đến ngữ nghĩa

**Bài 1 — Cú pháp hay kiểu?**

```java
void run(boolean ready) {
    if (ready);
    {
        System.out.println("Started");
    }
}
```

Công cụ cần tối thiểu thông tin gì để phát hiện mẫu? Nếu `ready == false`, chuỗi nào được in? Cách sửa nếu muốn điều kiện bao lấy việc in?

**Bài 2 — Vì sao không dùng regex đơn giản?**

```java
String help = "if (valid);";
// if (valid);
```

Tại sao tìm text `if (valid);` không đủ để xác định một `IfStatement`?

**Bài 3 — Phép so sánh `String`**

```java
String x = new String("A");
String y = new String("A");
boolean same = x == y;
```

Giá trị `same` là gì? Nếu muốn so nội dung, dùng cách nào? Nêu một trường hợp `==` trên String có thể là chủ ý.

**Bài 4 — Overload của `List`**

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));
values.remove(1);
```

Danh sách còn những phần tử nào? Nếu muốn xóa **giá trị Integer 10**, viết lời gọi nào?

**Bài 5 — Kiểu của phép toán**

```java
int a = 5;
int b = 2;
double x = a / b;
double y = (double) a / b;
```

`x` và `y` lần lượt là bao nhiêu? Vì sao kiểu của biến nhận không tự quyết định phép chia?

**Bài 6 — Cần thông tin luồng dữ liệu**

```java
static int measure(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Một rule chỉ nhìn kiểu `String` và lời gọi `length()` có thể kết luận NPE tại lời gọi không? Cần thêm thông tin gì?

**Bài 7 — AST và symbol**

```java
final class Profile {
    private String name;

    Profile(String name) {
        name = name;
    }
}
```

Vấn đề chính là gì? Vì sao symbol resolution hữu ích hơn so sánh tên identifier?

**Bài 8 — Security pattern**

Một rule thấy `Statement.executeQuery(...)` trong mã. Có thể kết luận SQL injection chưa? Hãy kể ít nhất ba loại thông tin còn thiếu để phân biệt SQL cố định với SQL ghép input không tin cậy.

**Bài 9 — Test rule**

Bạn phát triển rule cảnh báo `String == String`. Hãy nêu hai test **không được báo** và một test **nên báo**. Khi nào cần giữ cảnh báo ở mức gợi ý thay vì build blocker?

### Gợi ý đáp án

1. Cần AST nhận `IfStatement` với `EmptyStatement` làm then-body. Dù `ready == false`, vẫn in `"Started"`. Nếu muốn có điều kiện, bỏ dấu `;` và đưa lệnh in vào khối của `if`.
2. Text có thể nằm trong string/comment, không phải cấu trúc lệnh. Parser/AST tách đúng token thuộc chương trình.
3. `same == false`, vì hai lần `new String` tạo hai object riêng. So nội dung dùng `x.equals(y)` hoặc `Objects.equals(x,y)` tùy nullness. `==` có thể đúng khi chủ ý kiểm tra **cùng instance**.
4. Còn `[10, 30]` vì `remove(int)` xóa theo chỉ số 1. Muốn xóa giá trị 10, dùng `values.remove(Integer.valueOf(10))`.
5. `x == 2.0`; `y == 2.5`. `a / b` dùng phép chia `int` rồi mới chuyển kết quả sang `double`; cast ở toán hạng làm phép chia thành dạng thực.
6. Không. Phải phân tích CFG, nhánh `value == null` trả về và điều kiện còn lại `value != null`. Khi không có phép gán hoặc tác động khác, receiver ở lời gọi là non-null.
7. Hai identifier `name` trong `name = name` cùng chỉ tham số constructor; field `this.name` chưa được gán. Symbol resolution xác định đúng binding và giúp đề nghị `this.name = name`.
8. Chưa. Cần nguồn dữ liệu, quá trình truyền input qua biểu thức và lời gọi, loại sink/API, điều kiện đường đi, cách parameterize/sanitize phù hợp và khả năng tới được.
9. Không báo `a == null` và `intA == intB`. Nên báo `String a, b; a == b` dưới dạng khả năng nhầm content với identity. Giữ ở mức gợi ý khi code có thể chủ động so identity và rule chưa xác minh ý định nghiệp vụ.

**Ghi nhớ:** Một **mẫu cú pháp đáng ngờ** thường được nhận diện bằng AST, nhưng một **mẫu cần thông tin kiểu** phải biết kiểu biểu thức, symbol và chữ ký phương thức được chọn. Muốn kết luận **lỗi có thể xảy ra ở runtime**, đôi khi phải đi xa hơn đến CFG, data-flow, alias và hợp đồng API. Quy tắc chất lượng cao không chỉ tìm một hình dạng mã: nó phải giải thích **vì sao hình dạng đó có thể nguy hiểm, khi nào hoàn toàn hợp lệ, và bằng chứng nào hỗ trợ cách sửa**. Đó là nền tảng để dùng phân tích tĩnh Java trong IDE, build và CI mà không đánh đồng một cảnh báo với một bug đã được xác nhận.
