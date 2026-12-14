# Kiểm tra giới hạn suy luận và mô hình thư viện

## Mục tiêu học tập

Một công cụ phân tích tĩnh Java không nhìn thấy toàn bộ hành vi runtime của chương trình. Nó suy luận từ source, bytecode, kiểu, luồng điều khiển, luồng dữ liệu và những giả định về thư viện bên ngoài. Khi một lời gọi đi qua API mà analyzer không hiểu, kết luận có thể trở nên **quá bảo thủ**, **quá lạc quan** hoặc **không đủ thông tin để kết luận**.

Bài học này thuộc chương **Thiết kế và kiểm thử luật** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Ta sẽ học cách nhận diện giới hạn suy luận, thiết kế và xác minh **mô hình thư viện** (*library models*), rồi kiểm thử chúng bằng các ví dụ Java có đường dữ liệu và hợp đồng cụ thể. Trọng tâm gồm nullness, taint/source–sink, side effects, alias/ownership, resource lifecycle, exception flow, callback và dynamic dispatch.

Sau bài học, bạn có thể:

1. Phân biệt **giới hạn của detector**, **thiếu thông tin đầu vào**, **thiếu mô hình thư viện** và **lỗi trong chính mô hình**.
2. Giải thích soundness, precision, false positive, false negative và trạng thái unknown trong ngữ cảnh phân tích tĩnh thực tế.
3. Mô tả vai trò của library model đối với giá trị trả về, nullness, taint, side effects, alias, resource ownership và exception.
4. Nhận diện mô hình sai hoặc lỗi thời có thể tạo cảnh báo giả hoặc che lỗ hổng thật.
5. Thiết kế fixture kiểm thử cho API thư viện, bao gồm positive, negative, boundary và regression cases.
6. Kiểm tra model khớp đúng class, method signature, overload, phiên bản dependency và bytecode thực tế.
7. Đưa kết quả kiểm tra model vào IDE, build và CI, đồng thời công bố những giới hạn chưa được giải quyết.

## 1. Vì sao analyzer cần mô hình thư viện?

Một ứng dụng Java thường gọi rất nhiều API không nằm trong source code của module:

- JDK: `String`, `Objects`, `Files`, `Collections`, `ByteBuffer`, `ExecutorService`.
- Thư viện bên thứ ba: JSON parser, HTTP client, JDBC driver, ORM, logging, crypto.
- Framework: dependency injection, callback lifecycle, routing, serialization, event bus.
- Mã native, reflection hoặc plugin được nạp trong runtime.

Analyzer có thể có source/bytecode của một số thư viện, nhưng không phải lúc nào cũng có thể hoặc nên phân tích sâu toàn bộ implementation. Một **library model** cung cấp thông tin trừu tượng về hành vi của một API để rule có thể tiếp tục suy luận qua ranh giới thư viện.

Ví dụ, khi thấy:

```java
String normalized = externalTextLibrary.normalize(input);
```

Analyzer cần biết:

- Method có thể trả `null` không?
- Kết quả có thể chứa dữ liệu do caller kiểm soát không?
- Method có ghi vào object đầu vào không?
- Kết quả có phải object mới hay alias của tham số?
- Method có thể ném exception không?
- Nó có sanitize dữ liệu cho một sink cụ thể không?
- Nó có gọi callback hoặc lưu callback để gọi sau không?

Nếu không có câu trả lời, analyzer có thể đánh dấu kết quả **unknown**, dùng một giả định bảo thủ, hoặc dựa vào summary mặc định. Hành vi cụ thể phụ thuộc sản phẩm và detector.

### 1.1. Model là hợp đồng cho analyzer, không phải bản thay thế implementation

Một model có thể nói:

```text
API: java.util.Objects.requireNonNull(Object)

Precondition:
    arg0 may be null

Normal return:
    return aliases arg0
    return is NON_NULL

Exceptional behavior:
    throws NullPointerException if arg0 == null

Side effects:
    no mutation of arg0
```

Đây là **mô tả ngữ nghĩa ở mức trừu tượng**. Model không sửa code thư viện, không làm method chạy khác đi và cũng không chứng minh rằng implementation đang được dùng đúng với hợp đồng.

Nếu model ghi sai rằng method luôn trả non-null trong khi implementation có thể trả null, analyzer có thể bỏ qua một đường NPE. Nếu model ghi sai rằng một method trả dữ liệu đã sanitize, analyzer có thể bỏ qua lỗ hổng injection. **Model sai có thể nguy hiểm hơn việc không có model**, vì nó tạo ra cảm giác đã kiểm tra.

### 1.2. Những nhóm thông tin model thường biểu diễn

| Nhóm | Câu hỏi mà model trả lời | Rule sử dụng |
| --- | --- | --- |
| **Type/dispatch** | Kiểu, overload, target implementation nào có thể được gọi? | Type checking, call graph |
| **Nullness** | Tham số/kết quả có thể null không? | Null dereference |
| **Value/range** | Kết quả nằm trong miền giá trị nào? | Chia cho 0, bounds |
| **Taint** | Dữ liệu không tin cậy đi từ source tới đâu? | SQL/command/path injection |
| **Sanitization/validation** | Dữ liệu được bảo vệ trong context nào? | Security rules |
| **Alias/ownership** | Kết quả có trỏ cùng object với tham số/field không? | Representation exposure |
| **Side effects** | Method đọc/ghi field, heap hoặc global state nào? | Dataflow, concurrency |
| **Resource lifecycle** | Method tạo, đóng, mượn hoặc chuyển quyền sở hữu resource? | Resource leak |
| **Exception flow** | Method có thể ném loại exception nào và trong điều kiện gì? | Exceptional CFG |
| **Callback** | Method gọi callback khi nào, bao nhiêu lần, đồng bộ hay bất đồng bộ? | Interprocedural flow |

Không phải model nào cũng cần tất cả các trường. Một model nhỏ nhưng đúng với thuộc tính rule đang kiểm tra có thể hữu ích hơn một model rộng nhưng chứa nhiều giả định chưa được xác minh.

## 2. Giới hạn suy luận: bốn khái niệm cần phân biệt

### 2.1. Soundness

Trong cách nhìn phân tích trừu tượng, một phân tích **sound** đối với thuộc tính và mô hình semantics đã định nghĩa phải bảo đảm rằng những hành vi concrete có thể xảy ra không bị loại khỏi phần trừu tượng chỉ vì phân tích đã đơn giản hóa.

Nói trực quan: nếu một đường runtime có thể gây lỗi thuộc tính đang xét, phân tích over-approximation sound không được âm thầm loại đường ấy khỏi tập hành vi được biểu diễn.

