# Đọc annotation trên tham số phương thức lúc chạy

## 1. Bối cảnh và mục tiêu

Annotation được giới thiệu trong Java 5 để mô tả metadata ngay trong mã nguồn. Một trường hợp vẫn rất hữu ích trong Java hiện đại là gắn metadata lên **từng tham số của phương thức**, chẳng hạn đánh dấu tham số bắt buộc, giới hạn một giá trị số, mô tả tên trường đầu vào hoặc quy tắc chuyển đổi. Thư viện và framework có thể dùng reflection để đọc metadata đó khi chạy.

Ví dụ, phương thức có hai tham số:

```java
void register(@Required String username, @Range(min = 1, max = 20) int quantity) {
    // Xử lý đăng ký
}
```

Ở đây, `@Required` gắn lên tham số `username`; `@Range` gắn lên tham số `quantity`. Việc gắn annotation **không tự động kiểm tra** chuỗi rỗng hay số ngoài khoảng. Chương trình phải chủ động đọc annotation và áp dụng quy tắc thích hợp.

Sau bài này, bạn có thể:

- Định nghĩa annotation dành cho tham số bằng `@Target(ElementType.PARAMETER)` và giữ được ở runtime bằng `@Retention(RetentionPolicy.RUNTIME)`.
- Dùng `Method.getParameterAnnotations()` để đọc metadata theo **vị trí tham số**, kể cả khi không có tên tham số trong bytecode.
- Dùng `Method.getParameters()` và `Parameter.getAnnotation(...)` để truy cập tiện lợi theo API Java hiện đại.
- Phân biệt annotation trên **khai báo tham số** với annotation trên **kiểu của tham số** (`TYPE_USE`).
- Tránh các lỗi phổ biến về retention, overload, tên tham số, phương thức kế thừa và việc đọc metadata từ dữ liệu không tin cậy.

## 2. Điều kiện để đọc annotation bằng reflection

Hai meta-annotation cần quan tâm:

| Khai báo | Vai trò |
| --- | --- |
| `@Target(ElementType.PARAMETER)` | Cho phép gắn annotation lên **khai báo tham số** của phương thức hoặc constructor. |
| `@Retention(RetentionPolicy.RUNTIME)` | Giữ annotation để API reflection có thể truy vấn khi chạy. |

Ví dụ tạo hai kiểu annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface Required {
    String message() default "Giá trị bắt buộc";
}

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface Range {
    int min();
    int max();
}
```

`Required.message()` có giá trị mặc định; `Range.min()` và `Range.max()` phải được cung cấp khi sử dụng. Chúng là **phần tử annotation**, không phải các phương thức nghiệp vụ thông thường.

Nếu không khai báo `@Retention`, chính sách mặc định là `CLASS`. Annotation vẫn có thể tồn tại trong tệp class để phục vụ một số công cụ, nhưng **không được trả về qua reflection runtime thông thường**. `SOURCE` chỉ phục vụ giai đoạn mã nguồn; `RUNTIME` là lựa chọn cần thiết cho nội dung bài này.

Phạm vi `PARAMETER` khác `METHOD`:

```java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface Audited {}

class AccountService {
    @Audited // Annotation của phương thức
    void update(@Required String accountId) { // Annotation của tham số
    }
}
```

`@Audited` được đọc từ đối tượng `Method`; `@Required` phải được đọc từ **tham số của Method**. Hai vị trí có hợp đồng và API reflection riêng.

## 3. Ví dụ hoàn chỉnh: đọc annotation của từng tham số

Đặt toàn bộ mã sau trong tệp `RuntimeParameterAnnotationsDemo.java`. Ví dụ dùng cú pháp annotation có từ Java 5 và dùng API `Parameter` có từ Java 8, vẫn hỗ trợ trong Java hiện đại.

```java
import java.lang.annotation.Annotation;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public class RuntimeParameterAnnotationsDemo {

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Required {
        String message() default "Bắt buộc";
    }

    @Target(ElementType.PARAMETER)
    @Retention(RetentionPolicy.RUNTIME)
    public @interface Range {
        int min();
        int max();
    }

    static final class OrderService {
        public void create(
                @Required(message = "Thiếu mã khách hàng") String customerId,
                @Range(min = 1, max = 100) int quantity,
                String traceId
        ) {
            // Minh họa khai báo; không xử lý nghiệp vụ ở đây.
        }
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = OrderService.class.getDeclaredMethod(
                "create", String.class, int.class, String.class);

        Annotation[][] annotations = method.getParameterAnnotations();
        Parameter[] parameters = method.getParameters();

        for (int i = 0; i < parameters.length; i++) {
            Parameter parameter = parameters[i];

            String displayName = parameter.isNamePresent()
                    ? parameter.getName()
                    : "parameter #" + i;
            System.out.println(i + ": " + displayName);

            for (Annotation annotation : annotations[i]) {
                if (annotation instanceof Required) {
                    Required required = (Required) annotation;
                    System.out.println("  Required: " + required.message());
                }
                if (annotation instanceof Range) {
                    Range range = (Range) annotation;
                    System.out.println(
                            "  Range: " + range.min() + ".." + range.max());
                }
            }
        }
    }
}
```

Khi biên dịch với tùy chọn lưu tên tham số, ta có thể thấy kết quả tương đương:

```text
0: customerId
  Required: Thiếu mã khách hàng
