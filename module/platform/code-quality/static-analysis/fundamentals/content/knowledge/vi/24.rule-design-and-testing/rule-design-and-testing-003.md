# Chọn văn bản, AST, kiểu, CFG hay luồng dữ liệu đủ để kiểm tra

## 1. Một rule tốt bắt đầu bằng câu hỏi đúng

Khi xây dựng một quy tắc phân tích tĩnh cho Java, lựa chọn đầu tiên không phải là viết regex, duyệt AST hay chạy solver. Cần xác định **điều gì phải được phát hiện**, **bằng chứng nào đủ để kết luận**, và **những trường hợp nào không được báo nhầm**. Một rule kiểm tra lệnh gọi API bị cấm có thể chỉ cần phân giải tên method; rule phát hiện dereference `null` cần hiểu luồng điều khiển và trạng thái dữ liệu; rule tìm SQL injection thường cần theo dấu dữ liệu từ source đến sink qua nhiều method.

Chọn tầng biểu diễn quá yếu có thể tạo **false positive** và **false negative**. Chọn tầng quá mạnh làm tăng chi phí, độ phức tạp triển khai và nguy cơ rule khó bảo trì. Mục tiêu là **tầng đơn giản nhất vẫn đủ chứng minh thuộc tính mà rule cam kết**, có nêu rõ giả định và giới hạn.

Bài **Chọn văn bản, AST, kiểu, CFG hay luồng dữ liệu đủ để kiểm tra** thuộc chương **Thiết kế và kiểm thử luật** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài kết nối cách biểu diễn source/bytecode Java với **lexical analysis, AST, symbol/type resolution, control-flow graph (CFG), data flow, taint analysis, abstract interpretation và phân tích liên thủ tục**; đồng thời chỉ ra cách thiết kế test để rule có thể tin cậy khi chạy trong IDE, build và CI.

Sau bài này, bạn có thể:

- Phát biểu rule thành một **hợp đồng kiểm tra** có phạm vi, điều kiện, kết quả và giả định.
- Chọn đúng giữa **văn bản/token, AST, symbol/type, CFG, data flow nội phương thức và data flow liên phương thức**.
- Giải thích tại sao tên method giống nhau chưa đủ để nhận diện API, một nhánh có cú pháp không đồng nghĩa có thể chạy, và một source chưa chắc truyền tới sink.
- Xây ví dụ Java để thấy chi phí và lợi ích khi nâng tầng biểu diễn.
- Thiết kế positive/negative/boundary tests, đánh giá FP/FN và kiểm soát hiệu năng của rule.

> **Nguyên tắc thiết kế:** không có một tầng biểu diễn tốt nhất cho mọi rule. Chỉ chọn tầng đủ cho thuộc tính cần kiểm tra; nếu phải dùng giả định hoặc mô hình xấp xỉ, hãy làm rõ điều đó trong diagnostic và test.

## 2. Trước khi chọn kỹ thuật, định nghĩa thuộc tính cần kiểm tra

Một rule nên có mô tả ngắn, có thể kiểm chứng, thay vì một ý tưởng mơ hồ như “tìm code nguy hiểm”. Hãy trả lời các câu hỏi:

| Thành phần | Câu hỏi | Ví dụ rule SQL injection |
| --- | --- | --- |
| **Property** | Điều gì được xem là vi phạm? | Dữ liệu không tin cậy ảnh hưởng cú pháp SQL ở API thực thi. |
| **Scope** | Đơn vị nào được xét? | Method, module, project, entry points được cấu hình. |
| **Trigger** | Bằng chứng ban đầu nào kích hoạt rule? | Lời gọi JDBC nhận SQL text. |
| **Context** | Cần hiểu gì để kết luận? | Source, propagation, sanitizer, path và sink. |
| **Exclusions** | Trường hợp nào không thuộc rule? | Giá trị chỉ đi vào placeholder của `PreparedStatement`. |
| **Diagnostic** | Người đọc cần biết gì? | Source, đường truyền, sink, giả định và cách khắc phục. |
| **Limitations** | Trường hợp nào chưa được mô hình hóa? | Reflection target chưa phân giải, native code, plugin ngoài scope. |

### 2.1. Định nghĩa rule bằng một câu có điều kiện

Ví dụ:

> Báo khi một giá trị từ source được coi là không tin cậy có thể truyền tới tham số SQL-text của sink trên một đường khả thi mà không có biện pháp parameterization/validation phù hợp với ngữ cảnh SQL.

Câu này chỉ rõ **source, propagation, sink, path feasibility và sanitizer semantics**. Nó không thể được triển khai đúng bằng cách tìm chuỗi `executeQuery` đơn lẻ, bởi method có thể nhận SQL hằng, dữ liệu đã được parameterize hoặc code không reachable.

Một ví dụ rule đơn giản hơn:

> Báo khi code ứng dụng gọi `Thread.sleep(long)` trong method được đánh dấu là request handler đồng bộ, theo policy của dự án.

Rule này có thể chỉ cần **type/symbol resolution** để xác nhận method thực sự là API `java.lang.Thread.sleep(long)`; nó không cần data-flow toàn chương trình nếu policy chỉ kiểm tra sự hiện diện của lời gọi trong method có annotation/entry-point đã được xác định.

### 2.2. Phân biệt rule kiểm tra pattern với rule chứng minh thuộc tính

- **Pattern rule:** phát hiện cấu trúc đáng chú ý, ví dụ gọi API cũ hoặc dùng `==` để so sánh hai `String`.
- **Property rule:** suy luận một thuộc tính có thể vi phạm, ví dụ receiver có thể `null` tại dereference hoặc taint có thể tới SQL sink.
- **Policy rule:** kiểm tra điều kiện tổ chức quy định, ví dụ package mới không được phụ thuộc module nội bộ bị cấm.

Một pattern rule có thể đúng theo định nghĩa dù không phải bug trong mọi ngữ cảnh. Hãy ghi rõ rule đang báo **pattern cần review**, **vi phạm hợp đồng**, hay **nguy cơ runtime**. Severity và lời khuyên sửa cần phù hợp với loại kết luận.

## 3. Bản đồ các tầng biểu diễn

```mermaid
flowchart TD
    A["Source text / classfile"] --> B["Text và lexical tokens"]
    B --> C["AST: cấu trúc cú pháp"]
    C --> D["Symbols và types: binding, overload, API"]
    D --> E["CFG: nhánh, vòng lặp, exceptional edges"]
    E --> F["Data flow / abstract states"]
    F --> G["Interprocedural flow / call graph / summaries"]
    G --> H["Rule conclusion + diagnostic + confidence"]
    B -. "rule token đơn giản" .-> H
    C -. "rule cấu trúc" .-> H
    D -. "rule API/kiểu" .-> H
    E -. "rule reachability/path" .-> H
    F -. "rule nullness/taint" .-> H
```

Các tầng này không phải một pipeline cứng buộc mọi rule đi hết từ trên xuống. Một rule văn bản có thể kết thúc ở tầng token; một rule AST có thể không cần CFG; một rule bytecode có thể dùng call graph và summaries mà không có source AST.

| Tầng | Thông tin có được | Ví dụ câu hỏi phù hợp |
| --- | --- | --- |
| **Text** | Ký tự, dòng, vị trí, pattern. | Có chứa directive hoặc marker bị cấm không? |
| **Tokens** | Keyword, identifier, literal, operator. | Có token `==` trong một biểu thức không? |
| **AST** | Cấu trúc expression, statement, declaration. | `==` đang so sánh hai biểu thức trong điều kiện nào? |
| **Symbols/types** | Binding, overload, kiểu tĩnh, subtype, API. | Lời gọi có thật sự là `Thread.sleep` hay method tự định nghĩa? |
| **CFG** | Các cạnh điều khiển, branch, loop, exception. | Statement có reachable? Guard có bảo vệ dereference? |
| **Data flow** | Giá trị/taint/nullness lan truyền giữa statement. | Dữ liệu nào có thể tới lời gọi này? |
| **Interprocedural analysis** | Quan hệ caller/callee, heap và summaries. | Input từ controller có tới sink trong repository? |
| **Semantic/constraint reasoning** | Path conditions, invariants, solver facts. | Hai điều kiện có mâu thuẫn? Có witness gây lỗi không? |

