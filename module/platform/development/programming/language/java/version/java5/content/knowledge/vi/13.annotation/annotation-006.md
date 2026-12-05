# Phần tử annotation dạng mảng và annotation lồng nhau

## 1. Vì sao cần mảng và annotation lồng nhau?

Annotation là cơ chế khai báo metadata ngay trên thành phần mã Java. Được giới thiệu từ Java 5, annotation vẫn giữ vai trò quan trọng trong Java hiện đại: đánh dấu quy tắc kiểm tra, mô tả API, cấu hình công cụ, hoặc truyền thông tin cho framework và annotation processor.

Một annotation đơn giản có thể mang một chuỗi, ví dụ `@Label("guest")`. Khi cần mô tả **nhiều giá trị cùng loại** hoặc **một nhóm thuộc tính có cấu trúc**, Java hỗ trợ hai lựa chọn thiết thực:

- **Phần tử dạng mảng:** `String[] roles()`, `int[] retryCodes()` hoặc `Class<?>[] handlers()`, cho phép khai báo một danh sách giá trị.
- **Phần tử có kiểu annotation:** `Rule validation()` hoặc `Rule[] rules()`, cho phép đặt một annotation làm giá trị trong annotation khác.

Chúng tạo ra metadata có cấu trúc, nhưng **không tự chạy kiểm thử, xác thực hay thay đổi hành vi chương trình**. Cần có trình biên dịch, annotation processor, reflection hoặc framework đọc metadata và thực thi quy tắc tương ứng.

Mục tiêu của bài: khai báo đúng kiểu phần tử, viết cú pháp sử dụng gọn và rõ ràng, thiết kế giá trị mặc định, phân biệt annotation lồng nhau với annotation lặp lại, và đọc metadata tại runtime khi có nhu cầu.

## 2. Phần tử annotation được khai báo như thế nào?

Trong một kiểu annotation (`@interface`), các phần tử có cú pháp giống phương thức **không tham số**. Khai báo phần tử chỉ mô tả metadata, không phải phương thức có phần thân để tự thực hiện nghiệp vụ.

```java
public @interface ApiAccess {
    String[] roles();                  // Mảng chuỗi, bắt buộc truyền giá trị
    int[] retryableCodes() default {}; // Mảng rỗng theo mặc định
    boolean enabled() default true;    // Giá trị đơn
}
```

Những kiểu phần tử annotation được Java cho phép gồm:

| Kiểu phần tử | Khai báo mẫu | Giá trị annotation mẫu |
| --- | --- | --- |
| Kiểu nguyên thủy | `int limit() default 5;` | `limit = 10` |
| `String` | `String name();` | `name = "report"` |
| `Class` hoặc `Class<?>` phù hợp | `Class<?> handler();` | `handler = String.class` |
| Kiểu `enum` | `Mode mode();` | `mode = Mode.READ_ONLY` |
| Kiểu annotation khác | `Rule check();` | `check = @Rule(name = "mfa")` |
| **Mảng một chiều** của các kiểu trên | `String[] roles();` | `roles = {"ADMIN", "OPS"}` |

Các phần tử không được khai báo tùy ý như thuộc tính của một POJO. Chẳng hạn, các kiểu sau **không hợp lệ** làm kiểu phần tử annotation:

```java
// Các khai báo sai, chỉ để minh họa — không đặt trong annotation thật.
// List<String> roles();
// String[][] groups();
// Object configuration();
```

`List<String>` không phải kiểu phần tử được hỗ trợ; `String[][]` là mảng nhiều chiều; `Object` không phải kiểu hợp lệ cho một phần tử annotation. Muốn biểu diễn nhóm dữ liệu, hãy khai báo **một annotation khác** và dùng annotation đó hoặc mảng annotation làm phần tử.

### Chỉ chấp nhận một chiều, nhưng phần tử có thể có cấu trúc

`Rule[]` là **mảng một chiều**, dù mỗi `Rule` có nhiều phần tử `name`, `level`. Cách này giúp mô hình hóa danh sách đối tượng metadata có cấu trúc mà không cần đến `Rule[][]`.

## 3. Cú pháp truyền giá trị cho phần tử mảng

Giả sử ta định nghĩa annotation:

```java
@interface AllowedRoles {
    String[] value();
}
```

Với phần tử có tên `value`, có thể bỏ `value =` khi khai báo sử dụng chỉ phần tử đó:

```java
@AllowedRoles({"ADMIN", "AUDITOR"})
class AdminPage {}

@AllowedRoles("ADMIN")
class AdminOnlyPage {}

@AllowedRoles({})
class PublicPage {}
```

Ba trường hợp trên lần lượt tạo metadata tương đương với các mảng có **hai phần tử**, **một phần tử**, và **không phần tử**. Đây là ba annotation trên ba lớp khác nhau; chúng không thực hiện kiểm soát quyền tự động.

Nếu mảng có **đúng một giá trị**, có thể bỏ cặp ngoặc nhọn:

```java
@AllowedRoles(value = {"ADMIN"})
class A {}

@AllowedRoles(value = "ADMIN")
class B {}
```

`A` và `B` có cùng nội dung metadata. Ngoặc nhọn vẫn nên được giữ khi giúp cho người đọc hiểu ngay đây là một danh sách, đặc biệt khi một ngày nào đó có thể thêm phần tử thứ hai.

### Khi annotation có nhiều phần tử

```java
@interface EndpointPolicy {
    String[] roles() default {};
    int[] allowedStatusCodes() default {200};
    boolean audit() default true;
}

@EndpointPolicy(
    roles = {"ADMIN", "SUPPORT"},
    allowedStatusCodes = {200, 202},
    audit = true
)
class SupportEndpoint {}
```

Chỉ phần tử tên `value` mới được sử dụng cú pháp bỏ tên khi nó là phần tử duy nhất được chỉ định. Với phần tử tên `roles`, phải viết `roles = ...`; không thể viết `@EndpointPolicy({"ADMIN"})`.

## 4. Annotation lồng nhau: một annotation làm giá trị của annotation khác

Giả sử hệ thống cần khai báo chính sách truy cập: vai trò được chấp nhận và nhiều điều kiện phải kiểm tra. Mỗi điều kiện có tên và mức độ. Nếu dùng các mảng song song như `String[] names` và `int[] levels`, chúng có thể lệch số phần tử hoặc ghép sai cặp. **Mảng của annotation** biểu diễn cặp dữ liệu đó rõ ràng hơn.

Đoạn mã sau hoàn chỉnh trong một tệp `AnnotationMetadataDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class AnnotationMetadataDemo {

    @Retention(RetentionPolicy.RUNTIME)
    public @interface Check {
        String name();
        int level() default 1;
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface AccessPolicy {
        String[] roles() default {};
        Check[] checks() default {};
        Check primaryCheck() default @Check(name = "none");
    }

    @AccessPolicy(
        roles = {"ADMIN", "AUDITOR"},
        checks = {
            @Check(name = "mfa", level = 2),
            @Check(name = "audit-trail")
        },
        primaryCheck = @Check(name = "mfa", level = 2)
    )
    static final class AdminReport {
    }

    public static void main(String[] args) {
        AccessPolicy policy =
                AdminReport.class.getAnnotation(AccessPolicy.class);

        System.out.println(Arrays.toString(policy.roles()));
        // [ADMIN, AUDITOR]

        for (Check check : policy.checks()) {
            System.out.println(check.name() + " / level=" + check.level());
        }
        // mfa / level=2
        // audit-trail / level=1

        System.out.println(policy.primaryCheck().name());
        // mfa
    }
}
```

Các điểm quan trọng:

1. `Check` là **kiểu annotation** độc lập về ý nghĩa, được khai báo bên trong lớp ví dụ để gói mã vào một tệp.
2. `AccessPolicy.checks()` có kiểu `Check[]`, tức **một mảng các giá trị annotation**.
3. `AccessPolicy.primaryCheck()` có kiểu `Check`, tức **một giá trị annotation lồng** (không phải mảng).
4. `@Check(name = "audit-trail")` bỏ `level` vì phần tử đó có `default 1`.
5. `@Retention(RetentionPolicy.RUNTIME)` cho phép ví dụ đọc annotation qua reflection khi chương trình chạy.

