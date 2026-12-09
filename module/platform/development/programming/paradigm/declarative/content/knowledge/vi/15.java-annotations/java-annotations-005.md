# Annotation lặp lại, kế thừa và giới hạn lan truyền metadata

Java annotation là metadata gắn với các phần tử của chương trình như class, method, field, parameter hoặc type use. Compiler, annotation processor, thư viện reflection và framework có thể đọc metadata đó để kiểm tra, sinh mã hoặc điều khiển hành vi ứng dụng.

Hai tính năng thường bị hiểu rộng hơn phạm vi thật của chúng là **annotation lặp lại** (*repeatable annotations*) và **annotation kế thừa** (*inherited annotations*). `@Repeatable` cho phép khai báo nhiều annotation cùng loại tại một vị trí. `@Inherited` cho phép một số annotation trên class được nhìn thấy qua chuỗi lớp cha khi dùng reflection. Chúng giải quyết hai vấn đề khác nhau và không khiến metadata tự động lan truyền đến mọi phần tử liên quan.

Muốn dùng annotation chính xác, cần hiểu cả kiểu annotation, container, `@Target`, `@Retention`, API reflection và quy tắc kế thừa của Java. Framework có thể bổ sung cách tìm kiếm hoặc hợp nhất metadata riêng, nhưng hành vi đó không nên bị nhầm với ngữ nghĩa của ngôn ngữ Java.

## 1. Annotation là metadata có kiểu

Annotation được khai báo bằng `@interface`:

```java
public @interface Audited {
    String value();
}
```

Sau đó có thể gắn annotation vào phần tử phù hợp:

```java
@Audited("account-update")
public class AccountService {
}
```

Annotation không tự thực hiện hành động. Nó chỉ cung cấp metadata. Compiler, annotation processor, reflection code hoặc framework phải chủ động đọc và diễn giải metadata đó.

Ví dụ, `@Override` được compiler dùng để kiểm tra một method có thật sự override method trong kiểu cha hay không. Một annotation tùy chỉnh như `@Audited` không tự ghi audit log nếu không có processor, interceptor hoặc mã runtime triển khai hành vi đó.

### 1.1. Các thành phần ảnh hưởng khả năng nhìn thấy annotation

Ba meta-annotation quan trọng:

- `@Target`: giới hạn vị trí annotation được phép gắn.
- `@Retention`: xác định metadata tồn tại đến giai đoạn nào.
- `@Inherited`: xác định một quy tắc kế thừa đặc biệt đối với annotation trên class.

`@Repeatable` khai báo annotation có thể xuất hiện nhiều lần tại cùng vị trí thông qua một kiểu container.

Các meta-annotation này có trách nhiệm riêng. `@Target` không tự làm annotation lan truyền; `@Retention(RUNTIME)` không tự làm annotation được kế thừa; `@Repeatable` không đồng nghĩa với `@Inherited`.

## 2. Annotation lặp lại giải quyết vấn đề gì?

Trước Java 8, nếu muốn gắn nhiều giá trị cùng loại tại một vị trí, thường phải khai báo một annotation container chứa mảng:

```java
@Tags({
    @Tag("fast"),
    @Tag("integration")
})
class OrderService {
}
```

Từ Java 8, `@Repeatable` cho phép viết trực tiếp nhiều annotation:

```java
@Tag("fast")
@Tag("integration")
class OrderService {
}
```

Compiler biểu diễn các annotation lặp lại bằng container annotation tương ứng trong metadata của class file. Người viết mã có cú pháp ngắn gọn hơn, còn reflection có API chuyên biệt để lấy tất cả giá trị.

### 2.1. Khai báo kiểu annotation lặp lại

Trước hết, khai báo annotation chứa một giá trị:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.Repeatable;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Tags.class)
public @interface Tag {
    String value();
}
```

Sau đó khai báo container:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Tags {
    Tag[] value();
}
```

`@Repeatable(Tags.class)` cho compiler biết `Tags` là kiểu container dùng để biểu diễn nhiều `Tag` tại cùng vị trí.

Các điều kiện quan trọng của container:

- Phải có method `value()` trả về mảng của kiểu annotation lặp lại, ở đây là `Tag[]`.
- Container phải có phạm vi `@Target` tương thích để dùng được ở những vị trí mà annotation lặp lại được phép xuất hiện.
- Chính sách retention và các meta-annotation liên quan phải tương thích với annotation được chứa.
- Các yêu cầu cấu trúc của container được Java compiler kiểm tra khi biên dịch.

Nếu `Tag` có `@Inherited`, container `Tags` cũng cần có `@Inherited` để việc kế thừa các annotation lặp lại hoạt động đúng. Tương tự, các meta-annotation như `@Documented` cần được thiết kế nhất quán giữa annotation và container.

### 2.2. Sử dụng nhiều annotation cùng loại

```java
@Tag("fast")
@Tag("integration")
@Tag("requires-database")
class OrderService {
}
```

Ba giá trị được gắn tại cùng class. Mỗi annotation vẫn là một giá trị độc lập; thứ tự khai báo có thể được giữ trong biểu diễn và kết quả reflection, nhưng không nên dùng thứ tự đó làm quy tắc nghiệp vụ nếu hợp đồng không yêu cầu.

### 2.3. Có thể viết container trực tiếp

Do container là một annotation hợp lệ, có thể viết dạng tường minh:

```java
@Tags({
    @Tag("fast"),
    @Tag("integration")
})
class OrderService {
}
```

Hai cách viết biểu diễn cùng ý tưởng. Dùng cú pháp lặp trực tiếp thường dễ đọc hơn; dạng container tường minh hữu ích khi đọc mã cũ hoặc khi cần nhìn rõ cấu trúc metadata mà compiler biểu diễn.

## 3. Lấy annotation lặp lại bằng reflection

API reflection phân biệt việc lấy annotation trực tiếp và lấy annotation theo kiểu có hỗ trợ container.

```java
for (Tag tag : OrderService.class.getAnnotationsByType(Tag.class)) {
    System.out.println(tag.value());
}
```

`getAnnotationsByType(Tag.class)` trả về các annotation `Tag` được khai báo trực tiếp hoặc được chứa trong `Tags`. Nếu kiểu annotation có `@Inherited`, API này còn áp dụng quy tắc kế thừa class tương ứng.

### 3.1. `getAnnotation` không phải API để mở rộng container

Không nên dùng:

```java
Tag tag = OrderService.class.getAnnotation(Tag.class);
```

để lấy toàn bộ các `Tag` lặp lại. `getAnnotation` trả về một annotation của kiểu được yêu cầu nếu kiểu đó hiện diện theo quy tắc tra cứu tương ứng; nó không có hợp đồng trả danh sách annotation nằm bên trong container.

Để đọc một hoặc nhiều annotation lặp lại, dùng `getAnnotationsByType` hoặc `getDeclaredAnnotationsByType` tùy phạm vi mong muốn.

### 3.2. Phân biệt các API reflection

| API | Ý nghĩa |
| --- | --- |
| `getDeclaredAnnotations()` | Các annotation khai báo trực tiếp trên phần tử; không tìm annotation kế thừa từ class cha. |
| `getAnnotations()` | Các annotation hiện diện trên phần tử theo quy tắc reflection, có thể gồm annotation kế thừa trên class. |
| `getDeclaredAnnotationsByType(Tag.class)` | Các `Tag` khai báo trực tiếp, đồng thời mở rộng container `Tags`; không tìm từ class cha. |
| `getAnnotationsByType(Tag.class)` | Các `Tag` trực tiếp hoặc trong container, và có áp dụng kế thừa nếu kiểu annotation được đánh dấu `@Inherited`. |

Tên API có vẻ gần nhau nhưng khác nhau ở hai khía cạnh: có mở rộng container không và có tìm annotation kế thừa không.

### 3.3. Ví dụ quan sát container và annotation đã mở rộng

```java
var declared = OrderService.class.getDeclaredAnnotations();
var tags = OrderService.class.getDeclaredAnnotationsByType(Tag.class);

System.out.println(declared.length);
System.out.println(tags.length);
```

Khi có nhiều `Tag`, danh sách annotation khai báo trực tiếp có thể chứa annotation container `Tags`; còn `getDeclaredAnnotationsByType(Tag.class)` trả các phần tử `Tag` bên trong. Đây là lý do nên chọn API `ByType` khi code cần làm việc với kiểu annotation lặp lại thay vì tự giải mã container.

