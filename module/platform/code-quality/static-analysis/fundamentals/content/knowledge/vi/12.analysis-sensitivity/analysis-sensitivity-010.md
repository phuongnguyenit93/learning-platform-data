# Lựa chọn mức chi tiết theo câu hỏi và rủi ro cần kiểm tra

Trong phân tích tĩnh Java, **phân tích chi tiết hơn không phải lúc nào cũng là lựa chọn tốt nhất**. Một luật kiểm tra quy tắc đặt tên có thể không cần biết giá trị biến thay đổi qua từng câu lệnh. Ngược lại, muốn xác định dữ liệu HTTP chưa tin cậy có đi qua callback, lớp dịch vụ và truy vấn SQL hay không, công cụ có thể phải theo dõi nhiều phương thức, đối tượng, nhánh điều khiển và các hiệu ứng trên heap.

Mức chi tiết đó thường được mô tả bằng các dạng **độ nhạy phân tích** (*analysis sensitivity*). Lựa chọn độ nhạy là bài toán kỹ thuật: cần đủ thông tin để trả lời **câu hỏi về thuộc tính chương trình** đang quan tâm, đồng thời giữ thời gian chạy, bộ nhớ, số cảnh báo và độ bao phủ ở mức chấp nhận được.

Bài học thuộc chương **Độ nhạy phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Chúng ta sẽ lựa chọn độ nhạy theo các rủi ro thực tế của Java như `NullPointerException`, rò rỉ tài nguyên, dữ liệu không tin cậy tới sink bảo mật, lỗi số học và truy cập trạng thái chia sẻ. Tư duy này áp dụng khi đọc finding, phân biệt **false positive**, và quyết định nên chạy phân tích nào trong IDE, build hoặc CI.

## 1. Trước khi chọn mức chi tiết, hãy xác định câu hỏi

Cùng một đoạn mã có thể được kiểm tra theo những mục đích khác nhau:

~~~java
static int readLength(String input) {
    String value = input;

    if (value == null) {
        value = "guest";
    }

    return value.length();
}
~~~

Các câu hỏi khả dĩ gồm:

1. **Cú pháp:** có lời gọi phương thức `length()` hay không?
2. **Luồng điều khiển:** có nhánh nào đi đến `value.length()` mà không qua phép gán mặc định không?
3. **Nullness:** có đường bình thường nào đến `length()` khi `value == null` không?
4. **Liên phương thức:** nếu `input` được tạo từ một lời gọi khác, caller có bảo đảm `NON_NULL` không?
5. **Chứng minh thuộc tính:** những giả định nào về tham số, ngoại lệ và trạng thái môi trường phải đúng để kết luận không có NPE?

Để tìm sự xuất hiện của `length()`, AST đã đủ. Để kết luận an toàn nullness, cần theo dõi những đường đi và phép gán có liên quan. Không nên dùng kỹ thuật phân tích tốn kém như thực thi ký hiệu liên phương thức cho mọi câu hỏi nếu một phép phân tích đơn giản đã cung cấp bằng chứng cần thiết.

**Nguyên tắc thực hành:** lựa chọn độ nhạy theo **thuộc tính cần chứng minh hoặc nguy cơ cần phát hiện**, không theo mong muốn bật mọi tùy chọn nâng cao.

## 2. Độ nhạy không phải một thanh trượt duy nhất

Các phương pháp phân tích có nhiều trục độc lập hoặc liên quan với nhau. Một công cụ có thể **flow-sensitive** nhưng **context-insensitive**, hoặc theo dõi context khá tốt nhưng không tách mọi đường đi trong cùng phương thức.

| Trục độ nhạy | Câu hỏi được phân biệt | Ví dụ mất thông tin khi không phân biệt |
| --- | --- | --- |
| **Flow-sensitive** | Fact có thay đổi theo thứ tự câu lệnh và điểm chương trình không? | Gộp phép gán `null` trước đó với phép gán non-null sau này. |
| **Branch/path-sensitive** | Có giữ điều kiện hoặc quan hệ khác nhau giữa các nhánh/đường không? | Ghép hai nhánh mâu thuẫn thành đường lỗi không khả thi. |
| **Context-sensitive** | Hai ngữ cảnh gọi cùng một phương thức có được phân biệt không? | Gộp lời gọi tham số chắc chắn non-null với lời gọi tham số null. |
| **Object-sensitive** | Đối tượng receiver và ngữ cảnh cấp phát có được phân biệt không? | Trộn trạng thái của hai instance qua cùng phương thức factory. |
| **Field-sensitive** | Các field khác nhau của đối tượng có được theo dõi riêng không? | Gộp `safe` và `unsafe` thành một trạng thái không rõ. |
| **Alias/heap-sensitive** | Những reference nào có thể trỏ cùng đối tượng, và ghi vào vị trí nào? | Coi một phép ghi qua alias có thể thay đổi sai mọi đối tượng. |
| **Interprocedural** | Dữ liệu và hiệu ứng có đi qua lời gọi/callback không? | Bỏ mất đường source → helper → sink. |
| **Exception-aware** | Luồng kết thúc bất thường và cleanup có được xét không? | Bỏ mất đường rò rỉ tài nguyên khi callee ném exception. |
| **Concurrency-aware** | Các thao tác có thể xen kẽ trên nhiều thread không? | Giả định mọi phép đọc xảy ra theo một lịch tuần tự duy nhất. |

Bốn trục đầu thường được nhắc đến nhiều nhất khi bàn về *analysis sensitivity*, nhưng lựa chọn rủi ro thực tế còn phụ thuộc các mô hình phụ trợ như exception, string, số học, thư viện, callback và heap.

**Cần phân biệt:** *interprocedural* là phạm vi đi qua nhiều phương thức; *context-sensitive* là khả năng **phân biệt ngữ cảnh** trong phạm vi đó. Phân tích có thể liên phương thức nhưng vẫn gộp mọi caller của một callee vào cùng trạng thái.

## 3. Flow sensitivity: thứ tự gán có quan trọng không?

