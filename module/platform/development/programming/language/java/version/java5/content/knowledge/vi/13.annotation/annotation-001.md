# Annotation và vai trò của siêu dữ liệu trong chương trình

## 1. Annotation là gì?

**Annotation** là cách gắn **siêu dữ liệu** (*metadata*) có cấu trúc vào mã nguồn Java. Siêu dữ liệu mô tả một lớp, phương thức, trường, tham số hoặc vị trí sử dụng kiểu; nó cung cấp thông tin để **trình biên dịch, công cụ xây dựng, bộ xử lý annotation hoặc ứng dụng/framework** diễn giải theo một hợp đồng đã định.

Annotation được đưa vào Java 5, cùng thời kỳ với generics và nhiều cải tiến của ngôn ngữ. Cơ chế này vẫn là một nền tảng thiết thực trong Java hiện đại: kiểm tra ghi đè với `@Override`, đánh dấu API không nên tiếp tục sử dụng với `@Deprecated`, định nghĩa hợp đồng xử lý ở thời điểm biên dịch hoặc cấu hình hành vi cho các framework.

Ví dụ đầu tiên:

```java
class BaseService {
    String description() {
        return "base";
    }
}

class UserService extends BaseService {
    @Override
    String description() {
        return "user";
    }
}
```

`@Override` cho trình biên dịch biết tác giả **dự định ghi đè một phương thức**. Trình biên dịch sẽ báo lỗi nếu khai báo không thực sự ghi đè hoặc triển khai một phương thức hợp lệ trong kiểu cha/interface. Annotation này không phải một lời gọi phương thức và không tự thêm logic nghiệp vụ.

Kết thúc bài, bạn cần:

- Nêu được annotation lưu loại siêu dữ liệu nào và ai có thể tiêu thụ thông tin đó.
- Phân biệt annotation, comment, modifier và mã thực thi.
- Đọc và viết cú pháp annotation cơ bản, bao gồm phần tử bắt buộc và giá trị mặc định.
- Hiểu vai trò của `@Retention` và `@Target` đối với khả năng sử dụng và đọc annotation.
- Tạo một annotation đơn giản và dùng reflection đọc nó lúc chạy.
- Đánh giá khi nào annotation mang lại giá trị và những giới hạn cần lưu ý.

## 2. Siêu dữ liệu đóng vai trò gì trong một chương trình?

Siêu dữ liệu có thể được sử dụng ở **những thời điểm khác nhau** trong vòng đời phần mềm:

| Nơi sử dụng | Siêu dữ liệu giúp làm gì? | Ví dụ |
| --- | --- | --- |
| Trình biên dịch | Kiểm tra một chủ đích hoặc đưa ra cảnh báo | `@Override`, `@Deprecated`, `@SuppressWarnings` |
| Bộ xử lý annotation khi biên dịch | Phân tích khai báo, xác minh quy ước, tạo mã nguồn/tài nguyên khi được cấu hình | Tạo mã cho mapper, đăng ký thành phần hoặc hợp đồng kiểu |
| Công cụ phân tích, tài liệu | Đọc dấu hiệu mô tả API, chính sách hoặc ý nghĩa của khai báo | `@Documented` với annotation tùy chỉnh |
| Ứng dụng/framework lúc chạy | Dùng reflection để tìm cấu hình và quyết định xử lý | Ánh xạ endpoint, đăng ký tác vụ, kiểm tra điều kiện dữ liệu |

Luồng khái niệm:

```mermaid
flowchart LR
    A[Mã nguồn có annotation] --> B[Trình biên dịch Java]
    B --> C[Kiểm tra và bộ xử lý được cấu hình]
    B --> D[Class file]
    D --> E[Reflection hoặc framework lúc chạy]
    D --> F[Công cụ đọc bytecode]
```

Đây là sơ đồ **khả năng sử dụng**, không có nghĩa mọi annotation đều được xử lý qua tất cả các bước. Việc còn hiện diện trong class file và có thể đọc bằng reflection phụ thuộc `@Retention`; việc có một hành vi cụ thể phụ thuộc vào **thành phần hiểu annotation đó**.