## 4. `@Inherited` có ý nghĩa gì?

`@Inherited` là meta-annotation dùng để đánh dấu một kiểu annotation có thể được nhìn thấy trên lớp con thông qua chuỗi superclass khi dùng reflection.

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
public @interface RequiresAuthentication {
}
```

Gắn annotation lên lớp cha:

```java
@RequiresAuthentication
class BaseController {
}

class AdminController extends BaseController {
}
```

Tra cứu:

```java
boolean present = AdminController.class
    .isAnnotationPresent(RequiresAuthentication.class);
```

Kết quả là `true` vì `RequiresAuthentication` có `@Inherited` và `AdminController` kế thừa từ `BaseController`.

### 4.1. `@Inherited` chỉ áp dụng cho annotation trên class

Đây là giới hạn quan trọng nhất. `@Inherited` chỉ ảnh hưởng đến annotation gắn trên khai báo class và việc tra cứu qua superclass. Nó không làm annotation tự động kế thừa qua:

- Interface mà class triển khai.
- Annotation gắn trên method được override.
- Field của class cha.
- Constructor, parameter hoặc local variable.
- Package hoặc module.
- Type use chỉ vì kiểu được dùng trong một class con.

Ví dụ, nếu interface có annotation `@RequiresAuthentication`, class triển khai interface đó không tự động nhận annotation theo cơ chế `@Inherited`.

```java
@RequiresAuthentication
interface SecuredEndpoint {
}

class PublicEndpoint implements SecuredEndpoint {
}

// @Inherited không làm PublicEndpoint kế thừa annotation từ interface.
```

Nếu ứng dụng cần tìm annotation trên interface, method được override hoặc hierarchy phức tạp hơn, phải tự duyệt cấu trúc đó hoặc dùng API của framework có quy tắc rõ ràng.

### 4.2. `@Inherited` là quy tắc tra cứu, không phải sao chép metadata

Annotation trên class cha không được compiler sao chép thành annotation khai báo trực tiếp trên từng class con. `@Inherited` làm thay đổi kết quả tra cứu reflection theo quy tắc của Java.

Vì vậy:

```java
AdminController.class.getAnnotation(RequiresAuthentication.class);
```

có thể trả annotation kế thừa, trong khi:

```java
AdminController.class.getDeclaredAnnotation(RequiresAuthentication.class);
```

trả `null` nếu class con không khai báo annotation đó trực tiếp.

Sự khác biệt này quan trọng khi viết scanner, framework adapter hoặc công cụ kiểm tra metadata: cần biết đang hỏi “annotation có hiệu lực khi tra cứu” hay “annotation được khai báo trực tiếp tại class này”.

### 4.3. Lớp con khai báo annotation riêng

Khi class con tự khai báo annotation cùng kiểu, cơ chế kế thừa không tự động cộng dồn annotation từ lớp cha. Annotation được khai báo trên class con quyết định kết quả tra cứu cho kiểu đó theo quy tắc Java.

`@Inherited` không phải cơ chế hợp nhất danh sách hoặc ghép cấu hình từ tất cả lớp cha. Nếu cần hợp nhất, ví dụ kết hợp quyền của superclass và subclass, phải định nghĩa thuật toán merge riêng hoặc dùng framework cung cấp hợp đồng đó.

## 5. Kết hợp annotation lặp lại và kế thừa

Hai tính năng có thể được dùng cùng nhau, nhưng phải khai báo rõ cả annotation lặp lại và container.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(AccessRules.class)
public @interface AccessRule {
    String value();
}

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AccessRules {
    AccessRule[] value();
}
```

Lớp cha có nhiều quy tắc:

```java
@AccessRule("read")
@AccessRule("export")
class BaseReportService {
}

class MonthlyReportService extends BaseReportService {
}
```

Lấy metadata:

```java
AccessRule[] rules = MonthlyReportService.class
    .getAnnotationsByType(AccessRule.class);

for (AccessRule rule : rules) {
    System.out.println(rule.value());
}
```

