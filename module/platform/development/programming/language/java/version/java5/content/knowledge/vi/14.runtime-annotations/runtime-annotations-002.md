# Đọc annotation trên lớp, phương thức, hàm tạo và trường trong Java

Annotation là **metadata** gắn vào các khai báo Java. Một số annotation chỉ có ý nghĩa trong lúc biên dịch hoặc cho công cụ phân tích mã; một số khác được giữ lại khi chương trình chạy để framework hay ứng dụng đọc và xử lý. Cơ chế đọc annotation lúc chạy chủ yếu dựa trên **reflection** trong `java.lang.reflect` và giao diện `java.lang.reflect.AnnotatedElement`.

Trong chương **Annotation lúc chạy** của module `JAVA_VERSION_JAVA5`, bài này giải thích cách lấy annotation từ **lớp (`Class`), phương thức (`Method`), hàm tạo (`Constructor`) và trường (`Field`)**, đọc các giá trị của annotation và phân biệt annotation được khai báo trực tiếp với annotation có thể được kế thừa. Đây là nền tảng xuất hiện từ Java 5 và **vẫn cần thiết trong Java hiện đại**, đặc biệt khi xây dựng thư viện, bộ đăng ký handler, cơ chế kiểm tra cấu hình hoặc đọc metadata cho công cụ nội bộ.

## 1. Điều kiện tiên quyết: `@Retention(RUNTIME)`

