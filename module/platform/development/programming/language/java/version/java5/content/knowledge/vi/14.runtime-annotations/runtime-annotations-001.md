# Điều kiện lưu giữ để đọc annotation bằng reflection

## 1. Vì sao annotation có trong mã nguồn nhưng reflection không thấy?

Trong Java, **annotation** cung cấp metadata cho lớp, phương thức, trường và nhiều vị trí khác. Annotation xuất hiện từ **Java 5** và vẫn là nền tảng của framework, hệ thống kiểm tra cấu hình, thư viện kiểm thử và công cụ phân tích mã trong Java hiện đại. **Reflection** là API cho phép chương trình quan sát kiểu, phương thức và metadata khi đang chạy.

Xét một annotation đặt trên phương thức:

```java
@interface ScheduledTask {
    String value();
}

class Worker {
    @ScheduledTask("daily-report")
    public void execute() {
    }
}
```

Mã trên biên dịch được, nhưng nếu tìm `ScheduledTask` bằng `Method.getAnnotation(...)` lúc chạy, kết quả sẽ là `null`. Lý do: annotation **không khai báo chính sách lưu giữ runtime** nên Java mặc định dùng `RetentionPolicy.CLASS`.

Để đọc một annotation trực tiếp qua reflection, thông thường phải thỏa mãn các điều kiện:

1. **Kiểu annotation được khai báo `@Retention(RetentionPolicy.RUNTIME)`** để metadata còn sẵn cho Java runtime.
2. **Annotation thực sự được gắn vào đúng phần tử và đúng vị trí.** Một annotation trên phương thức khác annotation trên kiểu trả về của phương thức.
3. **Mã reflection truy vấn đúng đối tượng và dùng API phù hợp**, chẳng hạn `Class`, `Method`, `Field`, `Parameter` hoặc `AnnotatedType`.
4. **Kiểu, thành viên và metadata có thể được truy cập trong ngữ cảnh đang chạy.** Việc chọn sai lớp, sai chữ ký phương thức, khác class loader hoặc vị trí không được API reflection biểu diễn đều có thể khiến kết quả không như mong đợi.

`RUNTIME` là **điều kiện cần** cho cách đọc annotation bằng reflection thông thường, **không phải lời hứa rằng mọi loại annotation và mọi vị trí đều có API reflection tương ứng**. Annotation không tự chạy một tác vụ chỉ vì được lưu đến runtime.

## 2. `@Retention` và ba mức lưu giữ

`@Retention` thuộc `java.lang.annotation`, là meta-annotation dùng để cấu hình **chính sách tồn tại của annotation** được định nghĩa bằng `@interface`.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Traceable {
}
```

Ba hằng của enum `RetentionPolicy`:

| Chính sách | Có trong mã nguồn | Lưu trong `.class` | Thông thường đọc bằng Java reflection |
| --- | --- | --- | --- |
| `SOURCE` | Có | Không | Không |
| `CLASS` | Có | Có | Không |
| `RUNTIME` | Có | Có | Có, tại các vị trí API reflection hỗ trợ |

- **`SOURCE`** phù hợp với metadata dùng khi phân tích hoặc biên dịch mã nguồn. Ví dụ annotation `@Override` được trình biên dịch xử lý, không cần đọc lúc chạy.
- **`CLASS`** giữ metadata trong bytecode để công cụ xử lý class file có thể quan sát; JVM không mặc định đưa những annotation này vào kết quả truy vấn của API reflection. **Đây là giá trị mặc định khi không khai báo `@Retention`.**
- **`RUNTIME`** giữ metadata cho Java runtime và cho phép các phương thức reflection phù hợp đọc được.

Chọn retention dựa trên **ai cần sử dụng metadata và ở giai đoạn nào**. Nếu công cụ chỉ cần xem annotation trong lúc biên dịch, giữ đến runtime có thể là không cần thiết. Nếu chương trình cần tra cứu qua `getAnnotation` khi đang chạy, phải khai báo `RUNTIME`.

### `@Retention` khác `@Target`

`@Target` trả lời câu hỏi **“đặt annotation ở đâu?”**; `@Retention` trả lời **“giữ annotation đến lúc nào?”**. Chúng hoạt động độc lập và thường được khai báo cùng nhau:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface CommandName {
    String value();
}
```

