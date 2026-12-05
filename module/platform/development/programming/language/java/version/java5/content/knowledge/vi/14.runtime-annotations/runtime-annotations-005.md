# Đọc giá trị phần tử và giá trị mặc định của annotation

## 1. Bối cảnh: annotation lưu thông tin gì ở runtime?

Annotation là một tính năng nền tảng từ Java 5 vẫn được sử dụng rộng rãi trong Java hiện đại, đặc biệt ở các framework, thư viện kiểm thử, công cụ ánh xạ dữ liệu và hệ thống cấu hình theo metadata. Annotation có thể chứa các **phần tử** (*elements*), chẳng hạn số lần thử lại, tên thao tác hoặc danh sách quyền. Những phần tử này được khai báo giống các phương thức không tham số bên trong `@interface`.

Khi annotation có `@Retention(RetentionPolicy.RUNTIME)`, chương trình có thể dùng **reflection** để tìm annotation trên lớp, phương thức, trường hoặc thành phần khác, rồi đọc các phần tử. Một phần tử có thể đã được truyền **tường minh** tại nơi gắn annotation, hoặc nhận **giá trị mặc định** từ định nghĩa annotation.

Ví dụ:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RetryPolicy {
    int attempts() default 3;
    String operation();
}

@RetryPolicy(operation = "send-email")
class EmailJob {
}
```

Với `EmailJob`:

- `operation()` trả về `"send-email"` vì giá trị được chỉ định tường minh.
- `attempts()` trả về `3` vì phần tử này không được ghi tại nơi sử dụng và có `default 3` trong định nghĩa.

Mục tiêu của bài là hiểu **đọc giá trị hiệu lực** và **đọc khai báo giá trị mặc định** bằng API chuẩn của Java, đồng thời xử lý đúng các tình huống annotation không tồn tại hoặc không có mặc định.

Sau bài học, bạn có thể:

1. Khai báo annotation đọc được ở runtime và chọn phạm vi áp dụng phù hợp.
2. Tìm annotation trên lớp, phương thức hoặc trường bằng `getAnnotation(...)`.
3. Đọc giá trị phần tử qua phương thức của đối tượng annotation.
4. Dùng `Method.getDefaultValue()` để biết định nghĩa annotation có mặc định hay không.
5. Phân biệt `null` của “không có annotation”, “không có mặc định” và một phần tử annotation hợp lệ.
6. Xử lý kiểu primitive, enum, `Class`, annotation lồng nhau và mảng khi đọc metadata.

## 2. Điều kiện để đọc annotation ở runtime

Ba giá trị thường gặp của `RetentionPolicy`:

| Retention | Ý nghĩa | Đọc bằng core reflection ở runtime? |
| --- | --- | --- |
| `SOURCE` | Chỉ được giữ trong mã nguồn, không đưa vào tệp class theo cơ chế annotation retention thông thường | Không |
| `CLASS` | Được ghi vào tệp class nhưng không bắt buộc hiện diện cho reflection lúc chạy; đây là retention mặc định khi không khai báo `@Retention` | Không qua `getAnnotation(...)` thông thường |
| `RUNTIME` | Được giữ lại để chương trình có thể đọc bằng reflection | Có |

Để đọc được annotation trong chương trình đang chạy, cần khai báo:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Tracked {
    String value() default "default-name";
}
```

`@Target` chỉ rõ annotation được phép xuất hiện ở đâu. Ở đây `TYPE` cho phép gắn trên lớp và `METHOD` cho phép gắn trên phương thức. `@Target` không quyết định annotation có được giữ lại ở runtime hay không; đó là trách nhiệm của `@Retention`.

Một lưu ý thiết thực: **có annotation trong mã nguồn chưa đủ để `getAnnotation` đọc được**. Nếu quên `@Retention(RUNTIME)`, việc đọc có thể trả về `null` dù annotation đã được gắn trong source code.

## 3. Tìm annotation bằng reflection

Các thành phần phản chiếu của Java như `Class`, `Method`, `Field` triển khai giao diện `AnnotatedElement`. Giao diện này cung cấp API đọc annotation, trong đó `getAnnotation(Class<T>)` là lựa chọn cơ bản nhất.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Role {
    String value();
}

@Role("administrator")
class AdminService {
}

class GuestService {
}