Để đọc một annotation bằng reflection khi chạy, kiểu annotation đó cần khai báo **`@Retention(RetentionPolicy.RUNTIME)`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.TYPE,
    ElementType.METHOD,
    ElementType.CONSTRUCTOR,
    ElementType.FIELD
})
public @interface ApiInfo {
    String value();
    int version() default 1;
}
```

Ở đây:

- `@interface ApiInfo` định nghĩa **kiểu annotation** với phần tử `value()` bắt buộc và phần tử `version()` có giá trị mặc định `1`.
- `@Retention(RUNTIME)` yêu cầu giữ metadata trong class file và làm nó khả dụng qua API reflection lúc chạy.
- `@Target` cho phép đặt `@ApiInfo` trên lớp, phương thức, hàm tạo và trường. Muốn annotation dùng được ở đâu thì cần đưa đúng `ElementType` vào khai báo.
- `@ApiInfo("...")` là dạng rút gọn tương đương với `@ApiInfo(value = "...")` khi chỉ cung cấp phần tử có tên `value`.

Ba chính sách retention khác nhau:

| Retention | Sau khi biên dịch | Đọc annotation bằng reflection lúc chạy |
| --- | --- | --- |
| `SOURCE` | Không được giữ trong class file | Không |
| `CLASS` | Có thể nằm trong class file | Không qua reflection annotation thông thường |
| `RUNTIME` | Được giữ trong class file | Có |

Nếu không khai báo `@Retention`, giá trị mặc định là **`RetentionPolicy.CLASS`**. Do đó, **viết một annotation lên phương thức chưa đủ** để đọc được nó ở runtime. `@Documented` chỉ liên quan đến tài liệu API, còn `@Inherited` liên quan đến một số trường hợp kế thừa annotation trên lớp; cả hai **không thay thế** `@Retention(RUNTIME)`.

## 2. Tổng quan các API reflection cần dùng

`Class<?>`, `Method`, `Constructor<?>` và `Field` đều triển khai giao diện **`AnnotatedElement`**, nên đều hỗ trợ một nhóm phương thức đọc annotation thống nhất.

| API trên `AnnotatedElement` | Ý nghĩa |
| --- | --- |
| `getAnnotation(MyAnnotation.class)` | Lấy annotation của kiểu yêu cầu; trả `null` nếu không có annotation hiện diện theo quy tắc API |
| `getDeclaredAnnotation(MyAnnotation.class)` | Lấy annotation **khai báo trực tiếp** trên phần tử; trả `null` nếu không có |
| `isAnnotationPresent(MyAnnotation.class)` | Kiểm tra annotation kiểu đó có hiện diện không |
| `getAnnotations()` | Lấy các annotation hiện diện trên phần tử |
| `getDeclaredAnnotations()` | Lấy các annotation khai báo trực tiếp trên phần tử |
| `getAnnotationsByType(MyAnnotation.class)` | Lấy annotation theo kiểu, xử lý cả annotation lặp lại (`@Repeatable`) |
| `getDeclaredAnnotationsByType(MyAnnotation.class)` | Tương tự nhưng xét các annotation được khai báo trực tiếp |

Các API dạng `Declared` giúp phân biệt những annotation **thật sự khai báo trên phần tử hiện tại** với các annotation có thể được xem là hiện diện do cơ chế kế thừa trên lớp. Những phương thức `getDeclaredAnnotation`, `getAnnotationsByType` và `getDeclaredAnnotationsByType` được bổ sung từ Java 8 và vẫn được sử dụng trong Java hiện đại.

Điểm quan trọng: cơ chế `@Inherited` chỉ áp dụng cho **annotation trên lớp** khi truy vấn qua API liên quan; nó không tự sao chép annotation trên phương thức hoặc trường từ lớp cha xuống lớp con.

## 3. Ví dụ hoàn chỉnh: đọc annotation trên bốn loại phần tử

Ví dụ dưới đây chứa **một tệp Java chạy độc lập**. Kiểu annotation `ApiInfo` được khai báo lồng bên trong lớp demo để dễ thực hành. Một lớp nghiệp vụ `PaymentService` được đánh dấu ở bốn vị trí, rồi chương trình đọc lại bằng reflection.

**Tệp `RuntimeAnnotationDemo.java`:**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class RuntimeAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
        ElementType.TYPE,
        ElementType.METHOD,
        ElementType.CONSTRUCTOR,
        ElementType.FIELD
    })
    public @interface ApiInfo {
        String value();
        int version() default 1;
    }

    @ApiInfo("Dịch vụ thanh toán")
    static class PaymentService {
        @ApiInfo("Mã kho lưu trữ")
        private final String repositoryId;

        @ApiInfo(value = "Khởi tạo dịch vụ", version = 2)
        public PaymentService(String repositoryId) {
            this.repositoryId = repositoryId;
        }

        @ApiInfo("Xử lý thanh toán")
        public String process(long amount) {
            return repositoryId + ": " + amount;
        }
    }

    private static void printInfo(
            String label, AnnotatedElement element) {
        ApiInfo info = element.getAnnotation(ApiInfo.class);

        if (info == null) {
            System.out.println(label + ": không có @ApiInfo");
        } else {
            System.out.println(label + ": " + info.value()
                + " (v" + info.version() + ")");
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Class<PaymentService> type = PaymentService.class;

        Constructor<PaymentService> constructor =
            type.getDeclaredConstructor(String.class);

        Field field = type.getDeclaredField("repositoryId");

        Method method =
            type.getDeclaredMethod("process", long.class);

        printInfo("Lớp", type);
        printInfo("Hàm tạo", constructor);
        printInfo("Trường", field);
        printInfo("Phương thức", method);
    }
}
```

**Kết quả:**

```text
Lớp: Dịch vụ thanh toán (v1)
Hàm tạo: Khởi tạo dịch vụ (v2)
Trường: Mã kho lưu trữ (v1)
Phương thức: Xử lý thanh toán (v1)
```

Điểm cần quan sát:

1. `PaymentService.class` trả về đối tượng `Class<PaymentService>` dùng để truy vấn metadata của lớp.
2. `getDeclaredConstructor(String.class)` tìm hàm tạo có **đúng một tham số `String`**.
3. `getDeclaredField("repositoryId")` tìm trường theo tên, kể cả khi trường là `private`.
4. `getDeclaredMethod("process", long.class)` tìm phương thức `process` có **tham số `long`**, không phải `Long`.
5. `printInfo` nhận `AnnotatedElement`, vì vậy dùng được cùng một API cho cả bốn loại phần tử.
6. `info.value()` và `info.version()` đọc các phần tử của annotation. Giá trị `version` được khai báo tường minh ở hàm tạo; các vị trí khác dùng giá trị mặc định `1`.

