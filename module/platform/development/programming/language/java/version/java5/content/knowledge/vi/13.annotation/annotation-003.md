# Annotation đánh dấu, một phần tử và nhiều phần tử trong Java

## 1. Annotation dùng để làm gì?

**Annotation** là siêu dữ liệu (*metadata*) được gắn vào khai báo hoặc vị trí sử dụng kiểu trong mã Java. Một annotation có thể cung cấp thông tin cho trình biên dịch, công cụ phân tích mã, annotation processor hoặc framework. Annotation **không tự thực thi logic nghiệp vụ** chỉ vì nó xuất hiện trước một lớp hay phương thức: cần có thành phần đọc và xử lý siêu dữ liệu đó.

Java 5 giới thiệu cơ chế khai báo annotation tùy chỉnh bằng `@interface`. Cơ chế này vẫn được sử dụng rộng rãi trong Java hiện đại để diễn đạt hợp đồng, quy tắc kiểm tra, mô tả cấu hình và đánh dấu thành phần.

Ví dụ annotation quen thuộc:

```java
@Override
public String toString() {
    return "Example";
}
```

`@Override` giúp trình biên dịch kiểm tra rằng phương thức thực sự ghi đè hoặc thực hiện phương thức phù hợp từ kiểu cha. Đây là ví dụ hữu ích của **annotation đánh dấu**: không cần truyền thêm giá trị nào.

Bài học thuộc chương **Annotation** của module `JAVA_VERSION_JAVA5`. Trọng tâm là ba cách biểu diễn annotation vẫn còn thiết thực: **đánh dấu (*marker*)**, **một phần tử (*single-element*)** và **nhiều phần tử (*normal annotation*)**; tiếp theo là cách thiết kế annotation tùy chỉnh sao cho có thể sử dụng, đọc và bảo trì rõ ràng.

## 2. Phân biệt ba hình thức annotation

Xét ba tình huống trong một hệ thống quản lý yêu cầu:

- Chỉ cần **đánh dấu** rằng một phương thức phải được kiểm toán.
- Cần gắn **một nhãn** xác định nhóm sở hữu phương thức.
- Cần gắn **nhiều thuộc tính** như mã yêu cầu, độ ưu tiên và danh sách nhãn.

Các hình thức tương ứng:

| Hình thức | Ví dụ sử dụng | Ý nghĩa |
| --- | --- | --- |
| Đánh dấu (*marker*) | `@Audited` | Sự hiện diện của annotation chính là thông tin |
| Một phần tử (*single-element*) | `@Owner("payments")` | Giá trị được truyền cho phần tử tên `value` |
| Nhiều phần tử (*normal annotation*) | `@TaskInfo(id = "T-42", priority = 1)` | Truyền các cặp `tên = giá trị` |

Ba cách viết phản ánh **cú pháp tại nơi sử dụng**, không nhất thiết là ba loại kiểu Java hoàn toàn tách biệt. Một annotation có phần tử mặc định vẫn có thể dùng cách viết đánh dấu `@Config` nếu tất cả phần tử đều có `default`; một annotation có phần tử `value` và vài phần tử có giá trị mặc định vẫn có thể viết `@Config("x")` nếu chỉ cung cấp `value`.

## 3. Annotation đánh dấu (marker annotation)

### 3.1. Khai báo và sử dụng

Khai báo kiểu annotation bằng từ khóa `@interface`:

```java
@interface Audited {
}
```

Kiểu `Audited` không khai báo phần tử nào. Tại nơi sử dụng, chỉ cần viết tên annotation:

```java
class PaymentService {
    @Audited
    public void confirmPayment() {
        System.out.println("Xác nhận thanh toán");
    }
}
```

**Ý nghĩa:** sự hiện diện của `@Audited` có thể được một công cụ hoặc framework hiểu là “phương thức này cần được theo dõi”. Nếu không có logic nào đọc `@Audited`, việc thêm annotation **không tự tạo log hay ghi audit**.

