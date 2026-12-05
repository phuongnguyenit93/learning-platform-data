# Xây dựng bộ kiểm tra dữ liệu dựa trên annotation

## 1. Bài toán: biến quy tắc dữ liệu thành metadata có thể kiểm tra

Trong nhiều ứng dụng Java, dữ liệu đi qua biên hệ thống trước khi được đưa vào nghiệp vụ: JSON từ HTTP, thông điệp hàng đợi, biểu mẫu, lệnh gọi dịch vụ hay dữ liệu từ hệ thống khác. Mỗi trường có thể có một hợp đồng riêng: tên người dùng không được bỏ trống, tuổi phải nằm trong một khoảng, mã định danh phải có giá trị. Nếu kiểm tra bằng các câu `if` rải khắp controller và service, cùng một quy tắc dễ bị sao chép, bỏ sót hoặc thực thi không nhất quán.

**Runtime annotation** cho phép khai báo quy tắc ngay cạnh thành viên mang dữ liệu rồi dùng một **bộ kiểm tra (*validator*)** đọc annotation bằng Reflection khi ứng dụng chạy. Ví dụ:

~~~java
@NotBlank
public String getUsername() {
    return username;
}

@IntRange(min = 18, max = 120)
public Integer getAge() {
    return age;
}
~~~

Cú pháp trên chỉ mô tả metadata; nó **không tự kiểm tra dữ liệu**. Một chương trình hoặc thư viện phải chủ động đọc annotation, lấy giá trị của trường/phương thức và thực hiện quy tắc đã công bố.

Trong module `JAVA_VERSION_JAVA5`, annotation và cơ chế Reflection là nền tảng xuất hiện từ Java 5 và vẫn được dùng trong các framework Java hiện đại. Bài này tập trung xây dựng một validator nhỏ để hiểu nguyên lý, sau đó đối chiếu với các công cụ kiểm tra dữ liệu đang được dùng, nhất là Jakarta Validation. Những ví dụ sử dụng các API Java hiện đại còn phù hợp; mã minh họa đầy đủ ở phần 5 dùng Java 11 trở lên.

Sau bài học, bạn sẽ có thể:

- Tạo annotation với `@Target`, `@Retention(RUNTIME)` và các thuộc tính cấu hình.
- Đọc annotation bằng `Method.getAnnotation(...)`, gọi getter bằng Reflection và trả kết quả kiểm tra.
- Thiết kế hợp đồng rõ ràng cho `null`, kiểu dữ liệu sai, giá trị ngoài miền và annotation cấu hình sai.
- Giải thích sự khác biệt giữa phương thức kế thừa, annotation runtime, phần tử private và quy tắc truy cập module.
- Phân biệt ví dụ tự xây dựng để học cơ chế với việc sử dụng Jakarta Validation cho dự án thực tế.

## 2. Chuỗi xử lý của một bộ kiểm tra dựa trên annotation

Một validator chỉ thực sự có ích khi có đủ ba thành phần:

1. **Khai báo quy tắc:** Annotation nêu loại ràng buộc và các tham số, chẳng hạn `@IntRange(min = 18, max = 120)`.
2. **Bộ diễn giải quy tắc:** Mã Reflection tìm annotation, đọc metadata và lấy giá trị dữ liệu.
3. **Kết quả kiểm tra:** Trả về một danh sách lỗi có thể sử dụng để từ chối đầu vào, hiển thị thông báo hoặc ghi log có kiểm soát.

~~~text
Đối tượng đầu vào (SignUpRequest)
         |
         v
Đọc phương thức getter (Reflection)
         |
         v
Tìm @NotBlank / @IntRange
         |
         v
Đọc giá trị getter + thuộc tính annotation
         |
         v
Kiểm tra null / chuỗi trắng / khoảng số
         |
         +---- Hợp lệ ----> Danh sách lỗi rỗng
         |
         +---- Vi phạm ---> Danh sách lỗi kèm tên trường và quy tắc
~~~

Sự phân chia này tách **mô tả quy tắc** khỏi **mã thực hiện quy tắc**. Một lớp DTO có thể tập trung mô tả cấu trúc dữ liệu, còn validator thực hiện logic chung.

Tuy nhiên, metadata không thay thế kiểm soát ở biên dữ liệu: nơi nhận yêu cầu phải **gọi validator** và quyết định cách xử lý kết quả trước khi thực hiện thao tác nghiệp vụ.

