# @Inherited và giới hạn kế thừa annotation qua lớp cha trong Java

## 1. Vấn đề: annotation trên lớp cha có xuất hiện ở lớp con không?

Giả sử một ứng dụng Java dùng annotation để đánh dấu những lớp cần được ghi nhận thao tác kiểm toán (*audit*). Lớp dịch vụ cơ sở có cấu hình chung; các lớp con sử dụng cùng chính sách, trừ khi khai báo lại một chính sách khác.

```java
@AuditPolicy(level = "STRICT")
class BaseService {
}

class PaymentService extends BaseService {
}
```

Khi một thành phần gọi `PaymentService.class.getAnnotation(AuditPolicy.class)`, có lấy được cấu hình từ `BaseService` hay không?

**Câu trả lời phụ thuộc vào việc kiểu annotation có được đánh dấu `@Inherited` hay không.** Đây là một *meta-annotation* của `java.lang.annotation`, xuất hiện từ Java 5 và vẫn có ý nghĩa trong Java hiện đại. Với điều kiện thích hợp, `@Inherited` cho phép cơ chế tra cứu annotation bằng Java reflection tìm tiếp trên chuỗi **lớp cha (superclass)** khi lớp đang xét không tự khai báo annotation đó.

Điều quan trọng: `@Inherited` **không sao chép annotation vào mã nguồn hoặc bytecode của lớp con**, không khiến mọi annotation tự động được kế thừa và không thay thế việc thiết kế một hợp đồng rõ ràng giữa thư viện và ứng dụng.

**Mục tiêu bài học:** hiểu chính xác quy tắc tra cứu annotation qua superclass, nhận diện những trường hợp không được kế thừa, và chọn API reflection phù hợp. Nội dung chỉ tập trung vào những cơ chế từ Java 5 vẫn còn áp dụng trong các phiên bản Java hiện đại.

## 2. Định nghĩa @Inherited đúng cách

`@Inherited` được đặt trên **khai báo kiểu annotation**, không đặt trên mỗi lớp con. Thông thường, nếu ứng dụng cần đọc annotation lúc chạy, hãy khai báo cùng `@Retention(RetentionPolicy.RUNTIME)` và giới hạn đích bằng `@Target(ElementType.TYPE)`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AuditPolicy {
    String level() default "BASIC";
    boolean enabled() default true;
}
```

Giải thích từng thành phần:

| Thành phần | Vai trò |
|---|---|
| `public @interface AuditPolicy` | Khai báo một kiểu annotation với các phần tử `level` và `enabled` |
| `@Inherited` | Chỉ định tra cứu qua lớp cha khi đọc annotation này trên một lớp |
| `@Retention(RetentionPolicy.RUNTIME)` | Giữ annotation để Java reflection có thể truy xuất khi chạy |
| `@Target(ElementType.TYPE)` | Cho phép sử dụng trên khai báo kiểu, gồm lớp và interface |
| Giá trị mặc định trong annotation | Cho phép bỏ qua một số phần tử khi áp dụng annotation |

`@Inherited` tự thân là một meta-annotation có thể đặt trên **annotation type**. Viết `@Inherited` trực tiếp trên class, method hay field như sau là sai:

```java
// KHÔNG BIÊN DỊCH: @Inherited không được đặt trực tiếp trên class.
// @Inherited
// class BaseService {}
```

Muốn đánh dấu một class, hãy đặt `@AuditPolicy` trên class đó; còn `@Inherited` nằm trong định nghĩa `AuditPolicy`.

**Phân biệt `@Retention` và `@Inherited`:** `@Retention(RUNTIME)` làm annotation có thể đọc qua reflection; nó **không** khiến annotation tự động đi theo lớp con. `@Inherited` định nghĩa khả năng tra cứu qua superclass; nếu kiểu annotation không được giữ tới runtime, các lời gọi reflection minh họa trong bài không tìm thấy nó.

## 3. Ví dụ hoàn chỉnh: tìm annotation qua nhiều tầng kế thừa

Ví dụ sau là một tệp Java độc lập, dùng nested annotation type để dễ chạy thử:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

public class InheritedDemo {

    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface AuditPolicy {
        String level();
        boolean enabled() default true;
    }

    @AuditPolicy(level = "STRICT")
    static class BaseService {
    }

    static class IntermediateService extends BaseService {
    }

    static class PaymentService extends IntermediateService {
    }

    @AuditPolicy(level = "RELAXED", enabled = false)
    static class CustomService extends BaseService {
    }

    public static void main(String[] args) {
        AuditPolicy inherited =
                PaymentService.class.getAnnotation(AuditPolicy.class);

        System.out.println(inherited.level());   // STRICT
        System.out.println(inherited.enabled()); // true

        System.out.println(
                PaymentService.class.getDeclaredAnnotation(AuditPolicy.class));
        // null: PaymentService không trực tiếp khai báo @AuditPolicy.

        AuditPolicy local =
                CustomService.class.getAnnotation(AuditPolicy.class);

        System.out.println(local.level());   // RELAXED
        System.out.println(local.enabled()); // false
    }
}
```