`@Target(METHOD)` không thay thế `@Retention(RUNTIME)`; việc khai báo retention runtime cũng không cho phép đặt `@CommandName` trên một trường.

## 3. Ví dụ hoàn chỉnh: khai báo, gắn và đọc annotation lúc chạy

Tạo một tệp `RuntimeAnnotationDemo.java` với nội dung:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface TaskName {
    String value();
}

class ReportService {
    @TaskName("monthly-summary")
    public void generate() {
        System.out.println("Generating...");
    }

    public void cleanup() {
    }
}

public class RuntimeAnnotationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method generate = ReportService.class.getDeclaredMethod("generate");
        TaskName task = generate.getAnnotation(TaskName.class);

        if (task != null) {
            System.out.println(task.value()); // monthly-summary
        }

        Method cleanup = ReportService.class.getDeclaredMethod("cleanup");
        System.out.println(cleanup.getAnnotation(TaskName.class)); // null
        System.out.println(generate.isAnnotationPresent(TaskName.class)); // true
    }
}
```

Trong ví dụ:

1. `@interface TaskName` khai báo một kiểu annotation có phần tử `value()`.
2. `@Target(METHOD)` giới hạn nơi sử dụng: phương thức.
3. `@Retention(RUNTIME)` bảo đảm annotation được giữ để đọc qua reflection.
4. `ReportService.class.getDeclaredMethod("generate")` lấy **đúng phương thức** cần tra cứu.
5. `generate.getAnnotation(TaskName.class)` trả về đối tượng annotation nếu có; khi không có trả về `null`.
6. `task.value()` đọc giá trị được gắn trong `@TaskName("monthly-summary")`.

Phương thức `generate()` **không được gọi** khi chương trình đọc annotation. Reflection chỉ lấy metadata; để thực thi công việc, ứng dụng phải có mã chủ động gọi phương thức hoặc đưa ra hành động tương ứng.

Thí nghiệm hữu ích: bỏ dòng `@Retention(RetentionPolicy.RUNTIME)`, biên dịch và chạy lại. Kết quả `generate.getAnnotation(TaskName.class)` sẽ là `null` vì retention mặc định trở về `CLASS`.

## 4. Vì sao `CLASS` không đủ, dù annotation có trong tệp `.class`?

Để phân biệt hai khái niệm dễ nhầm, xét ba annotation sau:

```java
@Retention(RetentionPolicy.SOURCE)
@interface SourceOnly {}

@Retention(RetentionPolicy.CLASS)
@interface BytecodeOnly {}

