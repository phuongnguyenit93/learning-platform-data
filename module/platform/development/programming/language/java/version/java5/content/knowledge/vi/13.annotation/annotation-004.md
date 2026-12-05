# Các kiểu hợp lệ của phần tử annotation

## 1. Bối cảnh và mục tiêu

Annotation được đưa vào Java từ phiên bản 5 và đến nay vẫn là cơ chế quan trọng để gắn **metadata có cấu trúc** vào lớp, phương thức, trường và những phần khác của chương trình. Annotation được dùng trong biên dịch, công cụ kiểm tra mã, thư viện kiểm thử, dependency injection, ánh xạ dữ liệu và nhiều framework hiện đại.

Một annotation tùy biến được khai báo bằng `@interface`. Các phương thức không tham số trong thân khai báo được gọi là **phần tử annotation** (*annotation elements*). Khác với phương thức Java thông thường, **kiểu trả về của phần tử annotation bị giới hạn nghiêm ngặt**. Ta không thể khai báo tùy ý `List`, `Map`, một đối tượng nghiệp vụ hoặc mảng hai chiều làm phần tử.

Bài thuộc chương **Annotation** của module **JAVA_VERSION_JAVA5**, tập trung vào các kiểu phần tử hợp lệ vẫn còn áp dụng trong Java hiện đại. Sau bài học, bạn có thể:

- Nhận diện chính xác nhóm kiểu được Java chấp nhận trong phần tử annotation.
- Khai báo phần tử kiểu nguyên thủy, `String`, `Class`, `enum`, một annotation khác và mảng một chiều của các kiểu hợp lệ.
- Viết giá trị annotation và `default` đúng cú pháp, đúng giới hạn hằng biên dịch.
- Phân biệt **kiểu phần tử** với **biểu thức được phép dùng làm giá trị**.
- Xử lý nhu cầu cấu hình phức tạp bằng thiết kế metadata phù hợp mà không cố nhét đối tượng động vào annotation.

## 2. Cú pháp phần tử và quy tắc tổng quát

Ví dụ một annotation dành cho phương thức xử lý tác vụ:

~~~java
@interface TaskInfo {
    String name();
    int timeoutSeconds() default 30;
    boolean enabled() default true;
}
~~~

Trong khai báo này:

- `name()` là phần tử kiểu `String`, chưa có mặc định nên bên dùng phải cung cấp.
- `timeoutSeconds()` là phần tử kiểu `int`, có giá trị mặc định `30`.
- `enabled()` là phần tử kiểu `boolean`, có giá trị mặc định `true`.
- Các dấu ngoặc `()` **không có tham số**. Phần tử annotation được khai báo giống phương thức không đối số, không có phần thân.

Cách sử dụng:

~~~java
class Worker {
    @TaskInfo(name = "sync-data", timeoutSeconds = 45)
    void synchronize() {
        // Xử lý công việc.
    }

    @TaskInfo(name = "generate-report")
    void generateReport() {
        // Dùng các giá trị mặc định.
    }
}
~~~

Ở `generateReport()`, hai giá trị `timeoutSeconds = 30` và `enabled = true` đến từ khai báo annotation.

**Nhớ kỹ:** các thành viên của annotation có kiểu xác định ở thời điểm biên dịch. Chúng không phải các thuộc tính tự do có thể nhận mọi đối tượng như cấu hình JSON.

## 3. Danh sách đầy đủ các nhóm kiểu hợp lệ

Một phần tử annotation được phép dùng **một trong các kiểu** sau:

| Nhóm | Ví dụ phần tử | Giá trị minh họa |
|---|---|---|
| 8 kiểu nguyên thủy | `int retries();`, `boolean active();` | `3`, `true` |
| `String` | `String description();` | `"batch-job"` |
| `Class` hoặc dạng tham số hóa của `Class` | `Class<?> type();`, `Class<? extends Runnable> worker();` | `String.class`, `MyRunnable.class` |
| Một kiểu `enum` | `Mode mode();` | `Mode.SAFE` |
| Một kiểu annotation khác | `Audit audit();` | `@Audit(team = "security")` |
| **Mảng một chiều** của một kiểu hợp lệ ở trên | `String[] tags();`, `Mode[] modes();` | `{"fast", "safe"}`, `{Mode.SAFE}` |

Tám kiểu nguyên thủy được chấp nhận là:

`byte`, `short`, `int`, `long`, `float`, `double`, `char` và `boolean`.

Có hai giới hạn dễ bỏ sót:

1. **`void` không phải kiểu phần tử hợp lệ**, dù Java có kiểu trả về `void` cho phương thức thông thường.
2. **Chỉ mảng một chiều** của kiểu phần tử hợp lệ được phép. `String[][]`, `int[][]` hoặc `Class<?>[][]` không hợp lệ.

`String` và `Class` ở đây là hai kiểu đặc biệt được ngôn ngữ quy định; không thể suy rộng rằng mọi lớp của `java.lang` đều dùng được.

## 4. Nhóm kiểu nguyên thủy

Mọi primitive trừ `void` đều được phép làm kiểu phần tử:

~~~java
@interface RuntimeLimits {
    byte priority() default 1;
    short retries() default 3;
    int timeoutMillis() default 1000;
    long maxItems() default 100000L;
    float threshold() default 0.5f;
    double ratio() default 0.75;
    char category() default 'A';
    boolean enabled() default true;
}
~~~

Sử dụng:

~~~java
@RuntimeLimits(
    priority = 2,
    retries = 5,
    timeoutMillis = 2000,
    maxItems = 50000L,
    threshold = 0.8f,
    ratio = 0.95,
    category = 'B',
    enabled = false
)
class ImportTask {
}
~~~

Các giá trị phải **tương thích với kiểu khai báo** theo quy tắc của Java dành cho annotation. Không thể gán một giá trị tùy ý có kiểu khác. Ví dụ:

~~~java
@interface Retry {
    int count();
}

// Hợp lệ:
@Retry(count = 3)
class FirstJob {
}

// Không hợp lệ:
// @Retry(count = "3") // String không chuyển thành int.
// class SecondJob { }
~~~

Một trường hợp cần lưu ý là các **biểu thức hằng ở thời điểm biên dịch**. Cách viết sau hợp lệ:

~~~java
class ConfigConstants {
    static final int DEFAULT_RETRIES = 2 + 1;
}

@Retry(count = ConfigConstants.DEFAULT_RETRIES)
class JobWithConstants {
}
~~~

`DEFAULT_RETRIES` là một *constant variable* vì có kiểu primitive, `final` và được khởi tạo từ biểu thức hằng.

Ngược lại, một biến `static final` có giá trị được tính khi chạy không tự động trở thành biểu thức hằng:

~~~java
class DynamicConstants {
    static final int REBUILD_INTERVAL =
        Integer.parseInt("30"); // Tính khi chạy, không phải constant expression.
}

// Không hợp lệ nếu dùng trong annotation:
// @Retry(count = DynamicConstants.REBUILD_INTERVAL)
// class DynamicJob { }
~~~

Dù `REBUILD_INTERVAL` không đổi sau khởi tạo, lời gọi `Integer.parseInt(...)` không phải biểu thức hằng dành cho giá trị annotation.

## 5. `String`: văn bản hằng làm metadata

`String` là lựa chọn tự nhiên cho nhãn, khóa cấu hình, mã nghiệp vụ hoặc thông điệp ngắn cần được khai báo tĩnh.

~~~java
@interface Route {
    String path();
    String description() default "";
}

@Route(path = "/orders", description = "Tra cứu đơn hàng")
class OrdersResource {
}
~~~

Giá trị `String` có thể là chuỗi literal hoặc biểu thức hằng chuỗi:

~~~java
final class RoutePaths {
    private RoutePaths() {
    }

    public static final String PREFIX = "/api";
    public static final String ORDERS = PREFIX + "/orders";
}

@Route(path = RoutePaths.ORDERS)
class OrdersApi {
}
~~~

Đây là phép ghép chuỗi hằng, nên hợp lệ.

Giá trị trả về từ phương thức thực thi khi chạy không hợp lệ:

~~~java
class PathProvider {
    static String buildPath() {
        return "/orders";
    }
}

// Không hợp lệ:
// @Route(path = PathProvider.buildPath())
// class InvalidApi { }
~~~

Một annotation mô tả metadata **tại thời điểm biên dịch**; nó không phải nơi để gọi logic xây dựng dữ liệu động.

## 6. `Class` và `Class<?>`: tham chiếu một kiểu Java

Một phần tử có thể mang thông tin về lớp hoặc kiểu Java bằng `Class`, thường viết dưới dạng có tham số để tăng an toàn kiểu:

~~~java
@interface DataMapping {
    Class<?> valueType();
}

@DataMapping(valueType = String.class)
class StringMapping {
}
~~~

Giá trị `String.class` là **class literal**, một biểu thức hợp lệ khi gán cho phần tử kiểu `Class<?>`. Java không yêu cầu tạo một đối tượng `String`.

### Ràng buộc bằng generics trên Class

Có thể ràng buộc lớp được chọn phải triển khai một interface hoặc là lớp con của một kiểu nhất định:

~~~java
interface Processor {
    void process();
}

class DefaultProcessor implements Processor {
    public void process() {
        System.out.println("Processing");
    }
}

@interface UseProcessor {
    Class<? extends Processor> value();
}

@UseProcessor(DefaultProcessor.class)
class ProcessingTask {
}
~~~

`Class<? extends Processor>` là **kiểu phần tử hợp lệ**: nó là một dạng sử dụng tham số hóa của `java.lang.Class`. Ràng buộc generic giúp trình biên dịch từ chối lựa chọn không tương thích:

~~~java
// Không hợp lệ: String không triển khai Processor.
// @UseProcessor(String.class)
// class InvalidProcessingTask { }
~~~

Các dạng hợp lệ thường gặp:

~~~java
@interface TypeReferences {
    Class<?> anyType();
    Class<? extends Number> numericType();
    Class<?>[] candidateTypes() default {};
}
~~~

Sử dụng:

~~~java
@TypeReferences(
    anyType = String.class,
    numericType = Integer.class,
    candidateTypes = {String.class, Integer.class, Long.class}
)
class TypeReferenceDemo {
}
~~~

**Không dùng `new Class(...)`, `Class.forName(...)` hay lời gọi phương thức để tạo giá trị phần tử**. Ví dụ `Class.forName("java.lang.String")` chỉ có ý nghĩa như thao tác chạy chương trình, trong khi annotation cần một class literal thích hợp.

Một số câu hỏi thiết kế thường gặp:

- Có thể dùng `int.class` làm giá trị `Class<?>` không? **Có**.
- Có thể dùng `String[].class` không? **Có**: đó là class literal của một kiểu mảng.
- Có thể khai báo phần tử kiểu `Class<?>[]` không? **Có**: đó là mảng một chiều mà **mỗi phần tử** là một `Class`.
- Có thể khai báo `Class<?>[][]` không? **Không**: phần tử annotation không được là mảng hai chiều.

Điểm cuối nhấn mạnh khác nhau giữa **một class literal đại diện cho kiểu mảng** (ví dụ `String[][].class`, vốn là một `Class<?>`) và **một phần tử annotation mang mảng hai chiều các đối tượng Class**, vốn không được phép.

## 7. `enum`: giới hạn trong tập giá trị đặt tên

Nếu một tùy chọn có tập lựa chọn cố định, enum giúp tránh lỗi chính tả và cung cấp kiểm tra kiểu tại thời điểm biên dịch.

~~~java
enum ExecutionMode {
    SAFE,
    FAST,
    STRICT
}

@interface JobMode {
    ExecutionMode value() default ExecutionMode.SAFE;
}

@JobMode(ExecutionMode.STRICT)
class StrictJob {
}
~~~

Phần tử `value()` có kiểu `ExecutionMode`. Trong nơi sử dụng annotation, giá trị phải là **hằng enum đúng kiểu**, chẳng hạn `ExecutionMode.STRICT`.

~~~java
// Không hợp lệ:
// @JobMode("STRICT")                 // String không phải ExecutionMode.
// @JobMode(ExecutionMode.valueOf("STRICT")) // Lời gọi phương thức không hợp lệ.
// class InvalidJob { }
~~~

Đối với annotation, không nên dựa vào chuyển đổi giá trị động để gán phần tử enum. Nếu dữ liệu đến từ file cấu hình hoặc request, hãy chuyển đổi và kiểm tra nó **tại tầng xử lý runtime**, không phải trong cú pháp annotation.

**Lợi ích thiết kế:** khi thêm tùy chọn mới vào `ExecutionMode`, code sử dụng kiểu enum sẽ được kiểm tra về mặt cú pháp và kiểu. Tuy nhiên, nếu framework đọc và xử lý giá trị enum, logic runtime vẫn cần được cập nhật để hiểu ý nghĩa của tùy chọn mới.

## 8. Kiểu annotation lồng nhau làm giá trị phần tử

Một annotation khác có thể được khai báo làm kiểu của phần tử. Điều này giúp gom metadata có cấu trúc mà vẫn tuân thủ giới hạn ngôn ngữ.

~~~java
@interface AuditInfo {
    String owner();
    boolean required() default true;
}

@interface AuditedAction {
    String name();
    AuditInfo audit();
}

@AuditedAction(
    name = "delete-account",
    audit = @AuditInfo(owner = "security", required = true)
)
class DeleteAccountAction {
}
~~~

Giá trị `audit` là một **annotation literal** bắt đầu bằng `@AuditInfo`. Nó không phải một đối tượng được tạo bằng `new AuditInfo(...)`.