public class RoleReader {
    public static void main(String[] args) {
        Role admin = AdminService.class.getAnnotation(Role.class);
        if (admin != null) {
            System.out.println(admin.value()); // administrator
        }

        Role guest = GuestService.class.getAnnotation(Role.class);
        System.out.println(guest == null); // true
    }
}
```

Một lời gọi `AdminService.class.getAnnotation(Role.class)` trả về đối tượng thể hiện annotation nếu annotation kiểu `Role` hiện diện theo quy tắc của API; nếu không, trả về `null`. Vì thế cần **kiểm tra `null` trước khi gọi phần tử** như `value()`.

### 3.1. Trên lớp, phương thức và trường

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@interface Label {
    String value() default "unnamed";
}

@Label("type")
class OrderService {
    @Label("id-field")
    private long id;

    @Label("submit-method")
    public void submit() {
    }
}

public class LabelReader {
    public static void main(String[] args) throws ReflectiveOperationException {
        Label typeLabel = OrderService.class.getAnnotation(Label.class);

        Field idField = OrderService.class.getDeclaredField("id");
        Label fieldLabel = idField.getAnnotation(Label.class);

        Method submit = OrderService.class.getDeclaredMethod("submit");
        Label methodLabel = submit.getAnnotation(Label.class);

        System.out.println(typeLabel.value());   // type
        System.out.println(fieldLabel.value());  // id-field
        System.out.println(methodLabel.value()); // submit-method
    }
}
```

`getDeclaredField` và `getDeclaredMethod` tìm thành viên **được khai báo trong lớp**, kể cả `private`. Việc tìm đối tượng `Field` hoặc `Method` và đọc annotation của nó không đòi hỏi phải thực thi phương thức hay đọc giá trị trường. Trong Java hiện đại, vẫn nên tách rõ **đọc metadata** khỏi **truy cập dữ liệu riêng tư**; hai thao tác có quy tắc quyền truy cập khác nhau.

Các đoạn chương trình hoàn chỉnh trong bài có thể được đặt vào những tệp `.java` riêng tương ứng với tên lớp `public`; không ghép nhiều lớp `public` ở các ví dụ khác nhau vào cùng một tệp.

### 3.2. `getAnnotation` khác `getDeclaredAnnotation`

Từ Java 8, `AnnotatedElement` có thêm `getDeclaredAnnotation(...)` để chỉ lấy annotation **được gắn trực tiếp**. Đây vẫn là API hữu ích hiện nay.

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String value() default "global";
}

@Region("asia")
class BaseService {
}

class ChildService extends BaseService {
}

public class InheritedAnnotationDemo {
    public static void main(String[] args) {
        Region fromHierarchy = ChildService.class.getAnnotation(Region.class);
        Region direct = ChildService.class.getDeclaredAnnotation(Region.class);

        System.out.println(fromHierarchy.value()); // asia
        System.out.println(direct == null);         // true
    }
}
```

`@Inherited` chỉ tác động tới việc kế thừa annotation trên **lớp**, không tự áp dụng cho annotation của phương thức/field được override hay ẩn. Nếu cần kiểm tra “annotation này có được viết trực tiếp lên đúng thành phần đang xét không?”, `getDeclaredAnnotation` biểu thị mục đích rõ hơn.

## 4. Đọc giá trị hiệu lực bằng phương thức phần tử

Phương thức đọc đơn giản và có kiểu dữ liệu tường minh nhất là **gọi trực tiếp phần tử trên đối tượng annotation**.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RateLimit {
    int requestsPerMinute() default 60;
    String group();
}

@RateLimit(group = "public")
class PublicEndpoint {
}

@RateLimit(group = "internal", requestsPerMinute = 120)
class InternalEndpoint {
}

public class RateLimitReader {
    public static void main(String[] args) {
        RateLimit first = PublicEndpoint.class.getAnnotation(RateLimit.class);
        RateLimit second = InternalEndpoint.class.getAnnotation(RateLimit.class);

        System.out.println(first.group());             // public
        System.out.println(first.requestsPerMinute()); // 60 (default)

        System.out.println(second.group());             // internal
        System.out.println(second.requestsPerMinute()); // 120 (tường minh)
    }
}
```

Chú ý:

- `group()` trả về `String`, còn `requestsPerMinute()` trả về primitive `int`. Đây là **các phương thức đọc metadata**, không phải constructor hay hàm xử lý request.
- Khi annotation được tìm thấy và metadata hợp lệ, lời gọi phần tử trả về **giá trị hiệu lực**: giá trị tường minh nếu có, nếu không thì giá trị `default`.
- Việc đọc chỉ mô tả metadata. Annotation không tự giới hạn số lượng request; ứng dụng hoặc framework phải thực hiện logic áp dụng giới hạn.

### 4.1. Giá trị tường minh giống giá trị mặc định

```java
@RateLimit(group = "a")
class AEndpoint {
}

@RateLimit(group = "b", requestsPerMinute = 60)
class BEndpoint {
}
```

Khi đọc qua `getAnnotation(...).requestsPerMinute()`, cả hai lớp đều trả về `60`. API thông thường của đối tượng annotation **không có phương thức `wasExplicitlySpecified()`**. Chỉ so sánh giá trị hiệu lực với default không thể biết chắc người viết annotation đã ghi tường minh hay bỏ qua phần tử, vì hai trường hợp có thể cho cùng giá trị.

Nếu nghiệp vụ cần phân biệt “người dùng không cấu hình” với “đã cấu hình đúng bằng mặc định”, hãy đưa sự khác biệt đó vào thiết kế metadata hoặc cấu hình thay vì suy đoán từ kết quả đọc.

## 5. Đọc giá trị mặc định khai báo bằng `Method.getDefaultValue()`

Có hai câu hỏi khác nhau:

1. “Annotation gắn trên `PublicEndpoint` cho số request mỗi phút là bao nhiêu?” → Lấy đối tượng annotation rồi gọi `requestsPerMinute()`, nhận `60`.
2. “Kiểu annotation `RateLimit` định nghĩa mặc định cho `requestsPerMinute()` là bao nhiêu?” → Phản chiếu **phương thức phần tử trong `RateLimit.class`** rồi gọi `Method.getDefaultValue()`, nhận `Integer.valueOf(60)`.

Ví dụ:

```java
import java.lang.reflect.Method;

public class DefaultValueReader {
    public static void main(String[] args) throws NoSuchMethodException {
        Method limitElement =
                RateLimit.class.getDeclaredMethod("requestsPerMinute");
        Object declaredDefault = limitElement.getDefaultValue();

        System.out.println(declaredDefault);                  // 60
        System.out.println(declaredDefault instanceof Integer); // true

        Method requiredElement = RateLimit.class.getDeclaredMethod("group");
        System.out.println(requiredElement.getDefaultValue()); // null
    }
}
```

Trong ví dụ này, `RateLimit` là kiểu annotation đã khai báo ở phần trước; khi tách thành tệp độc lập cần có định nghĩa `RateLimit` trên classpath.

Hợp đồng của `Method.getDefaultValue()`:

- Trả về một `Object` biểu diễn giá trị mặc định của **phần tử annotation** do đối tượng `Method` đại diện.
- Khi phần tử có kiểu primitive, kết quả trả về được **boxing** vào lớp bao tương ứng: `int` → `Integer`, `boolean` → `Boolean`,...
- Trả về `null` nếu phần tử **không có default** hoặc nếu `Method` không đại diện cho phần tử được khai báo trong kiểu annotation.
- Không cho biết giá trị hiệu lực tại một lớp/phương thức cụ thể đang gắn annotation; chỉ phản ánh định nghĩa của **kiểu annotation**.

Ví dụ tổng quát khi cần phân tích một kiểu annotation:

```java
import java.lang.reflect.Method;

for (Method element : RateLimit.class.getDeclaredMethods()) {
    System.out.println(element.getName()
            + " -> default=" + element.getDefaultValue());
}
```

Kết quả có thể gồm `requestsPerMinute -> default=60` và `group -> default=null`. **Thứ tự** do `getDeclaredMethods()` trả về không được bảo đảm; đừng viết logic dựa vào thứ tự in ra này.

### 5.1. Không nhầm `getDefaultValue()` với `isDefault()`

`Method.getDefaultValue()` đọc giá trị mặc định của **phần tử annotation** (API từ Java 5).