### 3.1. Càng lên tầng cao không có nghĩa mọi kết luận càng chính xác

AST có thể hiểu cấu trúc nhưng không biết overload nếu thiếu symbol solver. CFG có thể dựng nhánh nhưng không biết giá trị đầu vào. Data flow có thể theo dõi taint nhưng dùng sanitizer model sai. Interprocedural analysis có thể thêm target giả nếu call graph quá rộng. **Độ chính xác phụ thuộc chất lượng mô hình và giả định**, không chỉ độ phức tạp tầng biểu diễn.

### 3.2. Một rule có thể kết hợp nhiều tầng

Rule phát hiện `String` so sánh bằng `==` thường cần:

1. AST để nhận diện binary equality expression.
2. Symbol/type resolution để xác định hai toán hạng có kiểu tham chiếu `String` (hoặc subtype/kiểu tương thích theo policy).
3. Có thể thêm data-flow/constant reasoning nếu muốn phân biệt trường hợp cụ thể hoặc hỗ trợ autofix an toàn.

Không cần full call graph chỉ để phát hiện pattern ấy. Ngược lại, rule taint có thể dùng AST/type để xác định JDBC sink, rồi CFG/data flow để chứng minh đường truyền.

## 4. Tầng văn bản và token: nhanh, nhưng chỉ phù hợp pattern hẹp

### 4.1. Khi nào text search là đủ?

Nếu policy kiểm tra một **marker văn bản** trong file cấu hình hoặc cấm một directive được quy định theo đúng chuỗi, text search có thể đủ. Ví dụ tìm `TODO(SECURITY):` trong source để tạo danh sách việc cần xử lý. Đây không phải suy luận ngữ nghĩa Java; mục tiêu chính là tìm chuỗi.

```java
// TODO(SECURITY): xác nhận chính sách trước khi release.
static void load() { }
```

Rule tìm marker không cần hiểu AST, kiểu hay CFG. Nhưng nếu mục tiêu là tìm **lời gọi API nguy hiểm**, regex trên source dễ sai vì tên có thể xuất hiện trong comment, string literal, import alias hoặc method tự định nghĩa.

### 4.2. False positive của regex API

```java
class Example {
    // Không có lời gọi Thread.sleep ở đây.
    String note = "Thread.sleep(1000)";

    void sleep() {
        my.package.Thread.sleep(1000);
    }
}
```

Một regex tìm `Thread.sleep(` có thể báo cả comment/string hoặc lời gọi tới class tự định nghĩa. Nếu rule cam kết phát hiện **API JDK thực**, text matching không đủ.

### 4.3. Token tốt hơn text nhưng vẫn thiếu binding

Lexer bỏ qua khoảng trắng/comment theo quy tắc, phân biệt keyword, identifier, literal và operator. Điều này giúp tránh match text trong comment/string. Tuy nhiên token `sleep`, dấu chấm và dấu ngoặc không cho biết **class nào định nghĩa method**; `Thread.sleep` có thể không phải `java.lang.Thread.sleep` nếu symbol resolution không được thực hiện.

### 4.4. Chi phí và giới hạn

| Điểm mạnh | Giới hạn |
| --- | --- |
| Rất nhanh, triển khai đơn giản. | Không hiểu binding, type, control flow hoặc taint. |
| Dùng được cho nhiều file text và config. | Dễ báo trong comment/string hoặc miss cách viết tương đương. |
| Hữu ích cho policy marker và migration checklist. | Không nên tuyên bố đã phát hiện bug runtime dựa trên chuỗi đơn thuần. |

**Quyết định:** chọn text/token khi rule được định nghĩa đúng bằng sự hiện diện của pattern. Nếu phải trả lời “đây có phải method API đó không?” hoặc “đoạn này có thực thi không?”, hãy nâng lên AST/type/CFG tương ứng.


## 5. AST: chọn khi cấu trúc cú pháp quan trọng

**Abstract Syntax Tree (AST)** biểu diễn source thành các node theo cấu trúc ngôn ngữ: class, method, call, assignment, conditional, loop, lambda, annotation, expression. AST cho phép rule phân biệt **một lời gọi method thực sự** với chuỗi ký tự trong comment/string; nó cũng cho biết biểu thức nằm trong return, điều kiện, assignment hoặc argument nào.

### 5.1. Ví dụ: tìm lời gọi `System.exit`

```java
class Shutdown {
    void stopProcess() {
        System.exit(1);
    }

    String documentation() {
        return "Do not call System.exit in a library";
    }
}
```

Rule AST có thể tìm **method invocation expression** thay vì tìm chuỗi `System.exit`. Điều đó loại được false positive từ string literal. Nhưng nếu AST chỉ so tên qualifier và method (`System.exit`), vẫn có thể chưa biết đó có phải `java.lang.System.exit(int)` hay một class `System` tự định nghĩa trong package hiện tại.

### 5.2. Node AST cần đủ ngữ cảnh

Khi rule tìm `==` với `String`, không nên chỉ match node `BinaryExpression(==)`. Cần đọc hai operand, parent context, loại expression, có phải `==` so primitive sau unboxing không, và vị trí node. AST có thể giúp phát hiện:

```java
String a = "x";
String b = new String("x");
boolean same = a == b;       // So sánh identity, thường không phải so nội dung.

int left = 1;
int right = 1;
boolean equal = left == right; // So sánh giá trị primitive.
```

Hai expression có cùng token `==` nhưng một rule cần cảnh báo **chỉ trường hợp tham chiếu `String`**, không phải mọi equality operator.

### 5.3. AST không tự hiểu ngữ nghĩa runtime

AST có thể thấy `if (x != null)`, nhưng để biết một dereference ở dòng sau có được bảo vệ hay không, cần biết **đường điều khiển và trạng thái x**. AST có thể thấy `repository.save(x)`, nhưng để biết dữ liệu `x` có tới SQL sink không, cần theo dõi data flow. AST là nền tảng tốt để xác định **cấu trúc**, không thay thế CFG/data-flow.

### 5.4. AST phù hợp với những rule nào?

- Cấm construct cú pháp, ví dụ `synchronized` trong một loại class.
- Tìm `catch (Exception)` quá rộng hoặc empty catch block.
- Tìm `new String(...)` với mục tiêu style/performance.
- Tìm `==`/`!=` trên expression có kiểu tham chiếu cụ thể (khi có type info).
- Kiểm tra annotation hoặc modifier trên method/class.
- Xác định lời gọi API nằm trong một annotation/statement/argument structure cụ thể.

### 5.5. Cân nhắc syntax version và parser errors

Nếu project dùng language level mới hơn parser, AST có thể không dựng được đầy đủ cho `record`, pattern matching, switch expression, text blocks hoặc construct mới. Một rule báo **0 findings** sau khi parser bỏ qua file không phải kết quả an toàn. Cần giữ trạng thái `parse error`/`unsupported syntax` và kiểm thử positive fixture ở đúng source level.

## 6. Symbol và type resolution: khi tên gọi chưa đủ để xác định API

Nhiều rule tưởng như chỉ cần AST nhưng thực chất cần **symbol resolution**: xác định identifier/method/field đang tham chiếu declaration nào; **type resolution**: biết kiểu tĩnh của receiver, argument và return. Đây là bước phân biệt một lời gọi cùng tên với một API cụ thể.

### 6.1. Hai method cùng tên nhưng khác owner

```java
class AppThread {
    static void sleep(long millis) {
        System.out.println("application sleep: " + millis);
    }
}

class Worker {
    void pause() throws InterruptedException {
        AppThread.sleep(100);
        Thread.sleep(100);
    }
}
```

Rule cấm `java.lang.Thread.sleep(long)` không được báo `AppThread.sleep(100)`. AST xác nhận có method invocation, nhưng cần **resolved owner + descriptor** để phân biệt hai method. Nếu chỉ match tên `sleep`, false positive là dễ xảy ra.