1: quantity
  Range: 1..100
2: traceId
```

Nếu không giữ tên tham số khi biên dịch, ví dụ vẫn đọc được **đúng annotation và giá trị**; chỉ tên hiển thị được thay bằng `parameter #0`, `parameter #1`, `parameter #2` nhờ nhánh `isNamePresent()`.

Điểm cần chú ý:

1. `getDeclaredMethod("create", String.class, int.class, String.class)` xác định đúng phương thức bằng **tên và thứ tự kiểu tham số**.
2. `getParameterAnnotations()` trả về một **mảng hai chiều**: chiều ngoài theo vị trí tham số, chiều trong là những annotation có mặt trên tham số đó.
3. Tham số `traceId` không có annotation nên `annotations[2]` là mảng rỗng, **không phải `null`**.
4. Annotation chứa metadata; vòng lặp trên là mã ứng dụng quyết định cách diễn giải metadata đó.

## 4. Cách đọc bằng `Method.getParameterAnnotations()`

Đây là hướng tiếp cận đã có từ Java 5. Khai báo phương thức:

```java
public Annotation[][] getParameterAnnotations()
```

Ý nghĩa có thể hình dung như sau:

```text
method: create(customerId, quantity, traceId)
                       |
                       v
             getParameterAnnotations()
                       |
              Annotation[][]
              ├── [0] -> [@Required(...)]
              ├── [1] -> [@Range(min=1, max=100)]
              └── [2] -> []
```

Để chỉ tìm annotation cụ thể, có thể duyệt theo lớp annotation thay vì phụ thuộc vào thứ tự các annotation trong mảng:

```java
import java.lang.annotation.Annotation;
import java.lang.reflect.Method;

// Biến method là java.lang.reflect.Method, đã lấy bằng getDeclaredMethod.
Annotation[][] all = method.getParameterAnnotations();
for (int parameterIndex = 0; parameterIndex < all.length; parameterIndex++) {
    for (Annotation annotation : all[parameterIndex]) {
        if (annotation.annotationType() == Required.class) {
            Required required = (Required) annotation;
            System.out.println(parameterIndex + " -> " + required.message());
        }
    }
}
```

Mã trên giả định `Required` là kiểu annotation đã định nghĩa trong phạm vi chương trình. Nếu `Required` là kiểu lồng trong `RuntimeParameterAnnotationsDemo` thì khi dùng từ lớp bên ngoài cần ghi `RuntimeParameterAnnotationsDemo.Required.class` hoặc import kiểu tương ứng.

### Khi nào mảng 2 chiều hữu ích?

- Khi cần viết một công cụ tương thích với API reflection Java 5.
- Khi phân tích **tất cả annotation trên tất cả tham số**, kể cả khi chưa biết trước kiểu annotation.
- Khi ánh xạ metadata theo **thứ tự tham số**, tránh việc phải dựa vào tên tham số có thể không được lưu trong class file.

Với phương thức thông thường, chỉ số của mảng annotation tương ứng với thứ tự tham số do reflection báo cáo. Khi xử lý cả constructor, phương thức được compiler sinh hoặc tham số ngầm định, cần kiểm tra thông tin về **synthetic/implicit parameters**; không giả định mọi phần tử trong danh sách reflection đều có một tên tham số viết tường minh trong source code.