Trong Java hiện đại, `Method.isDefault()` có ý nghĩa khác: nó kiểm tra một phương thức có phải **default method của interface** (phương thức có thân triển khai) hay không. Không dùng `isDefault()` để kiểm tra phần tử annotation có khai báo `default 60`.

## 6. Các kiểu dữ liệu đọc được ở runtime

Phần tử annotation có kiểu giới hạn theo JLS: primitive, `String`, `Class`, enum, một kiểu annotation khác hoặc mảng một chiều của các kiểu đó. Khi đọc bằng phương thức phần tử, kết quả có đúng kiểu đã khai báo; khi đọc default thông qua reflection, kết quả có kiểu `Object` cần được xử lý thích hợp.

Ví dụ:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.util.Arrays;

enum Mode {
    SAFE, FAST
}

@Retention(RetentionPolicy.RUNTIME)
@interface Owner {
    String name();
}

@Retention(RetentionPolicy.RUNTIME)
@interface JobMetadata {
    int retries() default 3;
    boolean enabled() default true;
    String category() default "general";
    Mode mode() default Mode.SAFE;
    Class<?> payloadType() default String.class;
    Owner owner() default @Owner(name = "unknown");
    String[] tags() default {};
}

@JobMetadata(tags = {"batch", "io"}, mode = Mode.FAST)
class ImportTask {
}

public class MetadataTypesDemo {
    public static void main(String[] args) {
        JobMetadata metadata = ImportTask.class.getAnnotation(JobMetadata.class);

        int retries = metadata.retries();
        boolean enabled = metadata.enabled();
        String category = metadata.category();
        Mode mode = metadata.mode();
        Class<?> payloadType = metadata.payloadType();
        String ownerName = metadata.owner().name();
        String[] tags = metadata.tags();

        System.out.println(retries);                 // 3
        System.out.println(enabled);                 // true
        System.out.println(category);                // general
        System.out.println(mode);                    // FAST
        System.out.println(payloadType.getName());   // java.lang.String
        System.out.println(ownerName);               // unknown
        System.out.println(Arrays.toString(tags));   // [batch, io]
    }
}
```

### 6.1. Đọc default theo kiểu qua reflection

Giả sử `JobMetadata` đã được định nghĩa như trên:

```java
import java.lang.reflect.Method;
import java.util.Arrays;

Method retriesMethod = JobMetadata.class.getDeclaredMethod("retries");
Integer retriesDefault = (Integer) retriesMethod.getDefaultValue();

Method tagsMethod = JobMetadata.class.getDeclaredMethod("tags");
String[] tagsDefault = (String[]) tagsMethod.getDefaultValue();

Method ownerMethod = JobMetadata.class.getDeclaredMethod("owner");
Owner ownerDefault = (Owner) ownerMethod.getDefaultValue();