Trong chương trình thực tế, quy tắc xử lý có thể được hiện thực bằng annotation processor, bước kiểm tra mã hoặc một cơ chế runtime cụ thể. Không nên dựa vào sự có mặt của annotation để giả định tính năng bảo mật, kiểm soát quyền hoặc giao dịch đã được triển khai.

### 3.2. Cú pháp đánh dấu và dấu ngoặc rỗng

Có thể gặp hai cách viết:

```java
@Audited
void actionA() {}

@Audited()
void actionB() {}
```

Cả hai đều hợp lệ khi annotation không yêu cầu phần tử nào. `@Audited` là cú pháp *marker annotation*; `@Audited()` là cú pháp *normal annotation* với danh sách phần tử rỗng. Trong ví dụ này, chúng mang cùng thông tin.

Annotation đánh dấu rất phù hợp cho nhãn dạng “có/không”, chẳng hạn chỉ thị một bộ kiểm tra nhận diện thành phần. Nếu cần bổ sung thông tin như mức độ hoặc mã cấu hình, nên khai báo phần tử phù hợp thay vì tạo hàng loạt marker có tên gần giống nhau.

## 4. Annotation một phần tử (single-element annotation)

### 4.1. Phần tử tên `value`

Java cho phép khai báo một phần tử annotation bằng phương thức **không có thân**, không có tham số:

```java
@interface Owner {
    String value();
}
```

Khi phần tử có tên chính xác là `value`, người gọi được phép bỏ phần `value =`:

```java
@Owner("payments")
class PaymentModule {
}
```

Cách viết đó tương đương:

```java
@Owner(value = "payments")
class PaymentModuleWithExplicitName {
}
```

Chữ `value` có vai trò đặc biệt **chỉ trong cú pháp rút gọn khi sử dụng annotation**. Nó vẫn là một phần tử bình thường về mặt khai báo và vẫn được đọc bằng phương thức `value()`.

Nếu phần tử tên là `team` thay vì `value`, cú pháp rút gọn **không áp dụng**:

```java
@interface Team {
    String team();
}

@Team(team = "payments")
class BillingModule {
}

// @Team("payments") // Lỗi biên dịch: không có phần tử tên value.
```

### 4.2. Phần tử `value` và các phần tử mặc định

Một annotation không bắt buộc chỉ có đúng một phần tử mới được dùng cú pháp rút gọn. Ví dụ:

```java
@interface OwnerInfo {
    String value();
    boolean notifyOnChange() default true;
}

@OwnerInfo("payments")
class PaymentTeam {
}

@OwnerInfo(value = "platform", notifyOnChange = false)
class PlatformTeam {
}
```

`@OwnerInfo("payments")` hợp lệ vì chỉ cung cấp `value`; `notifyOnChange` nhận giá trị mặc định `true`. Khi muốn truyền thêm phần tử khác, hãy dùng cú pháp `tên = giá trị` như ví dụ `PlatformTeam`.

**Quy tắc ghi nhớ:** khi viết `@Tên("...")`, Java tìm phần tử tên `value`. Mọi phần tử bắt buộc khác chưa được chỉ định phải có giá trị `default`; nếu không, trình biên dịch báo thiếu phần tử.

### 4.3. Phần tử mảng với một hoặc nhiều giá trị

Cú pháp một phần tử cũng tiện cho annotation nhận mảng:

```java
@interface Labels {
    String[] value();
}

@Labels({"core", "api"})
class CoreApi {
}

@Labels("core")
class SingleLabel {
}
```

Với phần tử có kiểu mảng, Java cho phép truyền một giá trị phần tử đơn và xem như mảng một phần tử. `@Labels("core")` tương đương `@Labels({"core"})`. Đừng nhầm việc này với chuyển đổi tùy ý giữa các kiểu mảng, hoặc với varargs trong khai báo phương thức: annotation element là `String[] value()`, **không** khai báo `String... value()`.

## 5. Annotation nhiều phần tử (normal annotation)

### 5.1. Khai báo các phần tử có tên

Khi một annotation cần mô tả nhiều thuộc tính, khai báo các phần tử độc lập:

```java
enum Severity {
    LOW, MEDIUM, HIGH
}

@interface TaskInfo {
    String id();                          // Bắt buộc.
    Severity severity() default Severity.MEDIUM;
    String[] tags() default {};
    boolean enabled() default true;
}
```

Mỗi khai báo như `String id();` là một **annotation element**; nó giống khai báo phương thức giao diện không tham số, không phải biến instance. Các dấu ngoặc `()` là bắt buộc khi khai báo phần tử, nhưng ở nơi sử dụng ta truyền dữ liệu bằng tên phần tử.

Áp dụng:

```java
@TaskInfo(
    id = "T-42",
    severity = Severity.HIGH,
    tags = {"audit", "payments"},
    enabled = true
)
class PaymentTask {
}
```

Trong đó:

- `id` không có `default` nên bắt buộc phải cung cấp;
- `severity`, `tags` và `enabled` đều có giá trị mặc định, có thể bỏ qua khi sử dụng;
- `tags` là mảng `String[]` nên có thể viết `{"audit", "payments"}`;
- `Severity.HIGH` là hằng của kiểu `enum`, giúp tránh giá trị tùy tiện như `"VERY_HIGH"` không được định nghĩa.

Cách sử dụng tối giản sau cũng hợp lệ:

```java
@TaskInfo(id = "T-43")
class SimpleTask {
}
```

Nó dùng `Severity.MEDIUM`, mảng thẻ rỗng và `enabled = true` từ khai báo `default`.

### 5.2. Mục nào bắt buộc, mục nào tùy chọn?

| Khai báo phần tử | Khi sử dụng | Nếu bỏ qua |
| --- | --- | --- |
| `String id();` | `id = "T-42"` | Lỗi biên dịch |
| `int priority() default 3;` | `priority = 1` | Nhận `3` |
| `boolean active() default true;` | `active = false` | Nhận `true` |
| `String[] tags() default {};` | `tags = {"a", "b"}` | Nhận mảng rỗng |

`default` là giá trị được định nghĩa **trong kiểu annotation**. Nó không có nghĩa là tại nơi sử dụng có thể truyền `null`; giá trị phần tử annotation **không được là `null`**.

Không thể viết phần tử theo kiểu biến cấu hình `String id = "x";` trong thân `@interface`. Cần khai báo phần tử như một phương thức, sử dụng `default` khi muốn cung cấp giá trị mặc định.

### 5.3. Thứ tự gán tên không quyết định ý nghĩa

Các cặp trong normal annotation được phân biệt bằng **tên phần tử**, vì vậy:

```java
@TaskInfo(enabled = false, id = "T-99", severity = Severity.LOW)
class AnotherTask {
}
```

không phụ thuộc vào thứ tự các cặp. Nhưng viết sai tên, lặp cùng tên hai lần hoặc truyền sai kiểu đều dẫn đến lỗi biên dịch.

Cú pháp một phần tử và nhiều phần tử có thể dùng chung một kiểu annotation:

```java
@interface Feature {
    String value();
    boolean enabled() default true;
}

@Feature("reports")
class Reports {
}

@Feature(value = "export", enabled = false)
class Export {
}
```

Hình thức viết được lựa chọn theo **những phần tử thực sự cần cung cấp**.

## 6. Kiểu dữ liệu nào được phép làm phần tử annotation?

Java giới hạn kiểu trả về của annotation element để công cụ có thể đọc siêu dữ liệu theo một cấu trúc xác định. Các nhóm hợp lệ gồm:

| Nhóm kiểu | Ví dụ khai báo |
| --- | --- |
| Primitive | `int count();`, `boolean enabled();` |
| `String` | `String name();` |
| `Class` và dạng tham số hóa được hỗ trợ | `Class<?> handler();` |
| Kiểu `enum` | `Severity severity();` |
| Một kiểu annotation khác | `Details details();` |
| Mảng một chiều của các kiểu trên | `String[] tags();`, `int[] ports();` |

