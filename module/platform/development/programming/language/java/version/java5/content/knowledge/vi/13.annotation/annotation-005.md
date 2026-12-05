# Giá trị mặc định và quy tắc giá trị hằng trong annotation

## 1. Bối cảnh và mục tiêu

Annotation (chú thích mã nguồn) được đưa vào Java 5 và vẫn là nền tảng của nhiều công cụ Java hiện đại: kiểm tra ở thời điểm biên dịch, annotation processing, cấu hình framework và đọc metadata bằng reflection. Một annotation có thể khai báo các **phần tử** (*elements*) thông qua phương thức không có tham số trong `@interface`. Khi sử dụng annotation, người viết mã cung cấp giá trị cho các phần tử cần thiết và có thể bỏ qua những phần tử đã có giá trị mặc định.

Điểm cần hiểu sâu là giá trị của annotation chịu **quy tắc riêng tại thời điểm biên dịch**. Không thể truyền tùy ý một biến, lời gọi phương thức hay đối tượng được tính ở runtime. Đồng thời, chữ `default` ở khai báo annotation không có ý nghĩa giống phương thức `default` của interface thông thường.

Sau bài này, bạn sẽ:

- Khai báo và sử dụng giá trị mặc định đúng cú pháp `default`.
- Nhận diện phần tử bắt buộc và phần tử có thể bỏ qua khi dùng annotation.
- Phân biệt **constant expression** với biến `final` chỉ được gán một lần nhưng tính giá trị ở runtime.
- Biết quy tắc giá trị cho primitive, `String`, `Class`, enum, annotation lồng nhau và mảng.
- Giải thích tác động của việc thay đổi giá trị mặc định đối với code đã biên dịch và metadata đọc bằng reflection.
- Áp dụng cách thiết kế annotation dễ đọc, ổn định khi bảo trì.

## 2. Cú pháp khai báo phần tử và giá trị mặc định

Ví dụ một annotation dùng để mô tả chính sách chạy tác vụ:

```java
@interface TaskPolicy {
    String name();                   // Bắt buộc: không có default
    int maxAttempts() default 3;     // Có thể bỏ qua
    boolean enabled() default true;  // Có thể bỏ qua
}

@TaskPolicy(name = "send-email")
class EmailJob {
}

@TaskPolicy(name = "sync-data", maxAttempts = 5, enabled = false)
class SyncJob {
}
```

Phần tử `name()` bắt buộc được cung cấp tại chỗ dùng vì không có giá trị mặc định. Với `EmailJob`, giá trị hiệu lực của `maxAttempts()` là `3` và `enabled()` là `true`. `SyncJob` ghi đè các giá trị mặc định thành `5` và `false`.

Đối với phần tử:

```java
int maxAttempts() default 3;
```

- `int` là kiểu dữ liệu của phần tử annotation.
- `maxAttempts` là tên phần tử, được biểu diễn bằng khai báo phương thức **không có tham số**.
- `default 3` là giá trị dùng khi không có giá trị tường minh ở chỗ sử dụng.
- Dấu `;` kết thúc khai báo; không có phần thân phương thức.

Phần tử annotation có giá trị mặc định **không phải** một `default method` (phương thức có triển khai) của interface thông thường. Trong annotation, `default` gắn **metadata giá trị**, không cung cấp code để thực thi.

Ví dụ không hợp lệ:

```java
@TaskPolicy
class MissingName {
}
// LỖI BIÊN DỊCH: thiếu giá trị cho phần tử name() không có default.
```

Muốn sử dụng dạng `@TaskPolicy` không có cặp ngoặc và không gán phần tử, cần tất cả các phần tử của annotation đó đều có giá trị mặc định.

## 3. Những kiểu dữ liệu nào được phép dùng làm phần tử?

Theo JLS §9.6.1, kiểu trả về của một phần tử annotation thuộc một trong các nhóm được hỗ trợ:

| Nhóm kiểu | Ví dụ khai báo hợp lệ |
| --- | --- |
| Primitive (8 kiểu) | `int retries() default 3;`, `boolean enabled() default true;` |
| `String` | `String category() default "general";` |
| `Class` hoặc kiểu `Class` có tham số kiểu phù hợp | `Class<?> handler() default Void.class;` |
| Một kiểu `enum` | `Mode mode() default Mode.SAFE;` |
| Một kiểu annotation khác | `Info info() default @Info(value = "basic");` |
| Mảng **một chiều** của các kiểu hợp lệ ở trên | `String[] tags() default {};`, `Mode[] modes() default {Mode.SAFE};` |