Quan sát:

1. `PaymentService` không khai báo `@AuditPolicy`, nên reflection tìm lên `IntermediateService`, rồi `BaseService`; nó trả về annotation `@AuditPolicy(level = "STRICT")` ở lớp cha.
2. `PaymentService.class.getDeclaredAnnotation(...)` trả `null` bởi vì phương thức này chỉ tìm annotation **trực tiếp trên chính lớp**.
3. `CustomService` có khai báo `@AuditPolicy` riêng, nên annotation của lớp đó được chọn; **không kết hợp** giá trị của lớp cha với giá trị của lớp con.
4. `enabled()` tại `PaymentService` nhận giá trị mặc định `true` của annotation; tại `CustomService` nhận `false` được khai báo tường minh.

### 3.1. Sơ đồ tra cứu

```mermaid
flowchart TD
    A["PaymentService: không khai báo @AuditPolicy"] --> B["IntermediateService: không khai báo"]
    B --> C["BaseService: @AuditPolicy(level = STRICT)"]
    C --> D["Trả về annotation từ BaseService"]

    E["CustomService: @AuditPolicy(level = RELAXED)"] --> F["Trả về annotation tại CustomService"]
```

Đây là mô hình **đi lên chuỗi superclass**. Reflection ngừng tìm đối với loại annotation đó tại lớp đầu tiên có annotation phù hợp.

## 4. Quy tắc tra cứu chi tiết khi sử dụng reflection

Với một kiểu annotation `A` có `@Inherited`, khi gọi `SomeClass.class.getAnnotation(A.class)`:

1. Nếu `SomeClass` có annotation `A` được khai báo trực tiếp, kết quả là annotation tại chính lớp đó.
2. Nếu không, cơ chế tìm theo từng superclass trực tiếp cho đến khi gặp một annotation `A` phù hợp.
3. Nếu đến cuối chuỗi lớp cha mà không thấy, kết quả là `null`.
4. Nếu `A` **không** được đánh dấu `@Inherited`, việc tra cứu qua superclass không diễn ra theo quy tắc kế thừa annotation này.

Có thể hình dung thứ tự:

```text
SpecializedService
    ↓ extends
ConfiguredService      @AuditPolicy(level = "STRICT")
    ↓ extends
BaseService            @AuditPolicy(level = "BASIC")
    ↓ extends
Object

SpecializedService.class.getAnnotation(AuditPolicy.class)
→ lấy chính sách STRICT từ ConfiguredService,
  vì đây là superclass gần nhất có @AuditPolicy.
```

Mỗi kiểu annotation được xét theo quy tắc riêng. Một lớp con có thể khai báo `@AuditPolicy` nhưng vẫn kế thừa **một kiểu annotation khác** có `@Inherited` từ lớp cha. Việc khai báo một annotation không tự chặn mọi annotation khác.