Điểm cần nhớ: **gắn annotation không tự chạy một tính năng**. Nếu định nghĩa `@AuditEvent` trên phương thức nhưng không có code hoặc framework đọc và thực thi quy tắc tương ứng, chương trình sẽ không tự ghi nhật ký kiểm toán. Annotation chỉ là dữ liệu mô tả.

## 3. Annotation khác comment, modifier và interface như thế nào?

```java
// TODO: xem lại chính sách cache
@Deprecated(since = "2.0")
public String oldApi() {
    return "old";
}
```

| Thành phần | Vai trò | Hệ quả |
| --- | --- | --- |
| Comment `// ...` hoặc `/* ... */` | Chú thích cho người đọc và công cụ xử lý nguồn | Không tự trở thành metadata của class file |
| Modifier `public`, `final`, `static` | Từ khóa có ngữ nghĩa được ngôn ngữ và JVM quy định | Ảnh hưởng trực tiếp đến truy cập, ghi đè, liên kết... |
| Annotation `@Deprecated` | Metadata có kiểu, được các thành phần hỗ trợ nhận biết | Có thể sinh cảnh báo hoặc được công cụ đọc theo quy tắc riêng |
| Interface | Hợp đồng kiểu mà lớp triển khai | Tham gia kiểm tra kiểu và đa hình |

Annotation không thay thế việc thiết kế kiểu, ràng buộc nghiệp vụ hoặc kiểm tra dữ liệu đầu vào. Ví dụ, một annotation `@Required` tùy chỉnh **không tự ngăn giá trị `null`**; cần có bộ kiểm tra thực sự để áp dụng ý nghĩa ấy.

## 4. Cú pháp sử dụng annotation trong Java

Một annotation được sử dụng bằng cú pháp `@TênAnnotation` trước vị trí được phép. Nó có thể không có phần tử, có một phần tử, hoặc có nhiều phần tử.

### 4.1. Marker annotation

Marker annotation không khai báo phần tử dữ liệu. Ví dụ annotation chuẩn:

```java
class OrderService {
    @Override
    public String toString() {
        return "OrderService";
    }
}
```

`@Override` là một annotation không cần truyền đối số. Bạn cũng có thể khai báo marker annotation riêng khi chỉ cần một dấu hiệu có/không:

```java
@interface InternalOnly {
}

@InternalOnly
class InternalCalculator {
}
```

`InternalOnly` trong ví dụ chỉ là dấu hiệu được khai báo. Vì chưa có bộ xử lý, nó **không tự chặn** việc truy cập lớp.

### 4.2. Annotation có phần tử và giá trị mặc định

Trong định nghĩa annotation, phần tử được khai báo giống phương thức không tham số. Giá trị của nó có thể được đặt bằng `default`:

```java
@interface ApiInfo {
    String owner();
    int version() default 1;
    String[] tags() default {};
}

@ApiInfo(owner = "team-orders", tags = {"billing", "core"})
class PaymentEndpoint {
}
```

Trong ví dụ:

- `owner()` là phần tử **bắt buộc**; nếu thiếu tại nơi sử dụng, trình biên dịch báo lỗi.
- `version()` có giá trị mặc định `1`; nơi sử dụng có thể ghi `version = 2` để thay đổi.
- `tags()` là mảng chuỗi; có thể truyền danh sách phần tử trong dấu `{ }`.
- Các giá trị của phần tử annotation phải là **hằng số hợp lệ tại thời điểm biên dịch** hoặc các dạng đặc biệt được ngôn ngữ cho phép; không thể gọi hàm bất kỳ để tạo giá trị động tại nơi khai báo.

### 4.3. Phần tử có tên `value`

Khi annotation có phần tử tên `value` và chỉ gán phần tử đó, Java cho phép bỏ `value =`:

```java
@interface Topic {
    String value();
}

@Topic("payments")         // viết ngắn gọn
class PaymentService {
}

@Topic(value = "shipping")  // tương đương
class ShippingService {
}
```

