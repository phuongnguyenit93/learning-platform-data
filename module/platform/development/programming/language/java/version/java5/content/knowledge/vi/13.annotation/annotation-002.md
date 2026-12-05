# Cú pháp sử dụng và khai báo kiểu annotation trong Java

## 1. Mục tiêu bài học

**Annotation** là metadata có cấu trúc, được viết bằng cú pháp bắt đầu với dấu `@`, gắn vào khai báo hoặc những vị trí kiểu dữ liệu được Java hỗ trợ. Annotation xuất hiện từ Java 5 và vẫn giữ vai trò quan trọng trong Java hiện đại: kiểm tra khi biên dịch, mô tả hợp đồng API, cấu hình framework, tạo mã trong annotation processor và cung cấp metadata cho reflection.

Trong module `JAVA_VERSION_JAVA5`, bài này tập trung vào nền tảng **cú pháp sử dụng** và **cách khai báo một annotation type**. Các khái niệm sẽ áp dụng được với `@Override`, `@Deprecated`, `@SuppressWarnings`, annotation tự định nghĩa và annotation do thư viện cung cấp.

Sau bài học, bạn cần:

1. Đọc và viết đúng ba dạng annotation: **marker**, **single-element** và **normal**.
2. Khai báo một kiểu annotation bằng `@interface`, định nghĩa các phần tử và giá trị mặc định.
3. Biết những kiểu dữ liệu nào được dùng làm phần tử annotation và các giá trị được phép truyền vào.
4. Dùng `@Target` và `@Retention` để xác định vị trí gắn và khả năng tồn tại sau biên dịch.
5. Hiểu annotation tự nó **không tự chạy logic nghiệp vụ**; compiler, annotation processor, framework hoặc mã reflection mới diễn giải metadata.
6. Nhận biết các lỗi cú pháp/tham số và những nhầm lẫn dễ gặp khi dùng annotation trong ứng dụng hiện đại.

## 2. Annotation là gì và khác lời gọi phương thức ra sao?

Xét ví dụ quen thuộc:

```java
class Parent {
    void process() {
    }
}

class Child extends Parent {
    @Override
    void process() {
        System.out.println("Processing");
    }
}
```

`@Override` là một annotation được gắn vào **khai báo phương thức**. Nó yêu cầu trình biên dịch kiểm tra rằng phương thức thực sự override hoặc implement phương thức tương ứng. Annotation này không phải lời gọi `Override()` và cũng không làm Java tự động gọi `process()`.

Các annotation thường gặp vẫn hữu ích hiện nay:

| Annotation | Nơi dùng | Tác dụng tiêu biểu |
| --- | --- | --- |
| `@Override` | Phương thức | Kiểm tra việc override/implement khi biên dịch |
| `@Deprecated` | Khai báo được hỗ trợ | Đánh dấu API không còn được khuyến nghị sử dụng; compiler và công cụ có thể cảnh báo |
| `@SuppressWarnings("unchecked")` | Khai báo được hỗ trợ | Yêu cầu compiler bỏ qua một loại cảnh báo cụ thể trong phạm vi áp dụng |
| `@FunctionalInterface` | Interface | Kiểm tra interface thỏa điều kiện functional interface |
| Annotation tự tạo | Tùy `@Target` | Lưu metadata cho mã hoặc công cụ có khả năng xử lý |

`@FunctionalInterface` được bổ sung sau Java 5 nhưng là một ví dụ hiện đại đúng ngữ cảnh; nguyên lý khai báo annotation vẫn như nhau.

**Phân biệt ba vai trò:**

- **Ngôn ngữ Java** cung cấp cú pháp, quy tắc kiểu, vị trí sử dụng và retention.
- **Compiler hoặc annotation processor** có thể kiểm tra hoặc xử lý metadata trong lúc biên dịch.
- **Runtime code hoặc framework** chỉ đọc/áp dụng metadata nếu nó được viết để làm điều đó; muốn đọc bằng reflection thì annotation cần có retention phù hợp.

Một annotation tùy chỉnh như `@RequiresRole("ADMIN")`, nếu không có cơ chế diễn giải và thực thi đi kèm, **không tự động bảo vệ phương thức**.

## 3. Ba dạng cú pháp sử dụng annotation