Trong ngữ cảnh này, “annotation lồng nhau” nói về **annotation được dùng như một giá trị của phần tử**. Điều đó không bắt buộc kiểu `Check` phải được khai báo bên trong một lớp hay annotation khác; có thể khai báo nó ở cấp package trong tệp phù hợp.

### Một annotation lồng nhau cũng có thể bỏ dấu ngoặc nhọn

Nếu phần tử đích là `Check[]` và chỉ cần một phần tử, cú pháp sau hợp lệ:

```java
@AnnotationMetadataDemo.AccessPolicy(
    checks = @AnnotationMetadataDemo.Check(name = "mfa"))
class AccountEndpoint {}

@AnnotationMetadataDemo.AccessPolicy(
    checks = {@AnnotationMetadataDemo.Check(name = "mfa")})
class EquivalentAccountEndpoint {}
```

Hai lớp trên có mảng `checks` gồm đúng một annotation. Trái lại, `primaryCheck` có kiểu `Check` nên nhận một annotation đơn, ví dụ `primaryCheck = @Check(name = "mfa")`.

## 5. Quy tắc quan trọng về giá trị và `default`

### 5.1. Mảng rỗng hợp lệ, `null` không hợp lệ

Phần tử annotation **không nhận `null` làm giá trị**. Có thể khai báo mảng rỗng, nhưng không thể dùng `null` để biểu diễn “không có annotation”:

```java
@interface FeatureConfig {
    String[] flags() default {};
}

@FeatureConfig(flags = {})
class NoFlags {}

// Sai, không biên dịch:
// @FeatureConfig(flags = null)
// class BadFlags {}

// Sai, không biên dịch:
// @interface BadDefault { String[] flags() default null; }
```

Với annotation lồng nhau cũng vậy: `primaryCheck = null` không hợp lệ. Nếu “không có giá trị” là trạng thái cần thể hiện, bạn có thể thiết kế `Check[] checks() default {}` để mảng rỗng biểu diễn không có điều kiện; hoặc dùng enum mô tả trạng thái nghiệp vụ rõ ràng.

### 5.2. Giá trị phải tuân thủ quy tắc hằng của annotation

Với phần tử nguyên thủy và `String`, giá trị phải là **biểu thức hằng tại thời điểm biên dịch**. `Class<?>` nhận class literal, enum nhận hằng enum, phần tử kiểu annotation nhận biểu thức annotation; phần tử mảng nhận các giá trị tương ứng qua cú pháp array initializer.

```java
public class ConstantDemo {
    static final String CATEGORY = "SECURITY"; // Constant variable
    static String runtimeName() {
        return "SECURITY";
    }

    @interface Category {
        String value();
    }

    @Category(CATEGORY)
    static class Valid {}

    // Sai, không biên dịch: gọi phương thức runtime không phải hằng
    // @Category(runtimeName())
    // static class Invalid {}
}
```

Tương tự, không thể tự tạo mảng bằng `new String[] {"A", "B"}` trong giá trị phần tử annotation; hãy dùng cú pháp `{"A", "B"}`. Không thể truyền kết quả từ lời gọi phương thức, biến cục bộ hoặc cấu trúc collection động làm nội dung annotation.

### 5.3. Giá trị `default` thuộc định nghĩa kiểu annotation

```java
@interface RetryPolicy {
    int[] retriableCodes() default {429, 503};
    int maxAttempts() default 3;
}

@RetryPolicy
class DefaultRetry {}

@RetryPolicy(retriableCodes = {}, maxAttempts = 1)
class NoAutomaticRetry {}
```

`@RetryPolicy` hợp lệ vì **mọi phần tử** đều có giá trị mặc định. Ngược lại, một phần tử không có `default` phải được cung cấp khi sử dụng annotation đó.

Thay đổi `default` ở phiên bản mới của thư viện có thể ảnh hưởng đến cách metadata cũ được diễn giải. Vì thế, với quy tắc nghiệp vụ quan trọng, nên xác định rõ ý nghĩa của mặc định và quản lý thay đổi như một phần của hợp đồng API.

## 6. Retention và nơi có thể gắn annotation

`@Retention` và `@Target` là các *meta-annotation*, tức annotation gắn lên **định nghĩa một kiểu annotation**.