Với annotation có nhiều phần tử, dùng cú pháp rõ tên thường dễ đọc hơn.

### 4.4. Kiểu nào được phép làm phần tử annotation?

Các kiểu trả về hợp lệ của phần tử gồm:

- Kiểu nguyên thủy như `boolean`, `int`, `long`.
- `String`.
- `Class` hoặc dạng tham số hóa được cho phép, ví dụ `Class<?>`.
- Một kiểu `enum`.
- Một kiểu annotation khác.
- Mảng **một chiều** của các kiểu hợp lệ nêu trên.

Ví dụ:

```java
enum Severity { INFO, WARNING, ERROR }

@interface Signal {
    Severity level();
    Class<?> handledBy();
    String[] categories() default {};
}
```

Không được khai báo phần tử trả về `List<String>`, `Map<String, Object>` hoặc một đối tượng tùy ý. `null` cũng không phải giá trị phần tử annotation hợp lệ. Điều này giúp siêu dữ liệu có cấu trúc rõ ràng và có thể lưu trong class file theo quy tắc của Java.

## 5. `@Retention`: annotation tồn tại đến giai đoạn nào?

Một annotation tùy chỉnh được khai báo bằng `@interface`. **Meta-annotation** là annotation đặt lên định nghĩa của annotation khác. `@Retention` xác định annotation tồn tại đến đâu.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RuntimeMarker {
}
```

| `RetentionPolicy` | Tồn tại trong mã nguồn | Có trong class file | Đọc bằng Java reflection lúc chạy |
| --- | --- | --- | --- |
| `SOURCE` | Có | Không | Không |
| `CLASS` | Có | Có | Không |
| `RUNTIME` | Có | Có | Có |

**Mặc định là `RetentionPolicy.CLASS`** nếu không ghi `@Retention`. Do đó, việc khai báo `@interface X {}` rồi dùng `getAnnotation(X.class)` lúc chạy sẽ không đem lại kết quả như mong đợi: annotation loại này không được giữ lại cho reflection.

Ví dụ về mục đích:

- `SOURCE` phù hợp với thông tin chỉ cần trong quá trình biên dịch hoặc phân tích mã nguồn.
- `CLASS` phù hợp với công cụ đọc class file nhưng không cần đưa annotation cho Java reflection.
- `RUNTIME` dành cho trường hợp chương trình/framework chủ động xem metadata tại thời gian chạy.

**Chọn mức giữ lại tối thiểu đáp ứng nhu cầu.** Không cần đặt tất cả annotation thành `RUNTIME`; metadata runtime chỉ hữu ích khi có thành phần cần đọc nó.

## 6. `@Target`: annotation được gắn ở đâu?

`@Target` hạn chế các vị trí có thể sử dụng annotation, giúp trình biên dịch phát hiện dùng sai ngữ cảnh:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface ReviewedMethod {
}

class ReportService {
    @ReviewedMethod
    void generate() {
    }
}
```

Nếu đặt `@ReviewedMethod` trực tiếp lên một trường, trình biên dịch sẽ từ chối vì annotation chỉ dành cho phương thức.

Các vị trí thường gặp:

| `ElementType` | Ý nghĩa |
| --- | --- |
| `TYPE` | Khai báo lớp, interface, enum, annotation |
| `METHOD` | Khai báo phương thức |
| `FIELD` | Khai báo trường hoặc hằng enum |
| `PARAMETER` | Tham số của phương thức hoặc constructor |
| `CONSTRUCTOR` | Khai báo constructor |
| `ANNOTATION_TYPE` | Khai báo kiểu annotation |
| `PACKAGE` | Khai báo package |
| `TYPE_USE` | Vị trí dùng một kiểu, gồm cả tham số kiểu generic (từ Java 8) |
| `TYPE_PARAMETER` | Khai báo tham số kiểu (từ Java 8) |
| `MODULE`, `RECORD_COMPONENT` | Các vị trí bổ sung trong các phiên bản Java mới hơn |