System.out.println(retriesDefault);              // 3
System.out.println(Arrays.toString(tagsDefault)); // []
System.out.println(ownerDefault.name());          // unknown
```

Đây là các **câu lệnh minh họa trong một phương thức** có khai báo `throws NoSuchMethodException` hoặc xử lý ngoại lệ tương đương.

Với phần tử mảng, dùng `Arrays.toString(...)` hoặc lặp phần tử để hiển thị nội dung; in trực tiếp một mảng qua `System.out.println(tags)` không cho ra danh sách dễ đọc. Không sửa mảng được trả về để mong thay đổi annotation thực tế: metadata annotation được coi là cấu hình mô tả, không phải một vùng dữ liệu lưu trữ có thể cập nhật thông qua các kết quả phản chiếu.

## 7. Phân biệt các trường hợp `null`

Một số API reflection cùng trả về `null` nhưng mang ý nghĩa khác nhau:

| Biểu thức | Khi nào là `null`? | Cách xử lý |
| --- | --- | --- |
| `clazz.getAnnotation(Config.class)` | Annotation kiểu `Config` không hiện diện theo quy tắc API | Kiểm tra trước khi đọc phần tử |
| `elementMethod.getDefaultValue()` | Phần tử annotation không có default; hoặc method không phải phần tử annotation | Kiểm tra định nghĩa phần tử hoặc dùng quy tắc bắt buộc |
| `annotation.value()` | Không trả về `null` với annotation hợp lệ theo quy tắc giá trị annotation | Không dùng `null` để biểu diễn “đã khai báo mặc định rỗng” |

Một phần tử annotation **không được khai báo giá trị `null`** tại nơi sử dụng hay trong `default`. Vì vậy:

```java
@interface Limits {
    String[] tags() default {};
    String label() default "";
}
```

Trong ví dụ, `tags()` mặc định là mảng rỗng và `label()` mặc định là chuỗi rỗng. Cả hai khác với `null`. Nếu muốn biểu diễn “không cấu hình”, hãy quy định rõ một giá trị sentinel có ý nghĩa hoặc dùng cấu trúc metadata riêng.

### 7.1. Dùng `isAnnotationPresent(...)` khi chỉ cần biết sự hiện diện

```java
boolean present = EmailJob.class.isAnnotationPresent(RetryPolicy.class);
if (present) {
    RetryPolicy policy = EmailJob.class.getAnnotation(RetryPolicy.class);
    System.out.println(policy.attempts());
}
```

Nếu đã cần đọc giá trị, bạn có thể gọi `getAnnotation(...)` một lần rồi kiểm tra `null`, tránh lặp lại thao tác tìm kiếm. `isAnnotationPresent` hữu ích khi chỉ cần một điều kiện đúng/sai.

## 8. Ví dụ tổng hợp có thể chạy

Lưu toàn bộ đoạn dưới vào `RuntimeAnnotationReadDemo.java`. Nó minh họa đọc phần tử có giá trị tường minh, phần tử dùng mặc định, annotation vắng mặt và cách lấy định nghĩa mặc định bằng reflection. Tất cả API chính đều còn phù hợp trong Java hiện đại.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Method;
import java.util.Arrays;

enum Priority {
    NORMAL, HIGH
}

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface RetryPolicy {
    String operation();                            // không có default
    int attempts() default 3;                      // primitive
    Priority priority() default Priority.NORMAL;   // enum
    Class<?> handler() default Void.class;         // Class literal
    String[] tags() default {};                    // mảng rỗng
}

@RetryPolicy(operation = "mail")
class EmailJob {
    @RetryPolicy(
        operation = "send",
        attempts = 5,
        priority = Priority.HIGH,
        tags = {"external", "urgent"}
    )
    public void send() {
    }

    public void unannotated() {
    }
}

public class RuntimeAnnotationReadDemo {
    static void show(String subject, AnnotatedElement element) {
        RetryPolicy policy = element.getAnnotation(RetryPolicy.class);
        if (policy == null) {
            System.out.println(subject + ": (no RetryPolicy)");
            return;
        }

        System.out.println(subject
            + " operation=" + policy.operation()
            + " attempts=" + policy.attempts()
            + " priority=" + policy.priority()
            + " handler=" + policy.handler().getSimpleName()
            + " tags=" + Arrays.toString(policy.tags()));
    }

    public static void main(String[] args) throws NoSuchMethodException {
        show("class", EmailJob.class);
        show("send", EmailJob.class.getDeclaredMethod("send"));
        show("other", EmailJob.class.getDeclaredMethod("unannotated"));

        Method attemptsElement =
                RetryPolicy.class.getDeclaredMethod("attempts");
        Method operationElement =
                RetryPolicy.class.getDeclaredMethod("operation");

        System.out.println("declared default attempts="
                + attemptsElement.getDefaultValue());
        System.out.println("declared default operation="
                + operationElement.getDefaultValue());
    }
}
```

Kết quả:

```text
class operation=mail attempts=3 priority=NORMAL handler=Void tags=[]
send operation=send attempts=5 priority=HIGH handler=Void tags=[external, urgent]
other: (no RetryPolicy)
declared default attempts=3
declared default operation=null
```

Phân tích:

1. `EmailJob` có `@RetryPolicy(operation = "mail")`, vì vậy `attempts()` dùng mặc định `3`, `priority()` là `NORMAL`, `tags()` là mảng rỗng.
2. Phương thức `send()` có giá trị tường minh cho `attempts`, `priority`, `tags`, nên chúng ghi đè mặc định.
3. Phương thức `unannotated()` không có annotation tương ứng, nên `getAnnotation(RetryPolicy.class)` trả về `null`. **Không có chuyện tự nhận toàn bộ giá trị mặc định khi annotation không tồn tại.**
4. `RetryPolicy.class.getDeclaredMethod("attempts").getDefaultValue()` trả về mặc định trong **khai báo kiểu annotation**, không phụ thuộc lớp hoặc phương thức nào đang gắn annotation.
5. `operation()` là phần tử bắt buộc, không có mặc định. Vì vậy `getDefaultValue()` trên phần tử này trả về `null`; đó không phải giá trị của `operation()` trên `EmailJob`.

