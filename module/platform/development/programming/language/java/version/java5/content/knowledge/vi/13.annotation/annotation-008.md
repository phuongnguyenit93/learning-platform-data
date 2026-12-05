# @Target và giới hạn vị trí sử dụng

## 1. `@Target` giải quyết vấn đề gì?

**Annotation** là cơ chế gắn siêu dữ liệu vào chương trình Java, được giới thiệu ở Java 5 và tiếp tục đóng vai trò quan trọng trong Java hiện đại: đánh dấu phương thức cần kiểm tra, mô tả ràng buộc dữ liệu, cung cấp thông tin cho bộ xử lý annotation hoặc framework, hay hỗ trợ công cụ phân tích tĩnh.

Khi tự định nghĩa annotation, ta cần xác định **annotation có thể được viết ở đâu**. Chẳng hạn, annotation `@AuditAction` mô tả hành động cần ghi nhật ký nên đặt trên phương thức, còn `@ColumnName` mô tả tên cột có thể cần đặt trên trường. Nếu sử dụng sai vị trí, chương trình nên bị phát hiện ngay khi biên dịch.

`@Target` là **meta-annotation** thuộc `java.lang.annotation`, dùng để khai báo các loại vị trí mà một annotation khác được phép xuất hiện.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface AuditAction {
}
```

Với khai báo này, `@AuditAction` được phép áp dụng lên **phương thức**:

```java
class OrderService {
    @AuditAction
    public void submitOrder() {
        System.out.println("Submitted");
    }

    // @AuditAction // Lỗi biên dịch: annotation không áp dụng cho field
    private String orderId;
}
```

Ở đây, `@Target` **kiểm soát cú pháp và ngữ cảnh sử dụng**, còn hành vi kiểm toán thật sự phải do mã xử lý, framework hoặc công cụ riêng đảm nhiệm. Tự gắn `@AuditAction` lên phương thức không khiến Java tự ghi log.

## 2. Cú pháp chính xác của `@Target`

Có hai cách dùng phổ biến:

**Chỉ một loại vị trí:**

```java
@Target(ElementType.METHOD)
@interface Endpoint {
}
```

**Cho phép nhiều loại vị trí:**

```java
@Target({ElementType.FIELD, ElementType.PARAMETER})
@interface ValidCode {
}
```

Giá trị của `@Target` có kiểu `ElementType[]`. Khi chỉ có một phần tử, Java cho phép bỏ cặp ngoặc nhọn `{}`; khi có nhiều phần tử, liệt kê chúng trong `{}`.

Ví dụ khai báo nhiều đích và sử dụng:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.FIELD, ElementType.PARAMETER})
@interface ValidCode {
}

class CouponService {
    @ValidCode
    private String currentCode;

    public void apply(@ValidCode String code) {
        currentCode = code;
    }

    // @ValidCode // Không hợp lệ: METHOD không có trong @Target
    public void clear() {
        currentCode = null;
    }
}
```

Lưu ý:

- `@Target` được đặt **trên khai báo kiểu annotation** (`@interface`), không đặt trực tiếp lên lớp hay phương thức nghiệp vụ để định nghĩa phạm vi.
- Các giá trị `ElementType` là hằng của enum `java.lang.annotation.ElementType`.
- Việc khai báo `@Target({ElementType.FIELD, ElementType.FIELD})` với **cùng hằng lặp lại** là lỗi biên dịch.
- Dấu `@` trước `Target` chỉ ra một annotation; dấu `@` trong `@interface` dùng để khai báo một kiểu annotation mới.
- `@Target` không quyết định khả năng truy cập `public`, `private` của thành viên và không tự kích hoạt xử lý annotation.

## 3. Các giá trị `ElementType` còn dùng trong Java hiện đại

Các hằng sau mô tả những vị trí cần quan tâm khi thiết kế annotation:

| `ElementType` | Vị trí hợp lệ điển hình | Ví dụ |
| --- | --- | --- |
| `TYPE` | Khai báo lớp, interface (kể cả annotation), enum, record | `@Marker class Report {}` |
| `ANNOTATION_TYPE` | Khai báo một kiểu annotation | `@Marker @interface Rule {}` |
| `FIELD` | Trường, gồm cả trường hằng enum | `@Marker private int id;` |
| `METHOD` | Khai báo phương thức | `@Marker void run() {}` |
| `PARAMETER` | Khai báo tham số hình thức của phương thức/constructor | `void run(@Marker String name)` |
| `CONSTRUCTOR` | Khai báo constructor | `@Marker Report() {}` |
| `LOCAL_VARIABLE` | Khai báo biến cục bộ | `@Marker int index = 0;` |
| `PACKAGE` | Khai báo package trong `package-info.java` | `@Marker package demo;` |
| `TYPE_PARAMETER` | Khai báo tham số kiểu generic (Java 8+) | `class Box<@Marker T> {}` |
| `TYPE_USE` | Vị trí sử dụng kiểu: đối số generic, kiểu trả về, kiểu trong khai báo, phép ép kiểu... (Java 8+) | `List<@Marker String>` |
| `MODULE` | Khai báo module trong `module-info.java` (Java 9+) | `@Marker module demo.app {}` |
| `RECORD_COMPONENT` | Khai báo thành phần record (Java 16+) | `record Item(@Marker String id) {}` |

Tất cả những ví dụ `@Marker` trong bảng **chỉ có ý nghĩa nếu kiểu annotation `Marker` được khai báo cho phép đúng `ElementType` tương ứng**. Chúng là các tình huống riêng biệt, không phải một đoạn mã có thể ghép nguyên xi.

### Phân biệt vị trí khai báo và vị trí sử dụng kiểu

Có hai nhóm ý tưởng cần tách bạch:

- **Declaration context (vị trí khai báo):** đánh dấu bản thân khai báo lớp, trường, phương thức, tham số hoặc các thành phần khác.
- **Type context (vị trí dùng kiểu):** đánh dấu sự xuất hiện của **một kiểu dữ liệu** tại vị trí nhất định, ví dụ `String` trong `List<String>` hoặc kiểu của một biến.

`FIELD` là mục tiêu cho **khai báo trường**; `TYPE_USE` là mục tiêu cho **kiểu của trường** và nhiều chỗ dùng kiểu khác. Hai vị trí có thể xuất hiện gần nhau trong mã nguồn nhưng mang ý nghĩa khác nhau, nhất là với reflection.

`TYPE_USE` được Java đặc tả để áp dụng rộng cho các ngữ cảnh dùng kiểu và cũng có thể áp dụng ở một số khai báo kiểu hoặc tham số kiểu. Khi mục tiêu chỉ là đánh dấu khai báo generic, `TYPE_PARAMETER` thể hiện ý định hẹp và rõ hơn.

## 4. Giới hạn ở một loại vị trí: `METHOD`

Đây là mẫu dễ bắt đầu nhất nếu annotation chỉ có ý nghĩa khi được đặt trên phương thức:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface Measured {
}

class InventoryService {
    @Measured
    public int countAvailable() {
        return 42;
    }

    // @Measured // Không hợp lệ: không được đặt trên constructor
    public InventoryService() {
    }
}
```

Khi viết `@Measured` lên constructor hoặc trường, trình biên dịch báo lỗi về **annotation không áp dụng được tại vị trí đó**. Lỗi được phát hiện ngay cả khi không có bộ xử lý annotation nào được cài đặt.

Đối với một annotation được dùng cho cả phương thức lẫn constructor, khai báo rõ hai target:

```java
@Target({ElementType.METHOD, ElementType.CONSTRUCTOR})
@interface TimedOperation {
}
```

Sau đó có thể viết:

```java
class Worker {
    @TimedOperation
    Worker() {
    }

    @TimedOperation
    void execute() {
    }
}
```

`@Target` cho phép vị trí, nhưng việc đo thời gian thực sự cần có mã thực thi hoặc công cụ quan sát tương ứng.

## 5. Hai vị trí gần nhau nhưng khác nghĩa: `PARAMETER` và `TYPE_USE`

Xét một phương thức:

```java
void save(String value) {
}
```

Ở đây:

- `value` là một **khai báo tham số**.
- `String` là **kiểu dữ liệu** được dùng trong khai báo đó.

Nếu muốn chú thích toàn bộ khai báo tham số, dùng `PARAMETER`:

```java
@Target(ElementType.PARAMETER)
@interface FromRequest {
}