@Retention(RetentionPolicy.RUNTIME)
@interface VisibleAtRuntime {}
```

Các khai báo trên là ví dụ rời, cần các import từ `java.lang.annotation` như những phần trước.

Nếu gắn cả ba lên một lớp, chỉ `VisibleAtRuntime` được API reflection thông thường đọc được sau khi biên dịch.

**Có trong bytecode** và **Java reflection có thể truy vấn** là hai mức bảo đảm khác nhau. Class-file tool hoặc bytecode library có thể phân tích thông tin `CLASS` tùy định dạng class file, nhưng `Class.getAnnotation(BytecodeOnly.class)` không trả về annotation đó.

Trong class file, metadata annotation còn tồn tại được biểu diễn bằng các thuộc tính phù hợp, chẳng hạn nhóm thuộc tính runtime visible và runtime invisible. Đây là cách diễn giải hữu ích khi điều tra sự cố, nhưng ứng dụng thông thường nên dùng API reflection thay vì tự giải mã class file.

**Lưu ý khi đổi retention:** nếu đã biên dịch lớp được gắn annotation với chính sách `CLASS`, sau đó chỉ đổi định nghĩa annotation sang `RUNTIME` mà không biên dịch lại lớp được gắn, metadata cũ chưa tự biến thành runtime-visible. Hãy biên dịch lại những lớp liên quan và kiểm tra artifact triển khai thực tế.

## 5. Đọc đúng phần tử: `Class`, `Method`, `Field`, `Constructor`

Reflection cung cấp các đối tượng biểu diễn thành phần của chương trình. Một annotation runtime không tự “chuyển” từ thành phần này sang thành phần khác.

| Annotation đặt tại | Đối tượng nên truy vấn | Ví dụ API |
| --- | --- | --- |
| Khai báo lớp/interface/enum | `Class<?>` | `MyType.class.getAnnotation(...)` |
| Khai báo phương thức | `Method` | `method.getAnnotation(...)` |
| Khai báo trường | `Field` | `field.getDeclaredAnnotation(...)` |
| Khai báo constructor | `Constructor<?>` | `constructor.isAnnotationPresent(...)` |
| Khai báo tham số phương thức | `Parameter` (Java 8+) hoặc danh sách annotation của tham số | `method.getParameters()[0].getAnnotation(...)` |
| Khai báo package | `Package` | `clazz.getPackage().getAnnotation(...)` |
| Khai báo record component (Java 16+) | `RecordComponent` | `type.getRecordComponents()[0].getAnnotation(...)` |
| Chú thích vào **kiểu dữ liệu** | `AnnotatedType` phù hợp (Java 8+) | `field.getAnnotatedType()` |

Ví dụ, annotation `@TaskName` được đặt trên **phương thức** trong phần trước. Việc gọi `ReportService.class.getAnnotation(TaskName.class)` không tìm thấy nó vì câu lệnh đang hỏi metadata của **lớp**, trong khi annotation nằm trên **phương thức**.

### Tên và chữ ký phương thức phải đúng

```java
class AccountService {
    @TaskName("lookup")
    public String findById(long id) {
        return "Account-" + id;
    }
}

// Đúng: findById nhận long
Method method = AccountService.class.getDeclaredMethod(
        "findById", long.class
);

// Sai nếu chạy: getDeclaredMethod("findById") ném NoSuchMethodException
// vì không có phiên bản không tham số.
```

`getDeclaredMethod` tìm phương thức **được khai báo trực tiếp** trên kiểu; `getMethod` tìm **phương thức public** và cũng có thể trả về phương thức được kế thừa. Tương tự, `getDeclaredField` thấy cả trường `private` đã khai báo, còn `getField` chỉ dành cho trường `public` đủ điều kiện.

**Đọc metadata của thành viên `private` không đồng nghĩa với gọi hoặc sửa thành viên đó.** Thông thường không cần `setAccessible(true)` chỉ để hỏi annotation của `Field` hoặc `Method`. Việc truy cập giá trị trường hoặc gọi phương thức lại chịu thêm các quy tắc truy cập, bao gồm ràng buộc module trên Java hiện đại.

## 6. `getAnnotation`, `getDeclaredAnnotation` và `isAnnotationPresent`

Các API thường gặp của `AnnotatedElement`:

| API | Ý nghĩa chính |
| --- | --- |
| `getAnnotation(A.class)` | Trả một annotation thuộc kiểu `A` nếu **present** theo quy tắc API; không có thì `null` |
| `getDeclaredAnnotation(A.class)` | Chỉ tìm annotation **trực tiếp có mặt** trên phần tử, không kế thừa |
| `isAnnotationPresent(A.class)` | Trả `true` nếu `getAnnotation(A.class)` tìm thấy |
| `getAnnotations()` | Mảng các annotation present trên phần tử |
| `getDeclaredAnnotations()` | Mảng các annotation được khai báo trực tiếp |
| `getAnnotationsByType(A.class)` | Tìm annotation theo kiểu, có xét trường hợp **repeatable** (Java 8+) |

Từ “present” có ý nghĩa đặc biệt với `@Inherited` trên lớp. Ngoài trường hợp đó, nếu một annotation nằm trên trường hay phương thức, nó không tự xuất hiện khi truy vấn `Class` chứa thành viên ấy.

Không nên giả định `getAnnotations()` luôn trả mọi annotation cùng loại khi annotation có thể lặp; mục 9 giải thích khi nào cần `getAnnotationsByType`.

### `@Inherited` chỉ áp dụng theo kế thừa lớp

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceTier {
    String value();
}

@ServiceTier("standard")
class BaseService {
}

class PremiumService extends BaseService {
}

public class InheritanceDemo {
    public static void main(String[] args) {
        ServiceTier viaHierarchy =
                PremiumService.class.getAnnotation(ServiceTier.class);
        ServiceTier onlyDeclared =
                PremiumService.class.getDeclaredAnnotation(ServiceTier.class);

        System.out.println(viaHierarchy.value()); // standard
        System.out.println(onlyDeclared);          // null
    }
}
```