Đổi lại, mô hình sound có thể bao gồm cả trạng thái **không thể xảy ra thật**, dẫn đến false positive.

### 2.2. Completeness

Một phân tích complete theo nghĩa mạnh sẽ chỉ ra chính xác mọi hành vi liên quan và không đưa thêm hành vi giả. Với chương trình tổng quát và các thuộc tính đủ biểu đạt, không thể mong đợi mọi công cụ thực tế vừa luôn kết thúc vừa giải quyết hoàn hảo mọi câu hỏi.

Trong sản phẩm thực tế, từ “complete” thường được dùng theo nghĩa vận hành hẹp hơn, ví dụ tất cả target đã được task xử lý. Không được nhầm **run completed** với **phân tích complete về mặt toán học**.

### 2.3. Precision

**Precision** mô tả mức độ kết quả trừu tượng gần với hành vi thật. Mất tương quan giữa biến, gộp nhiều object hoặc gộp nhiều call context có thể làm precision giảm.

Ví dụ, hai biến có giá trị tương quan:

```java
int divisor;
int numerator;
if (premium) {
    divisor = 2;
    numerator = 4;
} else {
    divisor = 4;
    numerator = 8;
}
return numerator / divisor;
```

Ở cả hai nhánh, kết quả đều là 2. Nếu analyzer chỉ giữ hai khoảng độc lập:

```text
divisor   ∈ [2,4]
numerator ∈ [4,8]
```

nó có thể không còn biết quan hệ `numerator = 2 * divisor`. Trong ví dụ này miền của divisor vẫn loại 0, nhưng với một thuộc tính cần tương quan giữa hai biến, mất quan hệ có thể tạo cảnh báo giả hoặc làm kết luận kém chính xác.

### 2.4. False positive, false negative và unknown

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **False positive** | Finding không tương ứng đường vi phạm khả thi theo semantics thực | Đưa phản chứng, cải thiện model hoặc tinh chỉnh rule |
| **False negative** | Lỗi thuộc phạm vi đáng lẽ rule phải phát hiện nhưng không được báo | Điều tra model, scope, rule và đường bị bỏ |
| **Unknown / inconclusive** | Không đủ thông tin để kết luận | Bổ sung model/bằng chứng hoặc giữ trạng thái chưa xác minh |
| **Not analyzed** | Target/rule chưa được xử lý | Không suy ra an toàn |
| **True positive** | Có đường vi phạm thực sự trong điều kiện đã nêu | Sửa code hoặc giảm thiểu rủi ro |

**Unknown không phải false positive và cũng không phải no finding.** Nếu một thư viện native hoặc reflective làm analyzer không biết giá trị được tạo ra thế nào, kết luận phù hợp có thể là unknown.

## 3. Một ví dụ sai model làm mất cảnh báo bảo mật

Giả sử ứng dụng gọi helper:

```java
final class LegacyText {
    private LegacyText() {}

    static String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}
```

Method chỉ loại khoảng trắng ở đầu/cuối và chuyển null thành chuỗi rỗng. Nó **không escape SQL**, không bind parameter và không làm dữ liệu trở thành an toàn với SQL parser.