Việc đọc annotation trên trường `private` bằng `getDeclaredField` rồi `getAnnotation` **không cần `setAccessible(true)`**. Hai lời gọi đó đọc metadata của khai báo, không đọc nội dung trường trong một đối tượng. Truy cập **giá trị** của trường private bằng reflection là thao tác khác và có thể chịu giới hạn truy cập của Java cũng như hệ thống module.

## 4. Đọc annotation trên lớp (`Class`)

Khi đã có kiểu lớp:

```java
Class<?> type = RuntimeAnnotationDemo.PaymentService.class;

RuntimeAnnotationDemo.ApiInfo info =
    type.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

if (info != null) {
    System.out.println(info.value()); // Dịch vụ thanh toán
}
```

`Class<?>` đại diện cho **một kiểu Java** đã được nạp và cho phép đọc annotation trên khai báo kiểu. Ngoài cách dùng literal `SomeClass.class`, hệ thống framework có thể nhận một `Class<?>` từ cơ chế đăng ký trước hoặc từ đối tượng đã có qua `object.getClass()`.

Các thao tác thường gặp:

```java
boolean annotated = type.isAnnotationPresent(
    RuntimeAnnotationDemo.ApiInfo.class
);

java.lang.annotation.Annotation[] annotations =
    type.getDeclaredAnnotations();
```

`isAnnotationPresent` phù hợp khi chỉ cần biết có metadata hay không. `getAnnotation` phù hợp khi cần đọc thêm cấu hình. `getDeclaredAnnotations()` trả về mảng các annotation khai báo trực tiếp, có thể rỗng nếu không có annotation; không nên dựa vào **thứ tự phần tử mảng** để quy định logic nghiệp vụ.

### Khai báo trực tiếp và kế thừa trên lớp

Với kiểu annotation có `@Inherited`, lời gọi `getAnnotation` trên lớp con có thể trả về annotation khai báo ở lớp cha:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Category {
    String value();
}

@Category("business")
class BaseService {
}

class OrderService extends BaseService {
}

class InheritanceDemo {
    public static void main(String[] args) {
        Category inherited =
            OrderService.class.getAnnotation(Category.class);
        Category declared =
            OrderService.class.getDeclaredAnnotation(Category.class);

        System.out.println(inherited.value()); // business
        System.out.println(declared);          // null
    }
}
```

`getAnnotation` thấy `@Category` hiện diện thông qua kế thừa; `getDeclaredAnnotation` chỉ nhìn trên chính `OrderService` nên trả `null`. `@Inherited` áp dụng cho **kế thừa lớp**, không tự áp dụng cho interface mà lớp thực thi, không kế thừa annotation trên field, constructor hoặc phương thức override.

## 5. Đọc annotation trên phương thức (`Method`)

Đối tượng `Method` đại diện cho khai báo một phương thức cụ thể:

```java
Method method = RuntimeAnnotationDemo.PaymentService.class
    .getDeclaredMethod("process", long.class);

RuntimeAnnotationDemo.ApiInfo annotation =
    method.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(annotation.value()); // Xử lý thanh toán