Để thấy đủ ba dạng, giả sử đã khai báo các annotation như sau:

```java
@interface Audited {
}

@interface Label {
    String value();
}

@interface Route {
    String value();
    String method() default "GET";
    String[] roles() default {};
}
```

### 3.1. Marker annotation: không truyền phần tử

```java
@Audited
class AuditRecord {
}
```

`@Audited` không có cặp ngoặc hoặc tham số. Nó chỉ biểu thị sự hiện diện của một marker do code hoặc công cụ có thể kiểm tra.

Cú pháp `@Audited()` cũng hợp lệ; dạng `@Audited` ngắn gọn và thông dụng hơn khi không có phần tử.

### 3.2. Single-element annotation: dùng tên đặc biệt `value`

Khi annotation có phần tử tên `value`, ta có thể sử dụng cú pháp rút gọn:

```java
@Label("Khách hàng")
class Customer {
}
```

Tương đương:

```java
@Label(value = "Khách hàng")
class Customer {
}
```

Điểm cần nhớ: cú pháp rút gọn áp dụng cho phần tử **đúng tên `value`**. Đổi thành `String text();` thì `@Label("Khách hàng")` không còn hợp lệ; phải viết `@Label(text = "Khách hàng")` với định nghĩa phù hợp.

Chú ý một annotation có thể có **nhiều phần tử** nhưng vẫn sử dụng cú pháp single-element nếu các phần tử khác đều có giá trị mặc định. Ví dụ `@Route("/orders")` hợp lệ vì `method` và `roles` đều có `default`.

### 3.3. Normal annotation: chỉ rõ tên phần tử

```java
@Route(value = "/orders", method = "POST", roles = {"ADMIN", "OPERATOR"})
class OrderController {
}
```

Các cặp `name = value` có tên trùng với **phần tử trong annotation type**. Thứ tự các cặp không làm thay đổi ý nghĩa.

```java
@Route(method = "POST", roles = {"ADMIN", "OPERATOR"}, value = "/orders")
class AnotherController {
}
```

Một annotation không cho phép gán **cùng phần tử hai lần**:

```java
// @Route(value = "/a", value = "/b") // Lỗi biên dịch: value bị lặp.
```

Với phần tử là mảng, có thể dùng dấu ngoặc nhọn:

```java
@Route(value = "/reports", roles = {"ANALYST"})
class ReportController {
}
```

Java cũng cho phép cú pháp một phần tử khi giá trị mong đợi là mảng:

```java
@Route(value = "/reports", roles = "ANALYST")
class AnotherReportController {
}
```

Hai dạng `roles = {"ANALYST"}` và `roles = "ANALYST"` đều tạo giá trị annotation tương ứng với một phần tử `String[]`; nên nhất quán với quy ước code của dự án.

**Các cách viết không hợp lệ:**

```java
// @Route("/orders", method = "POST") 
// Không được trộn shorthand value với cặp name=value trong cùng annotation.
// Viết: @Route(value = "/orders", method = "POST")

// @Route(method = "POST")
// Lỗi: thiếu value bắt buộc (không có default).
```

## 4. Khai báo một kiểu annotation bằng `@interface`

Trong Java, annotation type được khai báo bằng từ khóa ghép `@interface`:

```java
@interface Owner {
    String value();
    int priority() default 1;
    String[] tags() default {};
}
```

Đây là **khai báo một kiểu**, không phải gọi annotation. Bên trong:

- `String value();` là phần tử bắt buộc, cú pháp trông giống phương thức không tham số.
- `int priority() default 1;` là phần tử có giá trị mặc định `1`.
- `String[] tags() default {};` là phần tử mảng mặc định rỗng.
- Mỗi phần tử được khai báo bằng kiểu trả về, tên và `()`; không có thân phương thức.

Dùng annotation vừa khai báo:

```java
@Owner("team-platform")
class PlatformJob {
}

@Owner(value = "team-security", priority = 3, tags = {"review", "critical"})
class SecurityJob {
}
```

Ở `PlatformJob`, `priority()` nhận giá trị mặc định `1` và `tags()` nhận mảng rỗng. Ở `SecurityJob`, các giá trị được ghi trực tiếp sẽ thay mặc định.

**Giá trị `default` được định nghĩa trong annotation type**, không phải tại vị trí dùng annotation. Annotation không có cơ chế “đổi default” tùy đối tượng hoặc thời điểm chạy.