Ví dụ kết hợp các nhóm hợp lệ:

```java
enum Mode {
    FAST, SAFE
}

@interface Info {
    String value();
}

@interface JobOptions {
    int retries() default 3;
    String label() default "job";
    Class<?> payloadType() default String.class;
    Mode mode() default Mode.SAFE;
    Info info() default @Info("standard");
    String[] tags() default {};
}
```

Không thể khai báo phần tử annotation có kiểu `Integer`, `Object`, `List<String>`, `Map<String, String>` hoặc mảng đa chiều như `String[][]`. Những kiểu này có thể được sử dụng ở nơi khác trong Java, nhưng **không nằm trong tập kiểu phần tử annotation được JLS cho phép**.

```java
// Các khai báo sau đều KHÔNG HỢP LỆ nếu đặt trong @interface:
// Integer retries() default 3;
// Object payload();
// java.util.List<String> tags();
// String[][] matrix();
```

Nếu cần diễn đạt danh sách, dùng mảng một chiều với phần tử hợp lệ. Nếu cần mô tả cấu trúc phức tạp, có thể dùng annotation lồng nhau hoặc mã định danh đơn giản rồi xử lý bằng mã ứng dụng. Đừng cố lưu một đối tượng runtime trực tiếp vào metadata annotation.

## 4. Giá trị nguyên thủy và `String` phải là biểu thức hằng

Khi phần tử có kiểu primitive hoặc `String`, giá trị gán ở chỗ sử dụng annotation hoặc sau `default` phải là **constant expression** theo JLS §15.29, với kiểu phù hợp.

Các ví dụ hợp lệ:

```java
@interface Retry {
    int maxAttempts() default 2 + 1;
    long timeoutMillis() default 2L * 1000L;
    String prefix() default "job-" + "ready";
    boolean tracing() default false;
}

@Retry(maxAttempts = 4 * 2, prefix = "batch-" + "sync")
class BatchJob {
}
```

`2 + 1`, `2L * 1000L` và phép nối những chuỗi hằng được tính trong ngữ cảnh biên dịch. Giá trị của annotation được xác định mà không cần gọi phương thức nghiệp vụ hay truy cập một đối tượng ở runtime.

### 4.1. Constant variable khác với biến `final` nói chung

Một **constant variable** (JLS §4.12.4) là biến `final` thuộc kiểu primitive hoặc `String`, được khởi tạo bằng constant expression. Đối với trường lớp, `static final` thường được dùng để khai báo hằng có thể tham chiếu trong annotation, nhưng **hai modifier này chưa đủ** để biến một biểu thức runtime thành hằng biên dịch.

```java
final class Defaults {
    static final int RETRIES = 2 + 1;               // constant variable
    static final String LABEL = "order-" + "worker"; // constant variable

    static final int CALCULATED = Integer.parseInt("3");
    static final String FROM_ENV = System.getProperty("app.name");

    private Defaults() {
    }
}

@interface JobConfiguration {
    int retries() default Defaults.RETRIES;     // Hợp lệ
    String label() default Defaults.LABEL;      // Hợp lệ
}

@JobConfiguration(retries = Defaults.RETRIES)
class OrderWorker {
}
```

`Defaults.CALCULATED` và `Defaults.FROM_ENV` không phải constant variable vì được khởi tạo bằng lời gọi phương thức. Không thể dùng chúng cho `int` hoặc `String` của annotation:

```java
// @interface InvalidConfiguration {
//     int retries() default Defaults.CALCULATED; // LỖI BIÊN DỊCH
//     String name() default Defaults.FROM_ENV;   // LỖI BIÊN DỊCH
// }

// @JobConfiguration(retries = Integer.parseInt("3"))
// class InvalidJob { } // LỖI BIÊN DỊCH
```

Điểm kiểm tra khi review: **giá trị có thể được quyết định hoàn toàn ở thời điểm biên dịch không?** Nếu một trường `static final` được khởi tạo bằng method call, `new ...` hoặc dữ liệu cấu hình runtime, nó không đáp ứng điều kiện constant expression.

### 4.2. Không nhầm compile-time constant với mọi biểu thức hợp lệ trong Java

Phần lớn biểu thức Java đều có thể xuất hiện trong thân phương thức, nhưng không phải tất cả đều hợp lệ bên trong annotation.

