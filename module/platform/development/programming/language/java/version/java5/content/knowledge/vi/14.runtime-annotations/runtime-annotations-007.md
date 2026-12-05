# Các lỗi khi kiểu annotation hoặc giá trị tham chiếu không còn phù hợp

## 1. Vì sao annotation hợp lệ lúc biên dịch vẫn có thể lỗi lúc chạy?

Annotation là metadata gắn với khai báo Java: lớp, phương thức, trường, tham số hoặc thành phần khác. Từ Java 5, annotation có thể được giữ trong class file và đọc bằng **reflection** ở runtime, giúp framework cấu hình xử lý mà không cần hard-code từng lớp.

Ví dụ, thư viện xử lý tác vụ đánh dấu các lớp bằng annotation:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface TaskPolicy {
    int timeoutSeconds() default 30;
}
```

Ứng dụng biên dịch lớp tác vụ:

```java
@TaskPolicy(timeoutSeconds = 60)
public class BillingTask {
}
```

Một thành phần runtime đọc cấu hình:

```java
TaskPolicy policy = BillingTask.class.getAnnotation(TaskPolicy.class);
if (policy != null) {
    System.out.println(policy.timeoutSeconds()); // 60 nếu các binary tương thích
}
```

Nếu **lớp tác vụ được biên dịch với phiên bản thư viện A** nhưng khi chạy lại nạp **định nghĩa annotation hoặc kiểu mà annotation tham chiếu từ phiên bản B**, metadata có thể không còn phù hợp. Chẳng hạn:

- Một hằng số enum từng tồn tại đã bị xóa hoặc đổi tên.
- Class được lưu trong phần tử annotation đã biến mất khỏi classpath/module path.
- Kiểu trả về của một phần tử annotation bị đổi từ `int` sang `String`.
- Một phần tử bắt buộc được thêm vào annotation nhưng các class cũ chưa khai báo phần tử đó.
- Dữ liệu annotation hoặc container của annotation lặp lại không còn đúng định dạng mà reflection mong đợi.

**Kết quả:** mã nguồn các thành phần có thể từng biên dịch bình thường, nhưng chương trình lỗi khi đọc metadata ở runtime. Đây là nhóm rủi ro tương thích binary rất đáng chú ý trong ứng dụng Java hiện đại, nhất là khi cập nhật dependency, dùng plugin hoặc triển khai nhiều phiên bản dịch vụ.

Bài này làm rõ **lỗi gì xuất hiện, điều kiện nào dẫn đến lỗi, cách phát hiện sớm và cách thiết kế annotation có khả năng tiến hóa an toàn**. Các cơ chế cốt lõi có từ Java 5; phần annotation lặp lại từ Java 8 được dùng vì vẫn phổ biến hiện nay.

## 2. Cơ chế đọc runtime annotation: từ class file đến giá trị

Để reflection đọc được annotation theo cách thông thường, kiểu annotation cần có retention `RUNTIME`:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ComponentRole {
    String value();
}
```

Các bước diễn ra về mặt khái niệm:

```mermaid
flowchart TD
    A["Biên dịch class đã gắn annotation"] --> B["Lưu metadata vào .class"]
    B --> C["Chạy với classpath / module path hiện tại"]
    C --> D["Reflection: getAnnotation / getAnnotationsByType"]
    D --> E["Đọc từng phần tử: value(), type(), mode() ..."]
    E --> F{"Metadata còn khớp định nghĩa đang nạp?"}
    F -->|"Có"| G["Trả về giá trị"]
    F -->|"Không"| H["Exception hoặc lỗi định dạng phù hợp"]
```

Phải phân biệt **đối tượng annotation được trả về** và **giá trị từng phần tử** của annotation:

```java
TaskPolicy policy = BillingTask.class.getAnnotation(TaskPolicy.class);
int timeout = policy.timeoutSeconds();
```

Lời gọi thứ nhất truy xuất annotation; lời gọi thứ hai yêu cầu giải mã giá trị `timeoutSeconds`. Một số lỗi liên quan đến giá trị không hợp lệ có thể xuất hiện **khi truy cập phần tử**; một số lỗi metadata sai định dạng có thể xuất hiện **ngay trong bước quét/đọc annotation**. Không nên giả định mọi lỗi đều xảy ra ở đúng một dòng trên mọi phiên bản JVM và mọi API.

`@Retention(CLASS)` là giá trị mặc định nếu không khai báo retention; annotation có thể nằm trong class file nhưng **không khả dụng qua reflection thông thường**. `@Retention(SOURCE)` chỉ giữ cho giai đoạn nguồn. Không nhìn thấy annotation vì retention không phải lỗi tương thích phần tử giống các exception trong bảng tiếp theo.