| Meta-annotation | Vai trò | Liên hệ với phần tử lồng nhau |
| --- | --- | --- |
| `@Retention(RetentionPolicy.SOURCE)` | Giữ metadata ở nguồn, bỏ sau biên dịch. | Phù hợp với công cụ phân tích nguồn; reflection runtime không đọc được. |
| `@Retention(RetentionPolicy.CLASS)` | Giữ trong `.class` nhưng không khả dụng qua reflection runtime theo hợp đồng thông thường. | Có thể phục vụ công cụ phân tích bytecode. |
| `@Retention(RetentionPolicy.RUNTIME)` | Cho phép reflection truy vấn tại runtime. | Cần khi chương trình chủ động đọc `@AccessPolicy` bằng `getAnnotation()`. |
| `@Target(ElementType.TYPE)`, `@Target(ElementType.METHOD)`, ... | Giới hạn nơi **annotation được gắn**. | Không thay đổi loại dữ liệu của phần tử `Rule[]` hay `Rule`. |

Khi không khai báo `@Retention`, chính sách mặc định là `RetentionPolicy.CLASS`. Ví dụ ở phần 4 dùng `RUNTIME` một cách có chủ đích để đọc annotation trong `main`. Công cụ annotation processing ở thời điểm biên dịch có thể xử lý annotation mà không cần `RUNTIME`.

Mô hình metadata minh họa:

```text
AdminReport
  └── @AccessPolicy
        ├── roles: String[]
        │     ├── "ADMIN"
        │     └── "AUDITOR"
        ├── checks: Check[]
        │     ├── @Check(name="mfa", level=2)
        │     └── @Check(name="audit-trail", level=1)
        └── primaryCheck: Check
              └── @Check(name="mfa", level=2)
```

**Chú ý:** `@Retention` mô tả cách giữ metadata qua các giai đoạn, còn việc đọc được một annotation **gắn trực tiếp** lên phần tử nguồn phụ thuộc chính sách giữ của kiểu annotation đó. Annotation được dùng làm giá trị phần tử vẫn phải tuân thủ kiểu và cú pháp đã khai báo; không nên nhầm sự lồng cấu trúc với kế thừa annotation.

## 7. Phân biệt mảng annotation với `@Repeatable`

Từ Java 8, `@Repeatable` cho phép **gắn nhiều lần cùng một kiểu annotation lên một phần tử khai báo**. Điều này dễ bị nhầm với việc một annotation có phần tử kiểu mảng:

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Một cấu hình `@AccessPolicy` chứa nhiều quy tắc chi tiết | Phần tử `Check[] checks()` và các giá trị `@Check(...)`. |
| Gắn nhiều annotation độc lập `@Tag` lên cùng lớp/phương thức | `@Repeatable` với annotation container có phần tử `Tag[] value()`. |

Ví dụ về annotation lặp lại (cách dùng hiện đại, vẫn dựa trên mảng annotation trong container):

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

@Tag("security")
@Tag("internal")
class ReportService {}
```

Ở ví dụ này, muốn lấy các giá trị `Tag` trên `ReportService` bằng reflection, dùng `ReportService.class.getAnnotationsByType(Tag.class)`. Việc chỉ gọi `getAnnotation(Tag.class)` không thay thế được logic đọc nhiều annotation lặp lại.

Một phần tử mảng `Check[]` trong `@AccessPolicy` **không tự động biến `Check` thành annotation lặp lại**: cơ chế `@Repeatable` là một hợp đồng riêng, đòi hỏi khai báo container hợp lệ.

## 8. Rủi ro khi thiết kế metadata quá phức tạp

### Dùng mảng song song thay vì nhóm có cấu trúc

```java
// Dễ lệch cặp, khó review:
@interface ParallelChecks {
    String[] names();
    int[] levels();
}

// Rõ hơn: mỗi rule giữ dữ liệu thuộc về nó.
@interface RulePart {
    String name();
    int level();
}