### 4.1. Annotation cùng kiểu tại lớp con thay thế hoàn toàn annotation ở lớp cha

Xét một annotation có hai phần tử:

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface CachePolicy {
    int ttlSeconds() default 60;
    boolean enabled() default true;
}

@CachePolicy(ttlSeconds = 300, enabled = false)
class BaseRepository {
}

@CachePolicy(ttlSeconds = 30)
class ProductRepository extends BaseRepository {
}
```

`ProductRepository` có annotation trực tiếp với `ttlSeconds = 30`. Khi tra cứu trên lớp này, `enabled()` nhận giá trị **mặc định của kiểu annotation là `true`**, không tự lấy giá trị `false` từ `BaseRepository`.

```java
CachePolicy policy = ProductRepository.class.getAnnotation(CachePolicy.class);
System.out.println(policy.ttlSeconds()); // 30
System.out.println(policy.enabled());    // true
```

Không có hành vi “trộn cấu hình từng trường” mặc định. Nếu cần kế thừa một phần cấu hình và ghi đè một phần khác, chương trình hoặc framework phải thiết kế quy tắc hợp nhất riêng.

## 5. Phân biệt getAnnotation và getDeclaredAnnotation

Một sai lầm thường gặp là đọc annotation trực tiếp rồi kết luận rằng lớp con không có chính sách hiệu lực. Hai nhóm phương thức của `java.lang.Class` (qua `AnnotatedElement`) phục vụ mục đích khác nhau.

| API reflection | Có xét `@Inherited` qua superclass khi đối tượng là `Class`? | Kết quả đặc trưng |
|---|---|---|
| `clazz.getAnnotation(A.class)` | Có, với `A` mang `@Inherited` | Một annotation có hiệu lực hoặc `null` |
| `clazz.isAnnotationPresent(A.class)` | Có, theo logic của `getAnnotation` | `true`/`false` |
| `clazz.getAnnotations()` | Có | Mảng annotation hiện diện trực tiếp và được kế thừa theo quy tắc |
| `clazz.getDeclaredAnnotation(A.class)` | Không | Chỉ annotation trực tiếp trên lớp |
| `clazz.getDeclaredAnnotations()` | Không | Chỉ các annotation khai báo trực tiếp |
| `clazz.getAnnotationsByType(A.class)` | Có, theo quy tắc riêng cho repeatable annotations | Mảng annotation cùng kiểu, có xét kế thừa khi phù hợp |
| `clazz.getDeclaredAnnotationsByType(A.class)` | Không | Annotation trực tiếp/gián tiếp qua container, chỉ trên chính lớp |

Với annotation **không lặp lại** như `AuditPolicy` trong ví dụ trước:

```java
boolean available =
        PaymentService.class.isAnnotationPresent(
                InheritedDemo.AuditPolicy.class);
System.out.println(available); // true
```

Trong ví dụ gốc, `PaymentService` là nested class của `InheritedDemo`. Khi viết chương trình riêng, dùng tên kiểu được khai báo tương ứng với cấu trúc mã thực tế.

**Phân biệt “có thể tìm thấy” và “được khai báo trực tiếp”:** Khi `getAnnotation` trả về annotation của lớp cha, điều đó không đồng nghĩa annotation đã được chép vào class file của lớp con. `getDeclaredAnnotation` chính là cách kiểm tra nguồn khai báo trực tiếp.

**Lưu ý về API theo phiên bản:** `getAnnotation` và `getAnnotations` có từ lâu; nhóm phương thức `getDeclaredAnnotation`, `getAnnotationsByType` và `getDeclaredAnnotationsByType` có từ Java 8. Chúng vẫn là các API chuẩn nên được dùng phù hợp trong Java hiện đại.

## 6. Nếu không có @Inherited thì sao?

`@Retention(RUNTIME)` một mình chưa đủ để đưa annotation lên lớp con:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface LocalOnly {
}

@LocalOnly
class OriginalService {
}

class DerivedService extends OriginalService {
}
```