Xét:

~~~java
static int simpleLength() {
    String name = null;   // D0
    name = "Java";        // D1
    return name.length(); // U
}
~~~

Java thực hiện `D0` rồi `D1`. Ở `U`, `name` chắc chắn là `"Java"`.

Một phân tích **flow-insensitive** đơn giản có thể gộp các phép gán của `name` trong phương thức thành tập `{null, "Java"}` mà không phân biệt thời điểm. Nếu luật NPE diễn giải tập ấy là `MAYBE_NULL` tại `U`, nó có thể **báo thừa**.

Một phân tích **flow-sensitive** lưu fact theo điểm chương trình:

| Vị trí | Fact nullness của `name` |
| --- | --- |
| Sau `D0` | `NULL` |
| Sau `D1` | `NON_NULL` |
| Tại `U` | `NON_NULL` |

Không cần giải mọi tổ hợp đường đi: thứ tự hai phép gán đã đủ.

### Khi nào flow sensitivity có giá trị?

- Kiểm tra `NullPointerException` sau phép gán/kiểm tra và trước dereference.
- Theo dõi trạng thái mở/đóng tài nguyên tại từng điểm.
- Reaching definitions, definite assignment hoặc các luật đọc trước khi khởi tạo.
- Xác định dữ liệu có được làm sạch hoặc biến đổi **trước** khi tới sink.

Phân tích cú pháp đơn thuần hay quy tắc độc lập với thứ tự dữ liệu có thể không cần mức chi tiết này.

**Giới hạn:** flow sensitivity không tự giải quyết quan hệ giữa nhiều biến, alias hoặc đường đi mâu thuẫn. Một bộ phân tích đi đúng thứ tự câu lệnh vẫn có thể gộp nhánh quá mạnh.

## 4. Path sensitivity: giữ ràng buộc giữa các nhánh

Xét phương thức:

~~~java
static int safeLength(String input) {
    boolean present = input != null;

    if (present) {
        return input.length();
    }

    return 0;
}
~~~

Trong chương trình thực, nhánh `present == true` chỉ xảy ra khi `input != null`. Vì vậy lời gọi `input.length()` **không dereference null** trên những đường bình thường này.

Một bộ phân tích tách riêng các fact:

~~~text
input   = MAYBE_NULL
present = MAYBE_TRUE_OR_FALSE
~~~

nhưng không giữ quan hệ `present ⇔ (input != null)`, có thể kết luận `input` vẫn `MAYBE_NULL` ở nhánh true. Đây là ứng viên **false positive** do mất tương quan giữa các biến.

Một phân tích **path-sensitive** hoặc có miền quan hệ thích hợp có thể ghi:

~~~text
Đường A: present == true  AND input != null
Đường B: present == false AND input == null
~~~

Nhờ đó, điều kiện lỗi ở đường A:

~~~text
present == true AND input != null AND input == null
~~~

là **không thỏa được**.

### Một đường trên CFG chưa chắc khả thi

~~~java
if (x > 10) {
    if (x < 5) {
        dangerousOperation();
    }
}
~~~

CFG có đường nối qua cả hai nhánh đúng. Nhưng điều kiện đường đi `x > 10 ∧ x < 5` là mâu thuẫn. Phân tích không giữ điều kiện đường đi có thể đi sâu vào lời gọi `dangerousOperation` dù không thể đạt tới nó trên đường ấy.

### Nhạy nhánh khác nhạy toàn đường

Công cụ có thể tinh chỉnh trực tiếp từ `if (input != null)` theo hai cạnh **true/false**, nhưng vẫn không giữ quan hệ phức tạp được chuyển qua biến Boolean như `present`. Những mức chính xác có thể khác nhau:

- **Branch refinement:** thêm fact đơn giản trên cạnh của một điều kiện.
- **Relational analysis:** giữ quan hệ giữa nhiều biến, như `present ⇒ input != null`.
- **Symbolic/path-sensitive analysis:** theo dõi công thức đường đi, đôi khi dùng SMT solver.

Không phải mọi bộ phân tích ghi nhãn “path-sensitive” đều giữ toàn bộ các đường mãi mãi. Để tránh **bùng nổ đường đi**, công cụ có thể gộp trạng thái, giới hạn độ sâu hoặc loại bỏ thông tin ở một số điểm.

## 5. Context sensitivity: cùng phương thức, hai lời gọi khác nhau

Xét:

~~~java
static int requireLength(String value) {
    return value.length();
}

static void demo() {
    int safe = requireLength("hello");
    int risky = requireLength(null);
}
~~~

Ở lời gọi thứ nhất, `value` chắc chắn khác null. Ở lời gọi thứ hai, `value == null` và có NPE khi dereference.

Một phân tích liên phương thức **context-insensitive** có thể gộp tham số của hai call site:

~~~text
requireLength.value = MAYBE_NULL
~~~

Nếu thông tin này được dùng để báo lỗi tại tất cả call site mà không tinh chỉnh lại, lời gọi `requireLength("hello")` có thể bị báo thừa. Một phân tích **context-sensitive** phân biệt ít nhất hai ngữ cảnh:

~~~text
Ngữ cảnh C1: value = NON_NULL  -> an toàn tại length()
Ngữ cảnh C2: value = NULL      -> có NPE tại length()
~~~

### Khi nào cần theo dõi context?

- Một helper được gọi bằng dữ liệu có tính chất khác nhau ở nhiều nơi.
- Một phương thức generic xử lý nhiều nguồn dữ liệu, trong đó chỉ một số nguồn tainted.
- Factory hoặc method trên interface được gọi với các loại receiver khác nhau.
- Summary của thư viện có hiệu ứng phụ thuộc tham số, chẳng hạn trả non-null khi điều kiện được thỏa.

### Các cách phân biệt ngữ cảnh