## 9. Điều gì xảy ra khi thư viện thay đổi giá trị mặc định?

Theo JLS §9.6.2, **giá trị mặc định không được chép vào từng chỗ sử dụng annotation**. Nó được áp dụng khi annotation được đọc, dựa trên định nghĩa annotation có hiệu lực lúc đó.

Ví dụ ban đầu:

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

Nếu một phiên bản thư viện mới thay `default 10` thành `default 30`, thì khi chạy với định nghĩa mới:

| Nơi sử dụng | Khai báo ban đầu | `seconds()` với định nghĩa cũ | `seconds()` với định nghĩa mới |
| --- | --- | --- | --- |
| `ServiceA` | `@Timeout` | `10` | `30` |
| `ServiceB` | `@Timeout(seconds = 10)` | `10` | `10` |

Nhận xét quan trọng:

- Khi không có giá trị tường minh, kết quả đọc có thể đổi **ngay cả khi class gắn annotation chưa được biên dịch lại**.
- Giá trị được chỉ định tường minh thường giữ nguyên ý nghĩa nếu định nghĩa kiểu phần tử vẫn tương thích.
- Đổi default của annotation công khai là thay đổi **hợp đồng hành vi** đối với hệ thống đọc metadata, nên cần đánh giá tác động khi nâng cấp thư viện.

Một tình huống khác là thêm **phần tử mới không có default** vào kiểu annotation trong khi vẫn dùng những class cũ. Khi đọc phần tử mới mà annotation cũ không lưu giá trị, chương trình có thể gặp `IncompleteAnnotationException`. Thiết kế annotation dùng chung giữa nhiều phiên bản nên chú ý khả năng tương thích và cân nhắc mặc định phù hợp cho phần tử được bổ sung.

## 10. Các lỗi thường gặp khi đọc annotation ở runtime

| Tình huống | Hiện tượng | Cách xử lý |
| --- | --- | --- |
| Không khai báo `@Retention(RUNTIME)` | `getAnnotation` trả về `null` dù annotation xuất hiện trong source | Chọn retention phù hợp khi thiết kế annotation |
| Gọi `annotation.value()` khi `getAnnotation` trả về `null` | `NullPointerException` | Kiểm tra sự hiện diện trước |
| Dùng `getDefaultValue()` trên phương thức nghiệp vụ | Trả về `null` | Phản chiếu đúng phương thức phần tử của kiểu `@interface` |
| Nghĩ `getDefaultValue() == null` là “giá trị hiệu lực bằng null” | Diễn giải sai | `null` nghĩa không có mặc định (hoặc không phải phần tử annotation) |
| Nghĩ `@Config` vắng mặt vẫn nhận mặc định phần tử | Sai về mặt ngữ nghĩa | Chỉ áp dụng default khi annotation thật sự hiện diện |
| In trực tiếp mảng bằng `println(array)` | Khó đọc nội dung phần tử | Dùng `Arrays.toString(array)` |
| Giả định `getDeclaredMethods()` có thứ tự khai báo | Kết quả phụ thuộc triển khai | Tìm theo tên hoặc sắp xếp khi cần hiển thị ổn định |
| Dùng `getAnnotation` và tưởng annotation kế thừa là trực tiếp | Có thể nhầm với `@Inherited` | Dùng `getDeclaredAnnotation` khi cần kiểm tra khai báo trực tiếp |
| Giả định default giữ nguyên qua các phiên bản thư viện | Hành vi có thể đổi khi đọc | Kiểm tra thay đổi API khi nâng cấp |
| Gọi phần tử của metadata không tương thích | Có thể phát sinh ngoại lệ liên quan annotation tại runtime | Quản lý phiên bản thư viện, kiểm tra tương thích và xử lý lỗi tại biên phản chiếu |

### 10.1. Lỗi đặc thù khi metadata và định nghĩa không tương thích