Ví dụ annotation lồng nhau:

```java
@interface Details {
    String author();
}

@interface WorkItem {
    String name();
    Details details();
}

@WorkItem(name = "Import", details = @Details(author = "team-a"))
class ImportTask {
}
```

Những kiểu sau không được khai báo trực tiếp làm phần tử:

```java
// Các khai báo không hợp lệ trong @interface:
//
// List<String> names();    // Collection không phải kiểu element hợp lệ.
// Object metadata();       // Object không phải kiểu element hợp lệ.
// String[][] matrix();     // Mảng hai chiều không được phép.
// void action();           // Không thể trả về void.
// String name(String p);   // Phần tử annotation không có tham số.
```

Giá trị truyền vào annotation cần là dạng được Java cho phép tại thời điểm biên dịch: biểu thức hằng phù hợp cho `String`/primitive, hằng enum, class literal, annotation lồng nhau hoặc biểu thức khởi tạo mảng thích hợp. Không thể truyền kết quả tính toán tùy ý lúc chạy:

```java
@interface Timeout {
    int seconds();
}

class TimeoutExamples {
    static final int FIXED_TIMEOUT = 30; // Hằng số biên dịch.
    static int dynamicTimeout() { return 45; }

    @Timeout(seconds = FIXED_TIMEOUT)
    static class FixedJob {
    }

    // @Timeout(seconds = dynamicTimeout()) // Lỗi: không phải constant expression.
    // static class DynamicJob {}
}
```

Ví dụ này thể hiện điểm then chốt: annotation là **khai báo tĩnh trong mã nguồn**, khác với đối số truyền cho phương thức bình thường trong lúc chạy.

## 7. Meta-annotation: annotation được gắn vào đâu, tồn tại đến khi nào?

Khi định nghĩa annotation riêng, thường cần các **meta-annotation** thuộc gói `java.lang.annotation`:

- `@Target`: hạn chế vị trí có thể gắn annotation, ví dụ lớp hoặc phương thức.
- `@Retention`: xác định annotation tồn tại đến nguồn, tệp class hay runtime.
- `@Documented`: chỉ thị đưa annotation vào tài liệu API do công cụ tạo tài liệu phù hợp sinh ra.

Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
}
```

`@Target(ElementType.METHOD)` giúp phát hiện lỗi nếu ai đó đặt `@Audited` lên lớp hoặc trường thay vì phương thức. `@Retention(RetentionPolicy.RUNTIME)` cho phép code runtime đọc annotation bằng reflection.

### 7.1. Ba chính sách retention

| Chính sách | Có trong mã nguồn | Có trong tệp `.class` | Đọc bằng reflection lúc chạy |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Có | Không | Không |
| `RetentionPolicy.CLASS` | Có | Có | Không |
| `RetentionPolicy.RUNTIME` | Có | Có | Có |

Nếu không khai báo `@Retention`, mặc định là **`CLASS`**, vì vậy annotation tùy chỉnh **không mặc nhiên có thể đọc bằng reflection**.

Chọn theo nhu cầu thực tế:

- Annotation phục vụ kiểm tra của trình biên dịch hoặc công cụ xử lý nguồn có thể dùng `SOURCE`.
- Annotation cần lưu vào bytecode nhưng không cần reflection dùng `CLASS`.
- Annotation được đọc tại runtime, ví dụ trong chương trình minh họa bên dưới, phải dùng `RUNTIME`.

### 7.2. Target phù hợp và mở rộng của Java hiện đại

Một vài `ElementType` thường gặp:

| Target | Nơi gắn |
| --- | --- |
| `TYPE` | Khai báo lớp, giao diện, enum, record hoặc kiểu annotation |
| `METHOD` | Khai báo phương thức |
| `FIELD` | Trường |
| `PARAMETER` | Tham số phương thức hoặc constructor |
| `CONSTRUCTOR` | Constructor |
| `ANNOTATION_TYPE` | Khai báo một kiểu annotation khác |
| `TYPE_USE` | Vị trí sử dụng kiểu (hỗ trợ từ Java 8) |

Nếu muốn dùng ở nhiều vị trí, truyền mảng:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Reviewed {
}
```