Code sử dụng:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static void search(Connection connection, String userInput)
        throws SQLException {
    String normalized = LegacyText.normalize(userInput);
    String sql = "SELECT id FROM accounts WHERE owner = '"
            + normalized + "'";

    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

Nếu người viết model khai báo `LegacyText.normalize` là **SQL sanitizer**, analyzer có thể ngắt taint flow từ `userInput` trước khi tới `executeQuery`. Đó là một **model sai**, vì `trim()` không bảo đảm dữ liệu không thể thay đổi cấu trúc SQL.

### 3.1. Model đúng cho method này

Ở mức khái niệm:

```text
LegacyText.normalize(String arg0):
    return nullness:
        NON_NULL
    return taint:
        preserves untrusted input influence
    transformation:
        trims leading/trailing whitespace
        null maps to empty string
    sanitizes SQL:
        NO
```

Method có thể trả chuỗi rỗng khi input null, nhưng với input không null, nội dung vẫn chịu ảnh hưởng từ caller. **Nullness và taint là hai thuộc tính độc lập**: một kết quả non-null vẫn có thể chứa dữ liệu không tin cậy.

### 3.2. Cách sửa ở sink

Với truy vấn có giá trị động, dùng parameter binding:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void searchSafely(Connection connection, String userInput)
        throws SQLException {
    String normalized = LegacyText.normalize(userInput);
    String sql = "SELECT id FROM accounts WHERE owner = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, normalized);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

Placeholder `?` bind **giá trị dữ liệu** riêng khỏi cấu trúc SQL. Nó không thay thế tùy ý tên bảng/tên cột; identifier động cần allowlist hoặc mapping an toàn riêng.

### 3.3. Bài học khi model hóa sanitizer

- Sanitization luôn **gắn với context**. HTML text, HTML attribute, JavaScript string, URL, shell argument và SQL có quy tắc khác nhau.
- Validation chỉ giới hạn dữ liệu theo một policy cụ thể; nó không mặc nhiên escape cho mọi sink.
- `trim`, `replace`, `encode`, `escape` trong tên method không đủ để chứng minh an toàn.
- Model phải xác định **source, transformation, sink context và điều kiện**.
- Nếu không đủ bằng chứng về một sanitizer, không khai báo nó là sanitizer chung.

## 4. Nullness model: non-null có điều kiện

Một helper có thể trả non-null trong điều kiện bình thường nhưng ném exception hoặc trả null theo một nhánh khác.

```java
import java.util.Map;

final class UserDirectory {
    private final Map<String, String> names;

    UserDirectory(Map<String, String> names) {
        this.names = Map.copyOf(names);
    }

    String find(String id) {
        return names.get(id);
    }
}
```

`Map.get` có thể trả null nếu key không có mapping. Việc map được tạo bằng `Map.copyOf` không biến kết quả `get` thành non-null.

Caller:

```java
static int nameLength(UserDirectory directory, String id) {
    return directory.find(id).length();
}
```

Nếu model ghi `UserDirectory.find` luôn trả non-null, rule nullness có thể bỏ sót NPE khi key không tồn tại.

### 4.1. Model hợp lý

```text
UserDirectory.find(String id):
    return type:
        String
    return nullness:
        MAYBE_NULL
    condition:
        key absent -> null
    side effects:
        no mutation of directory state
```

Nếu API có thêm một method `requireName(id)` ném exception khi thiếu key, model cần mô tả riêng:

```text
requireName(id):
    normal return -> NON_NULL
    absent key -> throws MissingNameException
```

**Không chuyển hợp đồng của một method sang method overload hoặc method cùng tên khác** chỉ vì chúng cùng nằm trong một class.

### 4.2. Guard cần phản ánh đường thực tế

```java
static int safeNameLength(UserDirectory directory, String id) {
    String name = directory.find(id);
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

Guard kiểm tra cùng local value được dereference. Nếu code gọi lại một getter có side effect hoặc trạng thái thay đổi giữa hai lần gọi, model không thể tự giả định kết quả giống nhau:

```java
static int unstableLength(NameProvider provider) {
    if (provider.name() == null) {
        return 0;
    }
    return provider.name().length();
}

interface NameProvider {
    String name();
}
```

Một model tuyên bố `name()` trả cùng giá trị qua mọi lần gọi sẽ sai nếu implementation có thể thay đổi hoặc trả kết quả khác nhau. Nếu API có hợp đồng ổn định, cần căn cứ vào hợp đồng thực; nếu không, giữ khả năng thay đổi trong model.

## 5. Side effects và alias: method trả view hay snapshot?

Hai API có tên hoặc kiểu trả về tương tự có thể có semantics khác nhau.

### 5.1. Unmodifiable view

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static List<String> viewOf(List<String> source) {
    return Collections.unmodifiableList(source);
}
```

`Collections.unmodifiableList(source)` tạo **view không cho sửa qua reference view**. Nhưng nếu code còn giữ `source` và sửa list gốc, view sẽ phản ánh những thay đổi đó.

### 5.2. Snapshot list

```java
import java.util.List;

static List<String> snapshotOf(List<String> source) {
    return List.copyOf(source);
}
```

`List.copyOf` tạo một list không sửa được qua API list và không phản ánh những thay đổi cấu trúc về sau của source list. Tuy nhiên, nó **không deep-copy phần tử**.

### 5.3. Model phải khác nhau

```text
Collections.unmodifiableList(source):
    result list structure:
        unmodifiable through result
    result backing storage:
        aliases source structure
    later source mutation:
        visible through result

List.copyOf(source):
    result list structure:
        unmodifiable through result
    result backing storage:
        independent snapshot structure
    element references:
        may still alias mutable elements
```

Nếu model coi hai method đều “immutable deep copy”, nó có thể bỏ sót alias và side effect. Nếu model coi cả hai đều trả cùng source list, nó có thể báo false positive cho `List.copyOf`.

### 5.4. JUnit kiểm tra sự khác nhau

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class CollectionModelTest {
    @Test
    void unmodifiableViewReflectsSourceMutation() {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> view = Collections.unmodifiableList(source);

        source.add("B");

        assertEquals(List.of("A", "B"), view);
        assertThrows(UnsupportedOperationException.class,
                () -> view.add("C"));
    }

    @Test
    void copyOfDoesNotReflectLaterStructureChanges() {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> copy = List.copyOf(source);

        source.add("B");

        assertEquals(List.of("A"), copy);
        assertThrows(UnsupportedOperationException.class,
                () -> copy.add("C"));
    }
}
```

Các test này chứng minh semantics của hai API trong những trường hợp cụ thể. Chúng **không chứng minh analyzer đang dùng model tương ứng**; cần chạy rule test trên các method và xác minh raw findings.

## 6. Resource model: ai sở hữu stream và ai phải đóng?

Một API tạo resource có thể chuyển quyền sở hữu cho caller. Nếu analyzer không hiểu điều đó, detector leak có thể báo sai hoặc bỏ sót.

### 6.1. Factory tạo resource mới

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static InputStream openFile(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

`Files.newInputStream` tạo stream mới. Caller nhận stream và thường phải đóng nó sau khi sử dụng. Một resource model có thể mô tả kết quả là **owned resource** cần được đóng hoặc chuyển giao.

Caller đúng:

```java
static byte firstByte(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return (byte) input.read();
    }
}
```

### 6.2. Method mượn resource

```java
import java.io.IOException;
import java.io.InputStream;

static int readBorrowed(InputStream input) throws IOException {
    return input.read();
}
```

Method trên nhận stream từ caller và không đóng nó. Nếu contract nói đây là borrowed resource, việc callee không đóng là đúng. Model gán “mọi tham số InputStream đều phải đóng trong method nhận nó” sẽ tạo false positive và có thể làm code đóng resource quá sớm.

### 6.3. Ownership transfer

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static InputStream handOff(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Method mở resource và trả nó cho caller. Việc method không tự đóng có thể đúng nếu **ownership được chuyển giao** và caller chịu trách nhiệm đóng.

Model cần phân biệt:

| Ngữ cảnh | Hợp đồng resource | Kỳ vọng |
| --- | --- | --- |
| Method tự mở và tự dùng | Method sở hữu | Đóng trên mọi đường thoát phù hợp |
| Method nhận borrowed stream | Caller sở hữu | Callee không tự đóng nếu contract không yêu cầu |
| Method mở rồi trả cho caller | Chuyển ownership | Caller đóng sau khi nhận |
| Method lưu stream vào field | Ownership kéo dài | Cần lifecycle/close contract ở object |

### 6.4. Exceptional path cũng là một phần model

Nếu factory ném exception trước khi trả resource, không có handle nào để caller đóng. Nếu resource đã được tạo rồi wrapper tiếp theo ném exception, wrapper có thể phải đóng trước khi propagate. Model chỉ ghi “returns owned resource” mà bỏ qua exception/partial initialization có thể không đủ cho mọi rule resource lifecycle.

Không được giả định một API wrapper đóng tài nguyên chỉ vì tên method có chữ `with`, `safe` hoặc `managed`. Hãy xác minh implementation hoặc contract.

## 7. Exception model: normal return không phải đường duy nhất

Một method có thể:

- Trả về bình thường với một giá trị.
- Ném exception theo điều kiện input.
- Ném exception từ dependency.
- Gọi callback mà callback ném exception.
- Thay đổi state trước khi ném exception.

Ví dụ:

```java
static int parsePort(String value) {
    int port = Integer.parseInt(value);
    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException("invalid port");
    }
    return port;
}
```

Một model chỉ nói “return type là int” không đủ để suy luận mọi caller. Rule có thể cần biết:

- Normal return chỉ xảy ra khi `1 <= port <= 65535`.
- Input không hợp lệ có thể ném `NumberFormatException` hoặc `IllegalArgumentException`.
- Method không trả `null` vì kiểu trả là primitive.

Nếu caller dùng:

```java
try {
    return parsePort(configValue);
} catch (RuntimeException ignored) {
    return 8080;
}
```

thì exceptional edge có thể dẫn tới fallback. Analyzer bỏ qua exception flow có thể báo false positive về giá trị không hợp lệ ở caller hoặc bỏ sót side effect xảy ra trước exception ở một API khác.

**Model exception cần phân biệt exception được khai báo, unchecked exception có thể xảy ra và điều kiện thực tế của đường ném.** `throws` clause không liệt kê toàn bộ unchecked exceptions.

## 8. Callback và bất đồng bộ: model phải biết ai gọi ai

Một API có thể nhận callback và gọi nó ngay, gọi sau hoặc nhiều lần. Đây là nguồn phụ thuộc liên thủ tục khó nếu analyzer không có framework model.

### 8.1. Callback đồng bộ

```java
import java.util.function.Consumer;