### 6.2. Overload resolution thay đổi ý nghĩa

```java
class Converter {
    String convert(Object value) { return "object"; }
    String convert(String value) { return "text"; }
}

static String run(Converter converter, String value) {
    return converter.convert(value);
}
```

Với kiểu tĩnh `String`, Java chọn overload `convert(String)`. Một rule cần phát hiện việc gọi `convert(Object)` sẽ không thể dựa trên tên method; phải biết **compile-time binding** sau overload resolution. Generics, type erasure, bridge methods, varargs, autoboxing và inheritance có thể làm binding phức tạp hơn.

### 6.3. Type-based policy và subtype

Nếu policy cấm `java.sql.Statement.executeQuery(String)`, cần quyết định rule có bao gồm:

- Method được khai báo trực tiếp trên `Statement`.
- Implementation class triển khai interface đó.
- Wrapper/proxy có API khác nhưng chuyển tiếp xuống `Statement`.
- Method có cùng tên/descriptor trên một interface tự định nghĩa.

Đây là quyết định về **API identity và semantic sink model**. Rule đơn giản có thể match đúng symbol `Statement.executeQuery(String)`; rule security cần theo tiếp **propagation qua wrapper/proxy** nếu muốn nhận diện call gián tiếp.

### 6.4. Kiểu tĩnh và kiểu runtime không giống nhau

```java
interface Source { String read(); }

class SafeSource implements Source {
    public String read() { return "ok"; }
}

class NullableSource implements Source {
    public String read() { return null; }
}

static int size(Source source) {
    return source.read().length();
}
```

Tại call site, kiểu tĩnh là `Source`; runtime object có thể là một trong nhiều implementation. Type resolution cho biết method interface được gọi, nhưng để kết luận nullness cần biết **target set và return contracts** của các implementation có thể chạy. Không được coi `Source.read()` NonNull chỉ vì một implementation trả chuỗi hằng.

### 6.5. Khi nào type resolution đủ?

| Rule | Type/symbol đủ? | Vì sao |
| --- | --- | --- |
| Cấm lời gọi `System.exit(int)` | Thường đủ để nhận diện API; có thể cần scope/entry point cho policy. | Thuộc tính là lời gọi API cụ thể. |
| Cấm `==` trên hai `String` | Thường đủ cho rule pattern/type. | Không cần suy luồng dữ liệu toàn method. |
| Phát hiện method trả `null` có thể được dereference | Chưa đủ. | Cần return summary và caller/data flow. |
| Phát hiện HTTP input tới JDBC sink | Chưa đủ. | Cần source/propagation/path/sink. |
| Cấm dependency từ module A sang B | Có thể cần module/dependency graph hơn AST đơn lẻ. | Quan hệ nằm giữa compilation units. |

## 7. CFG: chọn khi reachability và nhánh điều khiển quyết định kết luận

**Control-Flow Graph (CFG)** biểu diễn các basic blocks và cạnh chuyển điều khiển. CFG cần thiết khi rule phải biết statement **có thể được thực thi**, guard có bảo vệ một thao tác, hoặc một path condition có thể xảy ra hay không.

### 7.1. Cú pháp có mặt không có nghĩa đường chạy khả thi

```java
static void unreachable() {
    if (false) {
        dangerousOperation();
    }
}
```

AST chắc chắn tìm thấy call expression `dangerousOperation()`. Nhưng nếu rule chỉ muốn báo **lời gọi có thể được thực thi**, CFG/constant propagation có thể chứng minh nhánh không reachable. Một rule kiểm tra “không được phép có tên API này trong source” có thể vẫn báo dù unreachable — vì policy của nó là **cấm sự xuất hiện**, không phải runtime reachability. Cần xác định property trước khi chọn CFG.

### 7.2. Guard null là quan hệ trên đường đi

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}

static int unsafeLength(String value) {
    if (value == null) {
        System.out.println("missing");
    }
    return value.length();
}
```

Hai method đều có `if (value == null)`, nhưng method thứ hai **không rời khỏi đường null**. Rule dựa trên việc “có một guard null trong method” sẽ sai. CFG cho thấy `safeLength` chỉ tới dereference qua nhánh `value != null`, còn `unsafeLength` có đường từ nhánh null đến dereference.

### 7.3. Path condition và tính khả thi

```java
static int impossible(int x) {
    if (x > 0) {
        if (x < 0) {
            return 1 / x;
        }
    }
    return 0;
}
```

Đường đến phép chia có điều kiện `x > 0 ∧ x < 0`, mâu thuẫn với cùng một biến `int` không bị gán lại. CFG cho thấy tồn tại một đường cấu trúc, nhưng **path feasibility** cần thêm suy luận điều kiện/constant domain để kết luận đường ấy `UNSAT`.

### 7.4. Exceptional control flow cũng là CFG

```java
static String load(String key) {
    try {
        return key.trim();
    } catch (RuntimeException ex) {
        return "fallback";
    }
}
```

Nếu `key == null`, `trim()` ném NPE; nhánh `catch` xử lý và method trả `"fallback"`. Rule kiểm tra “có NPE xảy ra” khác rule kiểm tra “NPE thoát khỏi API và làm caller thất bại”. CFG chỉ có normal edges mà bỏ exceptional edges có thể phân tích sai contract. **Điều kiện bắt ngoại lệ và đường thoát** phải phù hợp property.

### 7.5. Vòng lặp và điểm cố định

```java
static int firstPositive(int[] values) {
    for (int value : values) {
        if (value > 0) return value;
    }
    return 0;
}
```

CFG có back edge cho vòng lặp. Một rule phân tích biến được gán/khởi tạo hoặc taint qua nhiều vòng cần **fixed-point iteration** hoặc xấp xỉ tương ứng. Việc duyệt mỗi statement đúng một lần không đủ để suy trạng thái ở mọi lần lặp.

### 7.6. Khi CFG đủ và khi cần thêm data flow

CFG có thể đủ cho rule về **unreachable statements**, nhánh rỗng, đường không kết thúc hoặc cấu trúc exception. Nhưng để biết `value` có thể null tại một node, phải gắn **abstract state/data-flow facts** lên CFG. CFG mô tả **có thể đi đâu**; data flow mô tả **dữ liệu/trạng thái nào có thể đi theo đó**.


## 8. Data flow nội phương thức: chọn khi trạng thái của giá trị quyết định lỗi

**Data-flow analysis** gắn thông tin về giá trị/abstract state vào các điểm của CFG. Với Java, các domain thường gặp gồm **nullness**, hằng số, range số, taint, trạng thái resource (đã mở/đã đóng), lock, ownership hoặc khả năng khởi tạo biến.

### 8.1. Nullness: theo dõi trạng thái qua assignment và branch

```java
static int size(String input, boolean useFallback) {
    String value = input;
    if (value == null && useFallback) {
        value = "";
    }
    return value.length();
}
```

Ở điểm dereference, rule cần kết hợp hai nhánh:

- Nếu `input == null && useFallback`, `value` được gán chuỗi rỗng.
- Nếu điều kiện không đúng, `input != null` hoặc `useFallback == false`; trường hợp sau với `input == null` vẫn để `value == null`.

Vì vậy `value.length()` có thể ném NPE khi `input == null` và `useFallback == false`. Chỉ nhìn có assignment `value = ""` hoặc có kiểm tra null trong method không đủ; cần **propagate state theo từng path**.

### 8.2. Constant propagation và range analysis

```java
static int at(int[] values, int index) {
    if (values == null) return 0;
    if (index < 0 || index >= values.length) return 0;
    return values[index];
}
```

Một rule array-index safety cần theo dõi:

- `values != null` tại dereference `values.length`.
- Range của `index` trên đường tới `values[index]`.
- Việc `values` hoặc `index` có bị thay đổi giữa guard và access không.

CFG cung cấp đường đi; data flow/range domain cung cấp điều kiện `0 <= index < values.length`. Rule AST chỉ thấy một array access sẽ không thể chứng minh access được bảo vệ.

### 8.3. Taint: dữ liệu đến từ đâu và đi tới đâu?

Một taint rule thường mô hình hóa:

| Khái niệm | Vai trò | Ví dụ Java/web |
| --- | --- | --- |
| **Source** | Điểm dữ liệu không tin cậy/nhạy cảm đi vào. | HTTP parameter, message payload, file upload. |
| **Propagator** | Phương thức/biểu thức truyền hoặc biến đổi dữ liệu. | Assignment, string concatenation, builder, DTO mapper. |
| **Sanitizer/validator** | Biến đổi có hợp đồng an toàn trong ngữ cảnh cụ thể. | Allowlist cho tên cột; parameter binding cho giá trị SQL. |
| **Sink** | Điểm dữ liệu được dùng trong thao tác nhạy cảm. | SQL execution, command execution, HTML output, path access. |
| **Path condition** | Điều kiện để đường source tới sink có thể xảy ra. | Feature flag, branch, authorization guard. |

### 8.4. Một ví dụ source → propagation → sink trong cùng method

```java
static void search(java.sql.Statement statement, String requestName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + requestName + "'";
    statement.executeQuery(sql);
}
```

Nếu threat model đánh dấu `requestName` là source không tin cậy, analyzer có thể theo dõi assignment/concatenation tới đối số `executeQuery`. Đây là **intraprocedural taint flow**; chưa cần call graph liên phương thức nếu source và sink đều ở method.

### 8.5. Taint không đồng nghĩa mọi chuỗi đều nguy hiểm

```java
static void search(java.sql.PreparedStatement statement, String requestName)
        throws java.sql.SQLException {
    statement.setString(1, requestName);
    statement.executeQuery();
}
```

Nếu `statement` đã được chuẩn bị bằng SQL template có placeholder cố định, `requestName` đi vào **giá trị tham số**, không nối vào cú pháp SQL. Rule cần hiểu **JDBC API semantics**, không chỉ tìm source và bất kỳ lời gọi SQL nào trong cùng method. Việc gọi `setString` một mình chưa đủ chứng minh statement được chuẩn bị đúng; model cần theo dõi object/statement và template nếu rule cam kết kết luận chính xác.

### 8.6. Data-flow domain phải phù hợp thuộc tính

| Property | Domain/thông tin thường cần | Không đủ nếu chỉ dùng |
| --- | --- | --- |
| Có thể null | Nullness + CFG + alias/assignment | Text search `if (x == null)`. |
| Có thể chia cho 0 | Constant/range + CFG | AST tìm `/`. |
| SQL injection | Taint + SQL context + JDBC models | AST tìm `executeQuery`. |
| Resource leak | Resource state + exceptional flow + ownership | Text tìm `close()`. |
| Dữ liệu nhạy cảm bị log | Taint/classification + logging sinks | Token tìm `logger`. |

## 9. Phân tích liên phương thức: khi source, propagator và sink nằm ở nhiều method

Một rule data-flow thường cần **call graph, method summaries và context** nếu dữ liệu vượt ranh giới method. Cần nêu rõ có phân tích trong module/project nào và xử lý unknown call ra sao.

### 9.1. Từ controller tới repository

```java
class SearchController {
    void handle(String httpName, SearchService service) {
        service.search(httpName);
    }
}

