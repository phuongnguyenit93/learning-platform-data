# Phân biệt annotation khai báo trực tiếp và annotation được kế thừa

Khi dùng annotation lúc chạy trong Java, cùng một câu hỏi “lớp này có annotation đó không?” có thể cho những kết quả khác nhau tùy **annotation được viết trực tiếp ở đâu**, **annotation có `@Inherited` hay không**, và **API reflection nào được gọi**. Sự khác biệt rất quan trọng trong các hệ thống dùng annotation để khai báo cấu hình, đăng ký thành phần hoặc đánh dấu đặc điểm của một lớp.

Từ Java 5, Java đã có annotation, `@Retention(RetentionPolicy.RUNTIME)`, `@Inherited` và API reflection như `getAnnotation`, `getAnnotations`, `getDeclaredAnnotations`. Các cơ chế này vẫn được sử dụng trong Java hiện đại. Từ Java 8, reflection có thêm `getDeclaredAnnotation` và các phương thức `...ByType` giúp truy vấn thuận tiện hơn, đặc biệt với repeatable annotations.

**Mục tiêu:** phân biệt annotation **khai báo trực tiếp** (declared/directly present) với annotation **được tìm thấy qua kế thừa** (inherited/present); biết khi nào `@Inherited` có tác dụng; chọn đúng API reflection; và tránh suy luận sai về annotation ở interface, phương thức hoặc hệ thống phân quyền.

## 1. Hai khái niệm cơ bản: khai báo trực tiếp và kế thừa

Xét một annotation đánh dấu nhóm dịch vụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServiceGroup {
    String value();
}
```

Áp dụng lên một lớp cha:

```java
@ServiceGroup("orders")
class BaseOrderService {
}

class ExpressOrderService extends BaseOrderService {
}
```

Trong ví dụ:

- `BaseOrderService` **khai báo trực tiếp** `@ServiceGroup("orders")`: annotation nằm trên khai báo lớp này trong mã nguồn.
- `ExpressOrderService` **không khai báo trực tiếp** `@ServiceGroup`: trên mã nguồn của lớp con không có dòng annotation đó.
- Vì kiểu annotation `ServiceGroup` được đánh dấu `@Inherited`, một số API reflection của `Class` có thể trả về annotation từ lớp cha khi truy vấn `ExpressOrderService`.

Kế thừa annotation ở đây là **quy tắc tìm kiếm metadata của reflection**. Trình biên dịch không sao chép một bản `@ServiceGroup` vào khai báo hoặc class file của từng lớp con. Vì vậy “được kế thừa” và “được khai báo trực tiếp” vẫn là hai trạng thái khác nhau.

## 2. Điều kiện để reflection nhìn thấy annotation từ lớp cha

Đối với một annotation gắn trên khai báo lớp, các yếu tố sau phải phù hợp:

| Thành phần | Vai trò |
| --- | --- |
| `@Target(ElementType.TYPE)` | Cho phép dùng annotation trên khai báo lớp (và các loại khai báo type tương ứng) |
| `@Retention(RetentionPolicy.RUNTIME)` | Giữ metadata để core reflection có thể đọc lúc chạy |
| `@Inherited` | Cho phép cơ chế tìm annotation ở `Class` xem xét lớp cha nếu lớp đang hỏi không khai báo annotation cùng kiểu |
| Quan hệ `extends` giữa các lớp | Cung cấp chuỗi lớp cha để reflection tra cứu |
| API reflection phù hợp | `getAnnotation` và `getAnnotations` có thể bao gồm annotation kế thừa; `getDeclaredAnnotation` và `getDeclaredAnnotations` chỉ kiểm tra khai báo trực tiếp |

`@Target`, `@Retention` và `@Inherited` trả lời **ba câu hỏi khác nhau**:

1. Annotation được phép đặt ở đâu?
2. Annotation được lưu giữ tới giai đoạn nào?
3. Khi truy vấn annotation của một lớp con, có thể lấy annotation từ lớp cha hay không?

**Chỉ có `@Inherited` là chưa đủ** nếu annotation không có `RUNTIME`. Nếu quên `@Retention`, mặc định là `RetentionPolicy.CLASS`; annotation có thể còn trong tệp `.class` nhưng core reflection không đọc được theo những ví dụ trong bài.

## 3. Ví dụ hoàn chỉnh: truy vấn trực tiếp và truy vấn có kế thừa

Ví dụ dưới đây có thể lưu trong một tệp `AnnotationInheritanceDemo.java` và chạy trên JDK hiện đại:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ModuleName {
    String value();
}

@ModuleName("billing")
class BaseModule {
}

class InvoiceModule extends BaseModule {
}

@ModuleName("invoicing")
class CustomizedInvoiceModule extends BaseModule {
}

public class AnnotationInheritanceDemo {
    public static void main(String[] args) {
        show("BaseModule", BaseModule.class);
        show("InvoiceModule", InvoiceModule.class);
        show("CustomizedInvoiceModule", CustomizedInvoiceModule.class);
    }

    private static void show(String label, Class<?> type) {
        ModuleName declared = type.getDeclaredAnnotation(ModuleName.class);
        ModuleName visible = type.getAnnotation(ModuleName.class);

        String declaredValue =
                declared == null ? "<none>" : declared.value();
        String visibleValue =
                visible == null ? "<none>" : visible.value();

        System.out.println(label + " declared=" + declaredValue
                + ", visible=" + visibleValue);
    }
}
```