| Hướng tiếp cận | Ý tưởng | Giới hạn |
| --- | --- | --- |
| **Call-site sensitivity** | Phân biệt bằng một hoặc vài vị trí gọi gần nhất | Số ngữ cảnh tăng nhanh khi chuỗi gọi sâu. |
| **Object sensitivity** | Phân biệt theo đối tượng receiver hoặc ngữ cảnh cấp phát | Hữu ích cho Java hướng đối tượng, nhưng cần points-to. |
| **Value-/predicate-based contexts** | Phân biệt theo tính chất đầu vào quan trọng | Cần lựa chọn fact liên quan và cơ chế gộp. |
| **Method summaries** | Tóm tắt quan hệ giữa tiền điều kiện và hậu điều kiện | Summary quá thô vẫn có thể mất thông tin. |

Không phải mọi công cụ cho phép chọn trực tiếp số mức ngữ cảnh. Tên tùy chọn, thuật toán và phạm vi hỗ trợ phải được xác minh theo đúng phiên bản công cụ.

## 6. Field sensitivity: đừng gộp những field khác nhau

Xét đối tượng có hai field:

~~~java
final class Credentials {
    String userName;
    String optionalNote;
}

static int nameLength() {
    Credentials c = new Credentials();
    c.userName = "alice";
    c.optionalNote = null;
    return c.userName.length();
}
~~~

Một phân tích **field-insensitive** rất thô có thể coi các field tham chiếu của `c` như cùng một vị trí trừu tượng, trộn `"alice"` và `null` thành `MAYBE_NULL`. Khi đó nó có thể báo thừa tại `c.userName.length()`.

Phân tích **field-sensitive** theo dõi riêng:

~~~text
c.userName    = NON_NULL
c.optionalNote = NULL
~~~

Vì vậy việc `optionalNote` bằng null không tự khiến `userName` có nguy cơ null.

Nhạy theo field có ích khi kiểm tra:

- Nullness của nhiều field độc lập.
- Taint đi qua một field cụ thể, chẳng hạn `request.query`, chứ không phải mọi field trong object.
- Ownership và typestate của tài nguyên được lưu trong object.
- Bất biến của field trước và sau những lời gọi.

Nhưng phân biệt field vẫn chưa đủ nếu hai reference có thể trỏ tới **cùng một object**, hoặc một lời gọi có thể sửa field ở ngoài phạm vi đã phân tích.

## 7. Object và alias sensitivity: phân biệt hai instance

Xét factory:

~~~java
final class Box {
    String value;
}

static Box makeBox() {
    return new Box();       // Allocation site O
}

static int independentBoxes() {
    Box first = makeBox();
    Box second = makeBox();

    first.value = "safe";
    second.value = null;

    return first.value.length();
}
~~~

Ở **hai lần chạy của `makeBox()`**, Java tạo **hai đối tượng khác nhau**. Không có alias nào khác trong ví dụ, nên phép gán `second.value = null` không thay đổi `first.value`.

Một points-to analysis **allocation-site based** và **context-insensitive** có thể gộp cả hai đối tượng vào cùng vị trí trừu tượng `O` vì đều được tạo từ một dòng `new Box()`. Trong mô hình ấy, field `O.value` có thể bị trộn trạng thái `NON_NULL` và `NULL`.

Phân tích nhạy theo **ngữ cảnh cấp phát** hoặc theo **đối tượng** có thể phân biệt hai instance trong các call site cụ thể. Nhờ vậy giảm cảnh báo giả ở `first.value.length()`.

### Phân biệt may-alias và must-alias

- **Must-alias:** hai reference chắc chắn chỉ cùng một đối tượng ở điểm hiện tại.
- **May-alias:** hai reference có thể chỉ cùng một đối tượng trên ít nhất một đường.
- **No-alias:** công cụ có bằng chứng chúng không thể trỏ cùng một đối tượng.

Một phép ghi qua may-alias thường cần **weak update**: giữ khả năng giá trị cũ và giá trị mới. Khi biết chính xác một vị trí trừu tượng duy nhất bị ghi, có thể dùng **strong update** để thay thế trạng thái cũ.

| Tình huống | Cách suy luận cần cân nhắc |
| --- | --- |
| `b = a; b.value = null;` | `a` và `b` must-alias; phép ghi ảnh hưởng đối tượng chung. |
| `target = flag ? a : b;` | `target` có thể trỏ một trong hai; cần xử lý may-alias. |
| Hai lần gọi factory từ một allocation site | Có thể bị trộn trong mô hình không nhạy context. |
| Đối tượng được truyền tới callback chưa rõ | Callback có thể giữ hoặc sửa reference, cần model hiệu ứng. |

**Không phải mọi phân tích “object-sensitive” đều mặc nhiên chính xác**: còn phụ thuộc chiều sâu context, cấp phát trừu tượng, alias, trường hợp reflection và các giới hạn hiện thực.

## 8. Interprocedural sensitivity: đường dữ liệu đi qua nhiều lớp

Xét một luồng dữ liệu thực tế trong ứng dụng Java:

~~~java
final class InputService {
    String receive(javax.servlet.http.HttpServletRequest request) {
        return request.getParameter("name");
    }
}

final class Formatter {
    String prepare(String value) {
        return value.trim();
    }
}

final class UserService {
    String handle(String raw, Formatter formatter) {
        return formatter.prepare(raw);
    }
}
~~~

Mã trên minh họa một API request của hệ sinh thái Java Servlet cũ; các dự án dùng Jakarta Servlet có namespace khác. Điểm chính không nằm ở package mà là **đường dữ liệu** `HTTP parameter → receive → handle → prepare`.

Đối với **nullness**, nếu `getParameter("name")` trả `null` khi tham số không tồn tại, `Formatter.prepare` có thể gây NPE. Muốn phát hiện qua nhiều lớp, công cụ cần mô hình trả về của `getParameter`, nối các lời gọi và truyền trạng thái của `raw/value`.

Đối với **taint**, dù `prepare` gọi `trim()`, thao tác cắt khoảng trắng **không phải biện pháp tham số hóa SQL**. Nếu một giá trị chưa tin cậy sau `prepare` tiếp tục được ghép vào SQL, đường rủi ro vẫn tồn tại.

### Call graph đa hình làm bài toán khó hơn