## 3. Bảng nhận diện các lỗi quan trọng

| Trường hợp xảy ra | Kiểu lỗi thường gặp | Nguyên nhân kỹ thuật |
|---|---|---|
| Phần tử kiểu `Class<?>` tham chiếu đến lớp không thể tải trong JVM | `TypeNotPresentException` | Giá trị lớp trong metadata không giải được thành `Class` |
| Phần tử kiểu enum trỏ tới hằng số đã bị xóa/đổi tên | `EnumConstantNotPresentException` | Giá trị enum lưu trong metadata không còn tồn tại |
| Kiểu của phần tử annotation bị thay đổi không tương thích | `AnnotationTypeMismatchException` | Dữ liệu đã biên dịch không khớp kiểu phần tử hiện tại |
| Thêm phần tử bắt buộc mới nhưng annotation cũ chưa cung cấp giá trị | `IncompleteAnnotationException` | Thiếu phần tử và cũng không có `default` |
| Metadata annotation sai định dạng; container của repeatable annotation không hợp lệ | `AnnotationFormatError` | Parser hoặc API reflection phát hiện cấu trúc annotation không hợp lệ |
| Thay đổi/thiếu dependency khiến class cần cho quá trình nạp không tồn tại | Có thể là `ClassNotFoundException`, `NoClassDefFoundError` hoặc lỗi liên kết khác | Vấn đề nạp và liên kết lớp nói chung; cần phân biệt với lỗi phần tử annotation |

Bốn kiểu exception đầu tiên là các lỗi **unchecked** thường gặp khi truy cập phần tử annotation trong tình huống binary khác phiên bản. `AnnotationFormatError` kế thừa `Error`, thể hiện vấn đề bất thường ở cấu trúc metadata; cách xử lý vận hành của nó khác với lỗi cấu hình đầu vào thông thường.

Không nên dùng bảng này như cam kết rằng một thao tác bất kỳ luôn ném đúng một kiểu lỗi: kết quả phụ thuộc **nơi lỗi thực sự phát sinh**, khả năng tải kiểu và API đang gọi.

## 4. EnumConstantNotPresentException: hằng số enum không còn tồn tại

Một annotation có thể khai báo phần tử có kiểu enum. Mỗi giá trị enum trong annotation được mô tả bằng kiểu enum và **tên hằng số**, không phải bằng `ordinal()`.

### 4.1. Phiên bản thư viện ban đầu

Giả sử phiên bản 1 có enum:

```java
public enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

Và annotation:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Delivery {
    DeliveryMode mode();
}
```

Một class được biên dịch với phiên bản 1:

```java
@Delivery(mode = DeliveryMode.EXPRESS)
public class CheckoutHandler {
}
```

### 4.2. Phiên bản thư viện mới không còn EXPRESS

Phiên bản 2 thay đổi enum:

```java
public enum DeliveryMode {
    STANDARD,
    PRIORITY
}
```

Nếu giữ nguyên `CheckoutHandler.class` cũ nhưng khi chạy dùng `DeliveryMode` phiên bản 2, metadata vẫn tham chiếu tên `EXPRESS`. Khi runtime đọc:

```java
Delivery config = CheckoutHandler.class.getAnnotation(Delivery.class);

DeliveryMode mode = config.mode();
// Có thể ném EnumConstantNotPresentException:
// enum không còn hằng số EXPRESS.
```

`EnumConstantNotPresentException` cung cấp thông tin chẩn đoán:

```java
try {
    DeliveryMode mode = config.mode();
    System.out.println(mode);
} catch (EnumConstantNotPresentException ex) {
    System.err.println("Enum type: " + ex.enumType().getName());
    System.err.println("Missing constant: " + ex.constantName());
    throw ex;
}
```

**Cách khắc phục đúng:** khôi phục tương thích bằng cách giữ hằng số cũ khi còn người dùng, tái biên dịch toàn bộ các class phụ thuộc và/hoặc thực hiện migration theo hợp đồng. Tránh giả định đổi tên enum chỉ là refactor nội bộ khi enum đang xuất hiện trong annotation hoặc dữ liệu lưu trữ.

### 4.3. Phân biệt với valueOf

```java
DeliveryMode.valueOf("EXPRESS");
```

Nếu chỉ có enum phiên bản 2 thì `valueOf` ném `IllegalArgumentException`. Đó là lỗi tra tên enum thông thường. **Khi truy xuất giá trị enum bị thiếu từ metadata annotation đã biên dịch**, exception đặc thù là `EnumConstantNotPresentException`. Hai tình huống có nguyên nhân gần giống nhưng ngữ cảnh API khác nhau.