static void applyNow(String value, Consumer<String> callback) {
    callback.accept(value);
}
```

Ở đây callback được gọi đồng bộ trong method. Dataflow từ `value` có thể đi vào tham số callback.

### 8.2. Callback bất đồng bộ

```java
import java.util.concurrent.Executor;
import java.util.function.Consumer;

static void applyLater(
        Executor executor,
        String value,
        Consumer<String> callback) {
    executor.execute(() -> callback.accept(value));
}
```

Callback có thể được thực thi sau khi method trả về, trên thread khác và theo scheduling của executor. Một analyzer chỉ giả định callback chạy ngay có thể sai về:

- Thứ tự side effects.
- Thread-safety và visibility.
- Lifetime của object được capture.
- Exception propagation.
- Resource ownership trong lambda.

### 8.3. Những câu hỏi model cần trả lời

1. Callback có được gọi không?
2. Gọi đồng bộ hay bất đồng bộ?
3. Có thể gọi zero, one hay nhiều lần?
4. Callback có thể chạy trên thread nào?
5. Tham số callback có alias input hay object mới?
6. Exception từ callback được propagate, bắt lại hay chuyển sang handler khác?
7. API có giữ callback sau khi method trả về không?

Nếu không đủ thông tin, đừng tự giả định callback không chạy hoặc chạy đúng một lần. Một mô hình quá lạc quan có thể bỏ sót taint flow hoặc data race.

## 9. Reflection, native code và framework: ranh giới khó mô hình hóa

### 9.1. Reflection

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
```

Đích tạo object phụ thuộc chuỗi cấu hình. Nếu analyzer không biết giá trị cấu hình hoặc không mô hình hóa reflection, tập implementation khả thi có thể không đầy đủ.

Model có thể:

- Khai báo tập implementation hợp lệ từ cấu hình được kiểm soát.
- Dùng framework metadata/entry points nếu tool hỗ trợ.
- Đánh dấu dynamic target unknown khi tên lớp đến từ nguồn không thể xác minh.

Không hard-code một implementation duy nhất nếu runtime thực tế cho phép plugin khác.

### 9.2. Native method

```java
final class NativeDigest {
    native byte[] digest(byte[] input);
}
```

Analyzer bytecode nhìn thấy khai báo native và lời gọi, nhưng không nhất thiết nhìn thấy implementation C/C++ hoặc trạng thái native. Nếu model không mô tả:

- Kết quả có thể alias input hay luôn là mảng mới?
- Có thể trả null không?
- Có ghi vào buffer đầu vào không?
- Có giữ reference qua JNI không?

thì kết luận liên quan cần được đánh dấu giới hạn. Đừng mặc định native method luôn pure hoặc luôn trả fresh object.

### 9.3. Framework lifecycle

Framework có thể gọi constructor, callback, handler hoặc method theo convention. Một method không được gọi trực tiếp trong source vẫn có thể là entry point runtime.

Ví dụ:

```java
final class RequestHandler {
    public void handle(Request request) {
        // Framework gọi method này theo route/config.
    }
}
```

Nếu entry point `handle` không được khai báo cho analyzer, taint flow từ HTTP request có thể không bắt đầu; call graph và findings sẽ thiếu. Model framework thường cần mô tả:

- Entry points và lifecycle hooks.
- Dependency injection và object construction.
- Request/response sources và sinks.
- Callback registration và event dispatch.
- Thread/executor semantics.

Model framework phải gắn với version và cấu hình thực tế, vì convention có thể thay đổi theo bản nâng cấp.

## 10. Abstract interpretation và giới hạn miền trừu tượng

Một abstract interpreter không giữ mọi giá trị concrete. Nó ánh xạ trạng thái thực vào **abstract state** hữu hạn hoặc có khả năng tính toán được.

### 10.1. Concrete state và abstract state

Ví dụ một biến Java `int divisor` có thể nhận nhiều giá trị concrete. Một miền khoảng giữ:

```text
Concrete:
    divisor ∈ {2, 4, 6}

Abstract interval:
    divisor ∈ [2,6]
```

Miền khoảng gọn và hữu ích, nhưng nếu giá trị thật là `{2, 6}` thì interval `[2,6]` còn chứa 3, 4, 5. Đây là trạng thái giả được đưa vào bởi abstraction.

### 10.2. Join

Khi hai nhánh hợp lại:

```java
int divisor;
if (premium) {
    divisor = 2;
} else {
    divisor = 4;
}
return 100 / divisor;
```

Join của hai interval `[2,2]` và `[4,4]` có thể thành `[2,4]`. Vì 0 không thuộc khoảng, rule chia cho 0 vẫn có thể chứng minh an toàn trong mô hình này.

Nhưng nếu các nhánh gán `-2` và `2`, join interval `[-2,2]` chứa 0 dù không nhánh nào gán 0. Một rule đơn giản có thể báo possible division by zero — false positive do mất thông tin nhánh.

### 10.3. Widening và fixed point

Vòng lặp có thể tạo chuỗi giá trị tăng:

```java
int index = 0;
while (condition()) {
    index++;
}
```

Analyzer có thể cần tìm fixed point của dataflow. Widening giúp hội tụ bằng cách mở rộng miền trừu tượng theo một quy tắc; kết quả có thể ít chính xác hơn nhưng đảm bảo kết thúc trong một số miền.

Nếu widening quá sớm, cảnh báo giả có thể tăng. Nếu giới hạn vòng lặp/iteration quá thấp, kết quả có thể unknown hoặc không hoàn tất. **Không được coi một fixed point bị cắt do timeout là fixed point đã hội tụ.**

### 10.4. Context sensitivity

Một method được gọi từ hai caller:

```java
static int divide(int divisor) {
    return 100 / divisor;
}

static int safeCaller() {
    return divide(2);
}

static int unsafeCaller(int input) {
    return divide(input);
}
```

Phân tích context-insensitive có thể gộp input của hai caller thành một miền rộng. Context-sensitive có thể tạo summary riêng cho từng caller/call string hoặc abstraction context khác. Cách sau có thể chính xác hơn nhưng tốn bộ nhớ và thời gian.