Kết quả:

```text
BaseModule declared=billing, visible=billing
InvoiceModule declared=<none>, visible=billing
CustomizedInvoiceModule declared=invoicing, visible=invoicing
```

Ý nghĩa:

- `BaseModule.class.getDeclaredAnnotation(...)` trả về `@ModuleName("billing")` vì annotation được khai báo ngay trên lớp.
- `InvoiceModule.class.getDeclaredAnnotation(...)` trả về `null` vì lớp con không khai báo trực tiếp. `getAnnotation(...)` vẫn tìm thấy `@ModuleName("billing")` ở lớp cha nhờ `@Inherited`.
- `CustomizedInvoiceModule` khai báo `@ModuleName("invoicing")` riêng, nên `getAnnotation(...)` trả về annotation trực tiếp này. Annotation tương ứng từ lớp cha không thay thế cấu hình riêng của lớp con.

Chú ý: `Class.getDeclaredAnnotation(Class<A>)` được giới thiệu trong **Java 8**. Nếu làm việc với API cũ hơn, có thể duyệt mảng `getDeclaredAnnotations()` để tìm annotation khai báo trực tiếp. Với Java hiện đại, `getDeclaredAnnotation` thường dễ đọc hơn.

## 4. So sánh các API reflection

`java.lang.Class` triển khai `AnnotatedElement`, cung cấp các phương thức truy vấn annotation. Đối với **lớp** và **annotation không lặp lại**, có thể hiểu:

| API | Có thể trả về annotation khai báo trực tiếp? | Có thể thấy `@Inherited` từ lớp cha? | Không tìm thấy |
| --- | --- | --- | --- |
| `type.getDeclaredAnnotation(A.class)` | Có | Không | `null` |
| `type.getAnnotation(A.class)` | Có | Có | `null` |
| `type.isAnnotationPresent(A.class)` | Có | Có | `false` |
| `type.getDeclaredAnnotations()` | Có (mảng các annotation trực tiếp) | Không | Mảng rỗng |
| `type.getAnnotations()` | Có | Có (các annotation thừa kế theo quy tắc `@Inherited`) | Mảng rỗng |
| `type.getDeclaredAnnotationsByType(A.class)` | Có, bao gồm các annotation lặp lại theo cơ chế `@Repeatable` | Không | Mảng rỗng |
| `type.getAnnotationsByType(A.class)` | Có, bao gồm các annotation lặp lại theo cơ chế `@Repeatable` | Có trong điều kiện kế thừa tương ứng | Mảng rỗng |

Hai phương thức `getDeclaredAnnotation` và `getDeclaredAnnotationsByType`, cùng `getAnnotationsByType`, có từ **Java 8**. Các phương thức dạng `ByType` còn xử lý **repeatable annotations**; trường hợp lặp có quy tắc về container annotation, không nên suy ra mọi kết quả chỉ từ các hàng đơn giản của bảng.

### `isAnnotationPresent` có nghĩa gì?

```java
boolean visible = InvoiceModule.class
        .isAnnotationPresent(ModuleName.class); // true

boolean directlyDeclared = InvoiceModule.class
        .getDeclaredAnnotation(ModuleName.class) != null; // false
```