```

Khi lấy `Method` bằng tên, cần cung cấp **kiểu của các tham số theo đúng thứ tự**:

| Cách gọi | Điều được tìm |
| --- | --- |
| `getDeclaredMethod("run")` | Phương thức tên `run` không có tham số, khai báo ngay trên lớp |
| `getDeclaredMethod("process", long.class)` | Phương thức `process(long)` khai báo ngay trên lớp |
| `getMethod("process", long.class)` | Phương thức **public** với chữ ký đó, gồm phương thức public được thừa kế |
| `getDeclaredMethods()` | Mảng các phương thức khai báo trong lớp, kể cả private; không chỉ các phương thức có annotation |
| `getMethods()` | Mảng các phương thức public của lớp, gồm phương thức public được thừa kế |

`getDeclaredMethod` không tự tìm trong lớp cha nếu phương thức không được khai báo lại ở lớp hiện tại. `getMethod` có thể tìm thấy phương thức public được thừa kế. Vì vậy cần hiểu **mình muốn quét metadata của lớp hiện tại hay cả API public nhìn thấy từ lớp đó**.

Ví dụ quét những phương thức được đánh dấu:

```java
for (Method candidate
        : RuntimeAnnotationDemo.PaymentService.class
            .getDeclaredMethods()) {
    RuntimeAnnotationDemo.ApiInfo info =
        candidate.getDeclaredAnnotation(
            RuntimeAnnotationDemo.ApiInfo.class
        );

    if (info != null) {
        System.out.println(candidate.getName() + ": " + info.value());
    }
}
```

**Lưu ý về override:** nếu lớp con override một phương thức từ lớp cha mà không gắn lại annotation, đối tượng `Method` của phương thức override **không tự kế thừa** annotation của phương thức cha. Khi dùng framework có quy tắc tìm annotation theo cả hệ phân cấp phương thức, đó là **logic bổ sung của framework**, không phải điều `@Inherited` mặc định làm cho `Method`.

## 6. Đọc annotation trên hàm tạo (`Constructor`)

Hàm tạo không có tên như phương thức thông thường trong API reflection. Ta dùng:

```java
Constructor<RuntimeAnnotationDemo.PaymentService> constructor =
    RuntimeAnnotationDemo.PaymentService.class
        .getDeclaredConstructor(String.class);

RuntimeAnnotationDemo.ApiInfo info =
    constructor.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(info.version()); // 2
```

Các phương thức liên quan:

| API | Phạm vi |
| --- | --- |
| `getDeclaredConstructor(parameterTypes...)` | Tìm hàm tạo khai báo trong lớp, không hạn chế public |
| `getConstructor(parameterTypes...)` | Chỉ tìm hàm tạo public |
| `getDeclaredConstructors()` | Tất cả hàm tạo khai báo trong lớp |
| `getConstructors()` | Các hàm tạo public của lớp |

Constructor **không được thừa kế** khi lớp con mở rộng lớp cha. Vì vậy không có tình huống một constructor tự nhận annotation của constructor lớp cha.

Ví dụ nghiệp vụ có thể gắn `@Inject` hoặc annotation cấu hình lên constructor để mô tả cách xây dựng đối tượng. Tuy nhiên, **annotation tự nó không thực hiện dependency injection**. Framework phải tự tìm constructor, kiểm tra annotation và quyết định cách tạo đối tượng.

Để **chỉ đọc annotation**, không cần gọi `newInstance(...)` hay thay đổi quyền truy cập của constructor.

## 7. Đọc annotation trên trường (`Field`)

Tương tự phương thức và constructor:

```java
Field field = RuntimeAnnotationDemo.PaymentService.class
    .getDeclaredField("repositoryId");

RuntimeAnnotationDemo.ApiInfo info =
    field.getAnnotation(RuntimeAnnotationDemo.ApiInfo.class);

System.out.println(info.value()); // Mã kho lưu trữ
```

Các API chọn trường:

| API | Phạm vi |
| --- | --- |
| `getDeclaredField("fieldName")` | Trường được khai báo trực tiếp, gồm cả private |
| `getField("fieldName")` | Trường public, kể cả trường public được thừa kế |
| `getDeclaredFields()` | Mọi trường khai báo trong lớp |
| `getFields()` | Các trường public nhìn thấy qua lớp, gồm thành viên public thừa kế |

Ví dụ quét trường có metadata:

```java
for (Field candidate
        : RuntimeAnnotationDemo.PaymentService.class
            .getDeclaredFields()) {
    if (candidate.isAnnotationPresent(
            RuntimeAnnotationDemo.ApiInfo.class)) {
        System.out.println(candidate.getName());
    }
}
```

Điểm cần phân biệt:

- `Field#getAnnotation(...)` đọc metadata trên **khai báo trường**.
- `Field#get(instance)` đọc **giá trị trường** của một đối tượng và chịu quy tắc kiểm tra truy cập riêng.
- `getDeclaredFields()` chỉ duyệt trường khai báo tại lớp hiện tại; muốn xét các trường khai báo ở lớp cha, phải duyệt hệ phân cấp một cách có chủ đích.
- Không nên dùng `setAccessible(true)` chỉ để đọc annotation. Trên Java hiện đại, tính đóng gói bởi hệ thống module có thể chặn việc ép truy cập vào trường private.