| Biểu thức cho phần tử `int` hoặc `String` | Hợp lệ? | Lý do |
| --- | --- | --- |
| `3`, `2 + 1`, `"api" + "-v1"` | Có | Constant expression |
| `Defaults.RETRIES` | Có | Tham chiếu constant variable phù hợp |
| `Integer.parseInt("3")` | Không | Method call |
| `Math.max(2, 3)` | Không | Method call dù kết quả dễ đoán |
| `System.getenv("RETRY_COUNT")` | Không | Giá trị runtime |
| `new String("job")` | Không | Biểu thức tạo đối tượng |
| `Defaults.CALCULATED` | Không | `final` nhưng không phải constant variable |
| `null` | Không | Annotation element không chấp nhận `null` |

Việc phần tử dùng kiểu `String` không khiến các phép biến đổi như `toUpperCase()` trở thành giá trị hằng. Nếu cần giá trị phụ thuộc môi trường, hãy đọc dữ liệu cấu hình ở runtime từ nơi thích hợp thay vì cố đưa biểu thức đó vào annotation.

## 5. Giá trị của `enum`, `Class` và annotation lồng nhau

Quy tắc **constant expression** dành cho primitive và `String`. Những nhóm kiểu khác có quy tắc riêng; không nên nói chung rằng *mọi giá trị annotation đều phải là hằng kiểu số hoặc chuỗi*.

### 5.1. Phần tử enum: dùng tên hằng enum

```java
enum Level {
    LOW, NORMAL, HIGH
}

@interface Priority {
    Level value() default Level.NORMAL;
}

@Priority(Level.HIGH)
class UrgentJob {
}
```

`Level.NORMAL` hoặc `Level.HIGH` là tên hằng enum hợp lệ. Không thể thay bằng việc tính động giá trị:

```java
// @Priority(Level.valueOf("HIGH"))
// class InvalidUrgentJob { } // LỖI: method call không phải hằng enum
```

Enum constant **không phải constant expression theo định nghĩa dùng cho primitive và `String`**; nó hợp lệ vì JLS có quy tắc riêng cho phần tử kiểu enum.

### 5.2. Phần tử `Class`: dùng class literal

```java
@interface Payload {
    Class<?> value() default String.class;
}

@Payload(Integer.class)
class NumericMessage {
}
```

`String.class` và `Integer.class` là **class literals**, đúng loại giá trị được cho phép với phần tử `Class`. Không thể dùng lời gọi:

```java
// @Payload(Class.forName("java.lang.Integer"))
// class InvalidMessage { } // LỖI BIÊN DỊCH
```

Có thể dùng kiểu giới hạn để tránh chọn nhầm lớp:

```java
@interface NumberType {
    Class<? extends Number> value() default Integer.class;
}

@NumberType(Long.class)
class NumericTask {
}

// @NumberType(String.class) // LỖI: String không extends Number
// class InvalidNumericTask { }
```

### 5.3. Annotation lồng nhau: giá trị cũng là annotation

```java
@interface Owner {
    String name();
    String team() default "platform";
}

@interface ServiceInfo {
    Owner owner() default @Owner(name = "unknown");
}

@ServiceInfo(owner = @Owner(name = "Mai", team = "backend"))
class InventoryService {
}
```

Giá trị `owner` là một **annotation** khác có cấu trúc hợp lệ. Phần tử `name` của `Owner` vẫn bắt buộc phải có, kể cả khi `Owner` nằm trong biểu thức `default` của `ServiceInfo`.

## 6. Phần tử mảng: khai báo, giá trị rỗng và giá trị đơn

Mảng trong annotation chỉ được có **một chiều** và phần tử phải thuộc một trong những kiểu cho phép. Cú pháp thông dụng là dấu ngoặc nhọn, không phải biểu thức tạo mảng bằng `new`:

```java
@interface Roles {
    String[] value() default {};
}

@Roles({"reader", "writer"})
class Editor {
}

@Roles("reader")
class Viewer {
}

@Roles
class Guest {
}
```

Các cách dùng ở trên đều hợp lệ:

- `@Roles({"reader", "writer"})` truyền mảng có hai giá trị.
- `@Roles("reader")` là cú pháp rút gọn được Java cho phép: một phần tử đơn tương ứng với mảng một phần tử.
- `@Roles` dùng giá trị mặc định `{}`, tức mảng rỗng.

Ví dụ một annotation có nhiều phần tử:

```java
@interface Route {
    String path();
    String[] methods() default {"GET"};
    int[] successCodes() default {200};
}

@Route(path = "/orders")
class OrderEndpoint {
}

@Route(path = "/orders", methods = {"GET", "POST"}, successCodes = {200, 201})
class OrderEndpointCustom {
}
```

`@Route(path = "/orders", methods = "POST")` cũng hợp lệ; `methods` khi đọc sẽ là mảng một phần tử chứa `"POST"`. Đây là *cú pháp singleton* của phần tử mảng annotation, không thay đổi kiểu khai báo `String[]`.

Các ví dụ không hợp lệ:

```java
// @Route(path = "/orders", methods = new String[]{"GET"})
// class InvalidArraySyntax { } // LỖI: không dùng 'new' để tạo element value

// @interface InvalidArrayType {
//     String[][] paths(); // LỖI: mảng nhiều chiều
// }

// @interface InvalidNullValue {
//     String[] roles() default null; // LỖI: không được dùng null
// }
```

Mảng rỗng `{}` là giá trị hợp lệ; `null` không phải lựa chọn thay thế. Nếu nghiệp vụ cần phân biệt “chưa cấu hình” với “đã cấu hình rỗng”, nên thiết kế thêm phần tử biểu thị trạng thái hoặc quy ước rõ ràng và kiểm tra ở tầng xử lý metadata.

## 7. Khi bỏ qua phần tử mặc định, annotation được hiểu ra sao?

Một annotation **phải** chỉ rõ giá trị cho mỗi phần tử không có `default`; có thể bỏ qua mọi phần tử có `default`. Người dùng cũng có thể ghi tường minh một giá trị giống mặc định.

```java
@interface RetryPolicy {
    int attempts() default 3;
    boolean backoff() default true;
}

@RetryPolicy
class JobA {
}

@RetryPolicy(attempts = 3)
class JobB {
}

@RetryPolicy(attempts = 5, backoff = false)
class JobC {
}
```

Ở thời điểm sử dụng định nghĩa hiện tại, `JobA` và `JobB` đều có `attempts() == 3`. Tuy nhiên, hai khai báo **khác nhau về việc có ghi giá trị tường minh hay không**, và khác biệt này quan trọng khi thay đổi mặc định trong tương lai.

### 7.1. Phần tử tên `value` và cú pháp rút gọn

Nếu một phần tử tên `value`, và mọi phần tử khác đều có `default`, có thể bỏ tên `value =`:

```java
@interface Operation {
    String value();
    boolean audited() default true;
}

@Operation("create")
class CreateAction {
}

@Operation(value = "delete", audited = false)
class DeleteAction {
}
```

`@Operation("create")` tương đương `@Operation(value = "create")`. Vì `audited` có giá trị mặc định, nó không bắt buộc xuất hiện.

Nhưng `@Operation` đứng riêng là **không hợp lệ**, do `value()` không có `default`. Quy tắc cú pháp ngắn không loại bỏ nghĩa vụ cung cấp những phần tử bắt buộc.

### 7.2. Không có nghĩa là “khởi tạo giá trị khi đối tượng được tạo”

Annotation không hoạt động như constructor cấp đối tượng. `default 3` là thông tin trong định nghĩa annotation, không phải việc gọi hàm khởi tạo mỗi lần tạo instance của lớp được gắn annotation.

Ví dụ `@RetryPolicy(attempts = 5)` trên `JobC` không tự chạy lại tác vụ năm lần. Nó chỉ cung cấp metadata; một framework hoặc mã ứng dụng **phải đọc và chủ động sử dụng** giá trị đó mới tạo ra hành vi tương ứng.

## 8. Giá trị mặc định được áp dụng khi đọc annotation

JLS §9.6.2 quy định giá trị mặc định **không được biên dịch vào mỗi nơi sử dụng annotation**. Thay vào đó, giá trị mặc định được áp dụng khi annotation được đọc, dựa trên định nghĩa annotation có hiệu lực lúc đó.

Xét:

```java
@interface Timeout {
    int seconds() default 10;
}

@Timeout
class ServiceA {
}

@Timeout(seconds = 10)
class ServiceB {
}
```

Giả sử sau này thay định nghĩa thành:

```java
@interface Timeout {
    int seconds() default 30;
}
```