### 4.1. Giới hạn của phần tử annotation

Phần tử annotation có cú pháp tương tự **phương thức trừu tượng không tham số**, nhưng không phải phương thức thông thường có thân code. Không được viết:

```java
@interface InvalidExamples {
    // String name(String prefix);           // Sai: có tham số.
    // String name() { return "x"; }          // Sai: có thân hàm.
    // String other() throws Exception;      // Sai: throws.
    // java.util.List<String> tags();        // Sai: loại trả về không hợp lệ.
    // String fallback() default null;       // Sai: null không hợp lệ làm giá trị default.
}
```

Không có constructor, setter hoặc logic tính toán trong `@interface`. Nếu muốn ràng buộc, kiểm tra tính nhất quán hoặc tính toán từ metadata, hãy viết **mã xử lý riêng** hoặc annotation processor.

### 4.2. Tổ chức file và phạm vi truy cập

Quy tắc khai báo kiểu ở cấp file tương tự class/interface thông thường. Nếu tạo annotation `public @interface ServiceTag` ở cấp cao nhất, lưu trong file `ServiceTag.java`:

```java
// File: ServiceTag.java
public @interface ServiceTag {
    String value();
}
```

Các kiểu annotation không `public` có thể khai báo cùng file Java với một lớp `public` để làm ví dụ nhỏ. Trong dự án thật, nên đặt annotation có thể tái sử dụng tại một package rõ ràng, có tài liệu hợp đồng từng phần tử.

## 5. Những kiểu dữ liệu hợp lệ trong phần tử annotation

Java chỉ cho phép một tập kiểu giới hạn:

| Nhóm | Ví dụ phần tử hợp lệ |
| --- | --- |
| Kiểu nguyên thủy | `int level();`, `boolean enabled();`, `double ratio();` |
| `String` | `String path();` |
| `Class` hoặc kiểu tham số hóa của `Class` | `Class<?> handler();` |
| Enum | `Severity severity();` |
| Một annotation type khác | `Constraint rule();` |
| Mảng một chiều của các kiểu trên | `String[] tags();`, `Class<?>[] handlers();` |

Ví dụ:

```java
enum Severity {
    LOW, MEDIUM, HIGH
}

@interface Constraint {
    String message();
}

@interface ReviewPolicy {
    Severity severity() default Severity.LOW;
    Class<?> handler() default Object.class;
    Class<?>[] fallbackHandlers() default {};
    Constraint constraint() default @Constraint(message = "valid");
    int[] thresholds() default {10, 20};
}
```

Cách dùng:

```java
@ReviewPolicy(
    severity = Severity.HIGH,
    handler = String.class,
    fallbackHandlers = {Integer.class, Long.class},
    constraint = @Constraint(message = "must pass"),
    thresholds = {5, 10, 25}
)
class ValidatedAction {
}
```

Các kiểu **không hợp lệ** làm phần tử gồm `Object`, `List<String>`, `Map<String, Integer>`, các kiểu generic tự định nghĩa, mảng nhiều chiều như `String[][]` và `void`.

### 5.1. Giá trị phải là biểu thức phù hợp tại thời điểm biên dịch

Giá trị phần tử annotation được ràng buộc khi biên dịch. Trong các trường hợp thường gặp:

- Với `String` hoặc primitive, dùng một **constant expression** tương thích (hoặc biểu thức hằng có thể chuyển đổi theo quy tắc phù hợp).
- Với enum, dùng một **hằng enum** như `Severity.HIGH`.
- Với `Class<?>`, dùng **class literal** như `String.class` hoặc `Integer.class`.
- Với phần tử annotation lồng, dùng cú pháp như `@Constraint(message = "ok")`.
- Với mảng, cung cấp danh sách giá trị phần tử thỏa quy tắc tương ứng.

```java
final class Paths {
    static final String ROOT = "/api"; // Biểu thức hằng khi biên dịch.
}

// Hợp lệ: ROOT là constant variable có giá trị xác định khi biên dịch.
@Route(Paths.ROOT)
class ApiRoot {
}
```

Không được truyền giá trị tính được tại runtime:

```java
// @Route(System.getenv("API_PATH"))       // Sai: lời gọi phương thức.
// @Route(new String("/api"))             // Sai: không phải biểu thức hằng.
// @ReviewPolicy(handler = new Object())  // Sai: không phải class literal.
```

Không thể dùng `null` làm giá trị của phần tử hay giá trị `default`. Điều này khác với một trường đối tượng Java thông thường có thể nhận `null`.

## 6. `@Target`: Annotation được đặt ở đâu?

`@Target` là **meta-annotation** (annotation gắn lên một annotation type) trong package `java.lang.annotation`. Nó giới hạn những vị trí hợp lệ mà annotation được dùng.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface Timed {
}
```

Khi đó:

```java
class DataService {
    @Timed
    void load() {
    }
}

// @Timed
// class AnotherService {} // Lỗi biên dịch: Timed không áp dụng cho TYPE.
```

Một annotation có thể hỗ trợ nhiều vị trí:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@interface Auditable {
}
```

Một số `ElementType` hiện còn dùng:

| `ElementType` | Nơi có thể gắn |
| --- | --- |
| `TYPE` | Khai báo kiểu như class, interface, enum và annotation type |
| `METHOD` | Khai báo phương thức |
| `FIELD` | Trường |
| `PARAMETER` | Tham số hình thức |
| `CONSTRUCTOR` | Constructor |
| `LOCAL_VARIABLE` | Biến cục bộ |
| `ANNOTATION_TYPE` | Khai báo một annotation type |
| `PACKAGE` | Khai báo package |
| `TYPE_PARAMETER` | Tham số kiểu (generics), có từ Java 8 |
| `TYPE_USE` | Vị trí sử dụng kiểu, có từ Java 8 |
| `MODULE` | Khai báo module, có từ Java 9 |
| `RECORD_COMPONENT` | Thành phần record, có từ Java 16 |

Ví dụ `TYPE_USE` khác với `TYPE`: nó hướng đến **chỗ sử dụng một kiểu**, chẳng hạn kiểu phần tử generic hoặc kiểu của biểu thức.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@interface Checkable {
}

class CheckableExample {
    java.util.List<@Checkable String> labels;
}
```

`@Checkable` ở trên chỉ là metadata do ta định nghĩa; **Java không tự thực hiện null-check, validation hoặc kiểm tra an toàn chỉ vì xuất hiện annotation này**. Công cụ/processor/framework mới quyết định cách xử lý.

## 7. `@Retention`: Metadata tồn tại đến giai đoạn nào?

`@Retention` chỉ rõ vòng đời của annotation. Có ba mức:

| `RetentionPolicy` | Trong mã nguồn | Trong file `.class` | Đọc được qua reflection runtime? |
| --- | --- | --- | --- |
| `SOURCE` | Có | Không được giữ | Không |
| `CLASS` | Có | Có | Không được cung cấp cho reflection runtime theo hợp đồng |
| `RUNTIME` | Có | Có | Có, ở vị trí hỗ trợ reflection tương ứng |

Ví dụ annotation phục vụ reflection:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface FeatureFlag {
    String value();
}
```

Nếu **không khai báo `@Retention`**, mức mặc định là **`RetentionPolicy.CLASS`**, không phải `RUNTIME`.

- Dùng `SOURCE` cho annotation mà compiler hoặc công cụ xử lý ở lúc biên dịch là đủ.
- Dùng `CLASS` khi cần metadata trong class file nhưng không yêu cầu reflection chuẩn lúc chạy.
- Dùng `RUNTIME` khi code của ứng dụng hoặc framework cần đọc annotation tại runtime bằng reflection.

`@Retention(RUNTIME)` không làm phương thức “tự động được gọi”; nó chỉ bảo đảm metadata cần thiết có thể được phản ánh qua các API tương ứng.

Một số annotation do Java cung cấp như `@Override` có retention riêng, phù hợp với việc compiler sử dụng chúng. Không cần chuyển mọi annotation về `RUNTIME`.

## 8. Ví dụ hoàn chỉnh: Khai báo, gắn và đọc annotation bằng reflection

Ví dụ sau chứa **một lớp `public`** và một annotation package-private trong cùng file. Có thể đặt toàn bộ trong `AnnotationSyntaxDemo.java`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface AuditTag {
    String value();
    int level() default 1;
    String[] labels() default {};
}