void save(@FromRequest String value) {
}
```

Nếu muốn chú thích **kiểu `String`**, dùng `TYPE_USE`:

```java
@Target(ElementType.TYPE_USE)
@interface NonNullHint {
}

void save(@NonNullHint String value) {
}
```

Hai ví dụ này dùng những kiểu annotation khác nhau. Cú pháp tại nơi đặt dấu `@` có thể trông giống nhau, nhưng `@Target` quyết định annotation thuộc ngữ cảnh nào.

**Quan trọng:** `@NonNullHint` trong ví dụ chỉ là một **gợi ý siêu dữ liệu**. Java **không tự kiểm tra null** chỉ vì kiểu có annotation đó. Muốn đảm bảo điều kiện không null cần có kiểm tra khi chạy, bộ phân tích tĩnh hoặc framework thực thi quy tắc tương ứng.

## 6. `TYPE_PARAMETER` và `TYPE_USE` từ Java 8

### 6.1. Chú thích khai báo tham số kiểu generic

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_PARAMETER)
@interface DomainTypeParameter {
}

class Repository<@DomainTypeParameter ID> {
    private final ID id;

    Repository(ID id) {
        this.id = id;
    }

    ID getId() {
        return id;
    }
}
```

`@DomainTypeParameter` đặt trên **khai báo `ID`** trong `<ID>`. Nếu thử sử dụng annotation này trên trường `id` thì không hợp lệ vì `FIELD` hoặc `TYPE_USE` không được khai báo là đích cho kiểu annotation đó.

### 6.2. Chú thích nơi dùng kiểu

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;

@Target(ElementType.TYPE_USE)
@interface VerifiedType {
}

class DocumentQueue {
    private List<@VerifiedType String> documentIds;

    public @VerifiedType String findFirst() {
        return documentIds.get(0);
    }

    void setDocumentIds(List<@VerifiedType String> ids) {
        this.documentIds = ids;
    }
}
```

Trong ví dụ:

- `List<@VerifiedType String>` chú thích **đối số kiểu `String`** của một generic.
- `@VerifiedType String` trước tên phương thức chú thích **kiểu trả về**.
- `TYPE_USE` cũng hỗ trợ những ngữ cảnh kiểu khác như `new`, `instanceof` (tùy vị trí cú pháp), phép ép kiểu và các vị trí kiểu khác theo quy tắc của Java.

`TYPE_USE` cho phép diễn đạt các thuộc tính tinh tế của **chính sự xuất hiện của một kiểu**. Đây là nền tảng cho những bộ phân tích tĩnh về nullness hoặc hệ thống kiểu mở rộng. Nó không tự tạo quy tắc xác thực dữ liệu.

### 6.3. Không nhầm với `TYPE`

`@Target(ElementType.TYPE)` chủ yếu nhằm vào **khai báo kiểu** như `class Order {}` hoặc `interface Service {}`, thay vì một đối số kiểu nằm sâu trong `List<...>`.

```java
@Target(ElementType.TYPE)
@interface AggregateRoot {
}

@AggregateRoot
class Order {
}
```

Nếu muốn đánh dấu `String` trong `List<String>`, cần annotation chấp nhận `TYPE_USE`; chỉ thêm `TYPE` không đủ. Khi thiết kế thư viện, lựa chọn đúng target giúp người dùng hiểu ý nghĩa và ngăn viết annotation ở các ngữ cảnh không liên quan.

## 7. Sự khác nhau giữa `@Target` và `@Retention`

Hai meta-annotation phục vụ **hai câu hỏi độc lập**:

| Meta-annotation | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| `@Target` | Annotation được viết tại **vị trí nào** trong mã Java? | `METHOD`, `FIELD`, `TYPE_USE` |
| `@Retention` | Siêu dữ liệu được **lưu đến giai đoạn nào**? | `SOURCE`, `CLASS`, `RUNTIME` |

`RetentionPolicy` có các giá trị:

- `SOURCE`: chỉ giữ trong mã nguồn, không đưa annotation vào class file.
- `CLASS`: ghi vào class file, nhưng không mặc định có sẵn qua reflection lúc chạy.
- `RUNTIME`: giữ lại và có thể đọc qua các API reflection phù hợp.

Ví dụ có thể chạy độc lập trên Java hiện đại:

```java
// File: TargetReflectionDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface ActionName {
    String value();
}