Nếu annotation của framework dùng để cấu hình ánh xạ dữ liệu hoặc validation, hãy xử lý rõ trường không tồn tại, sai kiểu, thiếu annotation hoặc giá trị cấu hình không hợp lệ thay vì giả định mọi trường đều đã được đánh dấu.

## 8. So sánh `getAnnotation`, `getDeclaredAnnotation` và các API liên quan

Xét một `AnnotatedElement` bất kỳ:

```java
import java.lang.reflect.AnnotatedElement;

static void inspect(AnnotatedElement element) {
    for (java.lang.annotation.Annotation annotation
            : element.getDeclaredAnnotations()) {
        System.out.println(annotation.annotationType().getName());
    }
}
```

Đối với **phần tử không phải lớp**, sự khác biệt giữa "hiện diện" và "khai báo trực tiếp" thường không đến từ kế thừa class-level như `@Inherited`. Nhưng với `Class<?>`, phân biệt này có thể quyết định có lấy annotation của superclass hay không.

| Nhu cầu | Nên bắt đầu từ |
| --- | --- |
| Chỉ kiểm tra một marker annotation | `isAnnotationPresent(Marker.class)` |
| Đọc một annotation cụ thể | `getAnnotation(Config.class)` |
| Chỉ chấp nhận annotation gắn trực tiếp trên lớp | `getDeclaredAnnotation(Config.class)` |
| Quét mọi annotation khai báo trên phần tử | `getDeclaredAnnotations()` |
| Hỗ trợ annotation lặp lại được | `getAnnotationsByType(Flag.class)` |

### Annotation lặp lại (`@Repeatable`)

Từ Java 8, một annotation có thể được đánh dấu `@Repeatable` để gắn nhiều lần lên cùng một phần tử, khi khai báo đúng container annotation. Nếu thiết kế metadata theo dạng đó, ưu tiên API:

```java
MyTag[] tags = method.getAnnotationsByType(MyTag.class);
```

Trong dòng minh họa, `MyTag` phải là một kiểu annotation lặp lại hợp lệ đã được định nghĩa trong dự án. Khác với `getAnnotation(MyTag.class)`, `getAnnotationsByType` có thể lấy được nhiều giá trị annotation được chứa trong container, và có quy tắc kế thừa riêng khi áp dụng trên lớp. Không nên dựa vào một lời gọi `getAnnotation` để lấy đầy đủ các annotation lặp lại.

### Annotation trên tham số và vị trí sử dụng kiểu

Ngoài bốn vị trí chính của bài, Java còn hỗ trợ annotation trên **tham số** và **type use**. Chúng có API riêng: `Executable#getParameterAnnotations()` hoặc `Parameter#getAnnotations()` cho tham số, và các loại `AnnotatedType` cho type-use annotation. Nếu đặt annotation với `@Target(TYPE_USE)`, đừng mặc định rằng `Field#getAnnotation` hoặc `Method#getAnnotation` có thể hiện mọi annotation nằm trong cấu trúc kiểu.

## 9. Ứng dụng: đọc metadata để đăng ký handler

Một ví dụ sử dụng phổ biến là đăng ký các phương thức được đánh dấu bằng annotation riêng. Thay vì viết nhiều trường hợp xử lý theo tên phương thức, hệ thống có thể quét metadata rồi lập bảng cấu hình.