## 5. TypeNotPresentException: phần tử Class tham chiếu đến lớp không tải được

Một annotation thường mang thông tin về lớp triển khai, ví dụ strategy hoặc handler:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface UsesHandler {
    Class<?> value();
}
```

Khi biên dịch phiên bản 1:

```java
@UsesHandler(LegacyHandler.class)
public class EventSubscriber {
}
```

Ở phiên bản runtime sau, nếu `LegacyHandler` bị xóa, chuyển package hoặc không có trong module/class loader tương ứng, việc đọc `Class` từ annotation có thể thất bại:

```java
UsesHandler meta =
        EventSubscriber.class.getAnnotation(UsesHandler.class);

Class<?> handlerType = meta.value();
// Có thể ném TypeNotPresentException
// nếu LegacyHandler không thể được JVM truy cập.
```

Exception này có các thông tin hữu ích:

```java
try {
    Class<?> handlerType = meta.value();
    System.out.println(handlerType.getName());
} catch (TypeNotPresentException ex) {
    System.err.println("Unavailable type: " + ex.typeName());
    System.err.println("Underlying cause: " + ex.getCause());
    throw ex;
}
```

**Quan trọng:** giá trị annotation kiểu `Class<?>` là **mô tả class**, không phải đối tượng được tạo bởi `new`. Đọc `meta.value()` nhằm lấy đối tượng `Class`; việc tạo instance của handler là bước khác với các lỗi khác có thể xảy ra.

Những trường hợp tương tự có thể xuất hiện với phần tử `Class<?>[]` hoặc annotation lồng nhau chứa phần tử kiểu class. Một class có thể “tồn tại” trong source code nhưng không khả dụng trong môi trường chạy vì packaging thiếu JAR, module không được resolve hoặc class loader không nhìn thấy type đó.

### 5.1. Không đánh đồng mọi lỗi thiếu class với TypeNotPresentException

`Class.forName("...")` có thể ném `ClassNotFoundException` khi tự nạp lớp theo tên. Khi JVM liên kết những class trực tiếp phụ thuộc vào lớp không tồn tại, có thể gặp `NoClassDefFoundError`. **`TypeNotPresentException` trong bài này gắn với việc đọc phần tử annotation kiểu class**; đừng dùng nó để giải thích tất cả các lỗi classpath.

Cần xem đầy đủ stack trace và tên lớp được nêu trong exception để phân biệt **thiếu một class trên toàn ứng dụng** với **giá trị class tham chiếu từ annotation không giải mã được**.

## 6. AnnotationTypeMismatchException: kiểu phần tử annotation thay đổi

Compiler ghi metadata theo **định nghĩa annotation tại thời điểm biên dịch class được gắn annotation**. Nếu định nghĩa đó đổi kiểu phần tử về sau, metadata cũ có thể trở nên sai kiểu.

### 6.1. Phiên bản 1: timeout có kiểu int

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RetryPolicy {
    int timeoutSeconds();
}

@RetryPolicy(timeoutSeconds = 20)
public class PaymentWorker {
}
```

Các câu lệnh `import` cho `Retention`, `Target`, `ElementType` và `RetentionPolicy` được lược trong đoạn ngắn này; dùng phần import đầy đủ như ở ví dụ mục 2 khi tạo tệp thực tế.

### 6.2. Phiên bản 2: thay đổi kiểu trả về thành String

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RetryPolicy {
    String timeoutSeconds();
}
```

Nếu giữ `PaymentWorker.class` biên dịch từ phiên bản 1 trong khi JVM nạp `RetryPolicy.class` của phiên bản 2, giá trị `20` được mã hóa như số nguyên nhưng phương thức `timeoutSeconds()` hiện có kiểu trả về `String`.

```java
RetryPolicy policy =
        PaymentWorker.class.getAnnotation(RetryPolicy.class);

String timeout = policy.timeoutSeconds();
// Có thể ném AnnotationTypeMismatchException.
```

Exception này chứa:

```java
try {
    System.out.println(policy.timeoutSeconds());
} catch (java.lang.annotation.AnnotationTypeMismatchException ex) {
    if (ex.element() != null) {
        System.err.println("Changed element: " + ex.element().getName());
    }
    System.err.println("Found old data type: " + ex.foundType());
    throw ex;
}
```

`foundType()` là chuỗi mô tả dữ liệu tìm thấy; **định dạng không được đặc tả cố định**, có thể bao gồm giá trị hoặc không. `element()` có thể không có trong một số tình huống; vì vậy không nên parse thông báo lỗi bằng cách cắt chuỗi.

**Biện pháp tốt hơn:** tránh thay đổi kiểu trả về của phần tử annotation đã phát hành. Nếu muốn thêm giá trị biểu diễn theo định dạng mới, tạo phần tử mới có tên khác và cho phần tử cũ tiếp tục hoạt động trong giai đoạn chuyển đổi; hoặc phát hành một annotation type mới với hợp đồng riêng.

## 7. IncompleteAnnotationException: thêm phần tử bắt buộc mà dữ liệu cũ không có

Annotation type có thể thêm phần tử mới. Nhưng điều gì xảy ra với những class đã biên dịch trước khi phần tử đó tồn tại?

### 7.1. Phiên bản ban đầu

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
}

@Feature(name = "payments")
public class PaymentFeature {
}
```