class SearchService {
    void search(String name) {
        SearchRepository.query(name);
    }
}

class SearchRepository {
    static void query(String value) {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        execute(sql);
    }

    static void execute(String sql) {
        // Giả sử lời gọi thực thi JDBC nằm ở đây.
    }
}
```

Để báo source-to-sink, analyzer cần nối:

```text
HTTP source: SearchController.handle(httpName)
  -> call: SearchService.search(name)
  -> call: SearchRepository.query(value)
  -> concat: SQL text
  -> call: SearchRepository.execute(sql)
  -> JDBC sink (nếu được mô hình hóa)
```

Nếu `execute` là wrapper quanh JDBC, rule cần **summary/model** của wrapper để biết nó thực sự gọi sink. Nếu wrapper chỉ log chuỗi hoặc gửi qua một API khác, kết luận có thể khác. Tên method `execute` không đủ để khẳng định SQL execution.

### 9.2. Method summary giúp tránh mở lại toàn bộ thân method

Summary có thể mô tả thuộc tính cần cho rule:

```text
SearchRepository.query(value):
  SQL sink argument depends on value
  value flows into SQL text without parameter binding
  may throw SQLException
```

Một nullness summary có thể mô tả return là `NonNull` trên đường bình thường; taint summary mô tả return/field có thể phụ thuộc source; resource summary mô tả resource được đóng hay chuyển quyền sở hữu. **Summary phải được version hóa theo code, classpath, rule/model và assumptions**; summary cũ không thể tái sử dụng vô điều kiện sau khi callee đổi.

### 9.3. Context sensitivity và độ chính xác

```java
static String fromTrustedConfig() {
    return "active";
}

static String fromRequest(String request) {
    return request;
}

static void logValue(String value) {
    System.out.println(value);
}