`@Inherited` cho phép `getAnnotation` trên **lớp con** tìm annotation trên lớp cha (khi lớp con không khai báo trực tiếp annotation đó). `getDeclaredAnnotation` chỉ xét lớp con nên trả `null`.

Các giới hạn quan trọng:

- `@Inherited` chỉ có tác dụng với **annotation trên khai báo lớp** theo cơ chế kế thừa lớp; nó **không tự áp dụng cho interface**.
- Annotation trên phương thức, trường hay constructor **không tự kế thừa** bằng `@Inherited`. Nếu lớp con override một phương thức, phương thức mới không tự nhận annotation của phương thức lớp cha.
- Có thể dùng `getMethod` để nhận một phương thức được kế thừa từ lớp cha và đọc annotation trên chính phương thức lớp cha đó; điều này khác với việc annotation được sao chép sang phương thức override.

## 7. Annotation trên tham số phương thức

Annotation có thể gắn vào khai báo **tham số hình thức** và được đọc khi chạy, nếu annotation có target và retention phù hợp.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface RequiredInput {
}

class ImportService {
    public void importData(@RequiredInput String path, boolean dryRun) {
    }
}

public class ParameterAnnotationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        Method method = ImportService.class.getDeclaredMethod(
                "importData", String.class, boolean.class
        );

        Parameter[] parameters = method.getParameters();

        System.out.println(parameters[0]
                .isAnnotationPresent(RequiredInput.class)); // true
        System.out.println(parameters[1]
                .isAnnotationPresent(RequiredInput.class)); // false
    }
}
```

`Parameter` là API reflection của Java 8+. Ngoài ra, `Method.getParameterAnnotations()` trả về mảng hai chiều các annotation trên từng tham số, hỗ trợ làm việc với API cũ hơn.

Tên tham số (`path`, `dryRun`) có thể đòi hỏi cấu hình biên dịch như `-parameters` để hiện đúng trong reflection; **điều này độc lập với việc annotation của tham số có được giữ đến runtime hay không**.

## 8. `TYPE_USE`: lưu giữ đúng vẫn phải đọc qua `AnnotatedType`

Java 8 mở rộng annotation đến **vị trí sử dụng kiểu** (`ElementType.TYPE_USE`), ví dụ `String` trong `List<String>`. Annotation ở vị trí này không nhất thiết xuất hiện khi hỏi trực tiếp annotation trên trường hoặc phương thức.

Ví dụ độc lập, lưu vào `TypeUseRuntimeDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.util.List;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullType {
}

class MessageBatch {
    private List<@NonNullType String> messages;
}

public class TypeUseRuntimeDemo {
    public static void main(String[] args) throws NoSuchFieldException {
        Field field = MessageBatch.class.getDeclaredField("messages");

        System.out.println(field.isAnnotationPresent(NonNullType.class));
        // false: annotation không nằm trên khai báo field

        AnnotatedType fieldType = field.getAnnotatedType();
        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType) fieldType;

        AnnotatedType elementType =
                listType.getAnnotatedActualTypeArguments()[0];