```java
System.out.println(
        OriginalService.class.isAnnotationPresent(LocalOnly.class)); // true

System.out.println(
        DerivedService.class.isAnnotationPresent(LocalOnly.class));  // false
```

Vì `LocalOnly` không có `@Inherited`, Java reflection mặc định không áp dụng quy tắc tìm annotation của nó trên superclass.

Điều này hữu ích khi metadata chỉ nên mô tả **lớp đã khai báo**, chẳng hạn một annotation dành cho công cụ phân tích cấu trúc cụ thể, nơi tự động áp dụng cho lớp con có thể tạo ra ý nghĩa sai.

## 7. Giới hạn quan trọng: không kế thừa từ interface

`@Inherited` **chỉ có hiệu lực trên chuỗi superclass của class**. Nó không làm cho một class nhận annotation từ interface mà class đó `implements`; cũng không khiến một interface nhận annotation từ interface cha mà nó `extends`.

Ví dụ:

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TransactionBoundary {
}

@TransactionBoundary
interface TransactionalService {
}

interface ExtendedService extends TransactionalService {
}

class AccountService implements TransactionalService {
}
```

```java
System.out.println(
        TransactionalService.class.isAnnotationPresent(
                TransactionBoundary.class)); // true: có trực tiếp

System.out.println(
        ExtendedService.class.isAnnotationPresent(
                TransactionBoundary.class)); // false

System.out.println(
        AccountService.class.isAnnotationPresent(
                TransactionBoundary.class)); // false
```

Cả `ExtendedService` và `AccountService` đều không trực tiếp khai báo `@TransactionBoundary`. Java reflection **không** duyệt đồ thị interface theo cơ chế `@Inherited`.

### 7.1. Nếu lớp cha triển khai interface có annotation?

```java
@TransactionBoundary
interface SecuredOperation {
}

class ParentService implements SecuredOperation {
}

class ChildService extends ParentService {
}
```

`ChildService.class.getAnnotation(TransactionBoundary.class)` vẫn trả `null`: dù có một đường đi qua interface, không lớp nào trong chuỗi `ChildService → ParentService → Object` trực tiếp mang annotation đó.

Nếu cần thừa hưởng thông tin từ interface, phải thiết kế quy tắc tra cứu riêng hoặc sử dụng một thư viện có hỗ trợ đúng ngữ nghĩa mong muốn. Không nên suy từ tên “Inherited” rằng nó tự đi qua mọi quan hệ kế thừa của Java.

## 8. Giới hạn: không tự kế thừa annotation trên method, field và constructor

Dấu `@Inherited` trên **kiểu annotation** chỉ ảnh hưởng việc tra cứu annotation khi đích là **khai báo lớp**. Khi cùng annotation được phép áp dụng lên method hoặc field, bản thân các annotation ở những vị trí ấy **không tự động chuyển sang method/field tương ứng của lớp con**.

Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.FIELD})
@interface Trace {
}

@Trace
class ParentWorker {
    @Trace
    public String label;

    @Trace
    public void execute() {
    }
}

class ChildWorker extends ParentWorker {
    public String label;

    @Override
    public void execute() {
    }
}
```

```java
System.out.println(
        ChildWorker.class.isAnnotationPresent(Trace.class)); // true

System.out.println(
        ChildWorker.class.getDeclaredMethod("execute")
                .isAnnotationPresent(Trace.class));          // false

System.out.println(
        ChildWorker.class.getDeclaredField("label")
                .isAnnotationPresent(Trace.class));          // false
```

Giải thích:

- Annotation `@Trace` trên **class** `ParentWorker` có thể được tra cứu từ `ChildWorker` vì `Trace` mang `@Inherited`.
- Phương thức `ChildWorker.execute()` là một phương thức ghi đè nhưng **không tự nhận** annotation của `ParentWorker.execute()`.
- Trường `ChildWorker.label` che khuất trường cùng tên ở lớp cha nhưng **không tự nhận** annotation của trường cha.
- Constructor không được kế thừa như method, và `@Inherited` cũng không tạo cơ chế kế thừa annotation của constructor.