Vì cả annotation lặp lại và container đều được đánh dấu `@Inherited`, reflection có thể tìm các `AccessRule` từ superclass cho lớp con không khai báo annotation đó.

Nếu thiếu `@Inherited` trên kiểu annotation hoặc container không đáp ứng yêu cầu tương thích của repeatable annotation, hành vi mong muốn có thể không đạt được hoặc khai báo không hợp lệ. Hãy để compiler kiểm tra các điều kiện của container và viết test reflection cho trường hợp kế thừa.

### 5.1. Không giả định danh sách được cộng dồn

Giả sử lớp con khai báo một quy tắc riêng:

```java
@AccessRule("admin")
class AdminReportService extends BaseReportService {
}
```

Không nên mặc định kết quả là `read`, `export`, `admin`. Cơ chế `@Inherited` không định nghĩa phép hợp nhất danh sách annotation giữa class cha và class con. Khi class con có annotation cùng loại, tra cứu annotation của class con tuân theo quy tắc hiện diện của chính kiểu đó.

Nếu nghiệp vụ cần cộng dồn, hãy xây dựng hàm rõ ràng: duyệt superclass, lấy annotation khai báo trực tiếp ở từng cấp, xác định thứ tự ưu tiên và quy tắc loại trùng. Không nên dựa vào `@Inherited` để thực hiện chính sách merge.

## 6. `@Target` giới hạn vị trí, không quy định lan truyền

`@Target` xác định annotation có thể gắn ở đâu. Ví dụ:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
public @interface Monitored {
}
```

Annotation có thể gắn trên class hoặc method. Điều đó không có nghĩa annotation trên class sẽ tự xuất hiện trên các method của class, hoặc annotation trên method cha sẽ tự xuất hiện trên method override.

Một số target thường gặp:

| `ElementType` | Vị trí |
| --- | --- |
| `TYPE` | Class, interface, enum, record hoặc annotation type. |
| `METHOD` | Method declaration. |
| `FIELD` | Field declaration, bao gồm enum constant. |
| `CONSTRUCTOR` | Constructor declaration. |
| `PARAMETER` | Parameter declaration. |
| `ANNOTATION_TYPE` | Khai báo một annotation type. |
| `TYPE_USE` | Vị trí sử dụng kiểu dữ liệu. |
| `TYPE_PARAMETER` | Khai báo type parameter. |
| `PACKAGE` | Khai báo package. |
| `MODULE` | Khai báo module. |

`@Inherited` không mở rộng danh sách target. Nó chỉ có ý nghĩa kế thừa đặc biệt đối với annotation trên class declaration.

## 7. `@Retention` quyết định metadata tồn tại đến đâu

Annotation có thể được giữ ở các mức:

| Retention | Hành vi |
| --- | --- |
| `SOURCE` | Chỉ tồn tại trong source; compiler loại bỏ khỏi class file. |
| `CLASS` | Được ghi vào class file nhưng không yêu cầu runtime reflection truy cập được. |
| `RUNTIME` | Được giữ trong class file và có thể được truy cập bằng reflection. |

Ví dụ:

```java
@Retention(RetentionPolicy.RUNTIME)
public @interface RuntimeChecked {
}
```

Nếu một framework cần dùng `Class.getAnnotation`, annotation thường phải có `RetentionPolicy.RUNTIME`. Annotation processor chạy lúc biên dịch có thể đọc metadata từ source model hoặc class file tùy giai đoạn và công cụ; không phải mọi annotation đều cần runtime retention.

### 7.1. `@Inherited` không thay thế `@Retention(RUNTIME)`

`@Inherited` mô tả quy tắc tra cứu, còn `@Retention` quyết định metadata có sẵn ở runtime hay không. Nếu mục tiêu là tra cứu annotation kế thừa bằng reflection, cần khai báo retention phù hợp, thường là `RUNTIME`.

### 7.2. Container phải có retention tương thích

Với repeatable annotation, container không thể có retention ngắn hơn annotation được chứa. Nếu `Tag` cần runtime nhưng `Tags` chỉ có `CLASS`, metadata lặp lại không thể được phản ánh đầy đủ như mong muốn. Compiler kiểm tra tính tương thích theo quy tắc repeatable annotation.

## 8. Annotation trên method không tự kế thừa khi override

Một nhầm lẫn phổ biến là nghĩ annotation trên method của class cha sẽ xuất hiện trên method override ở class con.

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface RetryableOperation {
}

class BaseWorker {
    @RetryableOperation
    public void execute() {
    }
}

class FastWorker extends BaseWorker {
    @Override
    public void execute() {
    }
}
```