Một finding tại method `divide` có thể hợp lý ở mức **method-level** vì method nhận giá trị 0 được; một finding tại `safeCaller` có thể là false positive nếu analyzer gộp context và không giữ hằng số 2. Phải xác định **vị trí và semantics của rule**: method có thể lỗi nói chung hay call site cụ thể có lỗi?

## 11. Tính đúng đắn của library model: không suy từ tên method

Tên API thường gợi ý ý nghĩa nhưng không đủ để model.

| Tên dễ gây hiểu lầm | Điều không thể tự suy ra | Bằng chứng cần xem |
| --- | --- | --- |
| `sanitize` | Đã an toàn cho mọi sink | Context, encoding, validation contract |
| `copy` | Deep copy | Alias của phần tử/field lồng |
| `immutable` | Không có shared mutable backing state | Mutability và ownership semantics |
| `safeParse` | Không ném exception hoặc không trả null | Contract và implementation |
| `closeQuietly` | Luôn đóng đúng resource | Đầu vào null, exception, ownership |
| `validate` | Mọi dữ liệu sau đó an toàn | Predicate được kiểm tra và sink cụ thể |
| `normalize` | Loại bỏ taint | Transformation thực tế |
| `async` | Callback chạy một lần | Scheduling, retry, cancellation |

### 11.1. Sanitizer theo context

Một hàm encode HTML text không tự động bảo vệ:

- HTML attribute.
- JavaScript context.
- CSS.
- URL component.
- SQL.
- Shell command.

Model nên biểu diễn **context cụ thể** và điều kiện sử dụng. Nếu tool chỉ hỗ trợ một nhãn “sanitized” tổng quát, cần tránh gắn nhãn đó cho helper có phạm vi hẹp.

### 11.2. Validation không phải encoding

Một allowlist kiểm tra tên file chỉ cho phép ký tự chữ/số có thể giảm nguy cơ path traversal trong một API cụ thể. Nhưng validation đó không tự mã hóa chuỗi cho SQL hoặc HTML.

Một model bảo mật cần mô tả:

```text
Source:
    request parameter "filename"

Validation:
    allowed character set = [A-Za-z0-9._-]
    applied before filesystem path resolution

Sink:
    filesystem path operation

Claim:
    validated for this filename policy
Not claimed:
    safe for SQL / HTML / shell / URL contexts
```

Điều kiện “áp dụng trước path resolution” cũng quan trọng. Nếu code nối đường dẫn trước, hoặc xử lý symlink ngoài dự kiến, chỉ một regex không bảo đảm mọi rủi ro filesystem đã được giải quyết.

## 12. Thiết kế model: từ hợp đồng tới dữ liệu máy đọc

Một model có thể được viết trong định dạng riêng của analyzer: annotation, external annotations, XML/YAML, stub source, plugin API hoặc mã Java. **Không có một định dạng model chung cho mọi công cụ.**

### 12.1. Mẫu mô tả trung lập

Trước khi chuyển thành syntax cụ thể, ghi hợp đồng:

```text
Model ID:
Library:
Artifact coordinates:
Library version range:
Class binary name:
Method name + exact descriptor:
Overload / generic signature:
Nullness:
Return value / range:
Taint sources and sinks:
Sanitization context:
Alias / ownership:
Heap side effects:
Resource lifecycle:
Exceptions:
Callback semantics:
Evidence and test fixture:
Known limitations:
Model owner / review date:
```

Mẫu này giúp reviewer biết model đang khẳng định điều gì. Các trường không áp dụng có thể ghi N/A; trường chưa rõ nên ghi UNKNOWN, không tự điền giả định.

### 12.2. Model theo đúng method identity

Không định nghĩa model kiểu:

```text
method name = "normalize"
sanitizer = true
```

Một model có ý nghĩa hơn cần gắn:

```text
owner = example.text.LegacyText
method = normalize
parameters = (java.lang.String)
return = java.lang.String
library artifact = example-text:2.4.x
taint transformation = preserves input influence
sql sanitizer = false
nullness = NON_NULL
```

Đây là ví dụ metadata khái niệm, không phải cú pháp XML/YAML chính thức của SpotBugs hoặc sản phẩm khác.

### 12.3. Overload và bridge

Nếu thư viện có:

```java
String normalize(String input);
byte[] normalize(byte[] input);
```

Hai method cùng tên nhưng signature và semantics khác. Model cần gắn đúng signature và binary method identity. Với bytecode generic/bridge, cần xem descriptor và method thực sự được dispatch tới. Không sao chép model cho tất cả overload chỉ vì tên trùng.

### 12.4. Version range không được quá rộng

Một model đúng với `example-parser:1.8` có thể sai ở `2.0`, khi API:

- Bắt đầu trả `Optional`.
- Thay đổi nullness.
- Chuyển từ view sang snapshot hoặc ngược lại.
- Thay đổi callback từ synchronous sang asynchronous.
- Thay đổi cách xử lý exception.

Gắn model cho cả `1.x` và `2.x` mà không kiểm tra là rủi ro. Hãy pin version hoặc xác minh từng dải version bằng tests.

## 13. Kiểm thử library model bằng fixture

Một model cần được kiểm thử giống như code production. Mỗi claim nên có một fixture chứng minh hành vi được mô tả và một fixture phản chứng nếu claim không đúng.

### 13.1. Ma trận kiểm thử

| Model claim | Positive test | Negative/boundary test |
| --- | --- | --- |
| API luôn trả non-null | Caller dereference sau normal return không bị báo nullness | API ném exception trên input lỗi; không coi exceptional path là return |
| API có thể trả null | Caller dereference không guard được báo | Caller kiểm tra cùng local trước dereference |
| API preserve taint | Taint từ source đi qua helper tới sink vẫn được báo | Sink dùng parameter binding được xử lý theo model phù hợp |
| API sanitizes HTML text | Taint phù hợp được giảm ở HTML text sink | Không áp claim đó cho SQL hoặc JavaScript context |
| API trả fresh copy | Mutating input/result không đổi object nội bộ | Helper identity phải giữ alias |
| API trả unmodifiable view | Mutator qua view bị chặn | Source mutation vẫn phản ánh qua view |
| API tạo owned resource | Không đóng resource phải được detector xét | Caller dùng try-with-resources/close |
| API borrowed resource | Callee không bị buộc đóng | Caller vẫn chịu trách nhiệm lifecycle |
| Callback async | Phân tích giữ đường callback và thread boundary | Không giả định callback chạy ngay |

### 13.2. Positive và negative controls

Một bộ test model nên có:

- **Positive control:** trường hợp model phải cho phép rule phát hiện một vi phạm.
- **Negative control:** trường hợp API được dùng đúng hợp đồng và rule không nên báo.
- **Boundary case:** null, empty input, exception, overload, generic, callback, version khác.
- **Unknown case:** API không có implementation/model đủ để kết luận; xác nhận trạng thái không bị coi là PASS.

Không được chỉ test rằng model “làm mất finding”. Cần kiểm tra nó **không làm mất finding khác** ngoài phạm vi claim.

### 13.3. JUnit cho model identity và copy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class LibrarySemanticsTest {
    static byte[] identity(byte[] input) {
        return input;
    }

    static byte[] duplicate(byte[] input) {
        return input.clone();
    }

    @Test
    void identityPreservesAlias() {
        byte[] input = {1, 2};
        byte[] result = identity(input);

        assertSame(input, result);
        result[0] = 9;
        assertEquals(9, input[0]);
    }

    @Test
    void duplicateReturnsFreshArray() {
        byte[] input = {1, 2};
        byte[] result = duplicate(input);

        assertNotSame(input, result);
        result[0] = 9;
        assertEquals(1, input[0]);
    }

    @Test
    void listCopyDoesNotDeepCopyElements() {
        byte[] item = {1, 2};
        List<byte[]> result = List.copyOf(List.of(item));

        result.get(0)[0] = 9;

        assertEquals(9, item[0]);
    }
}
```

JUnit chứng minh semantics của các helper trong fixture. Để test analyzer model, harness cần chạy rule trên caller sử dụng các helper đó và kiểm tra finding mong đợi. **Unit test implementation không tự xác nhận model mà analyzer nạp.**

### 13.4. Test model theo artifact thực

Khi test model của thư viện bên ngoài:

1. Dùng đúng artifact/version và dependency lock.
2. Xác nhận class/method descriptor khớp bytecode.
3. Kiểm tra model được analyzer nạp (log hoặc diagnostic nếu tool cung cấp).
4. Chạy positive/negative fixture.
5. Thu raw findings trước suppression/baseline.
6. Kiểm tra trạng thái timeout/unknown và các target đã xử lý.
7. So kết quả khi model bật/tắt trong fixture cách ly.
8. Ghi hash/version và bằng chứng để regression sau nâng cấp.

Nếu tool không cung cấp cách xác minh model đã nạp, cần ghi rõ hạn chế đó; không suy từ việc file model tồn tại trong repository.

## 14. Differential testing: model so với implementation thật

Một cách hữu ích là kiểm tra **cùng input trên implementation runtime và model semantics**.

Ví dụ model cho `normalize` tuyên bố:

```text
null input -> empty non-null String
non-null input -> trimmed String
taint influence preserved
no mutation of input
```

Fixture runtime:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class NormalizeContractTest {
    @Test
    void nullBecomesEmpty() {
        assertEquals("", LegacyText.normalize(null));
    }

    @Test
    void trimsButDoesNotRemoveContent() {
        assertEquals("x' OR '1'='1",
                LegacyText.normalize("  x' OR '1'='1  "));
    }
}
```

Test thứ hai nhấn mạnh rằng việc trim **không loại bỏ nội dung có ý nghĩa đối với SQL**. Nếu model tuyên bố sanitizer SQL, test này là phản ví dụ.

Differential testing không chứng minh mọi input; nó tìm các khác biệt giữa contract/model và implementation qua bộ input đã chọn. Nên bổ sung property-based/fuzz tests nếu API có không gian input rộng và điều kiện phù hợp.

## 15. Kiểm thử giới hạn suy luận

Ngoài test model, cần có các fixture chủ động kích hoạt những giới hạn mà analyzer có thể gặp.

### 15.1. Reflection

```java
static Object instantiate(String className) throws Exception {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

**Test:** cấu hình một implementation an toàn và một implementation nguy hiểm, rồi xác minh analyzer xử lý target theo phạm vi công bố. Nếu không biết class name lúc phân tích, kết quả nên được ghi là dynamic/unknown hoặc theo cơ chế conservative đã định nghĩa.

### 15.2. Native method

```java
final class NativeBridge {
    native byte[] transform(byte[] input);
}
```

**Test:** không mặc định return là fresh hoặc alias. Nếu rule phụ thuộc điều đó mà không có model/native implementation, xác minh analyzer báo unknown hoặc áp chính sách phù hợp.

### 15.3. Callback

```java
import java.util.function.Consumer;