### 7.2. Phiên bản sau thêm owner bắt buộc

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    String owner(); // Không có giá trị mặc định
}
```

Nếu chạy `PaymentFeature.class` cũ với định nghĩa `Feature` mới, metadata của class cũ **không chứa phần tử `owner`**, trong khi định nghĩa mới đòi hỏi phần tử đó và không có default.

```java
Feature feature = PaymentFeature.class.getAnnotation(Feature.class);

System.out.println(feature.name());  // Có thể đọc "payments".
System.out.println(feature.owner()); // IncompleteAnnotationException
```

Đây là exception cho biết **annotation đang không có đủ thành phần theo hợp đồng hiện tại**:

```java
try {
    System.out.println(feature.owner());
} catch (java.lang.annotation.IncompleteAnnotationException ex) {
    System.err.println("Annotation: " + ex.annotationType().getName());
    System.err.println("Missing element: " + ex.elementName());
    throw ex;
}
```

### 7.3. Thêm default để duy trì tương thích

Nếu phần tử mới **có mặc định hợp lý**, các class đã biên dịch trước có thể dùng giá trị mặc định mà không cần bổ sung annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    String owner() default "unassigned";
}
```

Khi đọc class cũ, `feature.owner()` nhận `"unassigned"` do định nghĩa annotation type hiện tại cung cấp. Đây là lựa chọn thực dụng khi giá trị mặc định có ngữ nghĩa an toàn và chấp nhận được.

**Không lạm dụng default:** nếu `owner` là thông tin bắt buộc vì kiểm soát quyền hoặc compliance, giá trị mặc định tùy tiện có thể che giấu thiếu cấu hình. Khi đó, hãy quản lý migration và kiểm tra rõ ràng tại thời điểm khởi động; đừng hy sinh tính đúng đắn chỉ để tránh exception.

## 8. AnnotationFormatError: cấu trúc metadata không hợp lệ

`AnnotationFormatError` là `Error` được dùng khi parser đọc metadata annotation trong class file và phát hiện cấu trúc không hợp lệ.

Một trường hợp đáng nhớ với Java 8+ là **repeatable annotation**. Loại annotation lặp lại có một **container annotation**, thường sở hữu phần tử `value()` trả về mảng đúng kiểu annotation lặp lại.

Cặp khai báo hợp lệ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Tags.class)
@interface Tag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Tags {
    Tag[] value();
}

@Tag("billing")
@Tag("critical")
class PaymentOperation {
}
```

Đọc danh sách:

```java
Tag[] tags = PaymentOperation.class.getAnnotationsByType(Tag.class);

for (Tag tag : tags) {
    System.out.println(tag.value());
}
```

Nếu ở một trạng thái binary không tương thích, `@Repeatable` của `Tag` vẫn chỉ tới `Tags` nhưng container **không còn khai báo `value()` trả về `Tag[]`**, API đọc annotation có thể ném `AnnotationFormatError`.

Ví dụ **chỉ để minh họa ý tưởng sai**, không phải cặp source code có thể biên dịch chung:

```java
// Metadata Tag vẫn chỉ tới Tags.
// Nhưng bản binary Tags được nạp lại mang hợp đồng sai:

@interface Tags {
    String[] value(); // Không còn là Tag[].
}