`isAnnotationPresent` tương đương về ý nghĩa với kiểm tra `getAnnotation(...) != null` trong trường hợp thông thường. Vì vậy, **“present” không có nghĩa “được khai báo ngay trên lớp này”**.

Khi mã nghiệp vụ cần phân biệt hai trường hợp, đừng chỉ dùng `isAnnotationPresent`:

```java
static boolean declaresOwnModuleName(Class<?> type) {
    return type.getDeclaredAnnotation(ModuleName.class) != null;
}

static boolean hasEffectiveModuleName(Class<?> type) {
    return type.getAnnotation(ModuleName.class) != null;
}
```

Hai hàm mô tả hai ý nghĩa khác nhau; không nên đặt tên chung chung như `hasAnnotation` khi chính sách phụ thuộc vào việc annotation trực tiếp hay được kế thừa.

## 5. Chỉ `@Inherited` mới bật kế thừa annotation trên lớp

Không phải annotation nào cũng được reflection tìm ở lớp cha. Xét kiểu annotation **không có** `@Inherited`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface LocalRegistration {
}

@LocalRegistration
class RegisteredParent {
}

class UnregisteredChild extends RegisteredParent {
}
```

Kết quả:

```java
System.out.println(
        RegisteredParent.class.isAnnotationPresent(LocalRegistration.class)
); // true

System.out.println(
        UnregisteredChild.class.isAnnotationPresent(LocalRegistration.class)
); // false
```

Ngay cả khi `UnregisteredChild extends RegisteredParent`, annotation này không được báo là hiện diện trên lớp con, vì kiểu `LocalRegistration` không có `@Inherited`.

Đây thường là lựa chọn hợp lý cho các annotation có ý nghĩa **đăng ký chính lớp được đánh dấu**, chẳng hạn mỗi lớp phải khai báo rõ ràng việc tham gia một cơ chế xử lý. Ngược lại, annotation mô tả một đặc điểm chung của **cả họ lớp** có thể phù hợp với `@Inherited` nếu không có yêu cầu khai báo riêng.

## 6. Lớp cha nhiều cấp và khai báo lại trên lớp con

`@Inherited` cho phép reflection đi dọc **chuỗi các superclass**, không chỉ một lớp cha trực tiếp:

```java
@ModuleName("base")
class RootModule {
}

class IntermediateModule extends RootModule {
}

class LeafModule extends IntermediateModule {
}
```

```java
System.out.println(
        LeafModule.class.getAnnotation(ModuleName.class).value()
); // base

System.out.println(
        LeafModule.class.getDeclaredAnnotation(ModuleName.class)
); // null
```

Khi một lớp ở giữa chuỗi khai báo lại annotation cùng kiểu, lớp con sẽ nhìn thấy khai báo **gần nhất**:

```java
@ModuleName("base")
class Root {
}

@ModuleName("middle")
class Middle extends Root {
}

class Leaf extends Middle {
}

System.out.println(
        Leaf.class.getAnnotation(ModuleName.class).value()
); // middle
```

Các lệnh gọi `System.out.println(...)` này cần nằm trong phương thức hoặc khối hợp lệ của một lớp Java. Các khai báo enum/annotation/lớp trong các ví dụ là độc lập về ý tưởng và có thể gộp vào tệp demo khi đặt đúng vị trí.

**Nguyên tắc:** annotation trực tiếp trên lớp đang hỏi được ưu tiên; nếu không có, reflection mới xét những superclass theo quy tắc `@Inherited`. Việc truy vấn không làm thay đổi tệp `.class` của lớp con.

## 7. `@Inherited` không áp dụng cho interface

Một hiểu lầm phổ biến là interface được annotate thì các lớp triển khai interface sẽ tự nhìn thấy annotation đó nhờ `@Inherited`. **Điều này không đúng với cơ chế reflection chuẩn của Java.**

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ApiContract {
}

@ApiContract
interface PaymentGateway {
}

class BankGateway implements PaymentGateway {
}
```

Quan sát:

```java
System.out.println(
        PaymentGateway.class.isAnnotationPresent(ApiContract.class)
); // true

System.out.println(
        BankGateway.class.isAnnotationPresent(ApiContract.class)
); // false
```

`BankGateway` **implements** `PaymentGateway`, nhưng `@Inherited` chỉ điều khiển tra cứu dọc **quan hệ kế thừa superclass của lớp**, không đi theo quan hệ implement interface. Ngay cả một interface con `extends PaymentGateway` cũng không tự kế thừa annotation theo `@Inherited`.