## 3. Vì sao cần `@Retention(RUNTIME)` và `@Target`?

Một annotation do lập trình viên tạo có thể được dùng với nhiều mục đích: hướng dẫn compiler, công cụ sinh mã hoặc runtime framework. Để Reflection đọc được một annotation khi chương trình đang chạy, cần quy định retention phù hợp.

| Retention | Annotation tồn tại ở đâu? | Có thể đọc bằng Reflection runtime thông thường? |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Chỉ trong source; không cần lưu vào class file | Không |
| `RetentionPolicy.CLASS` | Lưu trong class file nhưng không được giữ để Reflection runtime truy cập | Không |
| `RetentionPolicy.RUNTIME` | Có trong class file và được JVM cung cấp cho Reflection | **Có** |

`CLASS` là retention mặc định khi không ghi `@Retention`. Do đó, một annotation tự tạo không có `@Retention(RetentionPolicy.RUNTIME)` thường khiến `getAnnotation(...)` trả về `null` khi chạy, dù source code có gắn annotation.

`@Target` giới hạn nơi annotation được phép xuất hiện:

| Target thường gặp | Ví dụ vị trí |
| --- | --- |
| `ElementType.FIELD` | Trường của lớp |
| `ElementType.METHOD` | Phương thức, thường là getter khi kiểm tra dữ liệu |
| `ElementType.PARAMETER` | Tham số phương thức hoặc constructor |
| `ElementType.TYPE` | Lớp, interface, enum hoặc annotation type theo phạm vi thích hợp |
| `ElementType.RECORD_COMPONENT` | Thành phần record trong Java hiện đại |
| `ElementType.TYPE_USE` | Nơi sử dụng một kiểu, như thành phần của generic |

Ví dụ dưới đây chọn **`METHOD`** và yêu cầu đặt annotation lên getter **public không nhận tham số**. Cách này cho phép Reflection gọi phương thức public và không phải mở quyền đọc trường private bằng `setAccessible(true)`. Nếu dự án chọn annotation trên field, validator cần một chiến lược Reflection khác; không được trộn cách khai báo và cách đọc một cách tùy tiện.

## 4. Xác định hợp đồng của hai ràng buộc

Ta cần một bộ kiểm tra cho dữ liệu đăng ký gồm tên người dùng và tuổi:

| Annotation | Kiểu áp dụng trong ví dụ | Giá trị hợp lệ | Giá trị không hợp lệ |
| --- | --- | --- | --- |
| `@NotBlank` | Getter trả `String` | Không `null` và chứa ít nhất một ký tự không phải khoảng trắng theo `String.isBlank()` | `null`, `""`, `"   "` |
| `@IntRange(min, max)` | Getter trả `int` hoặc `Integer` | Số nguyên trong đoạn **[min, max]**, gồm hai đầu mút | Ngoài khoảng, `null` với `Integer` |
 
Chọn loại lỗi cụ thể là một quyết định của API. Trong bộ kiểm tra học tập này, **`@IntRange` cố ý từ chối `null`** để cho thấy cách xác định hợp đồng. Trong Jakarta Validation, các constraint như `@Min`, `@Max` thông thường **chấp nhận `null`**; muốn trường bắt buộc phải thêm `@NotNull`. Không nên bê nguyên quy tắc nullable của một công cụ sang công cụ khác.

Ta cũng định nghĩa: `min > max` là **annotation bị cấu hình sai**, không phải lỗi do người dùng nhập liệu. Validator sẽ ném lỗi cấu hình để lập trình viên sửa khai báo.

Tương tự, nếu đặt `@NotBlank` trên phương thức trả `Integer`, đó là lỗi sử dụng annotation. Đừng âm thầm ép số sang chuỗi hoặc bỏ qua ràng buộc; bộ kiểm tra nên báo một lỗi cấu hình có thể phát hiện sớm.

## 5. Xây dựng validator hoàn chỉnh bằng Java