// Nếu biên dịch các kiểu này cùng @Repeatable(Tags.class),
// compiler phải từ chối cấu trúc container sai.
```

Trong thực tế, lỗi có thể đến từ **trộn nhiều bản JAR**, sinh bytecode bằng công cụ khác, hoặc chuyển đổi metadata không hợp lệ. Không nên cố xử lý bằng cách “bỏ qua một annotation” rồi tiếp tục chạy khi metadata cấu hình quan trọng đã bị sai.

Phân biệt: `AnnotationFormatError` là lỗi cấu trúc đọc annotation, còn `AnnotationTypeMismatchException` là lỗi khi một phần tử cụ thể mang dữ liệu có kiểu không còn khớp. Việc xác định đúng nguyên nhân dựa trên **stack trace và cặp binary đã được tải**.

## 9. Khi annotation type không còn tồn tại thì sao?

Có hai tình huống dễ bị gộp chung:

**Tình huống A — Phần tử annotation trỏ đến một class đã biến mất.** Ví dụ `@UsesHandler(LegacyHandler.class)` ở mục 5: khi truy cập phần tử class-valued, `TypeNotPresentException` là lỗi tiêu biểu.

**Tình huống B — Chính định nghĩa annotation biến mất.** Ví dụ class file cũ còn ghi `@OldAudit`, nhưng khi chạy không có `OldAudit.class`. Khi đó còn tùy JVM, class loader và API quét đang sử dụng: một công cụ có thể không nhìn thấy annotation không thể tải, một công cụ khác có thể thất bại khi chủ động nạp lớp hoặc liên kết dependency.

Không nên khẳng định trường hợp B **luôn** gây `TypeNotPresentException`. Cần kiểm tra hệ thống đang dùng reflection chuẩn, bytecode scanner hay một annotation processor/framework khác; mỗi cơ chế có thể có chính sách đọc metadata và báo lỗi riêng.

Một số điều nên kiểm tra:

- Annotation type hiện có trong đúng phiên bản dependency không?
- Có nhiều bản cùng tên binary trên classpath hoặc module path không?
- Component đang chạy ở class loader nào? Plugin và ứng dụng chủ có chia sẻ cùng API annotation không?
- Tên package/class có bị đổi mà artifact cũ chưa được biên dịch lại không?
- Annotation có `@Retention(RUNTIME)` không? Việc đổi retention có thể khiến reflection không còn nhìn thấy annotation ngay cả khi class vẫn tải được.

Các vấn đề về loading/linking và annotation parsing có thể liên quan nhau, nhưng phải xử lý theo cơ chế thực tế thay vì dựa vào một exception duy nhất.

## 10. Thời điểm phát lỗi: getAnnotation có thể thành công, đọc member mới lỗi

Xét:

```java
Feature annotation = PaymentFeature.class.getAnnotation(Feature.class);

if (annotation != null) {
    String name = annotation.name();
    String owner = annotation.owner(); // Có thể lỗi với binary cũ.
}
```

`getAnnotation(...)` có thể tạo/trả về một đối tượng đại diện cho annotation trước khi tất cả phần tử đã được truy xuất. Lỗi thiếu phần tử hoặc kiểu không khớp thường được báo khi gọi phần tử tương ứng.

Tuy nhiên, đối với metadata sai định dạng hoặc trường hợp tải class bị lỗi, một API quét annotation có thể thất bại sớm hơn. Vì vậy, khi lập trình lớp cấu hình, nên **đọc và xác thực đầy đủ những phần tử cần dùng trong một bước xác thực cấu hình**, không trì hoãn tới request đầu tiên.

### 10.1. Các API có mục đích khác nhau

| API | Mục đích | Ghi nhớ khi chẩn đoán |
|---|---|---|
| `getAnnotation(A.class)` | Tìm một annotation kiểu `A` trên phần tử | Có thể trả `null`; giá trị member chưa chắc đã được truy cập |
| `getDeclaredAnnotation(A.class)` | Chỉ đọc annotation khai báo trực tiếp | Không tìm qua superclass theo `@Inherited` |
| `getAnnotations()` | Lấy các annotation hiện diện | Có thể kích hoạt phân tích metadata khi quét |
| `getAnnotationsByType(A.class)` | Lấy annotation kể cả trường hợp lặp lại | Cần quan tâm tới container của `@Repeatable` |
| `annotation.member()` | Đọc giá trị phần tử | Có thể phát sinh lỗi tương thích phần tử theo bảng ở mục 3 |

Việc hai API cho kết quả khác nhau **không đủ để kết luận class file hỏng**. Ví dụ `@Inherited` và `@Repeatable` vốn thay đổi cách annotation được tra cứu; cần tách vấn đề **không tìm thấy** khỏi vấn đề **tìm thấy nhưng không giải mã được**.

## 11. Đọc metadata an toàn ở ranh giới khởi động

Một thư viện tự viết dùng annotation nên có điểm tập trung để chuyển metadata thành cấu hình ứng dụng **đã kiểm tra**, thay vì để nhiều service tùy ý đọc annotation ở những thời điểm khác nhau.

Ví dụ một lớp sử dụng lại định nghĩa `TaskPolicy` từ mục 1:

```java
import java.lang.annotation.AnnotationTypeMismatchException;
import java.lang.annotation.IncompleteAnnotationException;