`FastWorker.execute()` không tự được gắn `@RetryableOperation`. `@Inherited` cũng không giải quyết trường hợp này vì nó chỉ áp dụng cho annotation trên class declaration, không áp dụng cho method.

Một scanner muốn nhận diện annotation của method override có thể cần:

1. Tìm method tương ứng trên class hiện tại.
2. Duyệt superclass để tìm method có signature tương ứng.
3. Duyệt interface nếu hợp đồng yêu cầu.
4. Đọc annotation ở từng nơi theo quy tắc ưu tiên được định nghĩa.

Đó là logic scanner của ứng dụng hoặc framework, không phải sự kế thừa annotation mặc định của Java.

## 9. Reflection và annotation processing có phạm vi đọc khác nhau

Có hai cách phổ biến để xử lý annotation:

- **Reflection runtime:** ứng dụng chạy và đọc metadata từ class đã biên dịch.
- **Annotation processing compile-time:** processor đọc mô hình chương trình khi biên dịch để kiểm tra hoặc sinh mã/tài nguyên.

Reflection dùng `AnnotatedElement`, `Class`, `Method`, `Field` và các API liên quan. Annotation processor thường dùng `javax.annotation.processing` cùng `javax.lang.model` để làm việc với element và type mirror.

### 9.1. Reflection phù hợp khi hành vi cần quyết định lúc chạy

Ví dụ framework quét class để tìm handler, route hoặc cấu hình. Nếu metadata cần có trong runtime, retention phải cho phép reflection truy cập.

### 9.2. Annotation processor phù hợp để kiểm tra sớm

Processor có thể phát hiện annotation đặt sai vị trí, thiếu thuộc tính bắt buộc theo quy ước hoặc tổ hợp metadata không hợp lệ ngay trong build. Processor cũng có thể sinh registry hoặc mã adapter để tránh quét reflection lúc runtime.

Annotation processor không tự làm annotation kế thừa theo `@Inherited`. Nếu processor muốn duyệt superclass hoặc interface để tổng hợp metadata, nó phải triển khai thuật toán đó bằng model API.

## 10. Framework có thể áp dụng quy tắc metadata riêng

Một framework có thể cung cấp khái niệm như composed annotation, meta-annotation, alias, merged annotation hoặc hierarchy search. Những tính năng này có thể tìm annotation trên superclass, interface, method override hoặc annotation lồng nhau theo cách rộng hơn Java reflection cơ bản.

Ví dụ, framework web có thể định nghĩa annotation tùy chỉnh được meta-annotate bằng annotation route; framework dependency injection có thể đọc annotation trên constructor hoặc field; framework transaction có thể tìm metadata theo quy tắc riêng.

Khi dùng framework:

- Đọc rõ API scanner đang sử dụng.
- Phân biệt `getAnnotation` của Java với API merged metadata của framework.
- Kiểm tra cách framework xử lý interface, superclass, method override và meta-annotation.
- Không giả định hai framework có cùng thứ tự ưu tiên hoặc cách hợp nhất.
- Viết test cho đúng phiên bản framework đang dùng.

Nếu framework tìm thấy annotation trên interface trong khi `Class.getAnnotation` không trả annotation đó, đây có thể là hành vi scanner riêng, không phải Java vi phạm quy tắc `@Inherited`.

## 11. Giới hạn của metadata lặp lại và kế thừa

Hai tính năng giúp tổ chức metadata, nhưng không tạo ra một hệ thống kế thừa hoặc hợp nhất cấu hình tổng quát.

### 11.1. Annotation element có kiểu giới hạn

Giá trị annotation không thể là object Java tùy ý. Kiểu element được giới hạn vào các kiểu được Java cho phép như primitive, `String`, `Class`, enum, annotation và mảng của các kiểu hợp lệ đó.