@AuditTag(value = "billing", level = 2, labels = {"critical", "payment"})
public class AnnotationSyntaxDemo {
    @AuditTag("operation")
    public void process() {
        System.out.println("Processing...");
    }

    public static void main(String[] args) throws NoSuchMethodException {
        AuditTag typeTag =
                AnnotationSyntaxDemo.class.getAnnotation(AuditTag.class);

        System.out.println(typeTag.value());          // billing
        System.out.println(typeTag.level());          // 2
        System.out.println(typeTag.labels().length);  // 2

        AuditTag methodTag = AnnotationSyntaxDemo.class
                .getDeclaredMethod("process")
                .getAnnotation(AuditTag.class);

        System.out.println(methodTag.value());  // operation
        System.out.println(methodTag.level());  // 1 (default)

        System.out.println(AnnotationSyntaxDemo.class
                .isAnnotationPresent(AuditTag.class)); // true
    }
}
```

Biên dịch và chạy trong thư mục chứa file:

```text
javac AnnotationSyntaxDemo.java
java AnnotationSyntaxDemo
```

Đầu ra kỳ vọng (vì `process()` không được gọi):

```text
billing
2
2
operation
1
true
```

Giải thích:

1. `@AuditTag(...)` trên class ghi metadata cho class.
2. `@AuditTag("operation")` trên phương thức chỉ ghi `value`, còn `level` và `labels` nhận default.
3. `getAnnotation(AuditTag.class)` đọc annotation runtime khi annotation được giữ lại bởi `RUNTIME`.
4. `getDeclaredMethod("process")` tìm phương thức đã khai báo trên lớp; đoạn này không gọi `process()`.
5. `isAnnotationPresent(...)` kiểm tra annotation hiện diện theo hợp đồng của `AnnotatedElement`.

Đây là ví dụ về **đọc metadata**, chưa phải thực thi một chính sách audit tự động. Nếu cần ghi log, kiểm tra quyền hoặc xử lý sự kiện, phải thiết kế một thành phần tiêu thụ annotation tương ứng.

## 9. Các meta-annotation hữu ích khác trong Java hiện đại

Ngoài `@Target` và `@Retention`, một số meta-annotation được dùng rộng rãi để xác định cách annotation xuất hiện trong tài liệu, được kế thừa hoặc được lặp lại.

### 9.1. `@Documented`

`@Documented` báo cho công cụ tạo tài liệu như Javadoc rằng annotation nên được thể hiện trong tài liệu của phần tử được gắn.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.TYPE)
@interface PublicApi {
}
```

`@Documented` không làm annotation có retention runtime, không thay thế `@Retention` và không tự thêm nội dung giải thích nghiệp vụ cho Javadoc. Hãy ghi tài liệu ý nghĩa của annotation bằng Javadoc bình thường.

### 9.2. `@Inherited`

`@Inherited` có tác dụng với việc tra cứu annotation trên **class con** khi annotation được khai báo trên class cha theo quy tắc reflection. Nó **không** khiến annotation tự động được kế thừa trên phương thức, trường hoặc thông qua interface.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Classified {
    String value();
}

@Classified("internal")
class BaseService {
}

class ChildService extends BaseService {
}
```

```java
System.out.println(ChildService.class
        .getAnnotation(Classified.class).value()); // internal
```

Ví dụ cuối được đặt vào một phương thức phù hợp khi sử dụng. Việc tra cứu thông qua `getAnnotation` có thể nhìn thấy annotation được thừa kế theo luật `@Inherited`; `getDeclaredAnnotation` trên `ChildService.class` chỉ xét annotation khai báo trực tiếp và sẽ trả `null`.

### 9.3. `@Repeatable` (từ Java 8)

Khi một đối tượng có thể có **nhiều giá trị metadata cùng loại**, khai báo annotation lặp với container:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Policies.class)
@interface Policy {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Policies {
    Policy[] value();
}

@Policy("read")
@Policy("export")
class ReportService {
}
```

Khi đọc nhiều annotation lặp, ưu tiên `getAnnotationsByType(Policy.class)`:

```java
Policy[] policies = ReportService.class
        .getAnnotationsByType(Policy.class);

System.out.println(policies.length); // 2
System.out.println(policies[0].value()); // read
```