Khai báo phần tử có kiểu annotation khác cũng rất hữu ích cho cấu hình nhiều tầng:

~~~java
@interface Header {
    String name();
    String value();
}

@interface RequestConfig {
    Header[] headers() default {};
}

@RequestConfig(headers = {
    @Header(name = "Accept", value = "application/json"),
    @Header(name = "X-Client", value = "learning-platform")
})
class RequestHandler {
}
~~~

`Header[]` là mảng **một chiều** của kiểu annotation hợp lệ; từng giá trị trong mảng là một annotation `@Header(...)`.

Không được khai báo mảng hai chiều `Header[][]`. Nếu cần dữ liệu nhiều tầng hơn, có thể dùng một annotation phụ làm phần tử và mảng các annotation phụ, như `Header[]` ở trên.

## 9. Mảng một chiều của các kiểu hợp lệ

Mảng cho phép một phần tử annotation chứa nhiều giá trị cùng kiểu. Từ Java 5, đây là cách phổ biến để khai báo danh sách vai trò, nhãn, lớp xử lý hoặc enum.

~~~java
@interface AccessPolicy {
    String[] roles() default {};
    int[] allowedPorts() default {8080, 8443};
    Class<?>[] listeners() default {};
    ExecutionMode[] modes() default {ExecutionMode.SAFE};
}
~~~

Sử dụng:

~~~java
@AccessPolicy(
    roles = {"READER", "EDITOR"},
    allowedPorts = {8080, 9090},
    listeners = {Runnable.class, CharSequence.class},
    modes = {ExecutionMode.SAFE, ExecutionMode.STRICT}
)
class ApplicationPolicy {
}
~~~

**Quy tắc quan trọng:** cú pháp mảng trong giá trị annotation dùng danh sách trong dấu ngoặc nhọn `{ ... }`, không phải biểu thức `new String[] { ... }`.

~~~java
// Đúng:
@AccessPolicy(roles = {"ADMIN", "OPERATOR"})
class ValidArrayPolicy {
}

// Không hợp lệ:
// @AccessPolicy(roles = new String[]{"ADMIN", "OPERATOR"})
// class InvalidArrayPolicy { }
~~~

### Viết gọn mảng chỉ có một phần tử

Với phần tử kiểu mảng, Java cho phép bỏ cặp ngoặc nhọn khi giá trị chỉ có **một phần tử**:

~~~java
@AccessPolicy(roles = "ADMIN")
class AdminOnly {
}
~~~

Tương đương về giá trị với:

~~~java
@AccessPolicy(roles = {"ADMIN"})
class AdminOnlyExplicit {
}
~~~

Đây là tiện ích cú pháp khi *gán giá trị cho phần tử mảng*, không có nghĩa rằng kiểu của `roles()` đã thay đổi thành `String`. Khi đọc qua reflection, `roles()` vẫn có kiểu `String[]`.

### Tập rỗng và ràng buộc của mảng

~~~java
@interface Labels {
    String[] value() default {};
}

@Labels({})
class NoLabels {
}

@Labels({"stable"})
class OneLabel {
}
~~~

`{}` biểu diễn mảng rỗng hợp lệ. Trái lại:

~~~java
// Không hợp lệ:
// @Labels(null)             // Giá trị annotation không thể là null.
// @Labels({null})           // Phần tử trong mảng cũng không thể là null.
// @Labels({new String("x")}) // new String(...) không phải constant expression.
// class InvalidLabels { }
~~~

Mỗi phần tử trong mảng vẫn phải tuân theo quy tắc biểu thức giá trị annotation của kiểu đó.

## 10. Những kiểu không hợp lệ và lý do

Các kiểu sau **không được phép** là kiểu trả về của một phần tử annotation:

| Khai báo cố gắng sử dụng | Hợp lệ? | Lý do |
|---|---|---|
| `int count();` | Có | Kiểu nguyên thủy |
| `String id();` | Có | `String` được ngôn ngữ cho phép |
| `Class<?> handler();` | Có | `Class` với tham số kiểu |
| `ExecutionMode mode();` | Có | Kiểu enum |
| `AuditInfo audit();` | Có | Kiểu annotation |
| `String[] tags();` | Có | Mảng một chiều của `String` |
| `Integer retries();` | **Không** | Wrapper `Integer` không phải primitive `int` |
| `Object value();` | **Không** | `Object` không thuộc nhóm kiểu hợp lệ |
| `List<String> values();` | **Không** | Collection không phải kiểu phần tử được phép |
| `Map<String, String> options();` | **Không** | `Map` không phải kiểu phần tử được phép |
| `Optional<String> name();` | **Không** | `Optional` không thuộc nhóm kiểu hợp lệ |
| `int[][] matrix();` | **Không** | Mảng hai chiều |
| `Class<?>[][] types();` | **Không** | Mảng hai chiều |
| `void action();` | **Không** | `void` không phải kiểu phần tử |