~~~java
interface Validator {
    String validate(String raw);
}

final class SafeValidator implements Validator {
    public String validate(String raw) {
        return raw == null ? "guest" : raw;
    }
}

final class UnsafeValidator implements Validator {
    public String validate(String raw) {
        return raw.trim();
    }
}
~~~

Ở `validator.validate(input)`, nếu kiểu runtime chưa biết, phân tích cần xem các implementation khả dĩ. Chỉ phân tích implementation an toàn có thể **bỏ sót** NPE; coi mọi implementation đều có thể được gọi ở mọi nơi có thể tạo **cảnh báo thừa**.

Độ nhạy context, object và points-to giúp thu hẹp target, nhưng phải đối chiếu giới hạn của classpath, dependency injection, plugin, reflection và các lớp được tải động.

## 9. Taint analysis: cần chi tiết ở đâu để kiểm tra bảo mật?

Giả sử ứng dụng truyền dữ liệu chưa tin cậy vào câu truy vấn SQL:

~~~java
static void search(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql =
        "SELECT * FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}
~~~

Khi `userInput` xuất phát từ nguồn bên ngoài, dữ liệu có thể ảnh hưởng cú pháp SQL. Phân tích taint cần theo dõi:

~~~mermaid
flowchart LR
    A["Source: dữ liệu HTTP"] --> B["Gán / tham số"]
    B --> C["Helper / callback / field"]
    C --> D["Ghép câu SQL"]
    D --> E["Sink: executeQuery(sql)"]
~~~

Mức chi tiết cần thiết phụ thuộc câu hỏi:

- Chỉ cần phát hiện **ghép chuỗi rồi gọi `executeQuery` trong cùng phương thức**? Một phép kiểm tra nội phương thức có thể đủ.
- Dữ liệu đi qua **controller → service → repository**? Cần phân tích liên phương thức và source/sink model.
- Cùng helper được gọi với **dữ liệu đáng tin và chưa tin**? Context sensitivity có thể giảm cảnh báo thừa.
- Dữ liệu nằm trong **`request.userName`** nhưng field khác là `request.logTag`? Field sensitivity có thể ngăn lan taint không chính xác.
- Dữ liệu đi qua **collection hoặc callback**? Cần model heap, alias, callback và điểm gọi thực tế.
- Bộ phân tích cần xác định **đường lỗi có thật** sau nhiều nhánh làm sạch? Có thể cần path sensitivity và mô hình sanitizer.

Biện pháp sửa lỗi SQL ở ví dụ nên dùng **PreparedStatement** với placeholder và bind parameter thay vì ghép chuỗi trực tiếp. Không thể thay thế việc sửa code bằng cách tăng độ nhạy công cụ.

### Sanitizer phải có ý nghĩa đối với sink

Không phải mọi phép biến đổi chuỗi đều xóa taint:

~~~java
String normalized = userInput.trim();
~~~

`trim()` loại khoảng trắng ở hai đầu, không tự bảo đảm an toàn cho SQL, HTML, shell hoặc file path. Một model sanitizer chỉ nên được công nhận khi phép biến đổi đáp ứng thuộc tính an toàn **đối với sink và ngữ cảnh sử dụng cụ thể**.

Thực tế, để giảm false positive của luật bảo mật cần vừa phân tích đúng đường đi, vừa mô hình hóa chính xác những API bảo vệ. Tăng path/context sensitivity nhưng dùng source/sink/sanitizer model sai vẫn có thể cho kết quả sai.

## 10. Tài nguyên: đường thoát bất thường quan trọng hơn độ sâu tùy ý

Xét:

~~~java
static String firstLine(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.BufferedReader reader =
        java.nio.file.Files.newBufferedReader(path);

    String line = reader.readLine(); // Có thể ném IOException
    reader.close();
    return line;
}
~~~

Nếu `readLine()` ném `IOException`, lệnh `reader.close()` không được thực hiện trên đường đó. Một phép phân tích chỉ xét đường **normal exit** có thể bỏ sót khả năng tài nguyên chưa được đóng.

Cách viết ưu tiên:

~~~java
static String firstLineSafe(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
~~~

`try-with-resources` xử lý việc đóng theo ngữ nghĩa Java khi rời khối, kể cả nhiều đường ngoại lệ. Việc đóng có thể ném exception, và Java có cơ chế suppressed exceptions, nên mô hình chi tiết vẫn quan trọng trong những luật tài nguyên nghiêm ngặt.

Ở đây lựa chọn giá trị nhất thường là:

1. **Flow sensitivity** để biết tài nguyên đang `OPEN` hay `CLOSED` tại từng điểm.
2. **Exception-aware CFG** để xét những đường ném exception và cleanup.
3. **Interprocedural/ownership model** khi tài nguyên được trả về hoặc chuyển giao cho caller.

Không nhất thiết cần giữ mọi biểu thức path condition nếu mục tiêu chủ yếu là phát hiện đường thoát chưa đóng trong một phương thức đơn giản.

## 11. Số học và mảng: chọn miền giá trị đúng hơn là thêm mọi context

~~~java
static int read(int[] values, int index) {
    if (index >= 0 && index < values.length) {
        return values[index];
    }
    return -1;
}
~~~

Để chứng minh `index` nằm trong `[0, values.length - 1]`, cần giữ các **ràng buộc giá trị liên quan tới chiều dài mảng**. Một phân tích chỉ biết `index` là `int` không đủ. Kiểm tra điều kiện nhánh, nullness của `values` và khả năng `ArrayIndexOutOfBoundsException` cần được xem riêng.

Nếu `values == null`, việc đánh giá `values.length` có thể gây NPE ngay trong điều kiện, dù phép truy cập `values[index]` ở nhánh đúng được kiểm tra giới hạn.

### Overflow của Java int

~~~java
static boolean wraps(int x) {
    int next = x + 1;
    return x == Integer.MAX_VALUE && next < 0;
}
~~~

Với `x == Integer.MAX_VALUE`, phép cộng `int` tràn thành `Integer.MIN_VALUE` và biểu thức trả về đúng. Bộ phân tích dùng số nguyên toán học không chặn mà không mô hình overflow có thể bác bỏ nhầm đường này.

Khi kiểm tra rủi ro số học, việc chọn **miền bit-vector, khoảng giá trị, quan hệ giữa biến** và ngữ nghĩa Java có thể quan trọng hơn việc tăng context depth. Một solver chính xác trên công thức **mã hóa sai** vẫn cho kết luận sai về chương trình.

## 12. Concurrency: đừng suy từ một CFG tuần tự

~~~java
final class Counter {
    int count;

    void increment() {
        count++;
    }
}
~~~

Nếu chỉ một thread gọi `increment`, ta có thể phân tích tuần tự từng phép đọc và ghi. Nếu nhiều thread truy cập cùng instance mà không đồng bộ, `count++` không phải một phép cập nhật nguyên tử; các thao tác có thể xen kẽ và gây mất cập nhật.

Một phân tích **thread-insensitive** hoặc bỏ qua các đường chia sẻ có thể suy luận quá mạnh rằng hai lượt gọi `increment` luôn tăng `count` đúng `2`.

Khi rủi ro là data race, visibility hoặc deadlock, cần thông tin về:

- Những đối tượng/field có thể **được chia sẻ giữa thread**.
- Đường gọi **`Thread.start`**, `Executor`, callback và các API tạo task.
- Quan hệ đồng bộ, lockset hoặc **happens-before**.
- Các truy cập đọc/ghi xung đột và lịch xen kẽ khả dĩ.

Tăng flow sensitivity nội phương thức **không tự tạo** một mô hình concurrency đúng. Tùy công cụ, kiểm tra các thuộc tính này có thể cần bộ phân tích chuyên biệt hoặc kiểm thử runtime bổ trợ.

## 13. Độ chính xác, soundness, độ bao phủ và chi phí

Khi so sánh các cấu hình phân tích, đừng gộp mọi thứ thành một chữ “chính xác”. Có ít nhất bốn chiều khác nhau:

| Tiêu chí | Câu hỏi | Dấu hiệu cần quan sát |
| --- | --- | --- |
| **Precision / độ chính xác cảnh báo** | Trong các finding, bao nhiêu cảnh báo thực sự có căn cứ? | False positive, công sức triage, khả năng tái hiện. |
| **Soundness trong phạm vi** | Với thuộc tính và giả định đã công bố, công cụ có bao phủ mọi hành vi liên quan không? | Giới hạn mô hình, ngoại lệ, thư viện, ngữ nghĩa runtime. |
| **Coverage / độ bao phủ thực tế** | Bao nhiêu mã, lời gọi và đường thực thi đã được xét? | Số phương thức, classpath, callback, phạm vi entry points, timeout. |
| **Cost / chi phí** | Phân tích mất bao nhiêu thời gian và bộ nhớ? | Thời gian build, RAM, số path/context, số truy vấn solver. |

**False positive** là finding không tương ứng lỗi thực trong phạm vi đã xác định. **False negative** là lỗi thực trong phạm vi cần phát hiện nhưng không được báo.

Một phép phân tích bảo thủ (*sound* theo mô hình và giả định) thường chấp nhận cảnh báo thừa để tránh bỏ sót những hành vi được mô hình hóa. Nhưng việc tăng độ nhạy **không bảo đảm** sẽ luôn giảm false positive trong mọi công cụ: thay đổi engine, ngân sách, timeout, summary hoặc mô hình có thể làm kết quả phức tạp hơn.

Ngược lại, đặt giới hạn đường đi quá chặt có thể khiến công cụ **không khám phá** đủ đường lỗi. Khi đó không có finding **không phải** bằng chứng chương trình an toàn.

### Vì sao phân tích rất nhạy có thể tốn kém?

Giả sử có `n` điều kiện nhị phân độc lập. Nếu giữ mọi đường riêng lẻ, số kết hợp nhánh có thể tăng theo `2` lũy thừa `n`. Vòng lặp, đa hình, context và alias làm không gian trạng thái lớn thêm.

Biện pháp kiểm soát gồm:

- Gộp trạng thái tại những điểm phù hợp.
- Dùng summary của method và mô hình thư viện.
- Giới hạn context hoặc depth; phân tích lại phần có rủi ro cao.
- Dùng miền trừu tượng như nullness/interval/taint thay vì biểu thức ký hiệu đầy đủ ở mọi nơi.
- Ưu tiên đường dẫn tới sink quan trọng, đồng thời ghi nhận giới hạn bao phủ.
- Dùng cache và phân tích gia tăng ở IDE/build/CI.

Các tối ưu này là quyết định kỹ thuật, không phải cam kết đạt được tính đầy đủ cho mọi chương trình Java.

## 14. Ma trận chọn độ nhạy theo rủi ro

Bảng sau là **gợi ý xuất phát điểm**, không phải cấu hình bắt buộc cho một công cụ cụ thể. Mức độ và thứ tự tăng cường phải được điều chỉnh sau khi xem bằng chứng từ dự án.

| Câu hỏi/rủi ro | Mức phân tích khởi đầu hữu ích | Khi nào nên tăng chi tiết? |
| --- | --- | --- |
| Quy tắc tên, cú pháp hoặc API bị cấm | AST, kiểu và call-site cơ bản | Khi cần phân giải đa hình hoặc wrapper API. |
| Null dereference trong một method | Flow-sensitive + branch refinement + nullness | Khi cần quan hệ nhiều biến, alias hoặc đi qua lời gọi. |
| False positive do hai đường mâu thuẫn | Path predicates / symbolic reasoning có chọn lọc | Khi guard phân tán qua nhiều method hoặc field. |
| Resource leak trong method | Typestate flow-sensitive + exceptional CFG | Khi quyền sở hữu được chuyển giữa method/field/callback. |
| SQL injection hoặc command injection | Taint interprocedural + source/sink model | Khi có callback, đa hình, alias, sanitizer có điều kiện. |
| Lỗi index, overflow, chia cho 0 | Numeric domain + ngữ nghĩa số học Java + guards | Khi quan hệ giữa nhiều biến phức tạp cần SMT/bit-vector. |
| Trạng thái field bị gộp nhầm | Field-sensitive + points-to | Khi nhiều instance cùng allocation site hoặc alias qua factory. |
| Helper được gọi bằng đầu vào khác nhau | Context-sensitive hoặc summary có điều kiện | Khi gộp caller tạo nhiễu đáng kể. |
| Race trên object shared | Thread/escape/lock/happens-before analysis | Khi có executor, callback, nhiều alias tới shared state. |
| Phát hiện lỗi nhanh trong IDE | Tập luật nhẹ, tăng chi tiết tại điểm thay đổi | Khi finding cần trace sâu, rủi ro cao hoặc có thể tái hiện. |

### Đừng nhầm “nghiêm trọng” với “luôn bật tối đa”

Một cảnh báo bảo mật có hậu quả rất lớn nhưng xuất hiện trong code path đơn giản có thể được xử lý tốt bằng taint liên phương thức vừa đủ. Một lỗi nullness tưởng nhỏ nhưng nằm trong một thư viện dùng rộng rãi có thể cần phân tích context/alias sâu vì **phạm vi ảnh hưởng lớn**.

Tăng độ nhạy khi nó giải quyết được một **giả định thiếu cụ thể**, chẳng hạn không biết target của callback hoặc không biết quan hệ giữa guard với receiver; tránh bật thêm độ nhạy chỉ để cảm thấy phân tích “mạnh hơn”.

## 15. Quy trình quyết định từng bước

~~~mermaid
flowchart TD
    Q["1. Xác định thuộc tính và sink/điểm dùng"] --> R{"Cần giá trị thay đổi theo thời gian?"}
    R -->|Có| F["Bật flow-sensitive / typestate"]
    R -->|Không| T["Kiểm tra AST/type/basic rule"]
    F --> B{"Các nhánh có mất quan hệ?"}
    T --> B
    B -->|Có| P["Tăng branch/path/relational reasoning"]
    B -->|Không| C{"Fact qua nhiều method?"}
    P --> C
    C -->|Có| I["Interprocedural + model lời gọi"]
    C -->|Không| H{"Có field, alias, callback?"}
    I --> H
    H -->|Có| A["Field/object/points-to/callback sensitivity"]
    H -->|Không| E["Thử nghiệm trên finding thật"]
    A --> E
    E --> M["So sánh độ bao phủ, cảnh báo và chi phí"]
    M --> Z["Chọn mức đủ dùng; ghi giả định và giới hạn"]
~~~

Sơ đồ chỉ là **khung quyết định**, không có nghĩa mọi thuộc tính phải đi tuần tự qua tất cả các bước. Với concurrency, exception hay numeric overflow, cần thêm mô hình chuyên biệt ngay khi rủi ro thuộc loại đó.

### Bước 1: viết rõ điều muốn chứng minh

Ví dụ: “Không có đường bình thường nào tới `receiver.call()` với `receiver == null`” cụ thể hơn “code an toàn”. Với tài nguyên, nói rõ phạm vi ownership và đường thoát nào phải đóng. Với bảo mật, xác định source, sink và điều kiện sanitizer.

### Bước 2: chỉ ra loại thông tin thiếu

Đọc finding hoặc trace và tự hỏi:

- Công cụ đã biết thứ tự gán nhưng thiếu **quan hệ nhánh**?
- Nó đã phân tích callee nhưng gộp nhầm **hai call site**?
- Nó phân biệt biến nhưng trộn **hai field hoặc hai object**?
- Nó bỏ qua **đường exception** hoặc **callback**?
- Nó dùng miền số học không phản ánh **overflow Java**?

Chọn độ nhạy khắc phục đúng loại thiếu sót có khả năng đem lại lợi ích cao hơn bật mọi tính năng.

### Bước 3: đo chi phí và chất lượng

Sử dụng một tập finding đại diện gồm cả lỗi thật và false positive đã được xác minh. So sánh:

~~~text
Baseline:
  - thời gian chạy / bộ nhớ
  - số finding mới và cũ
  - lỗi thật được bắt
  - số false positive đã xác minh
  - phương thức, lớp và đường chưa được bao phủ

Cấu hình sâu hơn:
  - thay đổi nào trong tập finding?
  - vấn đề nào được giải quyết?
  - có timeout hoặc mất coverage không?
  - có làm chậm IDE/build/CI quá mức không?
~~~

Đừng chỉ so **tổng số warning**. Giảm số warning có thể là loại đúng false positive, nhưng cũng có thể là công cụ bỏ qua path do timeout hoặc giới hạn depth.

### Bước 4: ghi lại quyết định

Một quyết định phân tích có thể được ghi như sau:

> Luật nullness ở module xử lý đầu vào: dùng flow-sensitive, branch refinement và summary thư viện; bật phân tích context có chọn lọc cho những helper đang bị gộp nhầm. Duy trì exception-aware CFG ở phần tài nguyên. Không tuyên bố bao phủ reflection/callback chưa có model; kiểm tra thủ công các finding liên quan.

Đây là **mẫu diễn đạt chính sách**, không phải cú pháp cấu hình của một analyzer cụ thể.

## 16. Ba kịch bản lựa chọn thực hành

### Kịch bản A: false positive nullness do guard gián tiếp

~~~java
static int count(String text) {
    boolean exists = text != null;
    if (!exists) {
        return 0;
    }
    return text.length();
}
~~~

**Quan sát:** công cụ báo NPE ở `text.length()` dù nhánh `!exists` đã trả về.

**Giải thích:** phân tích thô có thể giữ `text = MAYBE_NULL` mà không liên kết `exists` với `text != null`.

**Nâng cấp có mục tiêu:** suy luận nhạy nhánh/quan hệ điều kiện hoặc symbolic path constraint. Tăng object sensitivity ở ví dụ này không giải quyết nguyên nhân vì không có hai object cần phân biệt.

**Kiểm chứng:** điều kiện tại điểm dùng là `exists == true`, và cách `exists` được gán buộc `text != null`. Do đó đường NPE không khả thi theo giả định không có thay đổi liên quan.

### Kịch bản B: false positive do gộp object

~~~java
final class Session {
    String token;
}

static Session create() {
    return new Session();
}

static int example() {
    Session a = create();
    Session b = create();

    a.token = "ok";
    b.token = null;

    return a.token.length();
}
~~~

**Quan sát:** công cụ thấy `token` có thể null ở `a.token` vì các instance bị gộp theo cùng allocation site trong `create`.

**Nâng cấp có mục tiêu:** phân biệt context cấp phát/đối tượng và giữ field sensitivity. Path-sensitive riêng trên câu `if` không giúp vì đoạn này không có nhánh điều kiện.

**Kiểm chứng:** hai lần gọi `create` tạo hai instance khác nhau, không được lưu/tham chiếu chéo trong ví dụ. Lời gọi `a.token.length()` an toàn.

### Kịch bản C: lỗ hổng đi qua callback

~~~java
@FunctionalInterface
interface Handler {
    void accept(String data);
}

static void register(Framework framework, Handler handler) {
    framework.onInput(handler);
}

Handler handler = data -> repository.executeSql(
    "SELECT * FROM users WHERE name = '" + data + "'"
);
register(framework, handler);
~~~

Đây là đoạn **minh họa** với `Framework` và `repository` do ứng dụng cung cấp. Nó không phải mã độc lập có đủ khai báo để biên dịch.

**Quan sát:** công cụ không báo đường taint vì không biết `framework` gọi `Handler.accept` khi nhận dữ liệu HTTP.

**Nâng cấp có mục tiêu:** thêm model framework/callback, source/sink và phân tích interprocedural. Nếu callback có nhiều implementation, cần call-graph/points-to đủ tốt để không bỏ target. Tăng độ sâu SMT thuần trong một method **không** tự tìm ra lời gọi callback bị thiếu.

**Khắc phục:** thay cách ghép SQL bằng câu lệnh tham số hóa; đồng thời cập nhật mô hình phân tích để lần sau phát hiện được đường tương tự.

## 17. Phối hợp trong IDE, build và CI

Mỗi môi trường có ngân sách và mục tiêu khác nhau.

| Môi trường | Mục tiêu | Gợi ý tổ chức |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh tại mã đang sửa | Luật nhẹ và phân tích tăng dần; cho phép chạy sâu theo yêu cầu ở phương thức/finding nghi ngờ. |
| **Build cục bộ** | Phát hiện lỗi trước commit | Bộ luật ổn định, thời gian dự đoán được; mở rộng trong các module nhạy cảm. |
| **CI pull request** | Chặn lỗi mới có rủi ro rõ ràng | So sánh baseline; phân tích source/bytecode nhất quán; ưu tiên finding có bằng chứng và mức độ phù hợp. |
| **CI định kỳ/chuyên sâu** | Quét liên phương thức hoặc bảo mật tốn kém | Ngân sách lớn hơn, rà soát callback/heap/path, triage và theo dõi thay đổi chất lượng. |

Đây là gợi ý cách phân tầng công việc, không có nghĩa một công cụ Java bất kỳ hỗ trợ đầy đủ mọi chế độ.

### Đảm bảo kết quả có thể so sánh

Khi thay cấu hình, ghi lại:

- Phiên bản analyzer và bộ luật.
- Phiên bản JDK, classpath, artifact source/bytecode.
- Entry points, call graph và model thư viện/framework.
- Mức context/path/heap, timeout, ngân sách solver.
- Cách xử lý `UNKNOWN` hoặc đường chưa khám phá.
- Baseline finding và lý do suppress.

Nếu IDE và CI khác nhau về JDK/classpath, một thay đổi về finding có thể do **mô hình chương trình khác nhau**, chứ không phải do độ nhạy tốt hơn.

### Không để suppression thay thế cải thiện mô hình

Khi một finding là false positive, ghi rõ đường đã bị giả định nhầm, guard hoặc contract nào đảm bảo an toàn, và cân nhắc model hoặc annotation thích hợp. Chỉ suppress **theo phạm vi hẹp** sau khi có bằng chứng. Suppress hàng loạt để đạt “0 warning” sẽ che khuất những lỗi mới xuất hiện.

## 18. Những nhận định sai thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Phân tích nhạy hơn luôn tốt hơn.” | Cần cân bằng thuộc tính, độ chính xác, độ bao phủ, chi phí và giới hạn model. |
| “Path-sensitive luôn loại mọi false positive.” | Model thư viện, alias, context và phép xấp xỉ vẫn có thể gây báo thừa. |
| “Interprocedural đồng nghĩa context-sensitive.” | Có thể phân tích qua nhiều method nhưng vẫn gộp mọi caller. |
| “Flow-sensitive đủ để hiểu mọi quan hệ nhánh.” | Có thể cần quan hệ giữa biến hoặc điều kiện đường đi. |
| “Field-sensitive sẽ phân biệt mọi object.” | Phân biệt field khác với phân biệt instance và alias. |
| “Có ít cảnh báo hơn nghĩa là bắt lỗi chính xác hơn.” | Có thể do timeout, bỏ đường hoặc tắt luật. |
| “Vùng code rủi ro cao nên luôn chạy SMT toàn chương trình.” | Chọn mô hình/độ nhạy theo đường lỗi; hạn chế path explosion và nguồn lực. |
| “Solver trả UNSAT là code hoàn toàn an toàn.” | UNSAT chỉ bác bỏ công thức/đường đang hỏi theo mô hình được mã hóa. |
| “Tăng context depth sẽ sửa được callback thiếu model.” | Cần xác định callback và điểm invoke trước; depth không tự tạo cạnh gọi. |
| “Một analyzer không báo là không có bug.” | Phạm vi luật, ngữ nghĩa, model, timeout và entry points đều có giới hạn. |

## 19. Bài tập tự kiểm tra kèm đáp án

### Bài 1: cần flow sensitivity hay context sensitivity?

~~~java
String value = null;
value = "ready";
System.out.println(value.length());
~~~

**Hỏi:** Độ nhạy nào trực tiếp giúp tránh báo NPE thừa?

**Đáp án:** **Flow sensitivity**. Phân tích cần biết phép gán `"ready"` xảy ra sau phép gán `null` và trước điểm dùng; không cần phân biệt nhiều caller.

### Bài 2: guard lưu vào biến Boolean

~~~java
boolean valid = text != null;
if (valid) {
    text.trim();
}
~~~

**Hỏi:** Nếu công cụ mất quan hệ `valid ⇔ text != null`, nên ưu tiên gì?

**Đáp án:** Phân tích nhạy theo nhánh/đường hoặc miền quan hệ thích hợp. Chỉ bật field sensitivity không trực tiếp giải được vấn đề.

### Bài 3: hai call site

~~~java
static int size(String value) {
    return value.length();
}

size("Java");
size(null);
~~~

**Hỏi:** Điều gì có thể xảy ra ở phân tích liên phương thức không nhạy context?

**Đáp án:** Nó có thể gộp tham số thành `MAYBE_NULL`, rồi áp kết luận lên cả lời gọi an toàn và lời gọi gây NPE. Phân tích context-sensitive hoặc summary có điều kiện sẽ phân biệt tốt hơn.

### Bài 4: hai field trên cùng object

~~~java
Credentials c = new Credentials();
c.userName = "alice";
c.optionalNote = null;
return c.userName.length();
~~~

**Hỏi:** Cần phân biệt field hay object trước?

**Đáp án:** **Field sensitivity** là điều trực tiếp: `userName` và `optionalNote` là hai field khác nhau của cùng `c`. Object sensitivity không giải quyết sự trộn field nếu bộ phân tích vẫn coi mọi field là một vị trí.

### Bài 5: hai instance từ một factory

**Hỏi:** Hai lần gọi `makeBox()` cùng đi qua một dòng `new Box()`. Vì sao allocation-site abstraction có thể báo thừa?

**Đáp án:** Vì hai object concrete có thể bị ánh xạ về cùng một object trừu tượng. Khi một object được gán `null`, giá trị trừu tượng của object còn lại bị trộn. Phân tích có ngữ cảnh cấp phát hoặc phân biệt instance tốt hơn có thể giảm nhiễu.

### Bài 6: tài nguyên và ngoại lệ

~~~java
var reader = java.nio.file.Files.newBufferedReader(path);
String text = reader.readLine();
reader.close();
return text;
~~~

**Hỏi:** Chỉ tăng path sensitivity trên nhánh `if` có đủ phát hiện vấn đề không?

**Đáp án:** Chưa đủ. Phải xét **cạnh ngoại lệ** từ `readLine()` và trạng thái mở/đóng tài nguyên. Một CFG có luồng exception kết hợp typestate sẽ liên quan trực tiếp hơn.

### Bài 7: đường bảo mật qua callback

**Hỏi:** Một rule không thấy source HTTP đi qua framework callback tới SQL sink. Nên tăng object depth hay bổ sung model callback?

**Đáp án:** Trước tiên cần **bổ sung model callback/call graph và đường truyền taint**. Object/context sensitivity chỉ giúp thêm nếu sau khi có cạnh gọi vẫn còn trộn nhiều target hoặc object.

### Bài 8: rủi ro số học

~~~java
int y = x + 1;
if (x == Integer.MAX_VALUE && y < 0) {
    report();
}
~~~

**Hỏi:** Vì sao mô hình số học đúng quan trọng hơn việc thêm context vô điều kiện?

**Đáp án:** Vì `int` Java tràn theo 32 bit. Mô hình số nguyên toán học không chặn có thể bác bỏ nhầm đường. Tăng context không sửa ngữ nghĩa overflow bị mô hình hóa sai.

### Bài 9: lựa chọn trong CI

**Hỏi:** Sau khi bật một bộ phân tích rất sâu, số finding giảm một nửa nhưng hàng loạt phương thức bị timeout. Có thể kết luận đã giảm false positive không?

**Đáp án:** Không. Cần so sánh finding đã xác minh, độ bao phủ và thống kê timeout. Số finding giảm có thể do những đường chưa được phân tích, tức có nguy cơ false negative.

### Bài 10: xác định sự đủ dùng

**Hỏi:** Một luật đặt tên package không cần dữ liệu runtime. Có lý do để luôn bật symbolic path analysis cho luật này không?

**Đáp án:** Không có lợi ích trực tiếp từ thuộc tính cần kiểm tra. Phân tích tên và cấu trúc AST là lựa chọn phù hợp hơn; tài nguyên phân tích sâu nên dành cho rủi ro cần trạng thái hoặc đường đi.

## 20. Ghi nhớ

**Độ nhạy phân tích là tập những lựa chọn về thông tin cần phân biệt**: thứ tự câu lệnh, điều kiện đường, ngữ cảnh gọi, instance, field, alias, heap, ngoại lệ và luồng chạy đồng thời. Mỗi trục giải quyết một kiểu mất thông tin khác nhau; bật một trục không tự thay thế những trục còn lại.

Khi chọn mức chi tiết, hãy bắt đầu từ **câu hỏi và rủi ro**: cần biết một reference có null không, dữ liệu có tới sink không, tài nguyên có được đóng trên mọi đường liên quan không, hay nhiều thread có thể ghi vào cùng object không. Tăng độ nhạy ở đúng điểm thiếu bằng chứng, đo **false positive, false negative, coverage, thời gian và bộ nhớ**, rồi ghi rõ phạm vi và giả định.

Một cấu hình phân tích tốt cho Java không phải cấu hình có nhiều tùy chọn nhất, mà là cấu hình **cung cấp bằng chứng đủ mạnh cho những quyết định cần đưa ra** trong IDE, build và CI, với chi phí và mức độ tin cậy có thể kiểm soát.