public final class PolicyReader {
    private PolicyReader() {
    }

    public static int timeoutSeconds(Class<?> taskType) {
        TaskPolicy annotation =
                taskType.getAnnotation(TaskPolicy.class);

        if (annotation == null) {
            throw new IllegalArgumentException(
                    "Missing @TaskPolicy on " + taskType.getName());
        }

        try {
            int timeout = annotation.timeoutSeconds();
            if (timeout <= 0) {
                throw new IllegalArgumentException(
                        "timeoutSeconds must be positive: "
                        + taskType.getName());
            }
            return timeout;
        } catch (AnnotationTypeMismatchException
                 | IncompleteAnnotationException
                 | EnumConstantNotPresentException
                 | TypeNotPresentException ex) {
            throw new IllegalStateException(
                    "Incompatible annotation metadata on "
                    + taskType.getName(), ex);
        }
    }
}
```

Các exception được liệt kê trong ví dụ là nhóm có thể xuất hiện khi mở rộng `TaskPolicy` sang phần tử khác; riêng `timeoutSeconds()` kiểu `int` trong ví dụ hiện tại thường liên quan trực tiếp nhất tới **type mismatch** hoặc **incomplete annotation**. Việc liệt kê các loại lỗi còn lại cho thấy nơi gom lỗi khi có thêm enum-valued hoặc class-valued elements; không có nghĩa lời gọi `int` có thể tự ném mọi kiểu đó.

Trong hệ thống sản xuất, nên đọc **tất cả các phần tử thực sự bắt buộc** trong pha startup, kiểm tra miền giá trị và log đủ tên class/annotation; sau đó chỉ dùng cấu hình đã chuẩn hóa. Không cần bắt mọi `RuntimeException` vì điều đó có thể che mất các bug khác của ứng dụng.

**`AnnotationFormatError` là `Error`**, vì vậy ví dụ trên cố ý không gom vào nhóm exception có thể phục hồi. Khi hệ thống đọc metadata quan trọng bị lỗi định dạng, giải pháp thường là sửa artifact/dependency và khởi động lại với bản build đúng, thay vì tiếp tục vận hành trong trạng thái không xác định.

## 12. Vì sao thay đổi annotation type là thay đổi hợp đồng công khai?

Annotation không chỉ là “chú thích trang trí”. Khi `Retention(RUNTIME)` và một thư viện đọc nó, các tên phần tử, kiểu phần tử, enum và class-valued references trở thành **hợp đồng giữa producer và consumer**.

Xét một vòng đời nâng cấp:

```mermaid
sequenceDiagram
    participant P as Producer (biên dịch class)
    participant B as Class file cũ
    participant R as Runtime mới
    participant A as Annotation reader

    P->>B: Ghi @Feature(name="payments")
    R->>R: Nạp Feature mới có owner() bắt buộc
    A->>B: getAnnotation(Feature.class)
    B-->>A: Metadata từ phiên bản cũ
    A->>B: feature.owner()
    B-->>A: IncompleteAnnotationException