        System.out.println(
                elementType.isAnnotationPresent(NonNullType.class)
        ); // true: annotation nằm trên kiểu String của phần tử List
    }
}
```

`getAnnotatedType()`, `getAnnotatedReturnType()`, `getAnnotatedParameterTypes()` và các đối tượng `AnnotatedType` cho phép đi tới metadata của **kiểu được dùng**, bao gồm đối số kiểu generic.

Nếu `@NonNullType` không có retention runtime, đường đọc `AnnotatedType` cũng không nhìn thấy annotation đó. Mặt khác, `@NonNullType` chỉ là metadata: JVM không tự kiểm tra `messages` hay từng phần tử có khác `null` hay không.

Một số vị trí trong mã nguồn, chẳng hạn **khai báo biến cục bộ**, không có đối tượng phần tử tương ứng để truy vấn bằng reflection chuẩn. Do đó, retention runtime không bảo đảm đọc được mọi annotation ở mọi vị trí trong thân phương thức bằng `Class`, `Method` hay `Field`.

## 9. Annotation lặp và `getAnnotationsByType`

Java 8 hỗ trợ **repeatable annotations**, cho phép dùng nhiều annotation cùng kiểu trên một khai báo. Nếu chỉ dùng `getAnnotation`, ta có thể không thấy những annotation được lưu gián tiếp trong **container annotation**. API `getAnnotationsByType` được thiết kế cho trường hợp này.

Ví dụ chạy trên Java 8+:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface Labels {
    Label[] value();
}

@Label("public")
@Label("reviewed")
class Manual {
}

public class RepeatableDemo {
    public static void main(String[] args) {
        Label[] labels = Manual.class.getAnnotationsByType(Label.class);

        for (Label label : labels) {
            System.out.println(label.value());
        }

        System.out.println(labels.length); // 2
        System.out.println(Manual.class.getAnnotation(Label.class)); // null
    }
}
```

Khi được dùng lặp như trong ví dụ, các `Label` được biểu diễn gián tiếp qua `Labels` tại thời điểm chạy. Vì vậy:

- `getAnnotationsByType(Label.class)` trả về cả hai `Label`.
- `getAnnotation(Label.class)` không tự bung container theo cơ chế của `getAnnotationsByType`, nên ví dụ này in `null`.
- Cần thiết kế **retention và target tương thích** cho annotation lặp cùng container. Nếu framework muốn nhận nhiều giá trị, nên truy vấn bằng API tương ứng thay vì giả định mỗi loại annotation chỉ có một giá trị.

## 10. Ví dụ ứng dụng: đọc metadata rồi quyết định hành động

Các framework thường đọc annotation lúc khởi động hoặc khi xử lý một đối tượng để xây dựng bảng ánh xạ, cấu hình, bộ xác thực hoặc danh sách công việc. Ví dụ sau mô phỏng việc phát hiện phương thức được gắn `@CommandName`.

```java
// File: CommandScannerDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface CommandName {
    String value();
}

class Commands {
    @CommandName("refresh-cache")
    public void refresh() {
    }

    @CommandName("clear-temp")
    public void clear() {
    }

    public void helper() {
    }
}

public class CommandScannerDemo {
    public static void main(String[] args) {
        for (Method method : Commands.class.getDeclaredMethods()) {
            CommandName name = method.getAnnotation(CommandName.class);

            if (name != null) {
                System.out.println(name.value() + " -> " + method.getName());
            }
        }
    }
}
```

Ví dụ chỉ **liệt kê** các phương thức được đánh dấu. Nó không thực thi các lệnh, cũng không tự triển khai bảo mật hoặc xác thực quyền. Trong một hệ thống thực, việc thực thi theo dữ liệu đầu vào đòi hỏi kiểm tra hợp đồng, quyền truy cập, chữ ký phương thức và xử lý lỗi một cách riêng biệt.

Đừng phụ thuộc vào **thứ tự** `getDeclaredMethods()` trong đầu ra; API không cam kết sắp xếp các phương thức theo thứ tự khai báo. Nếu muốn bảng lệnh ổn định, cần sắp xếp theo một quy tắc rõ ràng trước khi hiển thị hoặc sử dụng.