`@Repeatable` cho phép dùng nhiều lần cùng annotation trên một phần tử hợp lệ, không có nghĩa một annotation có thể chỉ định cùng **phần tử thành viên** hai lần trong một lần sử dụng.

## 10. Thiết kế annotation có ý nghĩa: ví dụ hợp đồng API

Giả sử một dịch vụ muốn đánh dấu phương thức cần kiểm tra quyền. Có thể khai báo:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresPermission {
    String value();
}
```

Sử dụng:

```java
class InvoiceService {
    @RequiresPermission("invoice:approve")
    public void approve(long invoiceId) {
        // Logic phê duyệt hóa đơn.
    }
}
```

**Hợp đồng của annotation** là: `value` chứa mã quyền mà thành phần kiểm tra quyền cần đọc. Chỉ gắn `@RequiresPermission` sẽ **không ngăn** được caller trái phép gọi `approve()`. Ứng dụng phải bảo đảm có cơ chế kiểm tra quyền trên mọi đường thực thi liên quan, ví dụ interceptor, proxy, filter hoặc lời gọi kiểm tra trực tiếp được triển khai đúng.

Cách viết annotation có thể đọc tốt thường gồm:

- **Tên biểu thị ý nghĩa:** `@RequiresPermission` rõ mục tiêu hơn `@Config` chung chung.
- **`@Target` giới hạn đúng vị trí:** chỉ `METHOD` nếu chỉ dùng trên phương thức.
- **`@Retention` phù hợp cách xử lý:** `RUNTIME` nếu thành phần thực thi đọc reflection; khác đi nếu chỉ xử lý tại compile time.
- **Phần tử có kiểu cụ thể:** `String permission()` hoặc `String value()`, tránh dùng nhiều thuộc tính khó hiểu.
- **Giá trị mặc định thận trọng:** không gán default che giấu cấu hình bắt buộc.
- **Tài liệu hóa trách nhiệm:** ai đọc annotation, khi nào, xử lý khi thiếu/sai metadata thế nào.

Nếu metadata chứa nhiều chế độ có tập giá trị đóng, enum rõ nghĩa hơn chuỗi tự do:

```java
enum LogLevel {
    BASIC, DETAILED
}

@interface Traceable {
    LogLevel level() default LogLevel.BASIC;
}
```

Không cần một lớp dữ liệu runtime lớn khi một vài phần tử annotation là đủ. Ngược lại, nếu cấu hình thay đổi theo yêu cầu, người dùng, thời gian hoặc môi trường, giá trị annotation cố định lúc biên dịch **không thay thế được** cấu hình runtime.

## 11. Lỗi biên dịch và nhầm lẫn thường gặp

| Cách hiểu hoặc viết sai | Quy tắc đúng |
| --- | --- |
| `@interface` giống interface thông thường và có thể chứa bất kỳ phương thức nào | Phần tử annotation không có tham số, không có thân, không `throws`; kiểu trả về bị giới hạn |
| `@Owner("team")` luôn hợp lệ với mọi annotation có một trường | Rút gọn chỉ áp dụng cho phần tử tên `value` |
| Annotation có phần tử bắt buộc nhưng không cung cấp giá trị | Phải truyền giá trị hoặc khai báo `default` |
| `@Route(value="/a", value="/b")` | Một phần tử không được khai báo lặp trong cùng lần sử dụng |
| Có thể đặt `List<String>` hoặc `Map` làm phần tử | Chỉ primitive, `String`, `Class`, enum, annotation và mảng một chiều của chúng |
| `default null` hợp lệ | Giá trị annotation và default không chấp nhận `null` |
| `@Route(getPathFromEnv())` hợp lệ | Giá trị `String` phải phù hợp biểu thức hằng ở thời điểm biên dịch |
| Không khai báo `@Retention` thì reflection đọc được | Retention mặc định là `CLASS`, không phải `RUNTIME` |
| Có `@Target(METHOD)` nhưng gắn lên class | Compiler từ chối vì không đúng target |
| `@Inherited` làm annotation truyền qua interface hoặc override method | Chỉ có hành vi thừa kế ở mức class như đặc tả |
| `@RequiresPermission` tự động áp dụng phân quyền | Annotation chỉ là metadata; cần thành phần thực thi kiểm tra quyền |
| `@Repeatable` là tính năng mặc định của mọi annotation | Phải khai báo `@Repeatable` với container phù hợp |

### Cẩn thận khi đổi các thuộc tính annotation đã công bố

Nếu annotation được dùng qua nhiều module, phần tử của nó là một phần của hợp đồng công khai. Thêm **phần tử bắt buộc không có default** có thể khiến các lần sử dụng cũ không còn biên dịch được. Đổi tên hoặc đổi kiểu phần tử có thể ảnh hưởng cả code nguồn, class file và công cụ đọc metadata.

Ví dụ nên ưu tiên:

```java
@interface EventInfo {
    String name();                    // Phần tử bắt buộc hiện có.
    boolean enabled() default true;  // Phần tử mới, có mặc định.
}
```

Việc dùng `default` có thể hỗ trợ duy trì các lần sử dụng cũ về mặt cú pháp. Tuy nhiên, khi thiết kế phiên bản API, vẫn cần xét tác động đến processor/framework đang đọc annotation, và khả năng tương thích binary hoặc dữ liệu đã biên dịch.

## 12. Tự kiểm tra với câu hỏi và đáp án

Cho các định nghĩa:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Endpoint {
    String value();
    String[] roles() default {};
    int timeoutSeconds() default 30;
}
```