Có thể cho phép nhiều vị trí:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@interface StableContract {
}
```

`@Target` chỉ giới hạn vị trí hợp lệ; nó **không tự tạo hành vi** tại vị trí được gắn. Ví dụ annotation trên tham số không tự xác thực giá trị của tham số.

## 7. Ví dụ chạy được: định nghĩa annotation và đọc bằng reflection

Hãy tạo tệp `AnnotationMetadataDemo.java`. Ví dụ minh họa một nhãn metadata về sự kiện nghiệp vụ; chương trình đọc nhãn bằng reflection và in thông tin.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AuditEvent {
    String action();
    int version() default 1;
    String[] tags() default {};
}

class PaymentService {
    @AuditEvent(
        action = "payment.refund",
        version = 2,
        tags = {"payments", "audit"}
    )
    public void refund(String paymentId) {
        System.out.println("Processing refund for " + paymentId);
    }
}

public class AnnotationMetadataDemo {
    public static void main(String[] args)
            throws NoSuchMethodException {
        Method method = PaymentService.class
                .getDeclaredMethod("refund", String.class);

        AuditEvent event = method.getAnnotation(AuditEvent.class);
        if (event != null) {
            System.out.println(event.action());               // payment.refund
            System.out.println(event.version());              // 2
            System.out.println(Arrays.toString(event.tags())); // [payments, audit]
        }
    }
}
```

Giải thích theo đường đi của dữ liệu:

1. `@interface AuditEvent` khai báo **kiểu metadata** với các phần tử `action`, `version` và `tags`.
2. `@Target(ElementType.METHOD)` giới hạn annotation chỉ gắn lên khai báo phương thức.
3. `@Retention(RetentionPolicy.RUNTIME)` cho phép reflection đọc metadata tại thời gian chạy.
4. `@AuditEvent(...)` trên `refund` **khai báo dữ liệu** về phương thức; không tự thực hiện kiểm toán.
5. `getDeclaredMethod("refund", String.class)` lấy đối tượng phản chiếu của phương thức có đúng tên và danh sách tham số.
6. `getAnnotation(AuditEvent.class)` trả về annotation tương ứng, hoặc `null` nếu không có metadata loại này trên phương thức.

Phần `main` chỉ **đọc và in metadata**; nó không gọi `PaymentService.refund` và không tự ghi một sự kiện kiểm toán thật. Trong một ứng dụng, framework hoặc thành phần xử lý cần chủ động đọc annotation rồi chạy logic có liên quan.

Nếu đổi retention thành `SOURCE` hoặc `CLASS`, lời gọi `getAnnotation` tại runtime không còn đọc được `AuditEvent` này. Đó là nguyên nhân thường gặp khi reflection trả về `null` dù nhìn mã nguồn vẫn thấy annotation.

## 8. Annotation có thể điều khiển framework như thế nào?

Khi một framework hỗ trợ annotation, nó thường xây dựng một **quy ước xử lý**: lớp hoặc phương thức nào mang annotation nào thì được đưa vào một danh sách, đăng ký một thành phần hoặc kiểm tra một quy tắc.

Ví dụ khái niệm trong ứng dụng web:

```java
// Cú pháp minh họa cho một framework có hỗ trợ tương ứng:
// @GetMapping("/orders/{id}")
// public OrderDto getOrder(@PathVariable String id) { ... }
```

Nếu framework hỗ trợ `@GetMapping` và `@PathVariable`, nó sẽ đọc metadata, xác định đường dẫn và liên kết tham số khi có yêu cầu. Java không có bộ máy web routing tự động chỉ vì xuất hiện ký hiệu `@...`. Hành vi đến từ **mã của framework được cấu hình**.

Các trường hợp hiện đại thường gặp:

| Bài toán | Metadata mô tả | Thành phần thực thi |
| --- | --- | --- |
| HTTP routing | Đường dẫn, phương thức HTTP, ràng buộc tham số | Web framework |
| Validation | Ràng buộc như không rỗng, độ dài, phạm vi giá trị | Validation engine được gọi đúng cách |
| Dependency injection | Điểm khai báo thành phần hoặc nơi cần cung cấp phụ thuộc | DI container |
| Serialization | Tên trường, quy tắc ánh xạ, cấu hình chuyển đổi | Serializer/deserializer |
| Kiểm thử | Đánh dấu phương thức kiểm thử và cấu hình thực thi | Test runner |
| Sinh mã lúc biên dịch | Ý định tạo lớp, bộ chuyển đổi hoặc mã phụ trợ | Annotation processor được cấu hình |