Khi chạy với **phiên bản định nghĩa annotation mới**, nơi sử dụng `@Timeout` không ghi `seconds` như `ServiceA` sẽ nhận giá trị mặc định mới là `30`, kể cả nếu lớp đó được biên dịch trước khi sửa mặc định. Trái lại, `ServiceB` đã ghi `seconds = 10` tường minh nên vẫn mang giá trị `10`.

Đây là vấn đề **tương thích hành vi**: thay `default` trong thư viện annotation công cộng có thể thay đổi cách hệ thống xử lý code cũ. Khi thay giá trị mặc định, cần đánh giá các lớp đang bỏ qua phần tử đó, kiểm tra tương thích và cập nhật tài liệu hoặc kiểm thử hành vi phù hợp.

## 9. Đọc giá trị mặc định bằng reflection

Nếu muốn đọc annotation khi chạy chương trình, khai báo `@Retention(RetentionPolicy.RUNTIME)`. Không khai báo retention thì mặc định là `CLASS`, vì vậy annotation có thể có trong tệp class nhưng **không được cung cấp cho reflection ở runtime** theo cách thông thường.

Chương trình độc lập dưới đây có thể lưu thành `AnnotationDefaultDemo.java` và chạy trên Java hiện đại:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

enum ExecutionMode {
    NORMAL, STRICT
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface JobSettings {
    String name();                                  // Bắt buộc
    int attempts() default 2 + 1;                  // Constant expression
    ExecutionMode mode() default ExecutionMode.NORMAL;
    Class<?> handlerType() default Void.class;
    String[] tags() default {};
}

@JobSettings(name = "import")
class ImportJob {
}

@JobSettings(
    name = "export",
    attempts = 5,
    mode = ExecutionMode.STRICT,
    handlerType = String.class,
    tags = {"batch", "io"}
)
class ExportJob {
}

public class AnnotationDefaultDemo {
    static void describe(Class<?> type) {
        JobSettings settings = type.getAnnotation(JobSettings.class);
        System.out.println(type.getSimpleName()
            + " | name=" + settings.name()
            + " | attempts=" + settings.attempts()
            + " | mode=" + settings.mode()
            + " | handler=" + settings.handlerType().getSimpleName()
            + " | tags=" + Arrays.toString(settings.tags()));
    }