Đây là ví dụ tự chứa, có thể đặt trong file `RuntimeAnnotationValidationDemo.java` và chạy bằng Java 11 trở lên. Nó dùng `String.isBlank()` (Java 11) và `List.copyOf()` (Java 10). Cơ chế annotation `RUNTIME` và Reflection vẫn là những nền tảng được duy trì từ Java 5.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class RuntimeAnnotationValidationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface NotBlank {
        String message() default "must not be blank";
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface IntRange {
        int min();
        int max();
        String message() default "is outside the allowed range";
    }

    public static final class SignUpRequest {
        private final String username;
        private final Integer age;

        public SignUpRequest(String username, Integer age) {
            this.username = username;
            this.age = age;
        }

        @NotBlank(message = "username must not be blank")
        public String getUsername() {
            return username;
        }

        @IntRange(min = 18, max = 120)
        public Integer getAge() {
            return age;
        }
    }

    public static final class Validator {
        public static List<String> validate(Object target) {
            Objects.requireNonNull(target, "target");
            List<String> errors = new ArrayList<>();

            for (Method method : target.getClass().getMethods()) {
                NotBlank notBlank = method.getAnnotation(NotBlank.class);
                IntRange range = method.getAnnotation(IntRange.class);

                if (notBlank == null && range == null) {
                    continue;
                }

                if (method.getParameterCount() != 0
                        || method.getReturnType() == void.class) {
                    throw new IllegalStateException(
                            "Constraint must annotate a zero-arg getter: "
                                    + method.getName());
                }

                if (notBlank != null
                        && method.getReturnType() != String.class) {
                    throw new IllegalStateException(
                            "@NotBlank requires String: " + method.getName());
                }

                if (range != null) {
                    Class<?> type = method.getReturnType();
                    if (type != int.class && type != Integer.class) {
                        throw new IllegalStateException(
                                "@IntRange requires int/Integer: "
                                        + method.getName());
                    }
                    if (range.min() > range.max()) {
                        throw new IllegalStateException(
                                "Invalid @IntRange on " + method.getName());
                    }
                }

                Object value;
                try {
                    value = method.invoke(target);
                } catch (IllegalAccessException e) {
                    throw new IllegalStateException(
                            "Cannot access getter " + method.getName(), e);
                } catch (InvocationTargetException e) {
                    throw new IllegalStateException(
                            "Getter failed: " + method.getName(), e.getCause());
                }

                if (notBlank != null
                        && (value == null || ((String) value).isBlank())) {
                    errors.add(method.getName() + ": "
                            + notBlank.message());
                }

                if (range != null) {
                    if (value == null) {
                        errors.add(method.getName() + ": "
                                + range.message());
                    } else {
                        int number = (Integer) value;
                        if (number < range.min() || number > range.max()) {
                            errors.add(method.getName() + ": "
                                    + range.message());
                        }
                    }
                }
            }

            Collections.sort(errors); // Thứ tự lỗi dễ dự đoán khi hiển thị.
            return List.copyOf(errors);
        }
    }

    public static void main(String[] args) {
        SignUpRequest invalid = new SignUpRequest("   ", 15);
        List<String> errors = Validator.validate(invalid);
        errors.forEach(System.out::println);

        SignUpRequest valid = new SignUpRequest("alice", 25);
        System.out.println("Valid: " + Validator.validate(valid).isEmpty());
    }
}
~~~

Kết quả của đối tượng không hợp lệ gồm hai dòng lỗi (đã sắp xếp):

~~~text
getAge: is outside the allowed range
getUsername: username must not be blank
Valid: true
~~~

**Những điều mã nguồn thực hiện:**

1. Hai annotation được định nghĩa với `RUNTIME` và `METHOD`; `IntRange` có thuộc tính bắt buộc `min`, `max` và một thông báo có giá trị mặc định.
2. `getMethods()` thu thập các phương thức **public** mà lớp cung cấp, bao gồm phương thức public được kế thừa. `getAnnotation(...)` kiểm tra metadata trên từng phương thức trả về.
3. Validator bỏ qua phương thức không có constraint và xác minh getter đúng dạng **không tham số, không trả void**.
4. Trước khi đọc giá trị, validator kiểm tra annotation có áp dụng đúng kiểu trả về và khoảng giá trị có hợp lệ không.
5. `Method.invoke(target)` gọi getter; một kết quả primitive `int` sẽ được Reflection đóng gói thành `Integer`.
6. Validator phân biệt lỗi dữ liệu với lỗi cấu hình hoặc lỗi gọi getter. Lỗi dữ liệu được đưa vào `List<String>`; lỗi cấu hình và lỗi Reflection được ném dưới dạng `IllegalStateException`.
7. Danh sách lỗi được sắp xếp và trả về ở dạng bất biến, để code phía gọi quyết định phản hồi cho client.