Khi thiết kế một API có annotation, cần mô tả rõ **ai đọc nó**, **đọc khi nào**, **không tìm thấy thì xử lý ra sao** và **tác dụng cụ thể**. Đừng coi sự hiện diện của annotation là bằng chứng rằng một ràng buộc bảo mật hoặc kiểm tra dữ liệu đã được áp dụng.

## 9. Một số annotation chuẩn vẫn rất hữu ích

### 9.1. `@Override`: trình biên dịch xác nhận ý định

```java
class User {
    @Override
    public String toString() {
        return "User";
    }
}
```

Annotation này giúp phát hiện lỗi đổi tên, sai tham số hoặc thay đổi hợp đồng kế thừa. Nó có retention `SOURCE`, vì thế không cần đọc bằng reflection tại runtime.

### 9.2. `@Deprecated`: truyền tín hiệu về vòng đời API

```java
class Prices {
    @Deprecated(since = "2.0", forRemoval = false)
    static int oldAmount() {
        return 100;
    }

    static int currentAmount() {
        return 100;
    }
}
```

`@Deprecated` khuyến cáo người gọi chuyển sang API mới. Từ Java 9, annotation có các phần tử `since` và `forRemoval`. `forRemoval = true` biểu thị dự kiến có thể loại bỏ trong tương lai; điều đó **không có nghĩa API bị xóa ngay lập tức**. Khi khai báo API deprecated, nên dùng thêm Javadoc `@deprecated` để chỉ cách thay thế.

### 9.3. `@SuppressWarnings`: giới hạn cảnh báo được bỏ qua

```java
@SuppressWarnings("unchecked")
static <T> T castTrustedValue(Object value) {
    return (T) value;
}
```

Ví dụ cho thấy cú pháp, **không khuyến nghị** ép kiểu tùy ý: compiler không xác minh được `(T) value` an toàn sau type erasure. Chỉ dùng suppression khi đã kiểm tra điều kiện an toàn của đoạn mã cụ thể. Không dùng để che lỗi logic hoặc bỏ qua cảnh báo cho toàn bộ dự án.

### 9.4. `@FunctionalInterface`: kiểm tra hợp đồng của interface

```java
@FunctionalInterface
interface Converter {
    String convert(int value);
}

Converter numberToText = value -> Integer.toString(value);
```

`@FunctionalInterface` (Java 8) yêu cầu interface có đúng một phương thức trừu tượng theo quy tắc *functional interface*, giúp trình biên dịch phát hiện thay đổi phá vỡ hợp đồng này. Cơ chế này liên quan trực tiếp tới lambda và method reference trong Java hiện đại.

## 10. Các meta-annotation khác cần biết

Ngoài `@Retention` và `@Target`, Java còn có các meta-annotation quan trọng:

| Meta-annotation | Vai trò |
| --- | --- |
| `@Documented` | Chỉ thị rằng nơi sử dụng annotation được đưa vào tài liệu API do công cụ như Javadoc tạo ra |
| `@Inherited` | Với annotation trên **lớp**, cho phép cơ chế tra cứu annotation ở lớp con kế thừa metadata từ lớp cha nếu lớp con không khai báo trực tiếp |
| `@Repeatable` | Cho phép dùng cùng một kiểu annotation nhiều lần trên cùng một vị trí theo hợp đồng của container annotation (từ Java 8) |

### 10.1. Giới hạn của `@Inherited`

`@Inherited` **không** có nghĩa annotation trên phương thức được tự sao chép xuống phương thức ghi đè, cũng không làm lớp triển khai tự kế thừa annotation từ interface.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceCategory {
    String value();
}

@ServiceCategory("billing")
class BasePaymentService {
}