## 5. Cách đọc hiện đại với `java.lang.reflect.Parameter`

Từ Java 8, `Method.getParameters()` trả về `Parameter[]`. Mỗi `Parameter` triển khai `AnnotatedElement` và cung cấp các thao tác như:

| API | Kết quả |
| --- | --- |
| `parameter.getAnnotations()` | Mảng annotation trên khai báo tham số; nếu không có thì mảng rỗng. |
| `parameter.getAnnotation(Required.class)` | Một `Required` nếu có, ngược lại trả `null`. |
| `parameter.isAnnotationPresent(Required.class)` | `true` hoặc `false` tùy annotation có mặt. |
| `parameter.getAnnotationsByType(Tag.class)` | Mảng các annotation `Tag`; xử lý được kiểu `@Repeatable`. |
| `parameter.getType()` | Kiểu tham số thô dưới dạng `Class<?>`. |
| `parameter.getParameterizedType()` | Thông tin kiểu khai báo, có thể chứa generic. |
| `parameter.getName()` | Tên do reflection cung cấp; cần kiểm tra `isNamePresent()` trước khi xem đó là tên trong nguồn. |
| `parameter.isNamePresent()` | Cho biết class file có metadata về tên tham số. |

Ví dụ đọc trực tiếp theo kiểu:

```java
Method method = OrderService.class.getDeclaredMethod(
        "create", String.class, int.class, String.class);

Parameter[] parameters = method.getParameters();
Required required = parameters[0].getAnnotation(Required.class);
Range range = parameters[1].getAnnotation(Range.class);
Required noRequired = parameters[2].getAnnotation(Required.class);

System.out.println(required.message()); // Thiếu mã khách hàng
System.out.println(range.max());         // 100
System.out.println(noRequired == null);  // true
```

Ở đây, `OrderService`, `Required` và `Range` là các kiểu đã khai báo trong ví dụ phần 3; bên ngoài lớp chứa ví dụ cần dùng tên kiểu phù hợp.

Nếu chỉ cần truy vấn một kiểu annotation tại một tham số, `getAnnotation(AnnotationType.class)` thường gọn hơn duyệt toàn bộ `Annotation[][]`. Ngược lại, nếu xây một bộ quét metadata tổng quát, duyệt `getAnnotations()` hoặc `getParameterAnnotations()` thuận tiện hơn.

## 6. Tên tham số và tùy chọn `-parameters`

**Đọc annotation không đòi hỏi giữ tên tham số trong class file.** Nhưng nếu chương trình muốn in hoặc ánh xạ theo tên thực `customerId`, `quantity`, `traceId` thì nên biên dịch với:

```bash
javac -parameters RuntimeParameterAnnotationsDemo.java
java RuntimeParameterAnnotationsDemo
```

Với `-parameters`, tên tham số được lưu vào thuộc tính `MethodParameters` trong class file và có thể được `Parameter.isNamePresent()` xác nhận. Nếu không có dữ liệu tên, `getName()` có thể trả một tên tổng hợp như `arg0`, không bảo đảm là tên viết trong mã nguồn.

Không dùng tên tổng hợp từ `getName()` làm khóa API, tên field trong JSON hoặc hợp đồng dữ liệu ngoài ứng dụng. Khi cần tên có nghĩa ổn định, có thể khai báo trực tiếp nó làm phần tử của annotation, ví dụ `@FieldName("customer_id")`, thay vì phụ thuộc vào cấu hình trình biên dịch.

## 7. Phân biệt annotation của tham số và annotation của *kiểu* tham số

Từ Java 8, `ElementType.TYPE_USE` cho phép gắn annotation lên **vị trí sử dụng kiểu**. Đây là khái niệm khác với `ElementType.PARAMETER`, vốn đánh dấu chính **khai báo tham số**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Method;

public class ParameterTypeUseDemo {
    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface NonEmptyType {}

    static void print(@NonEmptyType String message) {}

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = ParameterTypeUseDemo.class.getDeclaredMethod(
                "print", String.class);
        AnnotatedType type = method.getAnnotatedParameterTypes()[0];