static void register(Consumer<String> listener) {
    // Framework giữ listener và gọi vào một thời điểm sau.
}
```

**Test:** xác minh taint/alias hoặc resource được capture trong callback không bị mất chỉ vì callback chưa được gọi trực tiếp trong source method.

### 15.4. Interprocedural depth

```java
static String layer1(String input) { return layer2(input); }
static String layer2(String input) { return layer3(input); }
static String layer3(String input) { return input; }
```

**Test:** nếu analyzer giới hạn call depth, tạo chuỗi gọi dài hơn giới hạn và xác minh trạng thái partial/unknown hoặc warning bảo thủ theo semantics tool. Không coi việc không thấy finding là chứng minh dataflow đã bị cắt an toàn.

### 15.5. Exception và cleanup

```java
static void process(java.io.InputStream input) throws java.io.IOException {
    try {
        input.read();
    } finally {
        input.close();
    }
}
```

**Test:** kiểm tra cả normal path lẫn exceptional path. Nếu callback hoặc helper có thể ném trước/sau khi resource được tạo, model phải mô tả đúng thời điểm ownership bắt đầu.

## 16. False positive và false negative do model

| Sai lệch model | Hệ quả có thể xảy ra | Ví dụ |
| --- | --- | --- |
| Khai báo non-null quá mạnh | False negative nullness | `find(id)` có thể trả null nhưng model nói luôn non-null |
| Khai báo sanitizer quá rộng | False negative security | `trim()` bị xem như SQL sanitizer |
| Khai báo fresh copy sai | False negative alias/exposure | Helper trả nguyên input nhưng model nói clone |
| Khai báo view là snapshot | False negative side effect | `unmodifiableList` vẫn nhìn thấy source mutation |
| Khai báo owned resource cho borrowed input | False positive resource leak | Callee bị buộc đóng stream của caller |
| Khai báo callback synchronous sai | False negative concurrency/dataflow | Callback thực thi bất đồng bộ |
| Bỏ qua exception edge | FP hoặc FN tùy rule | Cleanup/taint/state thay đổi trước khi throw |
| Model sai overload/version | FP hoặc FN | Chữ ký khác nhưng model match theo tên |
| Thiếu dynamic targets | False negative | Reflection/plugin implementation không được xét |
| Model quá rộng cho mọi subtype | False positive | Chọn cả implementation không thể được nạp |

### 16.1. Triage theo chuỗi bằng chứng

Khi có finding nghi false positive:

1. Đọc rule ID, location, trace và phiên bản analyzer.
2. Xác nhận target và method signature.
3. Xác định thư viện/phiên bản thật trong runtime classpath.
4. Tìm model/stub/annotation áp dụng cho method.
5. So claim trong model với API contract và implementation.
6. Tạo input phản chứng hoặc test alias/nullness/resource.
7. Chạy lại khi model đã được sửa hoặc loại bỏ.
8. Nếu vẫn thiếu thông tin, giữ trạng thái inconclusive; không suppress chỉ để đóng finding.

Khi nghi false negative:

1. Tạo positive control có đường vi phạm cụ thể.
2. Kiểm tra source/bytecode target và rule activation.
3. Kiểm tra model có vô tình loại taint/alias/null/exception flow không.
4. Kiểm tra call graph, callback, reflection, native và depth limit.
5. So raw finding khi model bật và tắt trong fixture cách ly.
6. Lưu regression để bảo đảm sửa model không tái tạo lỗi.

## 17. Version drift: model có thể lỗi thời

Model là một dạng phụ thuộc của kết quả phân tích. Khi nâng JDK hoặc thư viện, semantics có thể đổi.

Các thay đổi đáng rà soát:

- Method overload mới làm model cũ match nhầm hoặc không match.
- Nullness contract thay đổi.
- Method chuyển từ returning view sang snapshot, hoặc ngược lại.
- Callback chuyển từ synchronous sang asynchronous.
- Resource lifecycle thay đổi.
- API bắt đầu ném exception khác hoặc có side effect mới.
- Bytecode compiler sinh bridge/synthetic methods khác.
- Annotation retention hoặc package thay đổi.

### 17.1. Quản lý vòng đời model

```mermaid
flowchart TD
    A["Model được đề xuất"] --> B["Gắn artifact + version + signature"]
    B --> C["Viết positive / negative / boundary fixtures"]
    C --> D["Đối chiếu contract và implementation"]
    D --> E{"Evidence đạt?"}
    E -- "Không" --> U["UNKNOWN / revise model"]
    E -- "Có" --> P["Pin và publish model"]
    P --> R["Theo dõi library/tool upgrades"]
    R --> V["Chạy lại model regression"]
    V --> X{"Semantics còn tương thích?"}
    X -- "Có" --> K["Giữ model"]
    X -- "Không" --> M["Version model / sửa / retire"]
```

Một model nên có:

- Owner chịu trách nhiệm.
- Artifact coordinate và version range đã kiểm chứng.
- Method signature/binary name.
- Test evidence.
- Known limitations.
- Ngày review hoặc trigger khi dependency/tool thay đổi.

### 17.2. Cache cũng phải phụ thuộc model version

Nếu đổi external model nhưng giữ nguyên source/bytecode, kết quả cũ vẫn có thể lỗi thời. Cache key cần tính đến model/config digest và phiên bản analyzer/rule. Nếu model nullness hoặc taint thay đổi, caller summaries có thể phải invalidated.

**Không được coi model file không đổi là đủ** nếu artifact thư viện hoặc compiler metadata đã thay đổi.

## 18. Tích hợp kiểm tra model trong IDE, build và CI

### 18.1. IDE

IDE giúp developer xem finding gần source, nhưng kết quả có thể khác CI do:

- Classpath hoặc module configuration khác.
- Analyzer/plugin version khác.
- Model/stub không được nạp trong IDE.
- Bytecode chưa được build lại.
- Generated code hoặc framework metadata thiếu.

Một finding biến mất trong IDE không chứng minh model đúng. Hãy xem **effective configuration và target** của cả hai môi trường.

### 18.2. Build local

Một workflow gợi ý:

```text
1. Resolve dependency versions.
2. Compile/build target artifacts nếu analyzer cần bytecode.
3. Nạp đúng rule set và library models.
4. Chạy model fixtures và analyzer.
5. Thu raw findings, model-load diagnostics và run status.
6. So sánh với expected findings.
7. Xuất report và lưu evidence.
```

Không có một lệnh Gradle/Maven duy nhất cho mọi model format. Một số công cụ dùng annotation, một số dùng external stubs, một số cần plugin custom hoặc configuration riêng. Phải pin version và làm theo tài liệu chính thức của analyzer đang dùng.

### 18.3. CI quality gate

CI nên có hai cửa:

```mermaid
flowchart TD
    S["Compile + resolve artifacts"] --> M["Load models / rules"]
    M --> T{"Model and target checks"}
    T -- "Missing / mismatch / unknown" --> I["INCOMPLETE or UNKNOWN"]
    T -- "Verified" --> A["Run analysis and model tests"]
    A --> C{"Completion evidence"}
    C -- "Partial / timeout / failed" --> I
    C -- "Completed" --> F{"Findings policy"}
    F -- "Unaccepted findings" --> X["FAIL / review / fix"]
    F -- "Within policy" --> P["PASS within declared scope"]