```

Bất đồng phiên bản có thể xảy ra ngay trong **một ứng dụng** nếu dùng build cache sai, dependency resolution khác giữa compile/runtime, hoặc đóng gói bản JAR cũ cùng bản JAR mới.

Do đó cần phân biệt:

- **Source compatibility:** nếu biên dịch lại nguồn cũ với API mới, compiler có chấp nhận không?
- **Binary compatibility:** class file đã biên dịch có thể liên kết với API runtime mới không?
- **Behavioral compatibility:** chương trình có tiếp tục đọc metadata đúng nghĩa hay không?

Một thay đổi có thể không gây lỗi trong bước nạp class, nhưng lại gây lỗi **khi phần tử annotation được đọc**. Không thể kết luận hệ thống tương thích chỉ vì ứng dụng đã khởi động và nạp được lớp.

## 13. Các biện pháp thiết kế để tránh lỗi

### 13.1. Ưu tiên phát triển theo hướng bổ sung có default

Khi thêm phần tử mới vào một annotation đã phát hành:

```java
public @interface TaskPolicy {
    int timeoutSeconds() default 30;
    String owner() default "unassigned";
}
```

Nếu default có ý nghĩa hợp lệ, các lớp cũ không cần ghi tường minh `owner`. Điều này giảm nguy cơ `IncompleteAnnotationException` khi đọc class file cũ.

Nhưng nếu `owner` bắt buộc về bảo mật, đừng tạo default giả. Thay vào đó, yêu cầu cập nhật tất cả nơi áp dụng annotation, chạy kiểm thử trước khi rollout và kiểm tra cấu hình ngay khi khởi động.

### 13.2. Tránh đổi tên hằng số enum đang được tham chiếu

```java
enum Mode {
    BASIC,
    ADVANCED
}
```

Nếu `@Policy(mode = Mode.ADVANCED)` đã tồn tại trong class file cũ, việc thay `ADVANCED` thành `PREMIUM` mà không chuyển đổi artifact cũ có thể gây `EnumConstantNotPresentException`. Giữ hằng số cũ trong một giai đoạn tương thích hoặc phát hành schema annotation mới, nếu cần thay đổi ý nghĩa.

### 13.3. Giữ ổn định kiểu trả về phần tử

Đừng thay:

```java
int timeoutSeconds();
```

bằng:

```java
String timeoutSeconds();
```

trong cùng một annotation type đã được nhiều class sử dụng, trừ khi có kế hoạch nâng cấp và tái biên dịch đồng bộ. Nếu muốn thêm một dạng cấu hình mới, cân nhắc phần tử tên khác hoặc annotation type khác.

### 13.4. Cẩn thận với class-valued element

Một cấu hình như `@UsesHandler(HandlerV1.class)` tạo ra sự phụ thuộc binary tới lớp `HandlerV1`. Khi đổi tên/move lớp, hãy rà soát mọi class đã được gắn annotation và các module cần tải chúng.

Có thể thay cấu hình bằng tên logic ổn định (`String`) trong một số plugin system để giảm phụ thuộc trực tiếp vào class binary, nhưng khi làm vậy cần một registry đã kiểm tra và chính sách xử lý tên lạ. **Không đổi sang chuỗi chỉ để giấu lỗi thiếu class**, vì chuỗi làm mất kiểm tra kiểu khi biên dịch.

### 13.5. Giữ đồng bộ repeatable annotation và container

Với `@Repeatable(Container.class)`, `Container.value()` cần trả về mảng đúng kiểu repeatable annotation. Thay đổi type, retention hoặc target mà không cập nhật đồng bộ có thể dẫn đến lỗi biên dịch hoặc lỗi metadata khi trộn các binary.

### 13.6. Đóng gói và kiểm soát classpath

Trong CI/CD, nên kiểm tra dependency tree, phát hiện nhiều bản cùng thư viện, bảo đảm artifact compile/runtime được tạo từ cùng BOM hoặc lockfile phù hợp. Với plugin hoặc class loader tùy biến, xác định rõ API annotation phải được chia sẻ ở class loader nào.

## 14. Hướng dẫn chẩn đoán một sự cố thực tế

Giả sử dịch vụ báo:

```text
java.lang.EnumConstantNotPresentException:
    example.DeliveryMode.EXPRESS
```

Đừng lập tức thay `catch` để bỏ qua giá trị. Hãy xử lý theo thứ tự:

1. **Đọc exception và stack trace:** xác định kiểu annotation, phần tử đang được truy cập, tên enum/class bị thiếu hoặc kiểu dữ liệu không khớp.
2. **Xác định lớp chứa annotation:** lớp này đã biên dịch với dependency nào, ở thời điểm nào? Artifact class file có bị giữ từ bản build cũ không?
3. **Kiểm tra bản đang chạy:** runtime đã tải enum, annotation type và dependency từ artifact/JAR nào? Có bản trùng trong classpath không?
4. **So sánh hợp đồng:** giữa compile-time và runtime đã xóa hằng số, đổi kiểu trả về, thêm phần tử bắt buộc hay đổi container chưa?
5. **Sửa nguồn gốc:** đưa binary về phiên bản tương thích, bổ sung default hợp lệ hoặc xây dựng migration; sau đó build/redeploy đồng bộ.
6. **Ngăn tái phát:** có test tích hợp đọc metadata của **tất cả các lớp được hỗ trợ**, thay vì chỉ kiểm thử một lớp được biên dịch mới nhất.

### 14.1. Phân biệt nhanh bằng các thuộc tính của exception

Các phương thức chẩn đoán hữu ích:

```java
// enum missing:
ex.enumType();
ex.constantName();

// class-valued member missing:
typeEx.typeName();
typeEx.getCause();

// annotation type/value mismatch:
mismatchEx.element();
mismatchEx.foundType();