**Câu 1.** Cách viết nào hợp lệ?

```java
@Endpoint("/users")
class UsersEndpoint {
}

@Endpoint(value = "/reports", roles = {"ADMIN"}, timeoutSeconds = 10)
class ReportsEndpoint {
}

// @Endpoint(roles = "ADMIN")
// class InvalidEndpoint {}
```

**Câu 2.** Tại sao `@Endpoint("/users")` hợp lệ dù annotation có ba phần tử?

**Câu 3.** `@Endpoint(value = getPath())` có hợp lệ nếu `getPath()` trả về `String` không?

**Câu 4.** `@Endpoint` có thể gắn trên field với định nghĩa `@Target` hiện tại không?

**Câu 5.** Nếu bỏ `@Retention(RUNTIME)` thì `UsersEndpoint.class.getAnnotation(Endpoint.class)` trả về gì?

**Câu 6.** Nếu `roles` không được truyền, giá trị khi đọc là gì?

**Câu 7.** Khai báo nào hợp lệ: `String[] tags();`, `String[][] tags();`, `java.util.List<String> tags();`?

**Đáp án tham khảo:**

1. Hai class đầu hợp lệ; ví dụ thứ ba thiếu phần tử bắt buộc `value` và sẽ lỗi biên dịch.
2. Vì `value` được truyền dưới dạng rút gọn, còn `roles` và `timeoutSeconds` đều có default.
3. Không, lời gọi phương thức runtime không phải biểu thức hằng hợp lệ cho phần tử `String`.
4. Không; `@Target` chỉ cho phép `TYPE` và `METHOD`.
5. Với retention mặc định `CLASS`, annotation không được cung cấp cho reflection runtime, nên lời gọi này trả `null`.
6. Nhận mảng `String[]` rỗng, có độ dài `0`.
7. Chỉ `String[] tags();` hợp lệ; mảng nhiều chiều và `List<String>` không là kiểu phần tử annotation được phép.

## 13. Tài liệu tham khảo

- [Java Language Specification, `9.6 — Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): cú pháp và quy tắc khai báo annotation type, kiểu phần tử, default và meta-annotation.
- [Java Language Specification, `9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): các dạng marker, single-element, normal và quy tắc sử dụng.
- [Java SE 25 API — `java.lang.annotation`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/package-summary.html): `Target`, `Retention`, `Documented`, `Inherited` và `Repeatable`.
- [Java SE 25 API — `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): API đọc annotation khi chạy, gồm `getAnnotation`, `getAnnotationsByType` và `isAnnotationPresent`.

**Ghi nhớ:** `@interface` khai báo một **kiểu metadata** có phần tử và default được kiểm tra lúc biên dịch. Dùng `@Annotation`, `@Annotation("value")` hoặc `@Annotation(name = value)` tùy định nghĩa; đặt `@Target` và `@Retention` theo nơi dùng và cách xử lý. Annotation chỉ phát huy tác dụng khi compiler, công cụ hoặc code runtime thực sự đọc và diễn giải nó.