**Annotation đánh dấu:**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Handles {
    String value();
}
```

**Lớp chứa handler:**

```java
class EventHandlers {
    @Handles("order.created")
    public void onOrderCreated(String payload) {
        System.out.println(payload);
    }

    @Handles("order.cancelled")
    public void onOrderCancelled(String payload) {
        System.out.println(payload);
    }

    public void helper() {
        // Không được đăng ký vì không gắn @Handles.
    }
}
```

**Quét và kiểm tra metadata:**

```java
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.HashMap;
import java.util.Map;

public class HandlerRegistryDemo {
    public static void main(String[] args) {
        Map<String, Method> registry = new HashMap<>();

        for (Method method : EventHandlers.class.getDeclaredMethods()) {
            Handles handles = method.getDeclaredAnnotation(Handles.class);
            if (handles == null) {
                continue;
            }
            if (!Modifier.isPublic(method.getModifiers())
                    || method.getParameterCount() != 1
                    || method.getParameterTypes()[0] != String.class
                    || method.getReturnType() != void.class) {
                throw new IllegalArgumentException(
                    "Sai chữ ký handler: " + method.getName()
                );
            }
            if (registry.putIfAbsent(handles.value(), method) != null) {
                throw new IllegalArgumentException(
                    "Trùng loại sự kiện: " + handles.value()
                );
            }
        }

        System.out.println(registry.keySet());
    }
}
```

Ví dụ cho thấy reflection giúp xây dựng **bảng tra cứu từ metadata**, nhưng annotation chỉ cung cấp dữ liệu. Muốn thực thi handler, ứng dụng còn phải quản lý đối tượng đích, cách gọi phương thức, xử lý lỗi và quy tắc bảo mật. Ở đây chỉ thực hiện bước đăng ký để tập trung vào việc **đọc annotation**, không gọi phương thức bằng reflection.

Trên hệ thống thực tế, nên giới hạn phạm vi quét ở những lớp được đăng ký rõ ràng, kiểm tra chữ ký và xử lý trùng key. Không cần quét toàn bộ classpath mỗi khi có sự kiện. Kết quả quét có thể được lưu trong registry chỉ đọc sau khi khởi tạo để tránh lặp lại chi phí reflection.

## 10. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `getAnnotation(...)` trả `null` dù source có annotation | Annotation dùng `SOURCE`, `CLASS` hoặc bỏ `@Retention` | Khai báo `@Retention(RUNTIME)` nếu cần runtime reflection |
| `NoSuchMethodException` khi tìm overload | Sai tên hoặc kiểu tham số, nhầm `int` với `Integer` | Truyền đúng kiểu, đúng thứ tự tham số |
| `NoSuchFieldException` | Tên trường sai hoặc dùng `getField` cho private field | Dùng `getDeclaredField` và kiểm tra tên |
| Không tìm được method ở lớp con | Dùng `getDeclaredMethod`, trong khi method chỉ khai báo ở lớp cha | Chọn `getMethod` khi cần phương thức public được thừa kế |
| Không thấy annotation trên phương thức override | `@Inherited` chỉ liên quan đến lớp | Gắn lại annotation hoặc tự thiết kế logic duyệt hierarchy |
| Annotation trên constructor không thấy ở lớp con | Constructor không được kế thừa | Đọc constructor của từng lớp |
| Truy cập trường private gây lỗi access | Nhầm đọc annotation với lấy giá trị của field | Chỉ dùng `getDeclaredField` và `getAnnotation` để đọc metadata |
| Quét có kết quả không ổn định theo thứ tự | Dựa vào thứ tự `getDeclaredMethods()` hoặc `getDeclaredFields()` | Không phụ thuộc thứ tự; sắp xếp tường minh nếu cần |
| Tên annotation đúng nhưng metadata sai | Không kiểm tra giá trị hoặc trùng định danh | Validate cấu hình khi tạo registry |
| Một annotation lặp lại bị bỏ sót | Chỉ gọi `getAnnotation` | Dùng `getAnnotationsByType` |

### Không nên xem annotation là cơ chế thực thi tự động

Đánh dấu `@Handles("order.created")` không tự làm phương thức được gọi. Tương tự, đánh dấu một annotation kiểm tra quyền không có nghĩa hệ thống đã **thực thi kiểm soát truy cập**. Các annotation runtime chỉ có tác dụng nghiệp vụ khi có code hoặc framework đọc chúng và áp dụng đúng quy tắc.

### Không giả định mọi thứ phản chiếu đều có thể truy cập

Reflection cho phép tra cứu metadata của nhiều thành viên không public, nhưng **tra cứu được không đồng nghĩa với được phép gọi phương thức hoặc truy cập dữ liệu private**. Khi dùng Java Platform Module System (JPMS), những gói chưa được mở có thể chặn thao tác truy cập sâu. Thiết kế runtime metadata nên tránh đòi hỏi `setAccessible(true)` khi không cần thiết.

## 11. Bài thực hành: dự đoán kết quả

Cho annotation và các kiểu sau:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Flag {
    String value();
}

@Flag("base-type")
class Parent {
    @Flag("base-method")
    public void run() {
    }
}

class Child extends Parent {
    @Override
    public void run() {
    }
}
```