Mã minh họa các khai báo **sai** (được chú thích để không gây lỗi cho ví dụ chạy):

~~~java
// Không hợp lệ:
// @interface InvalidMetadata {
//     Integer retries();
//     java.util.List<String> tags();
//     int[][] matrix();
//     Object value();
// }
~~~

Tại sao Java giới hạn như vậy? Metadata annotation phải có thể được trình biên dịch biểu diễn, kiểm tra và lưu dưới dạng các giá trị quy định trong class file. Những đối tượng tùy ý như `List`, `Map` hoặc một bean có vòng đời riêng không thuộc mô hình giá trị annotation.

### Không dùng mảng hai chiều để mô tả dữ liệu nhiều tầng

Giả sử muốn lưu danh sách cặp `key-value`. Thay vì `String[][]`, có thể khai báo một annotation kiểu cặp:

~~~java
@interface Entry {
    String key();
    String value();
}

@interface Entries {
    Entry[] value();
}

@Entries({
    @Entry(key = "host", value = "localhost"),
    @Entry(key = "port", value = "8080")
})
class ConnectionMetadata {
}
~~~

Với cấu hình thay đổi theo môi trường (host, credential, timeout động), nên lưu cấu hình ở hệ thống chuyên trách và chỉ giữ khóa tra cứu hoặc metadata tĩnh trong annotation. Không gắn bí mật hoặc giá trị phụ thuộc môi trường vào annotation trong mã nguồn.

## 11. Giá trị `default` phải phù hợp kiểu và được biết khi biên dịch

Từ khóa `default` sau phần tử annotation khai báo **giá trị mặc định**, không phải phương thức `default` của interface hiện đại.

~~~java
@interface RetryPolicy {
    int maxRetries() default 3;
    String strategy() default "FIXED";
    ExecutionMode mode() default ExecutionMode.SAFE;
    Class<?> processorType() default DefaultProcessor.class;
    String[] labels() default {"normal", "retry"};
}
~~~

Một số quy tắc:

1. **Không thể dùng `null` làm giá trị mặc định.** Với mảng, dùng `{}` nếu “không có giá trị” được biểu diễn bằng tập rỗng.
2. **Mặc định của phần tử `Class` phải là class literal** tương thích, ví dụ `String.class`.
3. **Mặc định của phần tử enum phải là hằng enum** cùng kiểu, ví dụ `ExecutionMode.SAFE`.
4. **Mặc định của phần tử annotation là annotation literal**, ví dụ `@AuditInfo(owner = "security")`.
5. **Mặc định của phần tử primitive hoặc `String` là biểu thức hằng** thích hợp, không phải kết quả gọi phương thức runtime.
6. **Mặc định của mảng** có thể là `{}`, `{...}`, hoặc trong trường hợp một phần tử có thể dùng biểu thức đơn thích hợp.

Ví dụ:

~~~java
@interface AuditRule {
    AuditInfo info() default @AuditInfo(owner = "platform");
    String[] roles() default {};
}
~~~

Khi một vị trí sử dụng annotation bỏ qua phần tử có mặc định, giá trị được hiểu theo `default` của khai báo phần tử. Việc đổi mặc định về sau có thể ảnh hưởng hành vi của code đọc annotation, kể cả những vị trí không khai báo giá trị rõ ràng. Vì vậy cần cân nhắc tương thích khi thay đổi default trong API hoặc framework dùng chung.

## 12. Trường hợp đặc biệt: phần tử tên `value()`

Java hỗ trợ cú pháp rút gọn khi phần tử của annotation có tên **`value`**:

~~~java
@interface FeatureKey {
    String value();
}

@FeatureKey("checkout")
class CheckoutFeature {
}
~~~

Cách viết trên tương đương:

~~~java
@FeatureKey(value = "checkout")
class CheckoutFeatureExplicit {
}
~~~

Nếu có nhiều phần tử, các phần tử khác được phép bỏ qua **khi chúng có giá trị mặc định**:

~~~java
@interface FeatureFlag {
    String value();
    boolean enabled() default true;
}

@FeatureFlag("export")
class ExportFeature {
}

@FeatureFlag(value = "billing", enabled = false)
class BillingFeature {
}
~~~

Không thể bỏ phần tử bắt buộc chỉ vì `value()` đã được chỉ định:

~~~java
@interface Endpoint {
    String value();
    String method();
}

// Không hợp lệ vì thiếu method():
// @Endpoint("/orders")
// class InvalidEndpoint { }
~~~

Phân biệt `value()` với kiểu trả về `String`: quy tắc rút gọn liên quan đến **tên phần tử `value`**, không giới hạn ở `String`. Phần tử `int value()` hoặc `ExecutionMode value()` cũng có thể dùng cú pháp rút gọn tương ứng.

## 13. Ví dụ hoàn chỉnh: annotation chứa đủ nhóm kiểu

Ví dụ sau dùng một tệp `AnnotationElementTypesDemo.java`. Nó có các kiểu `String`, `int`, `boolean`, `enum`, `Class<? extends ...>`, mảng `String[]` và một annotation lồng nhau. `@Retention(RUNTIME)` cho phép chương trình đọc dữ liệu qua reflection.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

enum Severity {
    LOW,
    NORMAL,
    HIGH
}

interface Processor {
    void execute();
}

class DefaultProcessor implements Processor {
    public void execute() {
        System.out.println("Executing");
    }
}

@Retention(RetentionPolicy.RUNTIME)
@Target({})
@interface OwnerInfo {
    String team();
    boolean audited() default false;
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface JobDefinition {
    String name();
    int timeoutSeconds() default 30;
    boolean enabled() default true;
    Severity severity() default Severity.NORMAL;
    Class<? extends Processor> processor() default DefaultProcessor.class;
    String[] roles() default {};
    OwnerInfo owner() default @OwnerInfo(team = "platform");
}

@JobDefinition(
    name = "daily-report",
    timeoutSeconds = 60,
    severity = Severity.HIGH,
    processor = DefaultProcessor.class,
    roles = {"REPORT_READER", "REPORT_WRITER"},
    owner = @OwnerInfo(team = "analytics", audited = true)
)
public class AnnotationElementTypesDemo {
    public static void main(String[] args) {
        JobDefinition info =
            AnnotationElementTypesDemo.class.getAnnotation(JobDefinition.class);

        if (info == null) {
            throw new IllegalStateException("Không tìm thấy JobDefinition");
        }

        System.out.println(info.name());                 // daily-report
        System.out.println(info.timeoutSeconds());       // 60
        System.out.println(info.enabled());              // true
        System.out.println(info.severity());             // HIGH
        System.out.println(info.processor().getName());  // DefaultProcessor
        System.out.println(Arrays.toString(info.roles()));
        // [REPORT_READER, REPORT_WRITER]
        System.out.println(info.owner().team());         // analytics
        System.out.println(info.owner().audited());      // true
    }
}
~~~

Phân tích:

| Phần tử | Kiểu khai báo | Dữ liệu được gán |
|---|---|---|
| `name` | `String` | `"daily-report"` |
| `timeoutSeconds` | `int` | `60` |
| `enabled` | `boolean` | Dùng mặc định `true` |
| `severity` | `Severity` | `Severity.HIGH` |
| `processor` | `Class<? extends Processor>` | `DefaultProcessor.class` |
| `roles` | `String[]` | Hai chuỗi |
| `owner` | `OwnerInfo` | `@OwnerInfo(team = "analytics", audited = true)` |

`@Target({})` trong `OwnerInfo` thể hiện kiểu annotation này được thiết kế để dùng làm **giá trị lồng bên trong annotation khác**, không nhằm gắn trực tiếp lên khai báo lớp hoặc phương thức. `@Target(ElementType.TYPE)` trong `JobDefinition` giới hạn vị trí gắn vào kiểu; `@Retention(RetentionPolicy.RUNTIME)` giữ metadata để đọc khi chạy. Những quy tắc về `Target` và `Retention` là khía cạnh sử dụng annotation, độc lập với quy tắc kiểu phần tử.

Ví dụ vẫn dùng cú pháp annotation, enum, generics và reflection có từ Java 5; các ứng dụng Java hiện đại có thể dùng tương tự.

## 14. Khi thiết kế API annotation trong ứng dụng hiện đại

Không phải mọi dữ liệu “cấu hình” đều nên được đưa vào annotation. Hãy chọn phần tử theo tính chất dữ liệu:

| Nhu cầu | Kiểu phần tử phù hợp | Lý do |
|---|---|---|
| Số lần thử lại cố định | `int` | Kiểm tra kiểu và giá trị hằng ở thời điểm biên dịch |
| Bật/tắt tính năng tĩnh | `boolean` | Thể hiện lựa chọn rõ ràng |
| Mã định danh hoặc khóa cấu hình | `String` | Lưu metadata ổn định |
| Lựa chọn giữa các chế độ xác định | Kiểu `enum` | Tránh chuỗi sai chính tả |
| Chọn một lớp xử lý theo hợp đồng interface | `Class<? extends Interface>` | Có kiểm tra ràng buộc kiểu |
| Danh sách tên quyền tĩnh | `String[]` hoặc `Enum[]` | Chứa nhiều giá trị cùng kiểu |
| Nhiều mục metadata có cấu trúc nhỏ | Annotation lồng nhau và mảng annotation | Không cần `Map` hoặc mảng hai chiều |
| Giá trị cần thay đổi khi chương trình đang chạy | Cấu hình runtime, service hoặc đối tượng riêng | Annotation không phù hợp để biểu diễn trạng thái động |

Hai giới hạn thực tế cần đặc biệt lưu ý:

**Thứ nhất, mã hóa cấu hình thành class file làm giảm tính linh hoạt runtime.** Nếu port, endpoint hay thông tin bảo mật thay đổi theo môi trường, đặt giá trị đó trong annotation có thể gây khó quản trị. Annotation nên mô tả metadata tĩnh; hệ thống cấu hình giải quyết phần dữ liệu biến động.

**Thứ hai, không nhầm “hợp lệ về kiểu” với “đúng về nghiệp vụ”.** `int timeoutSeconds()` chấp nhận số nguyên hợp lệ về cú pháp, nhưng số âm có thể không có ý nghĩa. Nếu annotation được tiêu thụ bởi framework hoặc bộ xử lý, cần kiểm tra thêm các ràng buộc nghiệp vụ tại điểm xử lý; kiểu phần tử chỉ bảo đảm một phần.

## 15. Các lỗi thường gặp và cách sửa

### Lỗi 1: Dùng wrapper thay primitive

~~~java
// Sai:
// @interface Retry {
//     Integer attempts();
// }

// Đúng:
@interface Retry {
    int attempts();
}
~~~

`Integer` không thuộc nhóm kiểu phần tử hợp lệ, trong khi `int` thuộc nhóm primitive được phép.

### Lỗi 2: Dùng List để có nhiều giá trị

~~~java
// Sai:
// @interface Tags {
//     java.util.List<String> names();
// }

// Đúng:
@interface Tags {
    String[] names();
}
~~~

Nếu danh sách thực tế phải được bổ sung từ cơ sở dữ liệu hoặc thay đổi khi chạy, hãy để phần dữ liệu đó ở tầng runtime.

### Lỗi 3: Dùng biểu thức chạy chương trình làm giá trị

~~~java
@interface Timeout {
    int seconds();
}

class RuntimeOptions {
    static int defaultSeconds() {
        return 60;
    }
}

// Sai:
// @Timeout(seconds = RuntimeOptions.defaultSeconds())
// class BackgroundTask { }

// Đúng:
@Timeout(seconds = 60)
class BackgroundTask {
}
~~~

Nếu cần dùng tên hằng, tạo một `static final int` khởi tạo bằng biểu thức hằng thay vì gọi phương thức.

### Lỗi 4: Dùng chuỗi thay hằng enum

~~~java
// Sai:
// @JobMode("SAFE")
// class SafeJob { }

// Đúng:
@JobMode(ExecutionMode.SAFE)
class SafeJob {
}
~~~

Dùng kiểu enum giúp trình biên dịch kiểm tra giá trị hợp lệ.

### Lỗi 5: Nhầm mảng giá trị với phần tử mảng hai chiều

~~~java
@interface Classes {
    Class<?>[] value();
}

@Classes({String.class, Integer.class})
class ValidClasses {
}

// Không hợp lệ: kiểu phần tử hai chiều.
// @interface InvalidClasses {
//     Class<?>[][] value();
// }
~~~

Mảng `Class<?>[]` là hợp lệ; `Class<?>[][]` không hợp lệ dù từng đối tượng `Class` bên trong có thể mô tả một kiểu mảng.

### Lỗi 6: Dùng giá trị null làm “không thiết lập”

~~~java
// Sai:
// @interface OptionalName {
//     String value() default null;
// }

// Đúng khi chuỗi rỗng là một sentinel đã quy ước:
@interface OptionalName {
    String value() default "";
}
~~~

Không có một biểu diễn thiếu giá trị dùng chung cho mọi annotation. Nếu `""` cũng là một giá trị có nghĩa, hãy chọn một quy ước khác hoặc thiết kế các phần tử bổ sung để diễn đạt trạng thái.

## 16. Bài tập tự kiểm tra

### Bài 1: Phân loại kiểu

Đánh dấu hợp lệ hay không hợp lệ cho từng phần tử:

~~~java
// Xét riêng từng khai báo:
boolean active();
String[] names();
Class<? extends Runnable> handler();
Long timeout();
int[][] matrix();
ExecutionMode[] modes();
AuditInfo reviewer();
java.util.Set<String> tags();
~~~

**Đáp án:** hợp lệ là `boolean`, `String[]`, `Class<? extends Runnable>`, `ExecutionMode[]` và `AuditInfo`. Không hợp lệ là `Long` (wrapper), `int[][]` (mảng hai chiều) và `Set<String>` (collection ngoài nhóm được phép).

### Bài 2: Xác định biểu thức annotation hợp lệ

Cho:

~~~java
@interface Batch {
    int size();
    String label();
}

class BatchDefaults {
    static final int FIXED_SIZE = 10 + 5;
    static final int DYNAMIC_SIZE = Integer.parseInt("15");
}
~~~

Các cách sử dụng nào hợp lệ?

~~~java
@Batch(size = 15, label = "main")
class BatchA {
}

@Batch(size = BatchDefaults.FIXED_SIZE, label = "fixed")
class BatchB {
}

// @Batch(size = BatchDefaults.DYNAMIC_SIZE, label = "dynamic")
// class BatchC { }
~~~

**Đáp án:** `BatchA` và `BatchB` hợp lệ. `BatchC` không hợp lệ vì `DYNAMIC_SIZE` được tính bằng lời gọi phương thức runtime và không phải constant variable.

### Bài 3: Viết annotation có mảng và giá trị mặc định

Yêu cầu tạo `@AccessRule` gồm:

- `String resource()` bắt buộc.
- `ExecutionMode mode()` mặc định `ExecutionMode.SAFE`.
- `String[] roles()` mặc định rỗng.
- `Class<?>[] handlers()` mặc định rỗng.

**Gợi ý lời giải:**

~~~java
@interface AccessRule {
    String resource();
    ExecutionMode mode() default ExecutionMode.SAFE;
    String[] roles() default {};
    Class<?>[] handlers() default {};
}

@AccessRule(
    resource = "orders",
    roles = {"READER", "AUDITOR"},
    handlers = {DefaultProcessor.class}
)
class OrderAccess {
}
~~~

### Bài 4: Thiết kế metadata nhiều cặp khóa và giá trị

Một annotation cần khai báo hai cặp `name-value`. Vì sao không thể dùng `String[][]`? Hãy tạo `Pair` và `PairList` tương ứng.

**Gợi ý lời giải:**

~~~java
@interface Pair {
    String name();
    String value();
}

@interface PairList {
    Pair[] value();
}

@PairList({
    @Pair(name = "environment", value = "staging"),
    @Pair(name = "owner", value = "platform")
})
class DeploymentInfo {
}
~~~

`Pair[]` là mảng một chiều của annotation `Pair`, phù hợp với quy tắc kiểu phần tử.

### Bài 5: Phân biệt kiểu phần tử và giá trị

Xét:

~~~java
@interface EnabledFeatures {
    String[] value();
}

@EnabledFeatures("search")
class SearchFeature {
}
~~~

`value()` có đổi kiểu thành `String` vì chỉ có một giá trị hay không?

**Đáp án:** Không. `value()` vẫn trả về `String[]`. Cú pháp `"search"` ở nơi gán được Java hiểu như một mảng một phần tử. Tương đương `@EnabledFeatures({"search"})`.

## 17. Ghi nhớ để áp dụng

Kiểu của phần tử annotation được giới hạn trong **primitive (trừ `void`), `String`, `Class` và dạng tham số hóa của `Class`, enum, annotation và mảng một chiều của các kiểu đó**. Những kiểu phổ biến trong mã ứng dụng như `Integer`, `List`, `Map`, `Optional`, đối tượng nghiệp vụ và mảng nhiều chiều không được phép. Khi dùng annotation, giá trị phải được khai báo theo cú pháp tĩnh hợp lệ: biểu thức hằng cho primitive/`String`, class literal cho `Class`, hằng enum cho enum, annotation literal cho annotation và danh sách phần tử hợp lệ cho mảng.

Trong Java hiện đại, nên dùng annotation để mô tả metadata ổn định, rõ kiểu và dễ kiểm tra; giữ cấu hình thay đổi khi chạy ở tầng xử lý phù hợp. Nếu dữ liệu cần nhiều trường nhỏ có cấu trúc, hãy kết hợp **annotation lồng nhau và mảng một chiều** thay vì tìm cách đưa collection hoặc đối tượng runtime vào phần tử.