Khi class chứa annotation được biên dịch với một phiên bản thư viện, còn runtime dùng định nghĩa annotation khác, thao tác đọc có thể thất bại. API reflection có các ngoại lệ như `IncompleteAnnotationException` (thiếu phần tử bắt buộc), `AnnotationTypeMismatchException` (giá trị lưu không còn tương thích với kiểu phần tử) hoặc `TypeNotPresentException` (kiểu được tham chiếu không tồn tại trong runtime).

Không nên giải quyết bằng cách bắt mọi `RuntimeException` và dùng một cấu hình mặc định im lặng. Với metadata liên quan đến quyền, giới hạn hoặc chính sách bảo mật, hãy báo lỗi rõ ràng và kiểm tra sự tương thích của thư viện/phiên bản triển khai.

## 11. Cách thiết kế và sử dụng an toàn

- **Đọc thông qua kiểu annotation** khi đã biết kiểu và phần tử cần dùng: `Config cfg = element.getAnnotation(Config.class); cfg.timeout();` rõ ràng hơn gọi các phương thức phản chiếu bằng chuỗi tên.
- **Dùng `getDefaultValue()` khi xây công cụ chung**: trình đọc schema annotation, bộ kiểm tra cấu hình hoặc trình hiển thị metadata cần biết mặc định được khai báo trong `@interface`.
- **Phân biệt “không có annotation” với “annotation có default”** ngay trong API xử lý. Quyết định riêng cách áp dụng chính sách trong mỗi trường hợp.
- **Giữ phần tử mặc định ổn định** với annotation dùng trong thư viện hoặc framework nhiều phiên bản. Kiểm thử các nơi dùng đã bỏ qua phần tử khi thay đổi default.
- **Tránh suy luận rằng tên phần tử là một API nghiệp vụ runtime.** Annotation chỉ lưu metadata; hành vi phụ thuộc công cụ hoặc code đọc annotation.
- **Đối với nhiều annotation cùng kiểu**, nếu thiết kế annotation là `@Repeatable`, dùng `getAnnotationsByType(...)` (API từ Java 8) để nhận các giá trị lặp theo đúng hợp đồng; `getAnnotation(...)` chỉ phù hợp với các trường hợp hiện diện thông thường.
- **Giữ phạm vi xử lý reflection rõ ràng**: kiểm tra `null`, lỗi tìm thành viên và lỗi không tương thích; không dùng tên phương thức và chuỗi metadata từ nguồn ngoài theo cách thiếu kiểm soát.

### Bài tập thực hành

1. Tạo `@CacheRule` có `int ttlSeconds() default 60` và `String region()` bắt buộc, với `@Retention(RUNTIME)`. Gắn nó lên hai lớp, một lớp dùng mặc định và một lớp truyền `ttlSeconds = 120`. Viết chương trình in giá trị hiệu lực.
2. Dùng `CacheRule.class.getDeclaredMethod("ttlSeconds").getDefaultValue()` để đọc giá trị mặc định, sau đó đọc `getDefaultValue()` của `region()`. Giải thích kết quả `null`.
3. Gắn annotation trên một phương thức có `@Target(METHOD)`, dùng `getDeclaredMethod(...)` và `getAnnotation(...)` để đọc giá trị, không thực thi phương thức đó.
4. Thêm phần tử `String[] tags() default {}`; hiển thị bằng `Arrays.toString(...)` và giải thích sự khác nhau giữa mảng rỗng với annotation không hiện diện.
5. Thay default `ttlSeconds` từ `60` thành `90`, dự đoán kết quả khi ứng dụng chạy với phiên bản định nghĩa mới cho các chỗ gắn annotation không ghi giá trị tường minh.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25 – §9.6.2 Defaults for Annotation Interface Elements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.2) — cách áp dụng giá trị mặc định khi đọc annotation.
- [Java SE 25 API – `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html) — `getAnnotation`, `getDeclaredAnnotation`, `isAnnotationPresent` và các phương thức liên quan.
- [Java SE 25 API – `Method.getDefaultValue()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#getDefaultValue()) — giá trị mặc định được khai báo của phần tử annotation.
- [Java SE 25 API – `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — phạm vi giữ lại annotation ở source, class file và runtime.
- [Java SE 25 API – `IncompleteAnnotationException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/IncompleteAnnotationException.html) — lỗi thiếu phần tử annotation cần thiết khi đọc metadata không tương thích.