Ví dụ các annotation để kiểm tra nullability tại vị trí sử dụng kiểu thường cần `TYPE_USE`. Đây là tính năng hiện đại có liên quan, nhưng không phải mọi annotation khai báo trên lớp/phương thức đều tự động có ngữ nghĩa cho type-use.

## 8. Ví dụ hoàn chỉnh: cả ba hình thức và reflection

Ví dụ bên dưới tự chứa trong một tệp, dùng thuần thư viện Java chuẩn. Nó định nghĩa marker `@Audited`, annotation một phần tử `@Owner` và annotation nhiều phần tử `@TaskInfo`, sau đó đọc siêu dữ liệu ở runtime.

Tạo tệp `AnnotationFormsDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

enum Severity {
    LOW, MEDIUM, HIGH
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Owner {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface TaskInfo {
    String id();
    Severity severity() default Severity.MEDIUM;
    String[] tags() default {};
    boolean enabled() default true;
}

public class AnnotationFormsDemo {
    @Audited
    @Owner("payments")
    @TaskInfo(
        id = "T-42",
        severity = Severity.HIGH,
        tags = {"audit", "payments"}
    )
    public void processPayment() {
        System.out.println("Processing...");
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method =
            AnnotationFormsDemo.class.getDeclaredMethod("processPayment");

        boolean audited = method.isAnnotationPresent(Audited.class);
        Owner owner = method.getAnnotation(Owner.class);
        TaskInfo task = method.getAnnotation(TaskInfo.class);

        System.out.println("audited=" + audited);
        System.out.println("owner=" + owner.value());
        System.out.println("id=" + task.id());
        System.out.println("severity=" + task.severity());
        System.out.println("tags=" + Arrays.toString(task.tags()));
        System.out.println("enabled=" + task.enabled());
    }
}
```

Chạy bằng JDK hiện đại:

```bash
javac AnnotationFormsDemo.java
java AnnotationFormsDemo
```

Kết quả:

```text
audited=true
owner=payments
id=T-42
severity=HIGH
tags=[audit, payments]
enabled=true
```

Giải thích trình tự:

1. `@Audited` chỉ đánh dấu phương thức `processPayment()`. `isAnnotationPresent` cho biết annotation có hiện diện ở phương thức đang xét hay không.
2. `@Owner("payments")` gán chuỗi cho phần tử `value()` của `Owner`. Reflection đọc lại qua `owner.value()`.
3. `@TaskInfo(...)` cung cấp `id`, `severity`, `tags`. Phần tử `enabled` bị lược bỏ nên trả về giá trị mặc định `true`.
4. Cả ba annotation được khai báo `RetentionPolicy.RUNTIME` nên `getAnnotation(...)` truy cập được lúc chạy.
5. Chương trình **chỉ đọc và in metadata**. Nó chưa hiện thực cơ chế ghi audit, kiểm soát quyền hay cấu hình tác vụ tự động.

Trong code sản phẩm, cần kiểm tra kết quả `getAnnotation(...)` trước khi truy cập phần tử nếu annotation có thể vắng mặt, vì phương thức này có thể trả về `null`.

## 9. Dùng cú pháp nào trong từng tình huống?

| Nhu cầu | Thiết kế thường phù hợp | Ví dụ |
| --- | --- | --- |
| Chỉ cần cờ có/không | Marker không phần tử | `@Audited` |
| Chỉ cần một giá trị chính | Phần tử `value()` | `@Owner("payments")` |
| Có một giá trị chính và vài tùy chọn | `value()` cộng các phần tử `default` | `@OwnerInfo("payments")` |
| Có nhiều giá trị mang ý nghĩa khác nhau | Phần tử có tên rõ ràng | `@TaskInfo(id = "T-42", severity = Severity.HIGH)` |
| Giá trị thuộc một tập cố định | Phần tử kiểu enum | `Severity severity()` |
| Cần danh sách giá trị | Phần tử kiểu mảng hợp lệ | `String[] tags() default {};` |
| Cần đọc bằng reflection | `@Retention(RUNTIME)` và `@Target` phù hợp | `@TaskInfo` được đọc qua `Method` |