Không thể khai báo element kiểu `List<String>`, `Map<String, String>` hoặc một object domain tùy ý. Nếu metadata cần cấu trúc phức tạp, có thể dùng nhiều annotation lặp lại, file cấu hình hoặc một registry riêng.

### 11.2. Annotation không phải nguồn trạng thái động

Giá trị annotation được xác định trong source hoặc bytecode. Chúng không tự cập nhật theo database, quyền người dùng hay cấu hình runtime. Nếu cần metadata động, nên dùng cấu hình hoặc service phù hợp.

### 11.3. Không có cơ chế merge mặc định

Java không tự gộp annotation từ class cha, interface, method và class con thành một cấu hình duy nhất. `@Inherited` chỉ điều chỉnh việc tra cứu annotation trên class theo superclass; `@Repeatable` chỉ cho phép nhiều annotation cùng loại ở một vị trí.

Nếu cần merge, phải định nghĩa:

- Nguồn nào được đọc.
- Thứ tự ưu tiên giữa class, interface, method và package.
- Annotation ở class con thay thế hay bổ sung metadata cha.
- Cách xử lý giá trị trùng.
- Cách biểu diễn giá trị bị xóa hoặc vô hiệu hóa.
- Cách kiểm thử khi hierarchy thay đổi.

### 11.4. Không nên dùng `@Inherited` cho mọi annotation

Một annotation như `@DocumentationOwner` có thể có ý nghĩa riêng cho từng class. Nếu tự động kế thừa, class con có thể bị gán nhầm người sở hữu. Một annotation cấu hình bảo mật cũng cần xem xét liệu lớp con có thực sự nên nhận chính sách của lớp cha hay không.

Chỉ dùng `@Inherited` khi ngữ nghĩa nghiệp vụ thực sự là: nếu class con không khai báo annotation đó, metadata từ superclass vẫn được coi là hiện diện.

## 12. Ví dụ kiểm thử các trường hợp kế thừa

Có thể viết test reflection để xác nhận hành vi thay vì dựa vào trực giác.

```java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ComponentMarker {
    String value();
}

@ComponentMarker("base")
class BaseComponent {
}

class ChildComponent extends BaseComponent {
}

@ComponentMarker("child")
class OverriddenComponent extends BaseComponent {
}
```

Kiểm tra:

```java
assert BaseComponent.class
    .getDeclaredAnnotation(ComponentMarker.class) != null;

assert ChildComponent.class
    .getAnnotation(ComponentMarker.class) != null;

assert ChildComponent.class
    .getDeclaredAnnotation(ComponentMarker.class) == null;

assert "child".equals(
    OverriddenComponent.class
        .getAnnotation(ComponentMarker.class)
        .value()
);
```

Các assertion cho thấy:

- Class cha khai báo annotation trực tiếp.
- Class con có thể nhìn thấy annotation cha qua `getAnnotation`.
- `getDeclaredAnnotation` chỉ thấy khai báo trực tiếp và do đó trả `null` ở class con.
- Khi class con khai báo annotation riêng, kết quả tra cứu phản ánh annotation của class con thay vì tự cộng dồn giá trị của class cha.

Với annotation lặp lại, nên bổ sung test cho `getDeclaredAnnotationsByType`, `getAnnotationsByType`, container và trường hợp subclass có annotation riêng.

## 13. Bảng tổng hợp: repeatable, inherited và propagation

| Cơ chế | Giải quyết việc gì | Không tự làm việc gì |
| --- | --- | --- |
| `@Repeatable` | Cho phép nhiều annotation cùng loại tại một vị trí qua container | Không kế thừa annotation từ class cha hoặc interface. |
| Container annotation | Biểu diễn một nhóm annotation lặp lại | Không tự hợp nhất metadata ở nhiều vị trí. |
| `@Inherited` | Cho phép tra cứu annotation trên class qua superclass | Không áp dụng cho interface, method override, field hoặc parameter. |
| `@Target` | Giới hạn vị trí được phép gắn annotation | Không quy định metadata lan truyền sang vị trí khác. |
| `@Retention` | Quy định metadata tồn tại đến source, class hay runtime | Không quyết định annotation có được kế thừa hay lặp lại. |
| Reflection `getAnnotationsByType` | Mở rộng container và áp dụng inheritance khi được hỗ trợ | Không duyệt mọi interface hoặc tự merge theo quy tắc framework. |
| Framework metadata scanner | Có thể cung cấp hierarchy search và merge riêng | Không đồng nghĩa với ngữ nghĩa Java; phụ thuộc framework và phiên bản. |