Phần code này minh họa một **lần kiểm tra một đối tượng có các getter công khai**, không phải thư viện validation đầy đủ. Các bước ánh xạ lỗi thành HTTP response, xử lý lồng nhiều tầng, collection, bản địa hóa thông báo và caching metadata là công việc bổ sung của ứng dụng hoặc một framework chuyên dụng.

## 6. Tìm annotation và gọi getter: các API Reflection cần nhớ

Các API chính ở ví dụ gồm:

| API | Tác dụng | Lưu ý |
| --- | --- | --- |
| `obj.getClass()` | Lấy `Class<?>` tương ứng với đối tượng | Chỉ dùng khi `obj` khác `null` |
| `Class.getMethods()` | Lấy các phương thức public, gồm public được kế thừa | Thứ tự trả về không được bảo đảm; có thể chứa method từ `Object` |
| `Class.getDeclaredMethods()` | Lấy phương thức khai báo trực tiếp bởi lớp, bất kể visibility | Không lấy các phương thức được kế thừa |
| `Method.getAnnotation(A.class)` | Lấy annotation thuộc kiểu `A` nếu có ở phương thức | Trả `null` nếu không hiện diện hoặc không có retention runtime |
| `Method.isAnnotationPresent(A.class)` | Kiểm tra có annotation kiểu `A` hay không | Tiện khi không cần đọc tham số annotation |
| `Method.invoke(target)` | Gọi phương thức thông qua Reflection | Có thể ném lỗi truy cập hoặc bọc exception của getter |
| `method.getParameterCount()`, `getReturnType()` | Kiểm tra hình dạng phương thức | Giúp tránh gọi một hàm không phải getter |

Trong ví dụ, validator dùng `getMethods()` vì annotation đặt trên getter `public`. Nếu chuyển sang `getDeclaredMethods()`, nó chỉ xem những phương thức lớp hiện tại trực tiếp khai báo; phải tự quyết định có đi qua các lớp cha hay không.

Khi cần đọc annotation trên trường, API sẽ là `Field.getAnnotation(...)` và `Field.get(object)`. Nhưng trường private không mặc nhiên được phép truy cập từ validator khác lớp. Trong Java hiện đại, dùng `setAccessible(true)` hoặc `trySetAccessible()` có giới hạn truy cập, đặc biệt dưới Java Platform Module System. Nên ưu tiên một hợp đồng Reflection rõ ràng hoặc thư viện validation đã xử lý các trường hợp này, thay vì cố vượt qua đóng gói của module.

## 7. Annotation trên lớp và phương thức kế thừa không hoàn toàn giống nhau

Đây là điểm dễ gây ngộ nhận khi thiết kế framework:

- `@Inherited` chỉ có ý nghĩa theo quy tắc Java cho **annotation trên khai báo class**, không khiến annotation của mọi method/field tự truyền xuống phương thức ghi đè.
- Khi `getMethods()` trả về một phương thức public **được kế thừa từ lớp cha** mà lớp con không ghi đè, Reflection có thể thấy annotation khai báo trên chính phương thức cha đó.
- Nếu lớp con **ghi đè getter** nhưng quên annotation, `Method` của phương thức ghi đè không tự có annotation từ phương thức cha. Validator minh họa ở đây có thể bỏ qua constraint đó.
- Với một interface, annotation đặt trên method interface cũng **không tự xuất hiện** trên method triển khai. Muốn dùng rule từ interface, validator phải chủ động đọc cấu trúc interface và hợp nhất metadata.

Ví dụ:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiredText {}

class ParentForm {
    @RequiredText
    public String getName() {
        return "parent";
    }
}

class ChildForm extends ParentForm {
    @Override
    public String getName() {
        return ""; // Không tự được gắn @RequiredText.
    }
}
~~~

Kết quả: `ChildForm.class.getMethod("getName").getAnnotation(RequiredText.class)` trả `null`, vì annotation không được sao chép sang phương thức override. Khi hệ thống cần thừa hưởng constraint từ superclass và interface, cần đặt ra **quy tắc hợp nhất cụ thể**, tính đến việc override/bridge method và hợp đồng của framework. Không nên giả định Reflection thuần tự hỗ trợ tất cả.

## 8. Phân biệt ba nhóm lỗi

Một validator dễ sử dụng cần nói rõ **lỗi dữ liệu** khác với **lỗi định nghĩa rule** hoặc **lỗi thực thi Reflection**.