static void run(String request) {
    logValue(fromTrustedConfig());
    logValue(fromRequest(request));
}
```

Một analyzer context-insensitive có thể gộp hai lần gọi `logValue` thành một trạng thái tổng hợp. Tùy domain và rule, nó có thể coi `value` là tainted tại mọi call hoặc mất tương quan giữa từng caller. Context-sensitive analysis giữ thông tin caller/arguments riêng hơn, có thể giảm false positive, nhưng tăng số context, bộ nhớ và thời gian.

### 9.4. Points-to và dynamic dispatch

Khi receiver có kiểu interface hoặc superclass, analyzer cần ước lượng object nào có thể được tham chiếu tại call site. Nếu target set quá rộng, có thể thêm đường giả; nếu quá hẹp, có thể bỏ implementation thực tế. Rule cần chọn chính sách phù hợp với:

- Tập classpath/module path của deployment.
- Dependency injection, service providers và plugin.
- Reflection, method handles, proxy và generated code.
- Native method/callback không có body Java trong scope.

Nếu target chưa được giải, kết quả cần giữ `UNKNOWN`/incomplete theo khả năng tool; không tự coi unknown là no-op hoặc clean mà không nêu giả định.

### 9.5. Khi nào interprocedural là cần thiết?

| Tình huống | Local có thể đủ? | Khi nào cần liên phương thức? |
| --- | --- | --- |
| Cấm `System.exit` theo symbol | Thường đủ trong method. | Nếu policy chỉ áp dụng entry points/module cụ thể. |
| Null dereference ngay sau guard | Thường đủ nếu alias/state không phức tạp. | Return nullness từ callee hoặc heap effects liên quan. |
| HTTP input tới SQL sink | Không nếu source/sink khác method. | Cần theo source, propagation, summaries và JDBC sink. |
| Resource mở trong method, trả cho caller | Chưa chắc. | Cần ownership/transfer contract của caller/callee. |
| Authorization check trong interceptor | Thường không đủ chỉ đọc method. | Cần framework entry point, proxy/advice và đường bypass. |

## 10. Abstract interpretation và symbolic execution: cần đến mức nào?

### 10.1. Abstract interpretation cho các miền trạng thái hữu hạn/xấp xỉ

Một nullness domain đơn giản có thể gồm:

```text
NULL
NON_NULL
MAYBE_NULL
UNREACHABLE
```

Ở nhánh `if (x == null)`, analyzer refine `x` thành `NULL` ở nhánh đúng và `NON_NULL` ở nhánh sai. Khi hai đường join, `NULL ⊔ NON_NULL = MAYBE_NULL`. Đây là ví dụ minh họa một **lattice trừu tượng**; các công cụ có thể dùng domain giàu hơn, có alias, field path, annotations và path partitions.

Để rule nullness hoạt động, không cần solver tổng quát nếu một domain hữu hạn cùng transfer functions đủ cho policy. Ngược lại, nếu rule cần chứng minh điều kiện số học hoặc tương quan nhiều biến phức tạp, miền đơn giản có thể tạo false positive.

### 10.2. Symbolic execution khi path condition quan trọng

```java
static int divide(int numerator, int denominator) {
    if (denominator == 0) {
        throw new IllegalArgumentException("zero");
    }
    return numerator / denominator;
}
```

Một rule chia cho 0 cần biết đường tới phép chia có `denominator != 0`. CFG cung cấp branch; data flow/abstract interpretation có thể refine range; symbolic execution/SMT có thể kiểm tra path condition cụ thể. Không phải mọi rule cần solver: với guard trực tiếp, phân tích path-sensitive đơn giản có thể đủ.

### 10.3. Solver `UNKNOWN` không phải `UNSAT`

Nếu solver hết ngân sách hoặc không hỗ trợ một phép toán, kết quả có thể là `UNKNOWN`. Không được diễn giải nó thành “đường không thể xảy ra”. Rule phải phân biệt:

- `SAT`: có mô hình/input witness theo giả định.
- `UNSAT`: không có nghiệm trong mô hình đã encode.
- `UNKNOWN`: chưa chứng minh được theo giới hạn solver.

### 10.4. Nâng tầng chỉ khi test chứng minh tầng cũ không đủ

Một rule kiểm tra lời gọi API bị cấm không cần symbolic execution. Một rule tìm SQL taint qua ba method không thể chỉ dùng regex. Một rule kiểm tra NPE sau guard có thể cần CFG + nullness; nếu alias, callbacks hoặc heap mutation phức tạp thì mới cần mở rộng sang heap/interprocedural analysis. **Chọn tầng dựa trên counterexample cụ thể mà tầng hiện tại không xử lý được**, thay vì nâng toàn bộ rule lên mức đắt nhất.


## 11. Quy trình thiết kế rule: từ yêu cầu đến mức phân tích tối thiểu

Một rule đáng tin nên được xây theo **chuỗi quyết định có thể review**, không phải bằng cách thêm điều kiện vào code checker đến khi số warning có vẻ hợp lý.

### 11.1. Bước 1 — Viết thuộc tính và threat/usage model

Ví dụ rule cấm sử dụng API Runtime.exec với dữ liệu do người dùng kiểm soát. Cần xác định:

- API nào là **sink** (owner, method, overload/descriptor).
- Source nào được xem là không tin cậy (HTTP parameter, message, file).
- Những biến đổi nào chỉ là propagation, những validation nào thực sự an toàn.
- Scope là một module, toàn project hay deployment.
- Rule phát hiện **mọi lời gọi API** hay chỉ lời gọi có data-flow từ source.

Hai mục tiêu này khác nhau. Nếu policy cấm mọi lời gọi Runtime.exec, AST + type resolution có thể đủ; nếu mục tiêu là phát hiện command injection, cần data flow và command context.

### 11.2. Bước 2 — Chọn tầng thấp nhất có thể đáp ứng oracle

| Câu hỏi của rule | Tầng tối thiểu thường phù hợp | Khi cần nâng tầng |
| --- | --- | --- |
| File có marker bắt buộc? | Text | Nếu marker chỉ có ý nghĩa trong một syntax node. |
| Có construct/call expression cụ thể? | AST | Nếu cần xác định owner/overload. |
| Có gọi đúng API/type? | AST + symbols/types | Nếu cần biết call reachable hoặc argument tainted. |
| Statement có reachable? | CFG + constant/path facts | Nếu điều kiện phụ thuộc data/heap/caller. |
| Receiver có thể null? | CFG + nullness data flow | Nếu alias/caller/heap effects ảnh hưởng. |
| Dữ liệu từ source có thể tới sink? | Taint + CFG | Nếu qua nhiều method/library cần interprocedural summaries. |
| Path có nghiệm? | Path-sensitive analysis/solver khi cần | Nếu solver UNKNOWN, cần fallback/giới hạn rõ. |

### 11.3. Bước 3 — Nêu rõ các giả định và giới hạn

Một rule có thể giả định:
- classpath/module path phản ánh build mục tiêu.
- Framework entry points được cấu hình.
- Native method được xem là unknown effect hoặc có model riêng.
- Reflection targets chỉ gồm các plugin đã khai báo.
- Một sanitizer model đúng với version thư viện cụ thể.

Nếu giả định không được xác minh, diagnostic nên nói **“không phân giải được target”** hoặc kết quả phải mang trạng thái incomplete; không được biến unknown thành clean.

### 11.4. Bước 4 — Xây positive, negative và boundary fixtures trước khi tối ưu

Ví dụ rule SQL injection:

| Loại test | Fixture | Expected |
| --- | --- | --- |
| Positive | HTTP source nối vào SQL string tới Statement.executeQuery. | Có finding. |
| Negative | SQL template cố định, input truyền qua PreparedStatement.setString. | Không có finding cho SQL value injection. |
| Boundary | Tên cột động nối vào SQL trước prepareStatement. | Có finding hoặc yêu cầu allowlist. |
| Boundary | Sanitizer chỉ escape HTML nhưng data đi tới SQL sink. | Vẫn có finding SQL. |
| Incomplete | Source qua reflection target không được phân giải. | UNKNOWN/incomplete, không tuyên bố clean. |

### 11.5. Bước 5 — Viết diagnostic theo bằng chứng

Diagnostic tốt nêu:
- **Vị trí**: node/sink cụ thể.
- **Lý do**: property bị vi phạm.
- **Đường dẫn**: source → propagators → sink nếu là data flow.
- **Giả định**: source trust level, target set, model version, path feasibility.
- **Khuyến nghị**: sửa theo ngữ cảnh, không phải mẹo tổng quát.
- **Confidence/uncertainty**: điều gì chưa được chứng minh.

Ví dụ thông điệp tốt hơn “Possible injection”:

> Giá trị request.name từ HTTP được nối vào SQL text và truyền tới Statement.executeQuery trên đường SearchController → SearchService → SearchRepository. Hãy dùng placeholder cho giá trị SQL; nếu dựng tên cột động, ánh xạ qua allowlist.

### 11.6. Bước 6 — Đo chi phí và chỉ mở rộng khi cần

Ghi thời gian, memory, số node/call edges, unresolved targets, số findings và test regression. Nếu rule AST đủ cho pattern, không nên tự xây call graph toàn project. Nếu counterexample chứng minh local rule bỏ sót caller/sink, hãy mở rộng sang interprocedural data flow hoặc yêu cầu một model/hợp đồng rõ.

## 12. Thiết kế test cho rule theo đúng tầng biểu diễn

Một rule không thể được kiểm chứng chỉ bằng một fixture “có lỗi”. Cần kiểm tra **cả điều kiện phải báo, điều kiện không được báo và những trường hợp ranh giới**.

### 12.1. Positive test: rule phải phát hiện

Ví dụ cho null dereference:

```java
static int unsafe(String value) {
    return value.length();
}
```

Oracle cần nêu vì sao value có thể null: method public nhận input tùy ý, hoặc caller cụ thể truyền null. Không chỉ ghi “đây là code xấu” mà phải xác định **entry assumptions**.

### 12.2. Negative test: code an toàn theo property

```java
static int safe(String value) {
    if (value == null) return 0;
    return value.length();
}
```

Kỳ vọng không có warning tại dereference nếu analyzer hiểu CFG/nullness. Nếu rule là “mọi public method phải có annotation NonNull” thì oracle khác; test phải khớp **đúng property**.

### 12.3. Boundary test: gần giống nhưng vẫn lỗi

```java
static int stillUnsafe(String value) {
    if (value == null) {
        System.out.println("missing");
    }
    return value.length();
}
```

Một rule pattern chỉ tìm if (value == null) có thể bỏ sót; CFG/data flow phải nhận ra đường null tiếp tục đến dereference. Boundary fixture rất hữu ích để chứng minh checker không chỉ match mẫu chữ.

### 12.4. Test cho type resolution

```java
class FakeSystem {
    static void exit(int code) { }
}