        System.out.println(
                type.isAnnotationPresent(NonEmptyType.class)); // true
    }
}
```

Trong ví dụ này `@NonEmptyType` được khai báo **chỉ cho `TYPE_USE`**, nên cần dùng `getAnnotatedParameterTypes()` để đọc metadata trên kiểu `String`. Đừng mặc định rằng `getParameterAnnotations()` sẽ trả annotation của vị trí sử dụng kiểu.

| Muốn đọc | Ví dụ annotation | API phù hợp |
| --- | --- | --- |
| Metadata về **khai báo tham số** | `@Required String id` với `@Target(PARAMETER)` | `Parameter.getAnnotation(...)` hoặc `Method.getParameterAnnotations()`. |
| Metadata về **kiểu được sử dụng** | `@NonEmptyType String id` với `@Target(TYPE_USE)` | `Method.getAnnotatedParameterTypes()`, rồi truy cập `AnnotatedType`. |

Một annotation có thể được khai báo cho nhiều `ElementType` nếu mục tiêu thiết kế đòi hỏi, nhưng điều đó không làm hai nhóm API trên trở thành tương đương. Đây là khác biệt quan trọng khi tích hợp thư viện kiểm tra kiểu hoặc các công cụ phân tích tĩnh.

## 8. Những lưu ý khi dùng reflection thực tế

### 8.1. Chọn đúng overload của phương thức

`Class.getDeclaredMethod(name, parameterTypes...)` tìm phương thức theo **tên và danh sách kiểu tham số chính xác**. Khi có nhiều overload, chỉ dùng tên mà không xét chữ ký là không đủ:

```java
class JobService {
    void run(@Required String id) {}
    void run(int jobId) {}
}

Method method = JobService.class.getDeclaredMethod(
        "run", String.class);
// Đọc annotation của phiên bản run(String), không phải run(int).
```

`getDeclaredMethod` truy vấn các phương thức khai báo trong lớp; `getMethod` chỉ tìm phương thức **public** nhưng có thể tìm cả phương thức public được kế thừa. Việc chỉ đọc metadata không đồng nghĩa với việc gọi phương thức, nên không cần tự ý mở quyền truy cập bằng `setAccessible(true)`.

### 8.2. Annotation trên tham số không được tự động sao chép khi override

`@Inherited` là quy tắc có phạm vi giới hạn đối với annotation trên lớp, **không tạo cơ chế tự động kế thừa annotation trên tham số của phương thức**. Ví dụ:

```java
interface Repository {
    void save(@Required String id);
}