## 14. Quy trình thiết kế annotation an toàn

Khi tạo annotation dùng trong framework hoặc ứng dụng, hãy quyết định theo thứ tự:

1. **Xác định ý nghĩa metadata:** annotation đánh dấu một class, method, field hay type use?
2. **Chọn `@Target`:** chỉ cho phép những vị trí thực sự có ý nghĩa.
3. **Chọn `@Retention`:** `SOURCE`, `CLASS` hay `RUNTIME` theo nơi cần đọc metadata.
4. **Xác định có lặp lại không:** nếu có, thiết kế container và kiểm tra tính tương thích.
5. **Xác định có kế thừa không:** chỉ dùng `@Inherited` nếu superclass semantics đúng với nghiệp vụ.
6. **Quy định hành vi lớp con:** annotation riêng thay thế hay hệ thống cần merge? Nếu merge, viết thuật toán riêng.
7. **Chọn API đọc:** `getDeclaredAnnotationsByType` hay `getAnnotationsByType` tùy cần metadata trực tiếp hay metadata có hiệu lực qua superclass.
8. **Kiểm tra interface và method:** nếu cần tìm metadata tại các vị trí đó, triển khai scanner rõ ràng.
9. **Kiểm thử bytecode/reflection/processor:** xác nhận metadata còn tồn tại và được đọc theo đúng hợp đồng.
10. **Tài liệu hóa framework behavior:** phân biệt quy tắc Java với phần mở rộng của thư viện.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| `@Repeatable` làm annotation được kế thừa. | Nó chỉ cho phép lặp lại tại một vị trí qua container. |
| `@Inherited` làm annotation lan truyền qua mọi quan hệ kiểu. | Nó chỉ ảnh hưởng đến annotation trên class qua superclass khi tra cứu reflection. |
| Annotation trên interface tự xuất hiện ở class triển khai. | Java `@Inherited` không tìm qua interface. |
| Annotation trên method cha xuất hiện trên method override. | Method annotation không được kế thừa theo `@Inherited`. |
| `getAnnotations()` và `getDeclaredAnnotations()` giống nhau. | Một API có thể bao gồm annotation kế thừa; API còn lại chỉ trả khai báo trực tiếp. |
| `getAnnotation()` trả mọi annotation nằm trong container. | Dùng `getAnnotationsByType()` để mở rộng repeatable container. |
| Annotation lặp lại tự cộng dồn từ class cha và class con. | Java không định nghĩa phép merge danh sách như vậy. |
| `@Target(TYPE)` làm annotation tự áp dụng cho method của class. | Target chỉ cho phép vị trí gắn, không tạo propagation. |
| Framework tìm được annotation nghĩa là Java reflection cũng tìm được. | Framework có thể dùng hierarchy scanner hoặc merged metadata riêng. |

## Kết luận

`@Repeatable` cho phép khai báo nhiều annotation cùng loại tại một vị trí thông qua container; `getAnnotationsByType` và `getDeclaredAnnotationsByType` là các API phù hợp để đọc chúng. `@Inherited` chỉ làm annotation trên class được nhìn thấy qua chuỗi superclass theo quy tắc reflection, không lan truyền qua interface, method override, field hoặc parameter.

`@Target` và `@Retention` tiếp tục giới hạn nơi annotation được gắn và thời điểm metadata còn tồn tại. Java không tự hợp nhất annotation từ nhiều cấp hoặc nhiều loại phần tử. Nếu ứng dụng cần tìm metadata rộng hơn hay kết hợp cấu hình từ hierarchy, phải định nghĩa thuật toán rõ ràng hoặc dùng API framework với hợp đồng được kiểm thử. Hiểu đúng các ranh giới này giúp annotation trở thành metadata khai báo dễ dự đoán, thay vì một cơ chế lan truyền ngầm khó kiểm soát.