class Example {
    void run() {
        FakeSystem.exit(1);
        System.exit(1);
    }
}
```

Nếu rule cấm java.lang.System.exit(int), expected là báo lời gọi thứ hai theo symbol/owner chính xác, không báo FakeSystem.exit. Một test chỉ có lời gọi thật không phát hiện được false positive do name-only matching.

### 12.5. Test cho CFG và exceptional flow

```java
static int divide(int x, int y) {
    if (y == 0) return 0;
    return x / y;
}

static int divideWrong(int x, int y) {
    if (y == 0) {
        System.out.println("zero");
    }
    return x / y;
}
```

Rule chia cho zero cần báo ở divideWrong, không báo tại divide theo điều kiện đầu vào được xét. Nếu rule quan tâm exception thoát khỏi method, hãy thêm fixture try/catch để xác định rõ **ArithmeticException xảy ra bên trong** và **exception có thoát ra ngoài hay không**.

### 12.6. Test cho taint source/sink và sanitizer

| Fixture | Property | Kỳ vọng |
| --- | --- | --- |
| HTTP string → concatenation → Statement.executeQuery | SQL injection | Báo. |
| HTTP string → placeholder + setString | SQL value injection | Không báo cho đường value này. |
| HTTP string → StringBuilder → Statement.executeQuery | SQL injection | Báo nếu model hỗ trợ builder. |
| HTML escape → SQL sink | Sai ngữ cảnh sanitizer | Vẫn báo SQL injection. |
| Allowlist hằng cho tên cột | SQL structure | Không báo nếu allowlist/model được chứng minh. |

### 12.7. Test ở ranh giới method

Positive fixture nên có source ở method A, propagation qua B và sink ở C. Negative fixture tương ứng nên có sanitizer/contract thật ở B. Điều này kiểm tra analyzer có **interprocedural flow** hay chỉ scan nội phương thức. Nếu tool tuyên bố chỉ hỗ trợ intraprocedural, không được kỳ vọng nó tự phát hiện fixture xuyên method; thay vào đó diagnostic/phạm vi phải nói rõ giới hạn.

### 12.8. Test không được phụ thuộc vào chính implementation hiện tại

Oracle nên dựa vào ngữ nghĩa Java và policy, không chỉ copy lại output của tool. Nếu test expected finding được sinh bằng chính rule logic đang test, cùng một bug có thể nằm ở cả checker và test. Hãy có review độc lập, ví dụ cụ thể, test runtime/witness khi phù hợp và tài liệu property.

## 13. False positive, false negative và completeness theo từng tầng

| Tầng/thiếu thông tin | False positive thường gặp | False negative thường gặp |
| --- | --- | --- |
| Text/regex | Match comment, string, tên API giả. | Miss import alias, whitespace/format, cách viết khác. |
| Tokens | Khớp tên token nhưng khác binding. | Không nhận diện semantic pattern khác cú pháp. |
| AST | Match node không reachable hoặc thiếu context. | Parser bỏ qua syntax mới hoặc generated source. |
| Types/symbols | Resolution sai/stale classpath; overload bị hiểu sai. | Missing JAR/module khiến call target không resolve. |
| CFG | Giữ nhánh không khả thi do thiếu path sensitivity. | Bỏ exceptional edge, callback hoặc branch do CFG incomplete. |
| Data flow | Join quá rộng, mất tương quan, sanitizer model quá yếu. | Alias/heap mutation hoặc transfer function bị bỏ sót. |
| Interprocedural | Call graph quá rộng, context bị gộp. | Reflection/native/plugin target bị thiếu. |
| Solver | UNKNOWN bị diễn giải quá bảo thủ thành finding. | Timeout/unsupported constraint bị coi như UNSAT. |

### 13.1. Đừng gọi mọi warning không mong muốn là false positive

Nếu rule được định nghĩa là “phát hiện mọi lời gọi System.exit trong source”, finding ở nhánh if (false) có thể **đúng theo policy**, dù không chạy. Nếu rule là “phát hiện lời gọi có thể thực thi”, cần CFG. Tương tự, một rule taint có thể báo MaybeTainted do unknown library call; đó có thể là cảnh báo bảo thủ chứ không phải lỗi matching cú pháp.

### 13.2. Đừng gọi mọi absence là false negative

Một Type 4 semantic clone không được CPD token-based báo không phải lỗi nếu tool không cam kết phát hiện semantic clone. Một taint flow qua native plugin không được rule hỗ trợ cũng phải ghi là **ngoài phạm vi/unknown**, không tự gắn nhãn false negative của một cam kết mà công cụ không có.

### 13.3. Completeness là một phần của kết quả

Một lượt phân tích nên phân biệt:
- COMPLETE: mọi đơn vị thuộc scope/rule đã được xử lý theo cam kết.
- PARTIAL: một phần bị skip hoặc chưa phân giải.
- UNKNOWN: không thể kết luận một đường/constraint theo budget/model.
- FAILED: parser/analyzer/build không chạy được.

Không có finding khi PARTIAL không tương đương COMPLETE_NO_FINDINGS. Rule designer cần giữ diagnostic cho lỗi môi trường và coverage; nếu không, pipeline có thể xanh do **không kiểm tra**.


## 14. Hiệu năng và độ phức tạp: tầng biểu diễn càng giàu càng có giá

### 14.1. Những nguồn chi phí chính

- **Parsing/type resolution:** đọc source, classpath, module graph, generic bindings.
- **CFG construction:** tạo blocks/edges, exceptional flow và loop structure.
- **Data-flow iteration:** transfer functions, joins, widening và convergence.
- **Interprocedural graph:** call graph, points-to, contexts và summaries.
- **Path sensitivity/solver:** số path partitions, constraints, SMT queries.
- **Reporting:** gom findings, deduplicate, fingerprint, baseline và serialization.

Không có một công thức hiệu năng áp dụng cho mọi tool. Một AST rule đơn giản trên project lớn có thể rẻ; một solver rule trên một method phức tạp có thể rất đắt.

### 14.2. Các cách giảm chi phí mà không làm sai property

1. **Pre-filter bằng cú pháp/type:** chỉ chạy taint rule ở các call sites có thể là sink đã xác định.
2. **Tái sử dụng symbol/classpath index:** tránh resolve lại cùng một type nhiều lần.
3. **Method summaries:** tóm tắt effect của callee, có versioning/invalidation.
4. **SCC/worklist:** cập nhật các method phụ thuộc đến fixed point thay vì quét vô hướng lặp lại.
5. **Context selection:** giữ context đủ phân biệt cho rule nhưng tránh nhân bản mọi caller.
6. **Budget rõ ràng:** khi timeout, báo incomplete thay vì tự coi đường chưa xét là an toàn.
7. **Scope theo mục tiêu:** local trong IDE, rộng hơn trong CI/release; công khai khác biệt bảo đảm.

### 14.3. Đừng dùng shortcut làm thay đổi nghĩa rule

Ví dụ bỏ toàn bộ method dài hơn 500 dòng khỏi taint scan có thể làm nhanh hơn, nhưng nếu method ấy chứa sink thì rule đã đổi **phạm vi phát hiện**. Tương tự, bỏ mọi call ngoài module mà không có summary có thể cắt đường source→sink. Tối ưu hợp lệ cần **giữ property và điều kiện kết luận**, hoặc công khai rằng nó chỉ là một lượt kiểm tra nhanh có coverage hạn chế.

### 14.4. Đo cùng độ bao phủ và chất lượng

| Metric | Điều cần ghi |
| --- | --- |
| Runtime | Thời gian parse, resolution, rule execution, solver và report. |
| Memory | Peak heap, cache, số node/edge/context. |
| Scope | File/method/class/entry point đã xét; file skip. |
| Precision signal | Findings được review là FP/TP trên fixtures hoặc triage. |
| Detection signal | Required positive controls còn xuất hiện. |
| Completeness | Unresolved calls, parser errors, timeout, unknown summaries. |
| Reproducibility | JDK, analyzer/rule version, classpath, config và source revision. |

Một rule chạy nhanh nhưng không còn bắt positive fixture không phải tối ưu; nó là **thay đổi hành vi phát hiện**.

## 15. Ví dụ thiết kế rule hoàn chỉnh: cấm String equality bằng identity

Giả sử policy muốn cảnh báo khi code so sánh nội dung hai chuỗi bằng toán tử == hoặc !=, vì thông thường ứng dụng muốn so sánh nội dung bằng equals. Đây là một ví dụ phù hợp để thấy tại sao AST + type resolution thường đủ, trong khi CFG/data-flow toàn chương trình không cần thiết cho bản rule cơ bản.

### 15.1. Contract của rule

```text
Rule ID: STRING_IDENTITY_COMPARISON
Trigger:
  Binary equality/inequality expression using == or !=
  where both operands have reference type java.lang.String