class RepositoryImpl implements Repository {
    @Override
    public void save(String id) {}
}
```

Đọc tham số của `RepositoryImpl.save(String)` sẽ không tự thấy `@Required` từ `Repository.save(String)`. Nếu framework muốn áp dụng annotation trên interface, nó phải có logic tìm và xử lý phương thức tương ứng trên interface một cách chủ động.

### 8.3. Annotation không tự kiểm tra giá trị runtime

Ví dụ `@Range(min = 1, max = 100)` chỉ cho biết khoảng giá trị được khai báo. Nếu muốn dùng annotation để kiểm tra yêu cầu thực tế, ứng dụng vẫn phải kiểm tra **giá trị truyền vào**:

```java
static void validateQuantity(int quantity, Range range) {
    if (range != null &&
            (quantity < range.min() || quantity > range.max())) {
        throw new IllegalArgumentException(
                "quantity ngoài khoảng cho phép");
    }
}
```

Hàm trên là logic minh họa cho một tham số đơn lẻ. Hệ thống thật còn cần định nghĩa cách ánh xạ giá trị đầu vào với vị trí tham số, xử lý kiểu, dữ liệu `null`, thông báo lỗi và kiểm tra quyền truy cập. Không coi annotation là một cơ chế bảo mật hoặc validation có hiệu lực nếu **không có thành phần thực thi**.

### 8.4. Phân biệt không có annotation với annotation có giá trị mặc định

Hai tình huống sau không giống nhau:

- `parameter.getAnnotation(Required.class) == null`: không tìm thấy annotation thuộc kiểu đó tại tham số đang xét.
- `@Required` có mặt nhưng không chỉ định `message`: đối tượng annotation vẫn tồn tại và `required.message()` trả giá trị mặc định được khai báo trong kiểu annotation.

Với API `getAnnotationsByType(...)`, nếu không có annotation phù hợp, kết quả là **mảng rỗng**. Đừng nhầm nó với `null` mà `getAnnotation(...)` trả về khi không tìm thấy kiểu yêu cầu.

### 8.5. Chi phí reflection và khả năng bảo trì

Trong công cụ tạo endpoint, binding tham số hoặc xử lý request số lượng lớn, việc quét reflection lặp lại theo mỗi request thường không cần thiết. Có thể đọc metadata khi khởi tạo thành phần, tạo mô tả quy tắc đã xác thực và lưu lại để tái sử dụng. Nếu làm vậy, cần xác định vòng đời và cơ chế quản lý cache phù hợp, đặc biệt khi ứng dụng nạp class động.

Không gắn logic nghiệp vụ nhạy cảm vào tên tham số do compiler tạo ra hoặc vào thứ tự annotation trong `Annotation[]`. Hãy xác định quy tắc qua **kiểu annotation** và tham số được định vị theo chữ ký phương thức.

## 9. Tình huống tự kiểm tra

**Câu 1.** Phương thức `void send(@Required String address, int retries)` có hai tham số. `getParameterAnnotations()` trả cấu trúc nào?

**Đáp án:** Mảng ngoài dài hai; phần tử `[0]` chứa `@Required`; phần tử `[1]` là một mảng annotation rỗng, không phải `null`.

**Câu 2.** Annotation được khai báo `@Target(PARAMETER)` nhưng không khai báo `@Retention`. Có thể dùng `Parameter.getAnnotation(...)` để đọc ở runtime không?

**Đáp án:** Không theo hợp đồng reflection runtime. Mặc định retention là `CLASS`; muốn đọc bằng reflection cần `@Retention(RetentionPolicy.RUNTIME)`.

**Câu 3.** Không dùng `javac -parameters`, chương trình có còn đọc được `@Range(min=1, max=100)` trên tham số không?

**Đáp án:** Có, miễn annotation có `RUNTIME` retention. Tùy chọn `-parameters` chỉ liên quan việc giữ tên tham số thực trong class file.

**Câu 4.** Vì sao `Method.getAnnotation(Required.class)` không thay thế được `method.getParameters()[0].getAnnotation(Required.class)`?

**Đáp án:** Câu đầu tìm annotation gắn lên **phương thức**; câu thứ hai tìm annotation gắn lên **tham số thứ nhất**.

**Câu 5.** Annotation được giới hạn `@Target(TYPE_USE)` và gắn trước `String` trong khai báo tham số. Đọc bằng API nào?

**Đáp án:** `method.getAnnotatedParameterTypes()[index]`, rồi sử dụng các phương thức của `AnnotatedType` để truy vấn annotation trên vị trí sử dụng kiểu.

**Câu 6.** Vì sao không nên dựa vào `@Required` đặt trên tham số của interface để giả định mọi lớp triển khai đều tự có annotation đó?

**Đáp án:** Annotation trên tham số phương thức không tự động kế thừa theo override. Framework phải tự quyết định cách tra cứu annotation ở interface, superclass và implementation.

## Ghi nhớ

Để đọc annotation trên tham số phương thức lúc chạy, hãy khai báo `@Target(ElementType.PARAMETER)`, `@Retention(RetentionPolicy.RUNTIME)` và dùng reflection lấy đúng `Method`. `getParameterAnnotations()` hỗ trợ đọc theo chỉ số từ Java 5, còn `Parameter.getAnnotation(...)` là API tiện lợi trong Java hiện đại. Tham số không có annotation trả mảng rỗng hoặc `null` tùy API; tên tham số thực phụ thuộc metadata khi biên dịch, còn annotation vẫn đọc được khi không có tên. Phân biệt metadata của **khai báo tham số** và của **kiểu tham số**; mọi quy tắc nghiệp vụ gắn bằng annotation cần thành phần xử lý thực sự.

### Tài liệu tham khảo

- [Java SE 25 API — `Method` và `Executable.getParameterAnnotations()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Executable.html): mảng annotation theo thứ tự tham số.
- [Java SE 25 API — `Parameter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Parameter.html): truy cập annotation, kiểu và thông tin tên tham số.
- [Java SE 25 API — `ElementType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): phân biệt `PARAMETER` với `TYPE_USE`.
- [Java SE 25 API — `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): `SOURCE`, `CLASS` và `RUNTIME`.
- [Java SE 25 API — `AnnotatedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html): đọc annotation gắn lên kiểu đang được sử dụng.