Một số framework có **quy tắc tìm annotation riêng** và có thể cố ý quét cả interface. Khi làm việc với framework, phải dựa vào hợp đồng của framework đó; không được đồng nhất nó với hành vi `Class.getAnnotation` của Java.

## 8. `@Inherited` không làm annotation của phương thức được kế thừa

`@Inherited` chỉ có tác dụng đặc biệt khi truy vấn **annotation trên khai báo class**. Nó không khiến một phương thức override tự có annotation của phương thức bị override.

Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface AuditedAction {
}

class BaseHandler {
    @AuditedAction
    public void handle() {
    }
}

class OverrideHandler extends BaseHandler {
    @Override
    public void handle() {
    }
}
```

Kiểm tra:

```java
import java.lang.reflect.Method;

Method parentMethod = BaseHandler.class.getMethod("handle");
Method childMethod = OverrideHandler.class.getMethod("handle");

System.out.println(
        parentMethod.isAnnotationPresent(AuditedAction.class)
); // true

System.out.println(
        childMethod.isAnnotationPresent(AuditedAction.class)
); // false
```

`OverrideHandler.handle()` là **một khai báo phương thức khác**; `@Inherited` không sao chép `@AuditedAction` vào nó. Nếu hệ thống cần tính metadata của các phương thức bị override, phải chủ động duyệt các phương thức liên quan trong chuỗi lớp cha, áp dụng quy tắc ưu tiên của chính hệ thống.

### Một điểm dễ gây nhầm với `getMethod`

Nếu lớp con **không override** phương thức:

```java
class PlainHandler extends BaseHandler {
}

Method method = PlainHandler.class.getMethod("handle");
System.out.println(method.getDeclaringClass() == BaseHandler.class); // true
System.out.println(method.isAnnotationPresent(AuditedAction.class)); // true
```

Ở đây `getMethod("handle")` tìm thấy **phương thức public được kế thừa và khai báo trong `BaseHandler`**. Do `Method` trả về thực chất mô tả phương thức của lớp cha, nó vẫn có `@AuditedAction`. Kết quả **không chứng minh** annotation của phương thức đã được `@Inherited` truyền sang một khai báo mới ở lớp con.

Nếu cần kiểm tra chỉ những phương thức do lớp con **khai báo**, dùng `getDeclaredMethod(...)` và xử lý `NoSuchMethodException` nếu không có.

## 9. `getAnnotations` và `getDeclaredAnnotations` có thể cho kết quả khác nhau

Giả sử một lớp con có thêm annotation của riêng mình:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface InternalOnly {
}

@ModuleName("base")
class ParentComponent {
}

@InternalOnly
class ChildComponent extends ParentComponent {
}
```

`ChildComponent.class.getDeclaredAnnotations()` chỉ bao gồm `@InternalOnly`. Trong khi đó, `ChildComponent.class.getAnnotations()` có thể trả về cả `@InternalOnly` **và** `@ModuleName("base")` do `@ModuleName` có `@Inherited`.

Để quan sát theo từng kiểu, có thể viết:

```java
Class<?> type = ChildComponent.class;

System.out.println(
        type.getDeclaredAnnotation(InternalOnly.class) != null
); // true

System.out.println(
        type.getDeclaredAnnotation(ModuleName.class) != null
); // false

System.out.println(
        type.getAnnotation(ModuleName.class) != null
); // true
```

**Đừng dựa vào thứ tự các phần tử** trong mảng trả về từ `getAnnotations()` hay `getDeclaredAnnotations()`. Nếu cần tìm annotation cụ thể, hãy truy vấn theo **kiểu annotation**, hoặc duyệt mảng và kiểm tra `annotation.annotationType()`.

### Phân biệt truy vấn theo phần tử

Các API như `getAnnotation` xuất hiện trên nhiều loại `AnnotatedElement`, nhưng quy tắc kế thừa được mô tả trong bài áp dụng cho **annotation trên class**:

| Đối tượng được truy vấn | Dùng khi cần metadata của | `@Inherited` tự động tìm ở lớp cha? |
| --- | --- | --- |
| `Class<?>` | Khai báo lớp | Có, nếu kiểu annotation được đánh dấu `@Inherited` và đủ điều kiện |
| `Method` | Một khai báo phương thức cụ thể | Không |
| `Field` | Một khai báo trường cụ thể | Không |
| `Constructor<?>` | Một khai báo constructor | Không |
| `Parameter` (Java 8+) | Một khai báo tham số được phản chiếu | Không |