Scope:
  Java source parsed and type-resolved in the configured modules
Report:
  Location of the operator/expression
Exclude:
  Primitive equality; unresolved expressions are not guessed as String
Limit:
  Does not prove whether the programmer intentionally compares identity
```

### 15.2. Positive fixture

```java
static boolean sameContent(String left, String right) {
    return left == right;
}
```

Theo policy, expression này phải được báo vì hai operand là String references và operator là ==.

### 15.3. Negative fixtures

```java
static boolean samePrimitive(int left, int right) {
    return left == right;
}

static boolean sameByValue(String left, String right) {
    return left.equals(right);
}
```

Không báo hai trường hợp trên: primitive == là phép so sánh giá trị; String.equals so sánh nội dung theo contract của String.

### 15.4. Boundary fixture: overload/boxing

```java
static boolean compare(Integer left, Integer right) {
    return left == right;
}
```

Đây là reference equality trên Integer, nhưng rule hiện tại **chỉ cam kết cho String**. Không báo không có nghĩa so sánh Integer bằng == luôn đúng; nếu tổ chức muốn bắt trường hợp đó, thiết kế rule riêng với contract rõ về boxing/caching và identity semantics.

### 15.5. Vì sao không cần CFG/data flow cho rule này?

Rule được định nghĩa theo **cấu trúc operator và kiểu tĩnh của hai operand**, không theo việc nhánh có reachable hay hai chuỗi có cùng nội dung tại runtime. Do đó AST + type resolution đủ cho contract. Nếu muốn chỉ báo khi hai biến chắc chắn khác object nhưng có cùng text, cần một property khác và phân tích sâu hơn; không nên mở rộng rule âm thầm.

### 15.6. Diagnostic và cách sửa

Thông báo nên nói rõ: “Dùng String.equals để so sánh nội dung; == kiểm tra đồng nhất tham chiếu.” Với khả năng null, đề xuất cần cẩn thận: left.equals(right) ném NPE nếu left == null; Objects.equals(left, right) có semantics null-safe. **Autofix** chỉ an toàn khi rule biết rõ null contract và yêu cầu dự án; không tự thay mọi == thành equals mà bỏ qua null.

### 15.7. Test matrix

| Case | Expected | Lý do |
| --- | --- | --- |
| String a; String b; a == b | Finding | Hai operand String reference. |
| int a; int b; a == b | No finding | Primitive equality. |
| a.equals(b) | No finding | Nội dung equality. |
| Integer a; Integer b; a == b | No finding cho rule này | Ngoài contract String. |
| String type chưa resolve | Unknown/skip diagnostic theo tool | Không đoán kiểu. |
| == trong comment/string literal | No finding | Không phải AST binary expression. |

## 16. Checklist chọn tầng biểu diễn trước khi triển khai

Hãy dùng checklist này trong review thiết kế rule:

- [ ] Rule phát biểu một property có thể kiểm tra, không chỉ một nhãn “code xấu”.
- [ ] Đã quyết định rule kiểm tra pattern, API identity, runtime reachability hay data-flow property.
- [ ] Đã chọn **tầng tối thiểu đủ** và ghi lý do không cần các tầng cao hơn.
- [ ] Nếu cần API identity, đã có symbol/type resolution và classpath/module assumptions.
- [ ] Nếu cần reachability, đã mô hình CFG, exceptional edges và path feasibility phù hợp.
- [ ] Nếu cần trạng thái giá trị, đã chọn data-flow domain và transfer functions.
- [ ] Nếu cần qua method, đã xác định entry points, call graph, summaries, dynamic dispatch và unknown calls.
- [ ] Đã xác định sanitizer/validator theo **ngữ cảnh**, không coi mọi transformation là clean.
- [ ] Có positive, negative và boundary fixtures, gồm trường hợp unresolved/incomplete.
- [ ] Diagnostic nêu vị trí, lý do, đường dữ liệu và giới hạn.
- [ ] Hiệu năng được đo cùng scope, completeness và positive-control detection.
- [ ] Tối ưu hoặc suppression không làm mất findings mà policy yêu cầu.


## 17. Bài tập tự kiểm tra: chọn đúng tầng để kiểm tra

Với mỗi tình huống, hãy trả lời ba điều: **property của rule là gì**, **tầng biểu diễn tối thiểu đủ** và **một trường hợp có thể tạo FP/FN nếu chọn sai tầng**. Các đoạn code là fixture rút gọn; khi chạy cần đặt trong class/import phù hợp.

### Bài 1 — Tìm marker hay tìm lời gọi thật?

Policy yêu cầu tìm marker văn bản TODO(SECURITY) trong source. Nên dùng text search, AST hay data flow? Nêu một trường hợp text search có thể không phù hợp.

### Bài 2 — Cấm một API JDK cụ thể

Rule cấm lời gọi java.lang.System.exit(int), nhưng không cấm method tự định nghĩa có tên exit. Regex theo chuỗi có đủ không? Cần thêm thông tin nào?

### Bài 3 — So sánh String bằng ==

Rule chỉ cảnh báo khi hai operand có kiểu String và dùng ==/!=. Chọn tầng nào? Vì sao CFG không cần thiết cho contract cơ bản?

### Bài 4 — Một guard null không bảo vệ dereference

```java
if (value == null) {
    logMissing();
}
return value.length();
```

AST có thể nhận ra cả if và dereference. Cần thêm CFG/data flow gì để kết luận? Tại sao rule chỉ tìm token if-null là không đủ?

### Bài 5 — Guard thật sự bảo vệ

```java
if (value == null) return 0;
return value.length();
```

Rule NPE nên kết luận gì tại dereference? Những assumptions nào có thể làm kết luận thay đổi (ví dụ field/alias/concurrency)?

### Bài 6 — Nhánh không thể xảy ra

```java
if (x > 10) {
    if (x < 0) {
        dangerous();
    }
}
```

AST thấy call, CFG thấy đường cấu trúc. Cần loại suy luận nào để kết luận đường không khả thi? Nếu policy cấm sự xuất hiện của API, kết luận có khác không?

### Bài 7 — Overload và symbol resolution

Một class có hai method convert(Object) và convert(String). Caller truyền biến có kiểu tĩnh String. Muốn rule phát hiện overload Object, có thể chỉ match tên convert không? Cần dựa vào thông tin nào?

### Bài 8 — Primitive và wrapper

```java
int a = 1;
Integer b = 1;
boolean x = a == b;
```

Để xác định semantics của == cần biết gì về type và unboxing? Một rule cấm String identity comparison có nên báo trường hợp này không?

### Bài 9 — Nullness qua return của callee

```java
static String find() { return null; }
static int use() { return find().length(); }
```

Rule nội phương thức chỉ phân tích use có thể làm gì nếu không có summary? Cần thêm bằng chứng nào để kết luận chính xác?

### Bài 10 — Taint trong cùng method

Một tham số HTTP được nối vào SQL string rồi truyền trực tiếp tới Statement.executeQuery trong cùng method. Tầng tối thiểu thường cần là gì? Có cần full call graph không?

### Bài 11 — Taint qua ba method

Source ở controller, propagator ở service, sink ở repository. Vì sao AST/type đơn thuần không đủ? Những thành phần liên phương thức nào cần thiết?

### Bài 12 — Sanitizer sai ngữ cảnh

Một method escape HTML được gọi trước khi dữ liệu đi tới SQL sink. Rule SQL injection có nên coi dữ liệu đã sạch không? Cần mô hình hóa điều gì?

### Bài 13 — SQL placeholder

Dữ liệu user được truyền bằng PreparedStatement.setString sau khi query template cố định đã được prepare. Vì sao một rule chỉ thấy source và executeQuery có thể báo FP? Cần hiểu API/statement state nào?

### Bài 14 — Unknown reflection target

Source đi qua Method.invoke, nhưng target class không nằm trong classpath analyzer. Có thể kết luận không có SQL sink không? Trạng thái thích hợp là gì?

### Bài 15 — Ngoại lệ bị bắt

Một method dereference null trong try block nhưng bắt NullPointerException rồi trả fallback. Nếu property là “NPE có thể thoát khỏi method”, rule cần xét những cạnh nào? Nếu property là “có thao tác có thể ném NPE” thì sao?

### Bài 16 — Resource leak

Một method mở InputStream, truyền stream cho callee, callee có thể đóng hoặc giữ ownership. Vì sao text search close() trong caller không đủ? Cần loại contract/analysis nào?

### Bài 17 — Parser không hỗ trợ source level

Project dùng syntax mới, parser rule không hỗ trợ và bỏ qua một số file. Báo cáo 0 findings có ý nghĩa gì? Nên báo trạng thái nào?

### Bài 18 — Tối ưu rule

Một taint rule đang chạy interprocedural trên mọi method, nhưng chỉ một tập nhỏ call sites có thể là JDBC sinks. Có thể giảm chi phí thế nào mà giữ property? Nêu một shortcut không an toàn.

### Bài 19 — Chọn tầng cho rule policy dependency

Policy cấm module payment phụ thuộc trực tiếp module internal-storage. Rule nên đọc một expression AST hay module/dependency graph? Vì sao?

### Bài 20 — Viết contract cho rule của riêng bạn

Chọn một rule (NPE, SQL injection, API deprecated, resource leak hoặc forbidden dependency). Viết ngắn: property, scope, tầng biểu diễn, assumptions, positive fixture, negative fixture và một giới hạn phải báo.

<details>
<summary>Đáp án và giải thích</summary>

1. **Text search** thường đủ vì property là sự hiện diện của marker. Nếu marker chỉ được xét trong annotation/comment syntax cụ thể, hoặc cần bỏ qua string/comment, cần lexer/AST phù hợp.
2. Không. Regex có thể match comment, string hoặc class tự định nghĩa. Cần AST để tìm method invocation và **symbol/type resolution** để xác định owner, signature và overload thực.
3. **AST + type resolution**. AST xác định binary operator; type resolution xác nhận hai operand là String references. CFG không cần nếu rule chỉ kiểm tra pattern operator/type, không quan tâm path feasibility.
4. Cần **CFG + nullness data flow** để biết nhánh null vẫn đi tới dereference; một marker if-null không chứng minh có return/throw/else guard.
5. Không báo NPE tại dereference theo đường bình thường vì nhánh null return sớm. Nếu value là field có thể bị thread khác thay đổi, hoặc có alias/side effect làm trạng thái thay đổi, cần heap/concurrency assumptions phù hợp; với local parameter không bị gán lại trong ví dụ, guard đủ.
6. Cần **path feasibility/constant reasoning** để chứng minh x > 10 và x < 0 không thể cùng đúng. Nếu policy cấm sự xuất hiện của API trong source, rule có thể vẫn báo call expression dù unreachable; property khác nhau tạo oracle khác.
7. Không. Cần resolved **method binding/descriptor** sau overload resolution, cùng kiểu tĩnh của receiver/arguments.
8. Cần biết primitive int và wrapper Integer; Java có thể unbox Integer để so sánh số học. Rule chỉ cấm String identity comparison không báo trường hợp này vì ngoài contract.
9. Local analyzer có thể đánh dấu return của find là unknown/maybe-null và báo bảo thủ, hoặc bỏ sót nếu summary mặc định sai. Cần summary của callee hoặc mở thân/call graph để biết return null.
10. **AST/type + CFG/data flow nội phương thức**: nhận diện source/sink đúng API, theo dõi concatenation và đường khả thi. Không cần full call graph nếu toàn bộ source/progression/sink nằm trong method.
11. Cần call graph/target resolution, source/propagator/sink models, method summaries và data-flow propagation xuyên call boundaries; type đơn thuần không theo giá trị.
12. Không. HTML escaping không phải SQL parameterization. Sanitizer phải được mô hình hóa theo **ngữ cảnh đích**; rule SQL phải tiếp tục xem dữ liệu là nguy hiểm cho SQL nếu chưa được bảo vệ đúng.
13. Vì dữ liệu vào **parameter value**, không vào SQL syntax. Cần model PreparedStatement object/template, setter và execute trên cùng statement; chỉ thấy source và executeQuery có thể không đủ.
14. Không. Ghi nhận unresolved/UNKNOWN/incomplete theo khả năng công cụ; không coi target chưa biết là no-op hoặc clean.
15. Nếu kiểm tra exception thoát method, phải xét **exceptional CFG** và catch handler để biết NPE có bị bắt. Nếu kiểm tra thao tác có thể ném NPE, finding có thể vẫn đúng dù exception được bắt.
16. Cần **resource-state/ownership analysis**, theo dõi stream qua call, contract đóng/chuyển quyền sở hữu và exceptional paths. Text search close() không biết close ở callee hoặc resource có được chuyển ownership.
17. 0 findings chỉ nói không có finding trong phần analyzer đã xử lý. Cần báo **PARTIAL/FAILED/unsupported syntax** và không tuyên bố clean.
18. Có thể pre-filter bằng AST/type để xác định JDBC sink candidates rồi chạy taint/data flow theo source liên quan, dùng summaries/cache. Shortcut không an toàn: bỏ mọi method ngoài diff hoặc coi unknown call là clean mà không kiểm tra dependency.
19. Cần **module/dependency graph** hoặc build metadata để kiểm tra dependency giữa modules; AST expression đơn lẻ không mô tả quan hệ dependency toàn compilation units.
20. Câu trả lời tùy rule. Một contract tốt nêu rõ **property + scope + evidence + assumptions + limitations**, cùng ít nhất một ca phải báo, một ca không báo và một ca unknown/boundary. Không chấp nhận câu trả lời chỉ ghi “dùng AST” mà không nói AST đủ chứng minh điều gì.

</details>

## 18. Tổng kết: chọn tầng đủ để chứng minh điều rule hứa

**Text/token** phù hợp với marker và pattern hẹp. **AST** phù hợp khi cấu trúc expression/statement/declaration quan trọng. **Symbol/type resolution** cần thiết khi phải nhận diện API, overload và kiểu operand. **CFG** cần khi reachability, nhánh, vòng lặp và exception quyết định kết luận. **Data flow** theo dõi nullness, range, resource state hoặc taint; khi source, propagation và sink nằm ở nhiều method, cần call graph, summaries và mô hình dynamic dispatch phù hợp. Abstract interpretation và symbolic execution chỉ nên được dùng ở mức cần thiết để xử lý trạng thái/path conditions mà tầng đơn giản hơn không chứng minh được.

Một rule đúng không phải rule có nhiều tầng nhất; đó là rule **định nghĩa đúng property, chọn đúng bằng chứng và công khai phần chưa biết**. Regex không chứng minh lời gọi API; AST không chứng minh một nhánh reachable; CFG không tự biết dữ liệu nào null; type resolution không tự chứng minh taint; interprocedural analysis cũng không đúng nếu classpath, reflection model hoặc sanitizer contract sai.

Khi thiết kế và kiểm thử rule Java, hãy có positive/negative/boundary fixtures, giữ trạng thái parser error/unknown/incomplete, viết diagnostic có đường dẫn và assumptions, và đo hiệu năng cùng độ bao phủ. **Tầng phân tích tối thiểu đủ** giúp rule dễ bảo trì và phản hồi nhanh; **kiểm thử theo property** bảo đảm việc đơn giản hóa không biến thành bỏ sót lỗi mà rule cam kết phải phát hiện.