Các truy vấn:

```java
Flag a = Child.class.getAnnotation(Flag.class);
Flag b = Child.class.getDeclaredAnnotation(Flag.class);
Flag c = Child.class.getDeclaredMethod("run")
    .getAnnotation(Flag.class);
Flag d = Parent.class.getDeclaredMethod("run")
    .getAnnotation(Flag.class);
```

**Đáp án:**

1. `a.value()` là `"base-type"`: `@Inherited` cho phép tìm annotation trên superclass khi truy vấn lớp `Child`.
2. `b` là `null`: `Child` không khai báo trực tiếp `@Flag`.
3. `c` là `null`: `Child.run()` là một phương thức override không gắn `@Flag` và annotation method không được kế thừa mặc định.
4. `d.value()` là `"base-method"`: annotation được khai báo trực tiếp trên `Parent.run()`.

**Bài mở rộng:** thêm một constructor có `@Flag` sẽ không biên dịch do `@Target` hiện chưa bao gồm `ElementType.CONSTRUCTOR`. Nếu cần hỗ trợ constructor, bổ sung target phù hợp vào khai báo `@Flag`, rồi lấy constructor qua `getDeclaredConstructor(...)` để đọc annotation.

## 12. Quy tắc áp dụng trong Java hiện đại

1. Dùng `@Retention(RUNTIME)` cho annotation phải đọc bằng reflection, và `@Target` để giới hạn đúng loại phần tử.
2. Lấy đối tượng `Class`, `Method`, `Constructor` hoặc `Field` bằng API phù hợp; ghi rõ **tên và kiểu tham số** khi tìm phương thức/hàm tạo.
3. Tái sử dụng `AnnotatedElement` khi cần một API đọc annotation chung cho nhiều loại phần tử.
4. Phân biệt `getAnnotation` và `getDeclaredAnnotation`, nhất là trên lớp có annotation `@Inherited`; không giả định annotation trên method/field/constructor được kế thừa.
5. Không gọi `setAccessible(true)` chỉ để đọc metadata. Việc truy cập dữ liệu hoặc gọi thành viên private là vấn đề riêng, có thể chịu giới hạn truy cập và module.
6. Khi xây dựng công cụ hoặc framework, kiểm tra chữ ký, kiểu dữ liệu và trùng metadata; giới hạn phạm vi quét và tạo registry khi khởi tạo thay vì quét liên tục.
7. Nhớ rằng annotation chỉ mô tả thông tin: **code xử lý annotation** mới quyết định hành vi của ứng dụng.

Khả năng đọc annotation runtime là cầu nối giữa **khai báo metadata** và **logic xử lý dựa trên metadata**. Hiểu rõ phạm vi của `Class`, `Method`, `Constructor` và `Field` sẽ giúp xây dựng những công cụ Java dễ kiểm tra, rõ ràng và phù hợp với cách phát triển ứng dụng hiện nay.