Ngoài ra, `@Inherited` không thay thế cơ chế phản chiếu các **type-use annotations**, repeatable annotations hoặc quy tắc riêng của framework. Phải chọn API phù hợp với đúng vị trí annotation được khai báo.

## 10. Ghi chú về repeatable annotations từ Java 8

Java 8 hỗ trợ `@Repeatable`, cho phép gắn nhiều annotation cùng kiểu lên một khai báo. Reflection từ Java 8 có thêm:

```java
type.getAnnotationsByType(Label.class);
type.getDeclaredAnnotationsByType(Label.class);
```

Các API này biết cách lấy nhiều annotation thông qua **container annotation** của `@Repeatable`. Vì vậy, chúng khác `getAnnotation`/`getDeclaredAnnotation` khi có nhiều lần khai báo cùng kiểu.

Khi một loại annotation vừa `@Repeatable` vừa `@Inherited`, cần hiểu thêm quy tắc container và việc một lớp khai báo annotation trực tiếp có thể ảnh hưởng đến tìm kiếm ở superclass. Không nên chỉ cộng tất cả annotation của lớp cha vào lớp con một cách thủ công rồi gọi đó là ngữ nghĩa `@Inherited`.

Với các marker **không lặp lại**, bảng ở phần 4 và những ví dụ `@ModuleName` là cơ sở rõ ràng nhất. Nếu triển khai metadata framework có repeatable annotations, cần dựa vào API `...ByType` và kiểm thử đúng trường hợp có container, khai báo trực tiếp và lớp cha.

## 11. Ứng dụng thực tế và lưu ý thiết kế

### 11.1. Khi nào nên dùng `@Inherited`?

`@Inherited` phù hợp nếu một annotation mô tả **đặc điểm mặc định của cả họ lớp** và cho phép lớp con kế thừa cấu hình khi chưa khai báo gì khác.

Ví dụ một hệ thống có thể dùng `@ModuleName` làm nhãn nhóm mặc định cho các lớp con:

```java
static String effectiveModuleName(Class<?> type) {
    ModuleName annotation = type.getAnnotation(ModuleName.class);
    return annotation == null ? "unknown" : annotation.value();
}
```

Đối với thành phần phải **đăng ký độc lập**, cần kiểm tra annotation khai báo trực tiếp:

```java
static boolean hasOwnRegistration(Class<?> type) {
    return type.getDeclaredAnnotation(ModuleName.class) != null;
}
```

Hai quy tắc này có mục đích khác nhau. Người thiết kế API nên ghi rõ hợp đồng: “cấu hình có thể kế thừa” hay “mỗi lớp phải khai báo trực tiếp”.

### 11.2. Thận trọng khi annotation liên quan đến bảo mật

Annotation dùng để mô tả quyền truy cập, điều kiện kiểm tra hoặc vai trò cần cân nhắc kỹ trước khi gắn `@Inherited`. Một lớp con mới có thể bất ngờ **thừa hưởng metadata** từ lớp cha dù tác giả lớp con không khai báo tường minh.

Điều đó không có nghĩa `@Inherited` tự động cấp quyền: annotation chỉ là metadata. Việc cấp hoặc từ chối quyền vẫn phụ thuộc vào code/framework diễn giải annotation, cấu hình, danh tính người dùng và tài nguyên được yêu cầu. Hệ thống bảo mật phải quyết định rõ **có chấp nhận kế thừa chính sách hay không**, kiểm tra tại nơi thực thi và có test cho lớp con mới.

### 11.3. Khác biệt giữa Java reflection và framework scanning

Một framework có thể triển khai cơ chế quét riêng: đọc annotation trên interface, trên phương thức bị override, trên superclass hoặc annotation tổng hợp (meta-annotation). Điều đó có thể mở rộng hành vi so với `Class.getAnnotation` và `Method.getAnnotation` của JDK.

Khi một annotation “được nhìn thấy” trong framework, cần biết framework đã dùng **quy tắc quét nào**. Không thể chỉ dựa vào `@Inherited` để suy ra kết quả của mọi thư viện.

### 11.4. Tránh hiểu nhầm khi kế thừa trong source code và class file