public class TargetReflectionDemo {
    @ActionName("process-order")
    public void process() {
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = TargetReflectionDemo.class.getDeclaredMethod("process");
        ActionName annotation = method.getAnnotation(ActionName.class);

        System.out.println(annotation.value()); // process-order
    }
}
```

Ở đây:

1. `@Target(METHOD)` bảo đảm `@ActionName` chỉ đặt tại những vị trí phù hợp với đích phương thức.
2. `@Retention(RUNTIME)` giúp reflection đọc được annotation trên phương thức ở thời điểm chạy.
3. Mã chương trình **chủ động** gọi `getAnnotation` và xử lý giá trị; `@Target` không tự thực thi hành vi.

Nếu không khai báo `@Retention`, chính sách mặc định là `RetentionPolicy.CLASS`. Khi thiết kế annotation cần đọc bằng reflection, phải chủ động lựa chọn `RUNTIME`.

### Reflection của type-use annotation

Cùng ký hiệu `@...` có thể được đọc bằng **API reflection khác nhau** tùy annotation gắn vào khai báo hay vào kiểu. Ví dụ:

```java
// File: TypeUseReflectionDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullType {
}

public class TypeUseReflectionDemo {
    private @NonNullType String name;

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = TypeUseReflectionDemo.class.getDeclaredField("name");

        System.out.println(
                field.getAnnotatedType().isAnnotationPresent(NonNullType.class)
        ); // true: annotation nằm trên kiểu của field

        System.out.println(
                field.isAnnotationPresent(NonNullType.class)
        ); // false: annotation không nhắm đến khai báo FIELD
    }
}
```

Chính vì thế, một framework muốn đọc type-use annotation cần sử dụng đường truy cập phù hợp, như `Field.getAnnotatedType()` hoặc `Method.getAnnotatedReturnType()`, chứ không thể luôn chỉ hỏi annotation trực tiếp trên `Field` hay `Method`.

## 8. Không có `@Target` thì sao?

Nếu một kiểu annotation **không khai báo `@Target`**, Java cho phép dùng nó ở nhiều **ngữ cảnh khai báo** mặc định. Tuy nhiên, điều đó **không** đồng nghĩa với việc annotation được phép đặt tại mọi vị trí sử dụng kiểu như `List<@Hint String>`; các ngữ cảnh đó cần hỗ trợ `TYPE_USE`. Việc khai báo tham số kiểu generic cũng có quy tắc áp dụng riêng.

```java
@interface Note {
    String value();
}

@Note("class")
class Task {
    @Note("field")
    private String id;

    @Note("method")
    void execute() {
    }
}
```

Cách khai báo không có `@Target` có thể phù hợp với annotation thử nghiệm dùng trên nhiều khai báo, nhưng **đối với API công khai hoặc framework nên đặt `@Target` tường minh**. Người dùng sẽ được trình biên dịch hướng dẫn rõ những vị trí được hỗ trợ.

Một kiểu annotation không có `@Target` cũng **không tự động có retention runtime**. Hai meta-annotation vẫn độc lập với nhau.

## 9. `PACKAGE`, `MODULE` và `RECORD_COMPONENT` trong Java hiện đại

Các đích ít xuất hiện trong bài học cơ bản nhưng vẫn hữu ích ở dự án thực tế.

### 9.1. `PACKAGE` và `package-info.java`

Khi annotation áp dụng cho khai báo package, đặt nó trên câu lệnh `package` trong tệp `package-info.java`:

```java
// File: demo/package-info.java
@PackageFeature
package demo;
```

Trong cùng package, có thể khai báo một annotation với `@Target(ElementType.PACKAGE)`:

```java
// File: demo/PackageFeature.java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
public @interface PackageFeature {
}
```

Tệp `package-info.java` được dùng để mô tả tài liệu và metadata ở mức package. Không đặt annotation package tùy tiện trước câu lệnh `package` trong tệp nguồn bất kỳ; `package-info.java` là vị trí quy ước dành cho mục đích này.

### 9.2. `MODULE` (Java 9+)

Trong dự án có **Java Platform Module System (JPMS)**, annotation nhắm đến `MODULE` có thể viết tại khai báo module trong `module-info.java`.

```java
// Tệp annotation, đặt trong một module cung cấp annotation
@Target(ElementType.MODULE)
public @interface ModuleMarker {
}