class OnlinePaymentService extends BasePaymentService {
}

class MetadataInspection {
    static void inspect() {
        // Có thể tìm annotation được thừa hưởng từ lớp cha.
        ServiceCategory meta =
                OnlinePaymentService.class.getAnnotation(ServiceCategory.class);
        System.out.println(meta.value()); // billing
    }
}
```

Với reflection, `getDeclaredAnnotation` chỉ tìm annotation khai báo **trực tiếp** trên phần tử đang xét; `getAnnotation` có thể nhận annotation kế thừa trên lớp theo quy tắc `@Inherited`. Chỉ áp dụng kế thừa theo hệ phân cấp lớp, không suy rộng sang mọi cấu trúc kiểu.

### 10.2. Annotation lặp lại

Từ Java 8, `@Repeatable` hỗ trợ gắn cùng một annotation nhiều lần:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Labels.class)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Labels {
    Label[] value();
}

@Label("internal")
@Label("payments")
class SettlementJob {
}

Label[] labels = SettlementJob.class.getAnnotationsByType(Label.class);
// labels.length == 2
```

`Labels` là annotation **container** chứa nhiều `Label`. Với annotation lặp lại, `getAnnotationsByType` phù hợp hơn `getAnnotation` khi cần lấy đầy đủ các nhãn cùng loại. Container phải đáp ứng các ràng buộc của Java về phần tử `value`, retention, target và các meta-annotation liên quan.

## 11. Nguyên tắc thiết kế annotation cho ứng dụng hiện đại

### 11.1. Đặt tên và phạm vi có ý nghĩa

Tên như `@AuditEvent`, `@PublicApi`, `@RequiresRole` mô tả mục đích rõ hơn một tên chung như `@Info`. Tuy nhiên, một annotation mang tên `@RequiresRole` chỉ là metadata cho đến khi một thành phần thực sự **kiểm tra quyền**; bản thân tên không tạo ra kiểm soát truy cập.

### 11.2. Giữ hợp đồng siêu dữ liệu ổn định

Annotation được dùng trong nhiều module có thể trở thành một phần của hợp đồng công khai. Thay đổi tên phần tử, xóa phần tử hoặc thêm phần tử bắt buộc mà không có `default` có thể làm mã sử dụng cũ không biên dịch hoặc gây vấn đề tương thích khi chạy. Xem xét phiên bản và tài liệu trước khi sửa một annotation đã công bố.

### 11.3. Chọn retention và target có chủ đích

Nếu chỉ cần phát hiện quy tắc trong biên dịch, `SOURCE` có thể đủ. Nếu reflection phải đọc thông tin, chọn `RUNTIME`. Giới hạn `@Target` giúp tránh annotation bị gắn sai nơi và khiến hợp đồng dễ hiểu.

### 11.4. Tách metadata khỏi nghiệp vụ

Một annotation dễ kiểm thử khi nó chỉ cung cấp dữ liệu cấu hình bất biến, còn logic xử lý nằm trong mã ứng dụng hoặc framework. Những quy tắc có nhiều phụ thuộc động như trạng thái người dùng, quyền theo phiên hoặc dữ liệu từ database vẫn cần bộ thực thi với đầu vào và xử lý lỗi rõ ràng.

### 11.5. Cân nhắc tính minh bạch

Khi thấy `@Something`, người đọc nên tìm được tài liệu cho biết nó được xử lý trong build hay runtime, xử lý theo thứ tự nào và làm gì nếu không có thành phần đọc metadata. Nếu một hành vi quan trọng khó lần theo dấu vết vì annotation được quét qua nhiều tầng, việc dùng lời gọi phương thức thông thường hoặc cấu hình tường minh có thể dễ bảo trì hơn.