@interface CheckConfig {
    RulePart[] value();
}
```

Mảng song song hợp lệ nhưng không có gì trong cú pháp annotation bảo đảm `names.length == levels.length`. Với cấu trúc có nhiều thuộc tính đi cùng nhau, một mảng annotation con thường dễ hiểu và dễ kiểm tra hơn.

### Lưu dữ liệu nghiệp vụ thay đổi liên tục trong annotation

Annotation đặc biệt thích hợp với **metadata cấu hình tĩnh** gắn liền mã nguồn. Các quyền hạn, danh sách đối tác hoặc quy tắc nghiệp vụ biến động theo tenant/người dùng nên được lấy từ nguồn cấu hình hoặc cơ sở dữ liệu phù hợp, thay vì buộc sửa source và build lại chỉ để cập nhật danh sách.

### Bỏ qua kiểm tra hợp lệ ở tầng xử lý

Java kiểm tra **kiểu** và **dạng biểu thức** của annotation nhưng không tự biết quy tắc nghiệp vụ như “mỗi `Check.name` phải duy nhất” hoặc “`roles` không được rỗng”. Annotation processor hoặc runtime framework cần xác thực những bất biến đó.

## 9. Bài tập và đáp án

**Câu 1.** Với `@interface Roles { String[] value(); }`, hai cú pháp `@Roles("ADMIN")` và `@Roles({"ADMIN"})` có khác nhau không?

**Đáp án:** Không khác về giá trị được khai báo; cả hai đều tạo một mảng có một phần tử `"ADMIN"`.

**Câu 2.** Có thể khai báo `String[][] permissions();` hoặc `List<String> permissions();` trong annotation không?

**Đáp án:** Không. Kiểu phần tử annotation chỉ chấp nhận một số kiểu xác định và mảng một chiều của các kiểu đó. Có thể mô hình hóa dữ liệu có cấu trúc bằng `@interface Permission` cùng phần tử `Permission[] permissions()`.

**Câu 3.** `@AccessPolicy(checks = @Check(name = "mfa"))` có đúng khi `checks()` được khai báo là `Check[]` không?

**Đáp án:** Có. Giá trị đơn có thể được dùng thay cho array initializer một phần tử; cách viết tường minh `checks = {@Check(name = "mfa")}` cũng đúng.

**Câu 4.** Vì sao ví dụ `getAnnotation(AccessPolicy.class)` cần `@Retention(RetentionPolicy.RUNTIME)`?

**Đáp án:** Vì chương trình đọc metadata qua reflection tại runtime; nếu annotation chỉ được giữ ở `SOURCE` hoặc `CLASS` thì API reflection không nhìn thấy nó theo cách đó.

**Câu 5.** Một phần tử `Check[] checks() default {};` không được khai báo tại vị trí sử dụng. Nó có giá trị gì?

**Đáp án:** Mảng rỗng `Check[]`. Annotation không tự hiểu một mảng rỗng là lỗi; ý nghĩa và việc kiểm tra phụ thuộc hệ thống sử dụng metadata.

**Câu 6.** Muốn gắn hai `@Tag` lên cùng một lớp, chỉ cần khai báo `Tag[] value()` trong `@Tags` hay chưa?

**Đáp án:** Chưa. Để gắn `@Tag` lặp lại trực tiếp, cần khai báo `@Repeatable(Tags.class)` trên `Tag` và container `Tags` hợp lệ.

## Ghi nhớ

Annotation của Java 5 cho phép khai báo **mảng một chiều** của các kiểu phần tử hợp lệ, cũng như dùng **một annotation hoặc mảng annotation** làm phần tử của annotation khác. Mảng rỗng được phép; `null`, collection tùy ý và mảng nhiều chiều không hợp lệ trong khai báo giá trị annotation. Hãy dùng mảng annotation con để mô tả metadata có cấu trúc, thiết kế `default` rõ nghĩa, và xác định `@Retention` phù hợp nếu cần đọc bằng reflection. Trong Java hiện đại, `@Repeatable` là tính năng bổ sung dành cho việc gắn lặp lại cùng một annotation, khác với một phần tử có kiểu mảng annotation.

### Tài liệu tham khảo

- [Java Language Specification, mục 9.6 — Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): kiểu phần tử hợp lệ, giá trị mặc định và cấu trúc annotation.
- [Java Language Specification, mục 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): cú pháp giá trị mảng, giá trị annotation lồng và quy tắc biểu thức.
- [Java SE API — `Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html) và [`Target`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): chính sách lưu giữ và nơi cho phép gắn annotation.
- [Java SE API — `Repeatable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Repeatable.html): cách khai báo annotation lặp lại với container.