## 11. Khi reflection trả `null` hoặc mảng rỗng: quy trình điều tra

Nếu annotation có trong mã nguồn nhưng công cụ không tìm thấy khi chạy, kiểm tra theo thứ tự:

1. **Xác định đúng định nghĩa annotation.** Có khai báo `@Retention(RetentionPolicy.RUNTIME)` không? Nếu không, mặc định là `CLASS`.
2. **Kiểm tra `@Target` và vị trí đặt.** Annotation gắn lên lớp, phương thức, field, tham số, hay *kiểu được dùng*?
3. **Xác nhận artifact được biên dịch lại và triển khai mới.** Đổi retention nhưng không biên dịch lại lớp được chú thích có thể giữ lại class file cũ.
4. **Truy vấn đúng kiểu và thành viên.** Với overload, cần đúng danh sách kiểu tham số khi gọi `getDeclaredMethod`; với `private` field, dùng `getDeclaredField` nếu phù hợp.
5. **Chọn đúng API.** `getAnnotation` cho một annotation; `getAnnotationsByType` cho repeatable; `getAnnotatedType` và các API liên quan cho type-use.
6. **Phân biệt khai báo trực tiếp và kế thừa.** Kiểm tra `getDeclaredAnnotation`, `getAnnotation`, `@Inherited` và việc override phương thức.
7. **Kiểm tra phiên bản runtime và môi trường nạp lớp.** Xác nhận chạy đúng artifact, đúng class loader/module; hai lớp cùng tên được nạp bởi class loader khác nhau có thể không phải cùng một kiểu annotation trong reflection.

Nếu `method.getAnnotation(TaskName.class)` trả `null`, không nên viết ngay `method.getAnnotation(TaskName.class).value()`. Hãy tách kết quả thành biến, kiểm tra `null` và quyết định có nên bỏ qua, báo lỗi cấu hình hay áp dụng mặc định theo yêu cầu ứng dụng.

### Bảng lỗi phổ biến

| Hiện tượng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `getAnnotation(...)` trả `null` với annotation mới tạo | Thiếu `@Retention(RUNTIME)` | Khai báo retention rồi biên dịch lại |
| Có `RUNTIME` nhưng hỏi trên `Class` không thấy annotation phương thức | Truy vấn sai phần tử | Lấy `Method` tương ứng trước |
| `NoSuchMethodException` | Sai tên/chữ ký hoặc dùng `getMethod` với method không public | Xem lại kiểu tham số và chọn `getDeclaredMethod` phù hợp |
| Annotation trên generic argument không hiện ở `Field.getAnnotation` | Annotation thuộc `TYPE_USE` | Đi qua `AnnotatedType` và đối số generic |
| `getAnnotation` không trả các annotation lặp | Annotation nằm trong container | Dùng `getAnnotationsByType` |
| Lớp con không thấy annotation của interface | `@Inherited` không áp dụng cho interface | Truy vấn interface và định nghĩa logic tìm kiếm riêng |
| Annotation của phương thức lớp cha không thấy trên phương thức override | Annotation trên method không tự kế thừa | Xác định có cần dò cấu trúc kế thừa riêng |
| Thấy annotation nhưng không có hành vi như mong đợi | Annotation chỉ chứa metadata | Bổ sung mã đọc và thực thi hành vi tương ứng |

## 12. Nguyên tắc thiết kế annotation runtime có thể bảo trì