## 12. Lỗi thường gặp và cách tự kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| Reflection trả `null` dù mã nguồn có annotation | Retention không phải `RUNTIME` hoặc xem sai phần tử | Kiểm tra `@Retention`, `getDeclaredMethod`, đúng kiểu annotation |
| Compiler báo annotation không được phép ở vị trí này | `@Target` không bao gồm vị trí đã sử dụng | Sửa target phù hợp hoặc đặt annotation đúng chỗ |
| Thiếu phần tử khi dùng annotation | Phần tử không có `default` | Cung cấp giá trị hợp lệ hoặc thiết kế mặc định nếu cần |
| Gắn annotation nhưng nghiệp vụ không thay đổi | Không có processor/framework đọc hoặc áp dụng metadata | Kiểm tra cấu hình, vòng đời quét và thành phần thực thi |
| Annotation trên interface không thấy khi hỏi lớp triển khai | `@Inherited` không áp dụng theo hướng interface → lớp | Tra cứu interface theo thiết kế công cụ, nếu cần |
| Tắt cảnh báo bằng suppression nhưng lỗi runtime vẫn xảy ra | Suppression chỉ ảnh hưởng cảnh báo biên dịch | Xác minh dữ liệu, kiểu và chứng minh phép chuyển đổi an toàn |

### Bài 1: Chọn retention

Một ứng dụng dùng reflection để tìm phương thức có `@AuditEvent` lúc chạy. Nếu định nghĩa annotation không khai báo `@Retention`, điều gì sẽ xảy ra?

**Đáp án:** Mặc định retention là `CLASS`; metadata không được cung cấp cho Java reflection lúc chạy. Cần `@Retention(RetentionPolicy.RUNTIME)` để `getAnnotation` đọc được.

### Bài 2: Phát hiện lỗi khai báo

```java
@interface HandlerInfo {
    String action();
    int priority() default 1;
}

// @HandlerInfo(priority = 3)
// class PaymentHandler {}
```

**Đáp án:** Thiếu phần tử bắt buộc `action`. Phải khai báo ví dụ `@HandlerInfo(action = "payment", priority = 3)`. Phần tử `priority` có mặc định nên có thể bỏ.

### Bài 3: Dự đoán hiệu lực

```java
@interface RequiresApproval {
}

@RequiresApproval
class TransferService {
    void transfer() {
        System.out.println("transfer");
    }
}
```

Nếu một ứng dụng chỉ tạo `new TransferService()` và gọi `transfer()`, có tự xuất hiện bước phê duyệt không?

**Đáp án:** Không. Annotation ở đây chỉ là metadata; chương trình chưa có mã hoặc framework xử lý yêu cầu phê duyệt. Hơn nữa, nếu muốn đọc bằng reflection thì phải thiết lập retention phù hợp.

### Bài 4: Đề xuất thiết kế

Một nhóm muốn công cụ biên dịch đánh dấu những phương thức không được dùng trực tiếp bên ngoài module. Nhóm cần metadata trong class file để framework chạy lúc runtime không?

**Đáp án gợi ý:** Nếu mục tiêu thực sự chỉ là kiểm tra tại build/compile time, có thể chọn retention `SOURCE`, target `METHOD` và phát triển hoặc cấu hình một bộ kiểm tra phù hợp. Nếu cần ngăn truy cập ở runtime, phải có cơ chế thực thi thực sự; annotation đơn lẻ không thay thế được access control.

## 13. Tài liệu đối chiếu

- [Java Language Specification — `9.7 Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): cú pháp, vị trí sử dụng và quy tắc annotation.
- [Java Language Specification — `9.6 Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): phần tử, giá trị mặc định và hợp đồng định nghĩa annotation.
- [Java SE 25 API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html) và [RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): thời gian tồn tại của metadata.
- [Java SE 25 API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html) và [ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): vị trí khai báo hợp lệ.
- [Java SE 25 API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): truy cập annotation bằng reflection.
- [Java SE 25 API — Deprecated](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): ngữ nghĩa `since` và `forRemoval`.

**Ghi nhớ:** Annotation là siêu dữ liệu có cấu trúc và có kiểu, được gắn vào mã để trình biên dịch hoặc các công cụ/phần mềm có hỗ trợ diễn giải. Cần nhìn đồng thời **nội dung annotation**, **retention**, **target** và **thành phần xử lý** để hiểu nó thực sự tạo tác động gì trong chương trình Java.