    public static void main(String[] args) throws NoSuchMethodException {
        describe(ImportJob.class);
        describe(ExportJob.class);

        Object defaultAttempts =
                JobSettings.class.getMethod("attempts").getDefaultValue();
        System.out.println("Declared default attempts=" + defaultAttempts);
    }
}
```

Kết quả dự kiến:

```text
ImportJob | name=import | attempts=3 | mode=NORMAL | handler=Void | tags=[]
ExportJob | name=export | attempts=5 | mode=STRICT | handler=String | tags=[batch, io]
Declared default attempts=3
```

Trong chương trình:

1. `ImportJob` chỉ truyền `name`, nên mọi phần tử khác dùng mặc định.
2. `ExportJob` ghi rõ các giá trị, nên chúng ghi đè mặc định.
3. `Class.getAnnotation(JobSettings.class)` lấy annotation có retention `RUNTIME` gắn trực tiếp lên lớp.
4. `Method.getDefaultValue()` đọc giá trị `default` được khai báo trên **phần tử của kiểu annotation**, khác với việc đọc giá trị hiệu lực của một chỗ sử dụng cụ thể.

Nếu đổi retention thành `SOURCE` hoặc `CLASS`, lời gọi `getAnnotation(JobSettings.class)` ở ví dụ trên không trả về đối tượng annotation lúc chạy; vì vậy cần xác định rõ annotation dành cho compiler, công cụ build hay reflection.

## 10. Các lỗi thường gặp và cách xử lý

| Tình huống | Kết quả hoặc rủi ro | Cách làm đúng |
| --- | --- | --- |
| Bỏ qua một phần tử không có `default` | Lỗi biên dịch | Cung cấp giá trị tại chỗ dùng annotation |
| Dùng `default Integer.parseInt("3")` cho `int` | Lỗi biên dịch | Dùng constant expression như `default 3` |
| Dùng `static final int X = compute()` làm giá trị `int` | Lỗi biên dịch vì `X` không phải constant variable | Khai báo hằng thực sự hoặc đưa cấu hình vào runtime |
| Dùng `Integer` hoặc `List<String>` làm kiểu phần tử | Không thuộc tập kiểu hợp lệ | Chọn primitive, `String`, `Class`, enum, annotation hoặc mảng một chiều |
| Dùng `null` để biểu diễn mặc định rỗng | Lỗi biên dịch | Với phần tử mảng dùng `{}`; với kiểu khác thiết kế giá trị sentinel rõ nghĩa nếu cần |
| Dùng `Enum.valueOf(...)` trong annotation | Lỗi biên dịch | Dùng tên hằng enum tường minh |
| Dùng `Class.forName(...)` cho phần tử `Class<?>` | Lỗi biên dịch | Dùng class literal như `String.class` |
| Chờ annotation thay đổi hành vi mà không có công cụ đọc nó | Không có logic thực thi tương ứng | Cài đặt processor/framework hoặc logic reflection rõ ràng |
| Đổi `default` rồi cho rằng lớp cũ không bị ảnh hưởng | Có thể thay đổi hành vi khi đọc annotation | Đánh giá tương thích của các chỗ dùng đã bỏ qua phần tử |
| Dùng reflection mà quên `@Retention(RUNTIME)` | Không thấy annotation ở runtime | Chọn retention đúng nhu cầu |

## 11. Khuyến nghị thiết kế annotation hiện đại

- **Chọn mặc định có ý nghĩa ổn định.** Ví dụ `enabled() default true` chỉ phù hợp khi bật mặc định thực sự an toàn và nhất quán cho mọi nơi dùng.
- **Phân biệt tham số bắt buộc với tham số tùy chọn.** Dữ liệu định danh quan trọng như `name` hoặc `path` thường nên được yêu cầu tường minh; những tùy chọn phổ biến mới nên có `default`.
- **Đừng đưa cấu hình runtime vào giá trị annotation.** Biểu thức lấy biến môi trường, gọi dịch vụ hoặc đọc tệp không thể xuất hiện trực tiếp làm giá trị phần tử. Dùng annotation để khai báo ý định, còn đọc cấu hình runtime trong mã xử lý.
- **Cân nhắc tác động khi thay đổi mặc định.** Với annotation được thư viện/framework công khai, việc đổi mặc định là một thay đổi về hợp đồng hành vi dù không sửa nơi sử dụng.
- **Ưu tiên kiểu enum hoặc `Class` khi mang ngữ nghĩa phù hợp.** Tránh dùng chuỗi tự do rồi tự phân tích nếu tập lựa chọn đã được xác định rõ.
- **Giữ annotation dễ quan sát.** Giá trị biểu thức hằng và annotation lồng nhau nên ngắn gọn; cấu hình nhiều cấp, rất động hoặc nhiều quan hệ thường phù hợp với đối tượng cấu hình ở runtime hơn.

### Bài tập tự kiểm tra

1. Viết annotation `@Audit` với phần tử bắt buộc `String event()` và phần tử tùy chọn `boolean enabled() default true`. Thử sử dụng `@Audit` không truyền `event`, rồi sửa cho biên dịch hợp lệ.
2. Cho `static final int LIMIT = Math.max(2, 5)`. Giải thích vì sao `@Limit(LIMIT)` không hợp lệ nếu `Limit.value()` có kiểu `int`; thay bằng một constant variable.
3. Khai báo `String[] roles() default {}`. Dùng annotation với 0, 1 và 2 vai trò, phân biệt mảng rỗng và một phần tử.
4. Tạo phần tử `Class<? extends Number> numericType() default Integer.class`. Chọn một giá trị hợp lệ và một giá trị không hợp lệ.
5. Biên dịch một lớp sử dụng `@Timeout` nhưng bỏ qua `seconds`. Sau đó thay mặc định trong định nghĩa annotation và lý giải điều gì thay đổi khi dùng định nghĩa mới để đọc annotation.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 26 – §9.6.1 Annotation Interface Elements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.1) — các kiểu phần tử được cho phép.
- [Java Language Specification, Java SE 26 – §9.6.2 Defaults for Annotation Interface Elements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.2) — cú pháp, giá trị mặc định và cơ chế áp dụng khi đọc annotation.
- [Java Language Specification, Java SE 26 – §9.7 Annotations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.7) — giá trị phần tử, annotation đơn phần tử, phần tử mảng và quy tắc hợp lệ.
- [Java Language Specification, Java SE 26 – §4.12.4 `final` Variables](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.12.4) và [§15.29 Constant Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.29) — phân biệt constant variable với giá trị runtime.
- [Java SE 26 API – `java.lang.reflect.Method.getDefaultValue()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html#getDefaultValue()) — đọc giá trị mặc định của phần tử annotation qua reflection.