Thiết kế annotation tốt thường là thiết kế **ít phần tử nhưng đủ ý nghĩa**. Không nên đưa cấu hình lớn, dữ liệu động hoặc trạng thái thay đổi trong quá trình chạy vào annotation, vì annotation là metadata tĩnh, và mọi phần tử phải đáp ứng những kiểu giá trị được JLS cho phép.

Đối với quy tắc nghiệp vụ phức tạp hoặc phụ thuộc môi trường, hãy cân nhắc class cấu hình, tham số phương thức hoặc một cấu trúc dữ liệu phù hợp. Annotation có thể là “điểm khai báo” để công cụ liên kết các thành phần, nhưng phần logic xử lý cần được thiết kế và kiểm thử riêng.

## 10. Các lỗi thường gặp

### 10.1. Bỏ quên phần tử bắt buộc

```java
@interface Endpoint {
    String path();
    String method() default "GET";
}

// @Endpoint             // Lỗi: thiếu path.
// @Endpoint()           // Lỗi: thiếu path.
@Endpoint(path = "/health")
class HealthEndpoint {
}
```

Phần tử `path()` không có `default`, nên không thể bỏ qua chỉ vì annotation có thể dùng ngoặc rỗng trong những trường hợp khác.

### 10.2. Nhầm tên phần tử bất kỳ với `value`

```java
@interface Role {
    String role();
}

// @Role("admin")          // Sai: không có value().
@Role(role = "admin")     // Đúng.
class AdminRole {
}
```

Cú pháp bỏ tên phần tử chỉ dành cho phần tử tên chính xác là `value`.

### 10.3. Dùng giá trị không phải hằng hợp lệ

```java
@interface Retry {
    int maxAttempts();
}

// @Retry(maxAttempts = Integer.parseInt("3")) // Sai: gọi hàm lúc chạy.
@Retry(maxAttempts = 3)                        // Đúng.
class RetryPolicy {
}
```

Giá trị nguyên thủy trong annotation phải là biểu thức hằng phù hợp; không thể dựa vào kết quả runtime để tạo giá trị annotation.

### 10.4. Quên `@Retention(RUNTIME)` khi cần reflection

```java
@interface InternalTag {
}

@InternalTag
class Handler {
}

// Handler.class.getAnnotation(InternalTag.class) trả về null:
// vì @Retention mặc định là CLASS.
```

Chỉ vì annotation xuất hiện trong mã nguồn và biên dịch thành công không có nghĩa API reflection sẽ thấy nó. Cần khai báo chính sách retention khớp với cách công cụ sẽ sử dụng metadata.

### 10.5. Dùng marker để giả định đã có chức năng

```java
@Audited
public void transfer() {
    // Mã xử lý nghiệp vụ.
}
```

Dòng `@Audited` không chứng minh rằng đã có bản ghi audit. Muốn đánh dấu trở thành hành vi, cần thêm một cơ chế đọc annotation và triển khai xử lý tương ứng. Với chức năng quan trọng như xác thực, phân quyền và kiểm toán, cần kiểm thử chính cơ chế đó thay vì chỉ kiểm tra có annotation trên mã nguồn.

### 10.6. Hiểu nhầm thừa kế và mở rộng annotation

`@Inherited` (nếu được dùng) chỉ ảnh hưởng tới việc tra cứu annotation trên lớp thông qua chuỗi kế thừa lớp trong những điều kiện được JLS quy định; nó **không tự áp dụng cho annotation trên phương thức**, không có nghĩa mọi annotation đều truyền xuống kiểu con. Khi xây dựng cơ chế reflection, cần xác định chính xác phạm vi tìm kiếm annotation.