| Nhóm | Ví dụ | Cách xử lý hợp lý |
| --- | --- | --- |
| Vi phạm dữ liệu đầu vào | Username chỉ có khoảng trắng, tuổi `15` | Tập hợp vi phạm, trả phản hồi phù hợp cho đầu vào không hợp lệ |
| Annotation hoặc getter bị cấu hình sai | `@NotBlank` trên `Integer`; `@IntRange(min=100, max=1)` | Báo lỗi cấu hình, sửa source; không đổ lỗi cho client |
| Lỗi đọc dữ liệu qua Reflection | Getter ném exception, không thể truy cập do module/visibility | Báo lỗi vận hành/lập trình hoặc xử lý theo hợp đồng ứng dụng |

Không nên gom cả ba thành thông báo `"invalid request"`, vì việc đó che lỗi mã nguồn và khiến vận hành khó xác định nguyên nhân. Trong ứng dụng web, thường nên kiểm tra cấu hình rule sớm lúc khởi động để tránh phát hiện lỗi annotation lần đầu khi nhận request.

Ví dụ dùng `List<String>` để dễ học; hệ thống thực thường cần lỗi có cấu trúc như `path`, `constraintCode`, `message` và đôi khi cả các tham số ràng buộc. Nhờ đó lớp API có thể trả mã lỗi nhất quán và nội dung hiển thị có thể được bản địa hóa mà không phân tích một chuỗi tự do.

## 9. Lời gọi validator phải nằm ở ranh giới tin cậy

Gắn annotation không tự động chặn dữ liệu sai:

~~~java
SignUpRequest request = new SignUpRequest("", 15);
// Annotation đã nằm trên các getter, nhưng vẫn chưa có bước kiểm tra.
List<String> violations =
        RuntimeAnnotationValidationDemo.Validator.validate(request);

if (!violations.isEmpty()) {
    throw new IllegalArgumentException("Invalid sign-up request: " + violations);
}

// Chỉ tiếp tục dùng request khi các quy tắc đã được kiểm tra.
~~~

Trong controller thực tế, không nên gộp mọi lỗi vào một `IllegalArgumentException` như ví dụ tối giản. Thay vào đó, bộ xử lý HTTP có thể chuyển lỗi dữ liệu thành một response có cấu trúc; các lỗi cấu hình hoặc Reflection được giữ riêng để điều tra.

Nên xác định điểm kiểm tra ở mỗi luồng vào dữ liệu: HTTP, message consumer, batch import hoặc lệnh gọi service từ bên ngoài module. Nếu một đường vào quên gọi validator, annotation trở thành tài liệu thụ động và không bảo vệ gì cả.

Một vấn đề nữa là **bất biến miền nghiệp vụ**. Dù DTO đã hợp lệ tại biên, một domain object vẫn cần tự bảo đảm các bất biến quan trọng qua constructor/factory hoặc phương thức nghiệp vụ. Validation metadata không thay thế được kiểm tra điều kiện gắn với trạng thái thay đổi, ví dụ số lượng đặt mua không vượt tồn kho tại thời điểm giao dịch.

## 10. Hạn chế của ví dụ và những trường hợp mở rộng

Bộ kiểm tra ở phần 5 cố ý giới hạn để dễ hiểu. Trước khi dùng cho dữ liệu phức tạp, cần giải quyết các vấn đề sau:

| Nhu cầu | Vấn đề nếu chỉ dùng ví dụ hiện tại | Hướng mở rộng |
| --- | --- | --- |
| Dữ liệu lồng nhau | Không tự đi vào object con | Tạo quy tắc đi sâu theo object graph, chống vòng lặp tham chiếu |
| Danh sách và map | Không kiểm tra từng phần tử | Định nghĩa rule cho phần tử/collection, đường dẫn như `addresses[2].city` |
| Validation nhiều trường | Không thể so sánh `startDate` với `endDate` | Constraint cấp class hoặc một rule phục vụ mô hình cụ thể |
| Nhóm kiểm tra theo ngữ cảnh | Đăng ký mới và cập nhật có yêu cầu khác | Validation groups hoặc các DTO/hợp đồng riêng |
| Constraint lặp và kết hợp | Một method chỉ có hai loại rule được code biết trước | Thiết kế registry/handler, hỗ trợ nhiều constraint có chủ đích |
| Kế thừa hoặc interface | Annotation của method override không tự được mang sang | Hợp nhất metadata từ cây kiểu theo chính sách cụ thể |
| Hiệu năng | Mỗi lần validate đều duyệt method và đọc annotation | Cache metadata chỉ đọc theo `Class<?>`, tránh gọi getter thừa |
| Getter có side effect | `Method.invoke` sẽ thực sự thực thi code của getter | Quy định getter không có tác dụng phụ và chỉ kiểm tra các kiểu dữ liệu được tin cậy |
| Truy cập private/module | Không phải mọi field/method đều có thể Reflection truy cập | Dùng accessor public hoặc cơ chế đã được module/framework hỗ trợ |
| Thông báo lỗi | `List<String>` khó máy xử lý, thiếu vị trí lỗi chuẩn | Dùng đối tượng `Violation` có path, code, params và message |