// Trong module-info.java của module dùng annotation
@ModuleMarker
module demo.app {
}
```

Các đoạn trên nhằm minh họa **vị trí annotation**, không phải một bộ tệp đủ để biên dịch độc lập; trong dự án thực tế cần khai báo package và cấu hình phụ thuộc module phù hợp. Phạm vi `MODULE` là khai báo module, không có nghĩa annotation sẽ áp dụng cho mọi lớp trong module.

### 9.3. `RECORD_COMPONENT` (Java 16+)

Với **record**, một thành phần xuất hiện trong header được gọi là *record component*. Java cung cấp `ElementType.RECORD_COMPONENT` để annotation nhắm rõ đến vị trí này.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.RECORD_COMPONENT)
@interface ColumnLabel {
    String value();
}

record Invoice(@ColumnLabel("Mã hóa đơn") String id, long amount) {
}
```

Đây là ví dụ hợp lệ trên Java 16 trở lên. Trường hợp thiết kế annotation áp dụng đồng thời lên record component, field, accessor hoặc tham số constructor, cần nghiên cứu các quy tắc lan truyền annotation của record và khai báo các target tương ứng. **Không giả định** `RECORD_COMPONENT` tự động có nghĩa là `FIELD`, `METHOD` hay `PARAMETER`.

## 10. Những lỗi thường gặp

| Tình huống | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Đánh dấu một field bằng annotation chỉ có `METHOD` | Target không cho phép `FIELD` | Chuyển annotation đến phương thức, hoặc bổ sung `FIELD` nếu thiết kế thật sự hỗ trợ |
| Dùng `@Target({FIELD, FIELD})` | Lặp phần tử `ElementType` | Chỉ khai báo mỗi target một lần |
| Gắn annotation `@Target(FIELD)` vào `List<@X String>` | Đang chú thích **kiểu** `String`, không phải khai báo trường | Cần `TYPE_USE` |
| Dùng `@Target(TYPE)` và mong chú thích được mọi generic argument | `TYPE` nhắm chủ yếu vào khai báo kiểu | Chọn `TYPE_USE` cho vị trí dùng kiểu |
| Không đặt `@Retention(RUNTIME)` nhưng muốn đọc bằng reflection | Retention mặc định là `CLASS` | Thêm `@Retention(RUNTIME)` khi cần đọc lúc chạy |
| Kỳ vọng `@NonNullHint` tự động chặn giá trị `null` | Annotation chỉ mang metadata | Cần bộ xử lý, công cụ phân tích hoặc kiểm tra runtime |
| Trông chờ reflection của `Field` đọc được annotation chỉ gắn lên kiểu của trường | Truy cập sai ngữ cảnh | Dùng `getAnnotatedType()` với type-use annotation |
| Dùng `MODULE` hoặc `RECORD_COMPONENT` trong cấu hình biên dịch không hỗ trợ | Hằng `ElementType` có theo các phiên bản Java tương ứng | Căn cứ vào JDK biên dịch và mức `--release` của dự án |

Để xác định lỗi, hãy xem **annotation được viết trước cấu trúc cú pháp nào**: khai báo thành viên, khai báo tham số kiểu hay vị trí dùng kiểu. Đó là bước đầu tiên trước khi quyết định sửa `@Target`.

## 11. Nguyên tắc thiết kế annotation có phạm vi rõ ràng

Khi tự xây dựng annotation dùng lâu dài, áp dụng những nguyên tắc sau:

1. **Chọn phạm vi hẹp nhất phản ánh đúng ý nghĩa.** Nếu annotation chỉ dành cho phương thức xử lý, dùng `METHOD`; không bổ sung `TYPE` hoặc `FIELD` chỉ vì “có thể cần sau này”.
2. **Tách mục tiêu khai báo và mục tiêu dùng kiểu.** Nếu muốn đánh dấu đối số generic, kiểu trả về hoặc kiểu phần tử mảng, cần xem xét `TYPE_USE`.
3. **Quy định nơi công cụ đọc metadata.** Với runtime reflection, kiểm tra `@Retention(RUNTIME)` và lựa chọn API reflection đúng vị trí.
4. **Không hứa hành vi chỉ nhờ có annotation.** `@Target` ngăn đặt sai chỗ; việc xác thực, kiểm toán, ánh xạ hay tạo mã phải được triển khai riêng.
5. **Xem xét tương thích phiên bản Java.** `TYPE_USE` và `TYPE_PARAMETER` có từ Java 8, `MODULE` từ Java 9, `RECORD_COMPONENT` từ Java 16. Dùng chúng khi dự án hướng tới phiên bản phù hợp.
6. **Kiểm tra annotation theo hợp đồng của framework.** Một framework có thể chỉ quét `FIELD` hoặc `METHOD` dù annotation được phép dùng rộng hơn; `@Target` không bảo đảm mọi công cụ sẽ đọc mọi vị trí hợp lệ.

Không nhất thiết một annotation phải hỗ trợ mọi vị trí có thể khai báo. Một thiết kế có target rõ ràng giúp API dễ hiểu, ngăn dùng sai sớm và giảm gánh nặng khi thay đổi về sau.

## 12. Bài tập tự kiểm tra

### Bài 1 — Chọn target

Với từng nhu cầu, hãy đề xuất `@Target` phù hợp:

- Đánh dấu phương thức thực hiện tác vụ cần theo dõi.
- Đánh dấu field và tham số nhận từ bên ngoài phải qua xác thực.
- Chú thích `String` trong `List<String>` để công cụ phân tích tĩnh đọc.
- Chú thích tham số kiểu trong `class Cache<K, V>`.
- Đánh dấu thành phần của một record.

Gợi ý lần lượt: `METHOD`; `{FIELD, PARAMETER}`; `TYPE_USE`; `TYPE_PARAMETER`; `RECORD_COMPONENT`.

### Bài 2 — Tìm lỗi khi biên dịch

Cho định nghĩa:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.FIELD)
@interface Sensitive {
}
```

Xét các vị trí:

```java
class Credentials {
    @Sensitive
    private String password; // A

    // @Sensitive // B: ngay trước phương thức
    String getPassword() {
        return password;
    }
}
```

Vị trí A có hợp lệ không? Nếu bỏ comment ở B, điều gì xảy ra? Hãy sửa thiết kế nếu yêu cầu phải đánh dấu được cả trường lẫn phương thức.

### Bài 3 — `@Target` và `@Retention`

Tạo annotation `@VisibleAction` chỉ nhắm vào `METHOD` và cần đọc qua reflection. Viết đầy đủ định nghĩa annotation và ví dụ dùng `getAnnotation`. Điều gì thay đổi nếu bỏ `@Retention(RUNTIME)`?

### Bài 4 — Phân biệt field và type use

Viết hai annotation:

- `@FieldTag` có target `FIELD`.
- `@TypeHint` có target `TYPE_USE`.

Gắn cả hai lên một trường kiểu `List<String>`, trong đó `@TypeHint` nằm trước `String` bên trong danh sách generic. Giải thích annotation nào gắn vào **khai báo trường** và annotation nào gắn vào **kiểu đối số generic**.

## 13. Ghi nhớ

- `@Target` xác định **các vị trí hợp lệ** để viết một annotation; trình biên dịch kiểm tra những giới hạn này.
- Khai báo bằng `@Target(ElementType.METHOD)` cho một đích hoặc `@Target({ElementType.FIELD, ElementType.PARAMETER})` cho nhiều đích.
- Phân biệt annotation trên **khai báo** (`FIELD`, `METHOD`, `PARAMETER`, ...) với annotation trên **vị trí dùng kiểu** (`TYPE_USE`); `TYPE_PARAMETER` nhắm đến khai báo tham số generic.
- `MODULE` và `RECORD_COMPONENT` là những target bổ sung trong Java hiện đại; chọn theo phiên bản JDK dự án hỗ trợ.
- `@Target` và `@Retention` là hai trách nhiệm khác nhau: **nơi được dùng** và **metadata tồn tại đến giai đoạn nào**.
- Annotation cung cấp metadata; nó **không tự thực thi kiểm toán, xác thực hay ràng buộc null** nếu không có mã hoặc công cụ hỗ trợ.