Một annotation kế thừa theo reflection không trở thành annotation **khai báo trực tiếp** trên lớp con. Khi dùng công cụ xem class file như `javap -v`, annotation trực tiếp của lớp cha nằm ở class file lớp cha; không có bảo đảm rằng metadata đó được sao chép thành annotation trực tiếp trong class file lớp con.

Vì vậy, nếu một công cụ chỉ đọc `Child.class` mà không duyệt superclass, nó có thể không tìm thấy annotation vốn được `Class.getAnnotation` trả về trong quá trình chạy.

## 12. Bài tập thực hành

### Bài 1 — Trực tiếp hay kế thừa?

Cho:

```java
@ModuleName("root")
class Parent {
}

class Child extends Parent {
}

@ModuleName("child")
class ChildOverride extends Parent {
}
```

Dự đoán:

```java
Parent.class.getDeclaredAnnotation(ModuleName.class) != null
Child.class.getDeclaredAnnotation(ModuleName.class) != null
Child.class.getAnnotation(ModuleName.class).value()
ChildOverride.class.getAnnotation(ModuleName.class).value()
```

**Đáp án:** lần lượt là `true`, `false`, `"root"`, `"child"`. Annotation khai báo trên lớp con được ưu tiên khi truy vấn annotation cùng kiểu.

### Bài 2 — Bỏ `@Inherited` sẽ thay đổi gì?

Giả sử xóa `@Inherited` khỏi kiểu annotation `ModuleName`, vẫn giữ `@Retention(RUNTIME)`, rồi biên dịch lại các lớp.

**Hỏi:** `Child.class.getAnnotation(ModuleName.class)` là gì?

**Đáp án:** `null`, vì `Child` không khai báo trực tiếp annotation và kiểu annotation không bật ngữ nghĩa kế thừa cho reflection. `Parent.class.getAnnotation(ModuleName.class)` vẫn đọc được annotation trực tiếp của `Parent`.

### Bài 3 — Interface và method

`@ApiContract` được đặt trên interface `PaymentGateway` và có `@Inherited`. `@AuditedAction` đặt trên `BaseHandler.handle()` cũng có `@Inherited`.

**Hỏi:** vì sao `BankGateway.class.isAnnotationPresent(ApiContract.class)` và `OverrideHandler.class.getMethod("handle").isAnnotationPresent(AuditedAction.class)` đều là `false`?

**Đáp án:** `@Inherited` không đi qua quan hệ `implements` của interface và không truyền annotation sang khai báo phương thức override. Trường hợp `PlainHandler` không override có thể cho kết quả khác vì `getMethod` trả về chính phương thức khai báo ở lớp cha.

### Bài 4 — Chọn API phù hợp

Một công cụ cần:

1. Biết lớp có **tự khai báo** annotation `@ModuleName` không.
2. Lấy tên module **hiệu lực** cho lớp, cho phép kế thừa từ superclass.
3. Chỉ lấy các annotation **khai báo trực tiếp** để hiển thị trong công cụ tài liệu.

**Đáp án:** (1) `getDeclaredAnnotation(ModuleName.class) != null`; (2) `getAnnotation(ModuleName.class)` rồi đọc `value()` nếu khác `null`; (3) `getDeclaredAnnotations()`.

## Ghi nhớ

- **Khai báo trực tiếp** là annotation viết trên chính phần tử đang xét; **được kế thừa** là annotation được API reflection tìm thấy từ superclass theo quy tắc `@Inherited`.
- `getDeclaredAnnotation` và `getDeclaredAnnotations` chỉ quan sát metadata trực tiếp; `getAnnotation`, `isAnnotationPresent` và `getAnnotations` có thể thấy annotation kế thừa trên **class**.
- `@Inherited` yêu cầu annotation có thể nhìn thấy tại runtime khi sử dụng core reflection; nó **không** áp dụng cho interface hoặc annotation của phương thức override.
- Lớp con khai báo annotation cùng kiểu sẽ dùng annotation trực tiếp của mình khi gọi `getAnnotation`.
- Reflection API thông thường và cơ chế quét annotation của framework có thể cho kết quả khác nhau; luôn kiểm tra hợp đồng của consumer.
- Khi metadata liên quan đến phân quyền, cấu hình quan trọng hoặc đăng ký thành phần, cần quyết định tường minh có cho phép kế thừa hay yêu cầu khai báo trên từng lớp.