Với hệ thống đa luồng, cache descriptor của annotation cần được triển khai an toàn (ví dụ dữ liệu cấu hình bất biến và cấu trúc concurrent khi cần). Tuy nhiên, **không nên tự viết một framework nhiều tính năng chỉ để dùng vài annotation**; nên chọn thư viện validation đã được kiểm chứng nếu yêu cầu đã vượt phạm vi ví dụ.

## 11. Trong dự án thực: Jakarta Validation

Java hiện đại thường dùng **Jakarta Validation** (API `jakarta.validation`) cùng một implementation tương thích, chẳng hạn Hibernate Validator. Đây là thư viện/đặc tả bên ngoài JDK, không phải annotation tự động có sẵn chỉ vì đang chạy Java.

Ví dụ DTO có ràng buộc:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public final class RegistrationDto {
    @NotBlank
    private String username;

    @NotNull
    @Min(18)
    @Max(120)
    private Integer age;

    // Constructor, getters/setters hoặc binding phù hợp do ứng dụng cung cấp.
}
~~~

Khác với `@IntRange` tự định nghĩa ở phần 5, các constraint chuẩn `@Min` và `@Max` không tự bắt buộc thuộc tính khác `null`; `@NotNull` đảm nhiệm điều đó. `@NotBlank` được dùng cho nội dung chuỗi không trống theo quy tắc của Jakarta Validation.

Để kiểm tra bằng API chuẩn, ứng dụng cần dependency API và provider tương thích; luồng khái niệm là:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.util.Set;

// registrationDto là một RegistrationDto được tạo/binding trước đó.
try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();
    Set<ConstraintViolation<RegistrationDto>> violations =
            validator.validate(registrationDto);
    // Chuyển violations thành kết quả theo hợp đồng API của ứng dụng.
}
~~~

Thông thường, `ValidatorFactory` nên được khởi tạo và tái sử dụng theo vòng đời ứng dụng thay vì tạo mới cho mỗi request; ví dụ dùng `try` chỉ để minh họa giải phóng tài nguyên. Một framework web có thể tích hợp việc gọi validator ở ranh giới request qua cơ chế riêng, nhưng **cần kiểm tra cấu hình tích hợp thực tế**: khai báo annotation không bảo đảm một endpoint luôn được validate.

So với bộ kiểm tra nhỏ, Jakarta Validation hỗ trợ nhiều constraint, lồng object graph (chẳng hạn `@Valid`), constraint tùy chỉnh, groups và kết quả `ConstraintViolation` có cấu trúc. Việc chọn annotation chuẩn hoặc tự định nghĩa vẫn phải dựa trên hợp đồng đầu vào, không chỉ vì muốn giảm vài dòng `if`.

## 12. Bài tập mở rộng có đáp án định hướng

Giả sử một API tạo tài khoản có dữ liệu:

~~~java
public final class RegistrationInput {
    private final String username;
    private final Integer age;

    public RegistrationInput(String username, Integer age) {
        this.username = username;
        this.age = age;
    }

    @RuntimeAnnotationValidationDemo.NotBlank
    public String getUsername() {
        return username;
    }

    @RuntimeAnnotationValidationDemo.IntRange(min = 18, max = 120)
    public Integer getAge() {
        return age;
    }
}
~~~

Câu hỏi:

1. Vì sao trường `username = "   "` bị từ chối nhưng `username = "alice"` hợp lệ?
2. Trường `age = null` có bị từ chối không? Điều gì xảy ra nếu bỏ kiểm tra `null` trong thân validator?
3. Nếu đổi `@Retention(RUNTIME)` của `IntRange` thành `@Retention(CLASS)` thì validator có còn thấy constraint khi Reflection không?
4. Nếu đặt `@IntRange` trên getter trả `Long`, ứng dụng nên báo lỗi dữ liệu hay lỗi cấu hình?
5. Nếu lớp con override `getAge()` mà không khai báo lại annotation, validator hiện tại có tự đọc được annotation của phương thức cha không?
6. Nếu hệ thống cần kiểm tra danh sách địa chỉ bên trong đối tượng người dùng, cần thêm khả năng gì?

**Gợi ý đáp án:**

- `String.isBlank()` nhận diện chuỗi rỗng hoặc chỉ gồm ký tự trắng; dữ liệu có ký tự không trắng thì đạt điều kiện `@NotBlank` minh họa.
- `@IntRange` của bài này từ chối `null`. Nếu bỏ kiểm tra, việc unbox/cast có thể dẫn đến lỗi hoặc dữ liệu thiếu bị xử lý sai ý nghĩa.
- `RetentionPolicy.CLASS` không cung cấp annotation cho Reflection runtime thông thường, nên `getAnnotation` trả `null` và ràng buộc bị bỏ qua.
- `@IntRange` trong ví dụ chỉ chấp nhận `int` hoặc `Integer`; đặt lên `Long` là lỗi khai báo rule, nên báo lỗi cấu hình.
- Annotation ở method của lớp cha không tự được sao chép vào method override. Muốn áp dụng constraint kế thừa, framework phải có chiến lược tra cứu/hợp nhất.
- Cần duyệt object graph, quản lý đường dẫn trường, xử lý collection, tránh chu trình tham chiếu và xác định quy tắc validation ở đối tượng con.

## 13. Checklist thiết kế và vận hành

Khi xây dựng hoặc sử dụng một bộ kiểm tra dữ liệu dựa trên annotation:

1. **Xác định hợp đồng dữ liệu trước:** Bắt buộc hay tùy chọn, cho phép `null` không, miền hợp lệ và lỗi nào phải trả cho người dùng.
2. **Đảm bảo annotation đọc được tại runtime:** Dùng đúng `@Retention(RUNTIME)` và `@Target` tương ứng với cách Reflection tra cứu.
3. **Tách lỗi đầu vào khỏi lỗi cấu hình:** Một ràng buộc khai báo sai phải được phát hiện rõ, không bị biến thành lỗi client.
4. **Kiểm soát cách truy cập:** Chọn getter/field phù hợp, tránh phụ thuộc vào việc mở quyền truy cập private không được cho phép.
5. **Định nghĩa kế thừa và nested validation:** Không mặc định metadata của method override, interface hoặc object con sẽ được phát hiện tự động.
6. **Gọi validator ở đúng điểm:** Đảm bảo mọi luồng dữ liệu cần tin cậy đều thực hiện validation trước nghiệp vụ.
7. **Giữ thông báo có cấu trúc:** Trả về đường dẫn, mã rule và thông điệp có thể bản địa hóa; tránh để lộ dữ liệu nhạy cảm trong thông báo.
8. **Lựa chọn công cụ theo nhu cầu:** Học cơ chế bằng Reflection và annotation tự viết, nhưng dùng Jakarta Validation/provider thích hợp khi cần tính năng đầy đủ trong sản phẩm.
9. **Đo hiệu năng có mục tiêu:** Cache metadata nếu cần, nhưng không tối ưu phản xạ theo suy đoán; chú ý getter có thể có tác dụng phụ.
10. **Duy trì kiểm tra nghiệp vụ:** Validation DTO bảo vệ biên dữ liệu, còn domain model cần bảo vệ các bất biến của chính nó.

Annotation chỉ mô tả một quy tắc; **validator thực sự đọc, giải thích và thực thi quy tắc ấy**. Khi sử dụng `RUNTIME` retention, chọn đúng nơi gắn annotation, phân biệt lỗi dữ liệu với lỗi cấu hình và kiểm soát Reflection rõ ràng, ta có thể xây dựng một tầng kiểm tra minh bạch. Những nguyên tắc này tiếp tục áp dụng trong Java hiện đại, dù phần lớn dự án thực tế sẽ dùng một implementation Jakarta Validation đã được duy trì thay vì tự phát triển toàn bộ framework.