- **Chỉ chọn `RUNTIME` khi có nhu cầu truy vấn metadata lúc chạy.** Với metadata chỉ phục vụ kiểm tra nguồn, retention thích hợp hơn có thể là `SOURCE`.
- **Khai báo `@Target` rõ ràng** để ngăn đặt sai vị trí. Không mở rộng thành `TYPE_USE` nếu framework chỉ biết đọc annotation khai báo trường hoặc phương thức.
- **Quy định API đọc metadata trong hợp đồng sử dụng.** Nếu annotation gắn trên method, nêu rõ framework sẽ kiểm tra `Method`; nếu trên type use, hãy dùng `AnnotatedType`.
- **Phân biệt không có annotation với annotation có giá trị mặc định.** Một phần tử annotation có `default` vẫn chỉ áp dụng khi bản thân annotation hiện diện hoặc khi mã thiết kế để sử dụng mặc định.
- **Không dựa vào thứ tự reflection không được cam kết.** Khi quét nhiều thành viên, sắp xếp kết quả nếu thứ tự có ý nghĩa đối với đầu ra.
- **Cẩn thận khi thay đổi tên annotation, phần tử hoặc retention trên API đã triển khai.** Có thể cần cập nhật lớp đã biên dịch, code dùng reflection và dữ liệu cấu hình liên quan.
- **Không xem annotation là cơ chế bảo mật hoặc kiểm tra dữ liệu tự động.** Quy tắc an toàn phải do thư viện, framework hoặc mã ứng dụng thực thi; với đầu vào không tin cậy vẫn cần xác thực và kiểm tra quyền đầy đủ.

## 13. Bài tập thực hành

### Bài 1 — Dự đoán kết quả

Giả sử có:

```java
@interface DebugTag {}

@DebugTag
class Example {}

boolean result = Example.class.isAnnotationPresent(DebugTag.class);
```

Giá trị `result` là gì? Hãy bổ sung khai báo nào để kết quả đổi thành `true` khi chạy? **Gợi ý:** `@Retention(RetentionPolicy.RUNTIME)` trên định nghĩa `DebugTag`.

### Bài 2 — Gắn đúng nơi

Tạo annotation `@MetricsName` chỉ áp dụng lên phương thức và có retention runtime. Đặt nó trên một phương thức nhận `String`; dùng `getDeclaredMethod("name", String.class)` để tìm đúng overload và in giá trị annotation. Thử tìm bằng `Class.getAnnotation` và giải thích sự khác biệt.

### Bài 3 — Đọc phần tử kiểu generic

Tạo trường `List<@NonNullType String>` từ phần 8. Dùng `getAnnotatedType()` và `AnnotatedParameterizedType` để kiểm tra annotation trên `String`. Hãy giải thích vì sao `Field.getAnnotation(NonNullType.class)` trả `null`.

### Bài 4 — Kế thừa và annotation lặp

Tạo lớp cha có `@ServiceTier` và lớp con không khai báo annotation. So sánh `getAnnotation` và `getDeclaredAnnotation`. Sau đó gắn hai `@Label` lên một lớp và so sánh `getAnnotation` với `getAnnotationsByType`.

### Bài 5 — Thiết kế scanner

Viết chương trình quét các phương thức `@CommandName` của một lớp. Chỉ in tên lệnh và tên phương thức; không gọi chúng. Thêm xử lý khi hai phương thức có cùng tên lệnh và giải thích vì sao chương trình không nên phụ thuộc vào thứ tự `getDeclaredMethods()`.

## 14. Ghi nhớ

- **`@Retention(RetentionPolicy.RUNTIME)` là điều kiện cơ bản** để annotation đọc được bằng Java reflection lúc chạy. Nếu bỏ `@Retention`, giá trị mặc định là `CLASS`.
- `SOURCE` không lưu vào class file; `CLASS` lưu trong bytecode nhưng không hiển thị qua reflection chuẩn; `RUNTIME` giữ metadata cho runtime.
- Muốn đọc đúng annotation, phải **truy vấn đúng phần tử và đúng vị trí**: `Class`, `Method`, `Field`, `Parameter`, `AnnotatedType`... theo khai báo.
- `@Inherited` chỉ điều chỉnh kế thừa annotation trên khai báo lớp; `getAnnotationsByType` dùng cho repeatable annotations; `AnnotatedType` dùng cho type-use annotations.
- Retention runtime không làm annotation tự xác thực, ghi log hay thực thi hành vi. Mã ứng dụng hoặc framework cần xử lý metadata bằng quy tắc riêng.
- Khi reflection không thấy annotation, kiểm tra retention, target, vị trí gắn, API truy vấn, việc biên dịch lại và artifact/class loader đang chạy.