```

**Model checks** có thể kiểm tra:

- Model đã được nạp và không có warning unresolved.
- Artifact/version/signature match.
- Positive và negative fixtures đạt expected result.
- Model không tạo finding drift ngoài dự kiến.
- Unknown/unsupported APIs được ghi nhận.

**Analysis completion** kiểm tra:

- Targets được yêu cầu đã được chọn.
- Rule set đúng phiên bản.
- Không có timeout/skipped target không được chấp nhận.
- Report thuộc đúng commit và artifact.
- Suppression/baseline không che finding ngoài policy.

### 18.4. Trạng thái đề xuất

Các nhãn sau là trạng thái **nội bộ gợi ý**, không phải enum chuẩn của mọi analyzer:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `MODEL_VERIFIED` | Model có test và bằng chứng khớp artifact/version đã khai báo |
| `MODEL_MISMATCH` | Model không khớp signature/version hoặc evidence phản bác claim |
| `MODEL_UNKNOWN` | Không đủ dữ liệu để xác minh semantics |
| `ANALYSIS_COMPLETE` | Task hoàn tất theo target/rule/budget đã định |
| `ANALYSIS_PARTIAL` | Một phần target/query chưa có kết luận |
| `ANALYSIS_NOT_RUN` | Rule/target chưa được phân tích |
| `FINDINGS_REVIEWED` | Findings được triage theo chính sách |

Một pipeline chỉ nên báo PASS trong phạm vi đã xác minh. `MODEL_UNKNOWN` không được tự động đổi thành `MODEL_VERIFIED` chỉ vì build xanh.

## 19. Checklist kiểm tra giới hạn suy luận

Khi một rule phụ thuộc thư viện:

### Đầu vào và identity

- Đúng artifact coordinate, version, checksum?
- Đúng class binary name, module và class loader assumptions?
- Đúng method overload, parameter descriptor, return descriptor?
- Generic signature/bridge method có liên quan?
- Source và bytecode có cùng revision?

### Hợp đồng model

- Nullness trên normal return và exceptional path?
- Value/range và điều kiện theo tham số?
- Taint source, propagation, sanitizer và sink context?
- Side effects trên heap/static/global state?
- Alias, fresh allocation, shallow/deep copy?
- Resource ownership, close và transfer?
- Exception và callback semantics?

### Giới hạn analyzer

- Có reflection, native, dynamic loading hoặc framework entry points?
- Call graph có đủ virtual targets?
- Có context/field/path sensitivity nào bị giới hạn?
- Solver/widening/timeout có thể trả unknown hoặc partial?
- Model có được nạp và cache invalidation đúng?

### Kết quả

- Raw findings trước suppression/baseline?
- Positive/negative/boundary fixtures?
- Có test hồi quy cho FP/FN trước đây?
- Run completed hay chỉ exit code 0?
- Unknown/unsupported cases có được báo rõ?

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao analyzer cần library model khi source của ứng dụng gọi API thư viện?

**Đáp án:** Để mô tả hành vi cần cho rule — nullness, taint, side effects, alias, resource, exceptions, callback — khi implementation không được phân tích đầy đủ hoặc cần summary trừu tượng.

**Câu 2.** Model nói `LegacyText.normalize` là SQL sanitizer, nhưng implementation chỉ gọi `trim()`. Rủi ro gì?

**Đáp án:** Model quá lạc quan có thể cắt taint flow trước SQL sink và tạo false negative, che injection.

**Câu 3.** Một giá trị non-null có nhất thiết là dữ liệu đáng tin cậy không?

**Đáp án:** Không. Nullness và taint là hai thuộc tính độc lập; chuỗi non-null vẫn có thể do attacker kiểm soát.

**Câu 4.** `Map.copyOf(map)` có bảo đảm `map.get(key)` không null không?

**Đáp án:** Không. Key không tồn tại vẫn làm `get` trả null; model nullness phải phản ánh khả năng đó.

**Câu 5.** `Collections.unmodifiableList(source)` khác `List.copyOf(source)` như thế nào về alias?

**Đáp án:** Unmodifiable list là view trên source và phản ánh thay đổi cấu trúc source; `List.copyOf` tạo snapshot cấu trúc không sửa được, nhưng không deep-copy phần tử.

**Câu 6.** Vì sao model resource phải phân biệt owned và borrowed stream?

**Đáp án:** Resource do method tạo thường phải được đóng hoặc chuyển giao; stream caller đưa vào có thể thuộc quyền sở hữu caller và callee không nên tự đóng nếu contract không yêu cầu.

**Câu 7.** Một method có return type `int` có nghĩa nó không ném exception không?

**Đáp án:** Không. Method vẫn có thể ném unchecked/checked exception hoặc exception từ dependency; model cần exceptional flow.

**Câu 8.** Vì sao callback async cần model khác callback synchronous?

**Đáp án:** Thời điểm, thread, lifetime, exception propagation và side effects khác; giả định callback chạy ngay có thể làm sai concurrency/dataflow.

**Câu 9.** Native method không có implementation bytecode. Có thể mặc định kết quả luôn fresh không?

**Đáp án:** Không. Nếu không có model hoặc bằng chứng implementation, alias/nullness/side effects có thể là unknown.

**Câu 10.** Sound over-approximation có thể tạo false positive vì sao?

**Đáp án:** Nó giữ cả trạng thái concrete không thể xảy ra để không loại nhầm hành vi thật; rule có thể báo trên trạng thái giả đó.

**Câu 11.** Run completed có chứng minh phân tích complete về mặt toán học không?

**Đáp án:** Không. Run completed thường là trạng thái vận hành; detector và abstraction vẫn có giới hạn.

**Câu 12.** Vì sao interval `[2,4]` có thể mất thông tin mà hai biến đang có tương quan?

**Đáp án:** Miền khoảng độc lập lưu biên từng biến, không lưu quan hệ như `numerator = 2 * divisor`; cần relational domain hoặc path/context sensitivity.

**Câu 13.** Nếu model của overload `normalize(String)` đúng, có thể tự áp cho `normalize(byte[])` không?

**Đáp án:** Không. Overload có signature và semantics khác; phải xác minh từng method identity.

**Câu 14.** Khi nâng thư viện, vì sao phải chạy lại model fixtures?

**Đáp án:** Contract, overload, nullness, side effects, ownership hoặc callback semantics có thể thay đổi; model cũ có thể stale.

**Câu 15.** Nếu analyzer không báo finding vì model unknown, có thể đánh dấu false positive không?

**Đáp án:** Không. Unknown là chưa đủ thông tin, không phải bằng chứng cảnh báo sai hay code an toàn.

**Câu 16.** Unit test chứng minh `duplicate()` trả mảng mới có xác nhận analyzer đã nạp model `duplicate` không?

**Đáp án:** Không. Cần chạy rule harness trên caller và kiểm tra model-load evidence/raw findings.

**Câu 17.** Vì sao model “sanitize mọi context” nguy hiểm?

**Đáp án:** Escaping/validation phụ thuộc sink context; HTML text encoding không tự bảo vệ SQL, JavaScript, URL hoặc shell.

**Câu 18.** Nếu CI báo exit code 0 nhưng một module bị skipped, có được tuyên bố đã phân tích đủ không?

**Đáp án:** Không. Phải kiểm tra target scope và completion evidence; module chưa chạy là not analyzed.

## Ghi nhớ

- **Library model là hợp đồng trừu tượng cho analyzer** về nullness, taint, side effects, alias, resource, exception và callback; model sai có thể gây false negative nghiêm trọng.
- **Tên method không chứng minh semantics**: `sanitize`, `copy`, `safe` hoặc `async` cần được xác minh bằng đúng signature, version và implementation/contract.
- **Soundness, precision và completion là các khái niệm khác nhau**; run hoàn tất không chứng minh mọi lỗi đã được phát hiện, còn unknown không phải an toàn.
- **Kiểm thử model phải có positive, negative, boundary, differential và regression cases**, so raw findings và xác minh model thật sự được nạp.
- Trong **IDE, build và CI**, pin dependency/tool/model versions, lưu bằng chứng scope/completion, rà soát khi nâng cấp và công bố rõ API chưa được mô hình hóa.