// missing required annotation member:
incompleteEx.annotationType();
incompleteEx.elementName();
```

Các tên biến chỉ minh họa phương thức trên **đúng kiểu exception**, không phải một khối Java độc lập có thể biên dịch. Với `foundType()`, không giả định định dạng chuỗi cố định. Khi ghi log, nên kèm tên class được quét, class loader hoặc module nếu môi trường có nhiều nguồn dependency.

## 15. Bài thực hành tình huống nâng cấp thư viện

**Bối cảnh:** Một thư viện `task-api` cung cấp annotation `@TaskConfig` được dùng trên các lớp tác vụ. Một ứng dụng lưu những class đã được biên dịch trước khi nâng cấp thư viện.

Phiên bản đầu tiên:

```java
enum Engine {
    STANDARD,
    FAST
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TaskConfig {
    Engine engine();
    int retries() default 1;
}

@TaskConfig(engine = Engine.FAST)
class DailyTask {
}
```

Hãy giải quyết các yêu cầu sau mà không trộn các định nghĩa annotation khác phiên bản vào cùng một lần biên dịch nguồn:

1. **Hằng số bị xóa:** Giả định `Engine.FAST` bị xóa khỏi binary runtime nhưng `DailyTask.class` cũ được giữ lại. Dự đoán exception khi truy cập `config.engine()` và đề xuất phương án nâng cấp.
2. **Thêm phần tử bắt buộc:** Giả định annotation mới có `String owner();` không default. Phân tích kết quả khi đọc `config.owner()` của class cũ.
3. **Thêm phần tử có default:** Đổi thành `String owner() default "unknown";`. Giải thích vì sao class cũ có thể truy xuất giá trị này và đánh giá default có hợp lệ với nghiệp vụ không.
4. **Đổi kiểu phần tử:** Thử thay `int retries()` bằng `String retries()` trong annotation type mới. Dự đoán lỗi khi đọc dữ liệu cũ.
5. **Class-valued element:** Bổ sung `Class<?> handler()` rồi gắn `LegacyHandler.class` trong bản ứng dụng được biên dịch. Khi runtime thiếu `LegacyHandler`, xác định lỗi có thể xuất hiện khi truy cập phần tử.
6. **Container sai hợp đồng:** Với `@Repeatable`, giải thích yêu cầu của `Container.value()` và nhóm lỗi khi container binary sai cấu trúc.
7. **Thiết kế kiểm thử:** Mô tả một integration test đọc **mọi phần tử** của annotation trên các class thực tế, bao gồm class file đã được biên dịch với phiên bản cũ, sử dụng đúng tập dependency runtime mới.

**Điều kiện đánh giá:** học viên chỉ ra đúng tình huống của `EnumConstantNotPresentException`, `TypeNotPresentException`, `AnnotationTypeMismatchException`, `IncompleteAnnotationException` và `AnnotationFormatError`; phân biệt lỗi giải mã annotation với lỗi nạp class thông thường; đưa ra cách sửa bằng **tương thích hợp đồng**, không che lỗi bằng `catch` vô điều kiện.

## 16. Ghi nhớ trọng tâm

- Annotation có retention `RUNTIME` chỉ an toàn khi **class đã được gắn annotation** và **định nghĩa annotation, enum, kiểu tham chiếu khi chạy** còn tương thích.
- `EnumConstantNotPresentException` thường gắn với **hằng số enum đã biến mất** khỏi định nghĩa runtime.
- `TypeNotPresentException` thường gắn với **phần tử kiểu `Class`** trỏ đến một type không có hoặc không truy cập được trong JVM.
- `AnnotationTypeMismatchException` phản ánh **giá trị metadata không khớp kiểu phần tử annotation hiện tại**.
- `IncompleteAnnotationException` phản ánh **phần tử bắt buộc còn thiếu và không có default**.
- `AnnotationFormatError` là **Error** cho cấu trúc metadata annotation không hợp lệ; với repeatable annotation, cần giữ container đúng hợp đồng.
- Lỗi có thể xuất hiện khi **đọc từng phần tử**, dù lấy được đối tượng annotation. Xác thực cấu hình sớm và kiểm tra binary trong pipeline triển khai.
- Khi phát triển API annotation, ưu tiên **mặc định có ý nghĩa**, giữ ổn định các tên/kiểu phần tử và không xóa hằng số enum hoặc class-valued dependencies khi người dùng còn class file cũ.

### Tài liệu tham khảo chuẩn

- [Java SE API — AnnotatedElement (ngữ nghĩa và lỗi khi đọc annotation)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java SE API — TypeNotPresentException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/TypeNotPresentException.html)
- [Java SE API — EnumConstantNotPresentException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/EnumConstantNotPresentException.html)
- [Java SE API — AnnotationTypeMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/AnnotationTypeMismatchException.html)
- [Java SE API — IncompleteAnnotationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/IncompleteAnnotationException.html)
- [Java SE API — AnnotationFormatError](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/AnnotationFormatError.html)
- [Java Language Specification — mục 9.6 về annotation interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6)