**Sắc thái khi dùng reflection:** nếu lớp con **không override** một phương thức và gọi `Child.class.getMethod("method")`, reflection có thể trả về đối tượng `Method` đại diện cho phương thức khai báo trong lớp cha. Khi đó annotation nhìn thấy được là annotation gắn **thực sự trên phương thức của lớp cha**, không phải bằng chứng rằng `@Inherited` đã sao chép annotation sang một phương thức mới của lớp con.

Tương tự, việc nhìn thấy field kế thừa bằng `getField(...)` không mang nghĩa field mới được sinh ra cùng annotation. Hãy kiểm tra `getDeclaringClass()` của `Method` hoặc `Field` để biết nơi thực sự khai báo thành viên.

## 9. @Target.TYPE và phạm vi có hiệu lực không giống nhau

Một annotation được khai báo với `@Target(ElementType.TYPE)` có thể được dùng trên nhiều loại khai báo kiểu: class, interface, enum, annotation type và một số dạng kiểu khác mà Java hỗ trợ. Nhưng việc được **phép đặt** lên một kiểu chưa đồng nghĩa `@Inherited` sẽ làm nó **được truyền qua mọi quan hệ kiểu**.

| Nơi khai báo annotation | `@Target(TYPE)` có cho phép? | `@Inherited` có thể phát huy khi tra cứu lớp con? |
|---|---|---|
| Class cha | Có | Có, qua chuỗi superclass |
| Interface cha | Có | Không, không duyệt interface |
| Một interface được class triển khai | Có | Không, không duyệt `implements` |
| Enum | Có | Không thể mở rộng enum bằng subclass thông thường để nhận annotation |
| Annotation type | Có | Không tự tạo cơ chế kế thừa qua một kiểu annotation khác |
| Method hoặc field | Không, nếu chỉ có `TYPE` | Không; muốn đặt lên thành viên phải bổ sung target tương ứng, nhưng `@Inherited` vẫn không tác động lên thành viên |

Điểm then chốt là phân biệt **vị trí hợp lệ của annotation (`@Target`)** với **cơ chế tra cứu annotation (`@Inherited`)**.

Ngoài ra, khi lồng một class trong class được đánh dấu, việc lồng về mặt từ vựng **không phải quan hệ extends**, nên annotation cũng không tự được kế thừa:

```java
@Trace
class Outer {
    static class Nested {
    }
}

System.out.println(
        Outer.Nested.class.isAnnotationPresent(Trace.class)); // false
```

`Nested` nằm trong `Outer` nhưng không extends `Outer`. Ví dụ giả định `Trace` được phép dùng trên kiểu như định nghĩa trong mục 8.

## 10. @Inherited kết hợp với annotation lặp lại từ Java 8

Java 8 bổ sung `@Repeatable`, cho phép đặt cùng một kiểu annotation nhiều lần tại một phần tử chương trình. Với repeatable annotations, cần phân biệt **annotation lặp lại** và **container annotation** chứa mảng các annotation đó.