Java hiện đại còn hỗ trợ `@Repeatable` cho trường hợp cần xuất hiện nhiều lần cùng một loại annotation trên một khai báo. Đây là tính năng được chuẩn hóa từ Java 8, khác với việc một annotation duy nhất chứa nhiều phần tử như `@TaskInfo(...)`. Chỉ sử dụng repeatable annotation khi mô hình thực sự có **nhiều bản ghi annotation độc lập**.

## 11. Bài tập tự kiểm tra

Cho khai báo:

```java
@interface Trace {
}

@interface Category {
    String value();
    boolean visible() default true;
}

@interface Ticket {
    String code();
    int priority() default 3;
    String[] labels() default {};
}
```

Hãy xác định các câu sau hợp lệ hay không:

```java
@Trace
class A {}

@Trace()
class B {}

@Category("payments")
class C {}

@Category(value = "security", visible = false)
class D {}

@Ticket(code = "T-1", labels = {"api", "auth"})
class E {}

// @Category(visible = false) class F {}  // (1)
// @Ticket("T-2") class G {}             // (2)
// @Ticket(code = "T-3") class H {}      // (3)
// @Category(value = null) class I {}   // (4)
```

Câu hỏi:

1. `@Trace` và `@Trace()` có cùng nội dung không? Khác nhau ở đâu về cú pháp?
2. Vì sao `@Category("payments")` hợp lệ dù `Category` khai báo hai phần tử?
3. Dòng (1), (2), (3), (4) hợp lệ hay không? Nêu lý do.
4. Nếu không khai báo `@Retention` cho `Ticket`, liệu `Ticket.class` hoặc `Class.getAnnotation` có làm cho annotation trên `H` tự xuất hiện trong reflection hay không?
5. Khi nào nên dùng phần tử kiểu `enum` thay vì `String` cho một giá trị cấu hình?

**Đáp án và giải thích:**

1. Cả hai hợp lệ và cùng biểu thị sự hiện diện của `Trace` không phần tử. `@Trace` là dạng marker, `@Trace()` là dạng normal annotation với danh sách rỗng.
2. `Category` có phần tử `value()` bắt buộc và `visible()` có giá trị mặc định, nên chỉ truyền `value` là đủ.
3. (1) **sai**, thiếu `value` bắt buộc; (2) **sai**, `Ticket` không khai báo phần tử `value()`; (3) **đúng**, `priority` và `labels` có giá trị mặc định; (4) **sai**, không thể gán `null` cho phần tử annotation.
4. Mặc định retention là `CLASS`, nên annotation đã gắn trên khai báo không được truy cập qua reflection runtime bằng `getAnnotation` nếu không chỉ định `RUNTIME`. `Ticket.class` chỉ là đối tượng lớp của **kiểu annotation**, không biến retention của các lần sử dụng thành runtime.
5. Khi dữ liệu phải chọn từ một tập tên hữu hạn và ổn định trong mã Java, kiểu enum giúp trình biên dịch phát hiện giá trị sai. Nếu dữ liệu thực chất là một mã bên ngoài linh hoạt, cân nhắc thiết kế hợp đồng dữ liệu riêng thay vì giả định chuỗi nào cũng ánh xạ được sang hằng enum.

## 12. Tài liệu tham khảo

- [JLS 9.6 — Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): cách khai báo phần tử, kiểu phần tử hợp lệ và giá trị mặc định.
- [JLS 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): cú pháp marker, single-element và normal annotation.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): chính sách lưu giữ annotation.
- [Java SE API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): vị trí được phép áp dụng annotation.
- [Java SE API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): các phương thức đọc annotation bằng reflection.

**Ghi nhớ:** `@Marker` diễn đạt sự hiện diện; `@Single("x")` rút gọn phần tử có tên `value`; `@Multiple(key = "x", enabled = true)` truyền nhiều phần tử theo tên. Khi tự định nghĩa `@interface`, hãy chọn kiểu phần tử hợp lệ, gán `default` cho phần tử tùy chọn, dùng `@Target` để giới hạn vị trí và dùng `@Retention(RUNTIME)` nếu chương trình cần truy cập bằng reflection.