Nếu muốn annotation lặp lại được kế thừa trên các lớp con, hãy khai báo `@Inherited` nhất quán trên **cả repeatable annotation type và container type**.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Roles.class)
@interface Role {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Roles {
    Role[] value();
}

@Role("READER")
@Role("REVIEWER")
class BaseUser {
}

class DerivedUser extends BaseUser {
}

@Role("ADMIN")
class PrivilegedUser extends BaseUser {
}
```

Khi đọc qua `getAnnotationsByType`:

```java
Role[] inheritedRoles =
        DerivedUser.class.getAnnotationsByType(Role.class);
System.out.println(inheritedRoles.length);       // 2
System.out.println(inheritedRoles[0].value());    // READER
System.out.println(inheritedRoles[1].value());    // REVIEWER

Role[] directRoles =
        PrivilegedUser.class.getAnnotationsByType(Role.class);
System.out.println(directRoles.length);          // 1
System.out.println(directRoles[0].value());      // ADMIN
```

Giải thích:

- Java có thể lưu hai `@Role` lặp lại qua một annotation chứa `@Roles`.
- `getAnnotationsByType(Role.class)` hỗ trợ đọc cả annotation khai báo trực tiếp và dạng chứa trong container, đồng thời xét kế thừa theo quy tắc của repeatable annotations.
- `DerivedUser` không có `@Role` của chính nó, nên lấy hai vai trò từ `BaseUser`.
- `PrivilegedUser` có `@Role("ADMIN")` trực tiếp, nên tập annotation của lớp con được ưu tiên và **không tự hợp nhất** với hai vai trò của lớp cha.

**Cảnh báo thiết kế:** `@Inherited` không có nghĩa “luôn cộng dồn” các annotation trên mọi lớp cha. Nếu muốn tổng hợp vai trò từ nhiều tầng, cần xây dựng quy tắc merge riêng, cân nhắc thứ tự ưu tiên và xử lý trùng lặp.

Về đặc tả, khi một **repeatable annotation type** được đánh dấu `@Inherited` thì container annotation type của nó cũng phải có `@Inherited`. Kết hợp này là kiến thức Java 8+ vẫn quan trọng trong Java hiện đại.

### 10.1. Tại sao không chỉ dùng getAnnotation cho annotation lặp lại?

Với annotation lặp lại, `getAnnotation(Role.class)` không phải API thích hợp để lấy **toàn bộ** các vai trò. Khi hai annotation trực tiếp được thể hiện bằng container, một lời gọi `getAnnotation(Role.class)` không tự giải nén mảng vai trò cho người gọi. Hãy sử dụng `getAnnotationsByType(Role.class)` nếu yêu cầu là đọc tất cả giá trị thuộc một kiểu repeatable.

## 11. Khi nào nên dùng @Inherited?

**Trường hợp phù hợp:** Một annotation định nghĩa **chính sách mặc định của cả một nhánh kế thừa class**, chẳng hạn cấu hình để một bộ phân tích reflection áp dụng cho tất cả các lớp chuyên biệt của một base class.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Audited {
    String category();
}

@Audited(category = "BILLING")
class BillingService {
}

class InvoiceService extends BillingService {
}
```

Nếu một công cụ chủ động đọc `InvoiceService.class.getAnnotation(Audited.class)`, nó có thể thấy `category = "BILLING"` mà không cần khai báo lại.

**Trường hợp cần cân nhắc:** Một annotation chỉ nên áp dụng cho lớp được đánh dấu rõ ràng, hoặc logic mang tính quy ước của framework, ví dụ tìm metadata từ interface, method override hay các meta-annotation. Chỉ đặt `@Inherited` chưa đủ để hiện thực các quy tắc đó.

Ba câu hỏi trước khi thêm `@Inherited`:

1. Chính sách này có **thực sự an toàn để mọi subclass nhận mặc định** không?
2. Thành phần đọc annotation có đang dùng API reflection với ngữ nghĩa tra cứu có xét `@Inherited`, hay chỉ quét các khai báo trực tiếp?
3. Khi subclass khai báo lại annotation, hệ thống sẽ coi đó là **thay thế** hoàn toàn hay muốn **hợp nhất** từng thuộc tính?

Không nên gắn `@Inherited` chỉ vì tên meta-annotation nghe giống “kế thừa toàn diện”. Nó phải khớp với cách thành phần đọc metadata xử lý class hierarchy.

## 12. Khi cần tra cứu interface hoặc method: thiết kế chính sách riêng

Java reflection chuẩn không tự biến `@Inherited` thành cơ chế tìm annotation trên mọi quan hệ của hệ thống kiểu. Khi yêu cầu nghiệp vụ thực sự đòi hỏi tìm trên interface, có thể viết một bộ tra cứu chuyên biệt hoặc dùng thư viện/framework có API xác định rõ chính sách đó.

Ví dụ đơn giản để minh họa **chủ động duyệt interface** (chỉ kiểm tra các interface trực tiếp):

```java
import java.lang.annotation.Annotation;

static <A extends Annotation> A findOnDirectInterfaces(
        Class<?> type, Class<A> annotationType) {

    for (Class<?> contract : type.getInterfaces()) {
        A annotation = contract.getDeclaredAnnotation(annotationType);
        if (annotation != null) {
            return annotation;
        }
    }
    return null;
}
```

Đây **không phải hành vi của `@Inherited`**; nó là quy tắc ứng dụng tự quyết định. Phương thức trên chưa đệ quy qua superinterfaces, chưa duyệt interfaces từ superclass và chưa định nghĩa cách chọn khi có nhiều interface đều mang cùng kiểu annotation.

Nếu yêu cầu lớn hơn, cần quy định rõ:

- Có tìm theo superclass, superinterface và interface của superclass hay không?
- Khi có nhiều nguồn, thứ tự ưu tiên và quy tắc giải quyết xung đột là gì?
- Có đọc meta-annotation và repeatable annotation không?
- Có cần cache kết quả theo `Class<?>` hoặc class loader không, và cơ chế vô hiệu hóa cache ra sao?

Một số framework có quy tắc tìm annotation tổng hợp (*merged annotations*) phong phú hơn reflection chuẩn. **Phải đọc hợp đồng của API framework đang dùng** trước khi suy luận rằng chỉ cần thêm `@Inherited` sẽ tạo đúng hành vi mong muốn.

## 13. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân phổ biến | Hướng xử lý |
|---|---|---|
| `Subclass.class.getAnnotation(A.class)` trả `null` | `A` không có `@Inherited` | Nếu chính sách cho phép kế thừa qua superclass, thêm `@Inherited` vào khai báo annotation |
| Reflection không thấy annotation dù có `@Inherited` | Annotation không được giữ ở runtime | Khai báo `@Retention(RetentionPolicy.RUNTIME)` |
| Class triển khai interface không thấy annotation trên interface | `@Inherited` không duyệt `implements` | Tự định nghĩa cơ chế tìm interface khi thật sự cần |
| Method override không thấy annotation của method cha | `@Inherited` không áp dụng cho method | Khai báo lại hoặc dùng bộ tìm kiếm method hierarchy riêng |
| `getDeclaredAnnotation` ở subclass trả `null` | Phương thức này cố ý chỉ đọc annotation trực tiếp | Dùng `getAnnotation` khi muốn xét inheritance |
| Subclass khai báo một phần cấu hình và mất thông tin từ cha | Annotation cùng kiểu tại subclass thay thế toàn bộ annotation của cha | Thiết kế giá trị mặc định hoặc quy tắc merge chủ động |
| Annotation lặp lại không đọc đủ bằng `getAnnotation` | Các lần lặp có thể được chứa trong container | Dùng `getAnnotationsByType` |
| Kết quả không như mong đợi ở framework | API framework có chính sách quét khác Java reflection | Kiểm tra nguồn metadata, thứ tự ưu tiên và loại API đang gọi |

**Một phép kiểm tra nhanh, dễ tái hiện:** Viết một base class có `@A`, subclass không có `@A`, rồi so sánh `getAnnotation` và `getDeclaredAnnotation`. Thêm một interface có `@A` để quan sát giới hạn. Cuối cùng khai báo trực tiếp `@A` ở subclass để kiểm tra nguyên tắc ưu tiên.

## 14. Thực hành từng bước

**Tình huống:** Hệ thống thực thi tác vụ có annotation `@ExecutionPolicy` xác định `timeoutSeconds` và `retryable`. Mục tiêu là để các tác vụ kế thừa chính sách mặc định từ lớp cơ sở, còn tác vụ đặc biệt được quyền khai báo lại.

### Bài tập A: Kế thừa qua class hierarchy

1. Tạo `@ExecutionPolicy` với `@Inherited`, `@Retention(RUNTIME)`, `@Target(TYPE)`, có hai phần tử `int timeoutSeconds() default 30` và `boolean retryable() default false`.
2. Đặt `@ExecutionPolicy(timeoutSeconds = 120, retryable = true)` trên `BaseJob`.
3. Tạo `ImportJob extends BaseJob` không mang annotation trực tiếp.
4. Dùng `getAnnotation`, `getDeclaredAnnotation` và `isAnnotationPresent` để chứng minh `ImportJob` nhận chính sách từ lớp cha nhưng không có annotation khai báo trực tiếp.
5. Tạo `FastJob extends BaseJob` với `@ExecutionPolicy(timeoutSeconds = 10)`. Quan sát rằng `retryable()` của `FastJob` là `false` theo **default của annotation type**, không phải `true` từ `BaseJob`.

### Bài tập B: Interface và override

1. Tạo `interface ScheduledJob` có `@ExecutionPolicy(timeoutSeconds = 60)`.
2. Tạo `class ScheduleRunner implements ScheduledJob`. Xác minh `ScheduleRunner.class.getAnnotation(ExecutionPolicy.class) == null` nếu không có superclass mang annotation.
3. Bổ sung `@Target({TYPE, METHOD})` để đặt cùng annotation trên một method của lớp cha.
4. Override method đó trong lớp con nhưng không gắn annotation. Kiểm tra annotation bằng `getDeclaredMethod(...).getAnnotation(...)`.
5. Giải thích tại sao kết quả hai trường hợp không phải lỗi của reflection.

### Bài tập C: Repeatable annotations

1. Tạo `@Role` cùng container `@Roles` mang `@Inherited` và `@Retention(RUNTIME)`.
2. Gắn hai `@Role` trên lớp cha; lớp con không khai báo vai trò.
3. Dùng `getAnnotationsByType(Role.class)` để thu được hai vai trò.
4. Đặt một `@Role` trực tiếp trên lớp con và so sánh kết quả. Giải thích vì sao không có tự động cộng dồn.

**Tiêu chí hoàn thành:** Phân biệt được annotation *declared* và *inherited*, biết chính xác phạm vi superclass, giải thích được việc một annotation khai báo trực tiếp thay thế annotation cùng kiểu từ lớp cha, và lựa chọn đúng reflection API cho annotation thường và annotation repeatable.

## 15. Ghi nhớ trọng tâm

- `@Inherited` là **meta-annotation trên kiểu annotation**, giới thiệu từ Java 5 và vẫn dùng trong Java hiện đại.
- Khi tìm annotation trên **class** bằng các API reflection phù hợp, annotation mang `@Inherited` có thể được lấy từ **superclass gần nhất** có annotation đó.
- Nó **không** làm annotation xuất hiện trong `getDeclaredAnnotations()` của subclass, không sao chép metadata và không trộn thuộc tính giữa lớp cha/lớp con.
- Nó **không** xét interface được implement, superinterface, annotation trên method override, field, constructor hoặc quan hệ nested class.
- Để đọc annotation lúc runtime, cần chú ý `@Retention(RUNTIME)`; `@Target(TYPE)` quyết định vị trí được gắn nhưng không mở rộng phạm vi kế thừa.
- `getAnnotation` / `isAnnotationPresent` xét kế thừa trên class; `getDeclaredAnnotation` / `getDeclaredAnnotations` chỉ kiểm tra nơi khai báo trực tiếp.
- Với annotation **repeatable** (từ Java 8), dùng `getAnnotationsByType` và khai báo `@Inherited` nhất quán cho annotation lặp lại và container của nó.
- Các framework có thể tự định nghĩa cách tìm metadata phức tạp hơn; cần hiểu API đang sử dụng để không nhầm với hành vi mặc định của ngôn ngữ.

### Tài liệu chuẩn

- [Java API — java.lang.annotation.Inherited](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Inherited.html)
- [Java API — java.lang.reflect.AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java API — java.lang.Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Java Language Specification, mục 9.6.4.3 — @Inherited](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.3)
- [Java Language Specification, mục 9.6.3 — Repeatable Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.3)
