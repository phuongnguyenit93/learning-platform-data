# Giới hạn giữa siêu dữ liệu và cơ chế thực thi nghiệp vụ

## 1. Vấn đề cốt lõi: annotation mô tả, mã thực thi mới hành động

Annotation là một cách gắn **siêu dữ liệu (metadata)** có cấu trúc vào kiểu, phương thức, trường, tham số hoặc vị trí được ngôn ngữ hỗ trợ. Từ Java 5, annotation đã giúp chương trình biểu đạt những thông tin như “phương thức này yêu cầu một quyền”, “đối tượng này cần được kiểm tra” hoặc “thao tác này cần ghi nhận nhật ký”.

Khi annotation được giữ lại ở runtime bằng `@Retention(RetentionPolicy.RUNTIME)`, chương trình có thể đọc nó qua reflection. Tuy nhiên, **sự hiện diện của annotation không tự động chạy một quy tắc nghiệp vụ**. Mã chuyên trách phải tìm metadata, diễn giải giá trị, quyết định hành động và thực sự thực hiện hành động đó.

Ví dụ một phương thức có:

```java
@RequiresRole(Role.ADMIN)
public void approveInvoice(long invoiceId) {
    // Phê duyệt hóa đơn.
}
```

Dòng `@RequiresRole(Role.ADMIN)` **không tự chặn** người không có quyền `ADMIN` gọi `approveInvoice`. Để có kiểm soát truy cập, một thành phần tin cậy phải kiểm tra quyền tại mọi đường gọi cần bảo vệ. Nếu có một đường gọi bỏ qua thành phần này, annotation không cứu được hệ thống.

Bài học đặt trong nền tảng annotation của module `JAVA_VERSION_JAVA5`, tập trung vào các nguyên tắc vẫn có giá trị trong Java hiện đại: retention, reflection, chính sách thực thi, phạm vi áp dụng, tương tác với kế thừa/proxy và kiểm thử hành vi thực tế.

Sau bài học, bạn cần trả lời được:

1. Annotation có lưu lại đến runtime hay không, và có thể đọc ở đâu?
2. Một framework hoặc mã ứng dụng phải làm gì để biến metadata thành hành vi?
3. Vì sao gọi trực tiếp, self-invocation hoặc định vị sai phương thức có thể bỏ qua logic dựa trên annotation?
4. Khi nào annotation chỉ đóng vai trò mô tả, khi nào có thành phần thực thi đủ đáng tin cậy?
5. Cách kiểm thử để chứng minh một chính sách **thực sự được áp dụng** thay vì chỉ tồn tại trên mã nguồn.

## 2. Ba tầng cần phân biệt

Hãy chia hệ thống dùng runtime annotation thành ba tầng:

| Tầng | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Khai báo metadata** | Phần tử này được gắn quy tắc/thông tin gì? | `@RequiresRole(Role.ADMIN)` |
| **Đọc và diễn giải** | Có annotation không, giá trị là gì, quy tắc ánh xạ ra sao? | `method.getAnnotation(RequiresRole.class)` |
| **Thực thi nghiệp vụ** | Phải chặn, cho phép, ghi log, validate hay bắt đầu transaction? | `if (role != required) throw new SecurityException(...)` |

Hai tầng đầu **không thay thế** tầng thực thi. Có thể minh họa bằng luồng xử lý:

```mermaid
flowchart TD
    A["Mã nguồn gắn annotation"] --> B["Compiler lưu metadata theo retention"]
    B --> C["Runtime: thành phần đọc metadata"]
    C --> D{"Có cơ chế diễn giải và áp dụng?"}
    D -->|Có| E["Thực thi kiểm tra/transaction/logging/validation"]
    D -->|Không| F["Chỉ là metadata; hành vi nghiệp vụ không thay đổi"]
    E --> G["Phương thức nghiệp vụ được gọi theo chính sách"]
```

Đây là mô hình logic, không hàm ý mọi framework đều dùng cùng một cơ chế. Thành phần xử lý có thể là interceptor, proxy, filter, invoker, mã reflection, mã được sinh lúc biên dịch hoặc kiểm tra trực tiếp trong phương thức.

**Điều cần thận trọng:** annotation mang tên `@RequiresRole` hoặc `@Validated` không có đặc quyền của ngôn ngữ Java. Tên annotation không tạo hiệu ứng tự động; cơ chế thực thi phải được thiết kế và kiểm thử.

## 3. `@Retention` quyết định khả năng đọc, không quyết định hành vi

Mỗi annotation type có một chính sách lưu giữ:

| Chính sách | Có trong mã nguồn | Có trong file `.class` | Reflection runtime tiêu chuẩn đọc được? |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Có | Không được giữ lại | Không |
| `RetentionPolicy.CLASS` | Có | Có | Không |
| `RetentionPolicy.RUNTIME` | Có | Có | Có, ở vị trí reflection phù hợp |

Nếu không ghi `@Retention`, mặc định là `CLASS`.

Ví dụ một annotation phục vụ kiểm tra lúc chạy:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresRole {
    Role value();
}

enum Role {
    USER, ADMIN
}
```

`@Target(ElementType.METHOD)` giới hạn vị trí gắn ở **khai báo phương thức**. `@Retention(RUNTIME)` cho phép reflection tìm thấy metadata trên phương thức. Cả hai là hợp đồng ở mức ngôn ngữ/metadata; không có dòng nào ở trên tự đọc danh tính người gọi hoặc so sánh quyền.

### 3.1. Thay đổi retention sẽ ảnh hưởng gì?

Với annotation định nghĩa như sau:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.CLASS)
@interface InternalHint {
}
```

Nếu gắn `@InternalHint` lên class, đoạn này không tìm được nó bằng reflection runtime tiêu chuẩn:

```java
@InternalHint
class Handler {
}

System.out.println(
    Handler.class.isAnnotationPresent(InternalHint.class)
); // false
```

Điều đó **không có nghĩa metadata không nằm trong file class**: `CLASS` cho phép các công cụ đọc bytecode xử lý metadata, nhưng nó không được cung cấp qua API reflection runtime theo hợp đồng.

Ngược lại, `RUNTIME` chỉ cho phép API đọc; không có nghĩa JVM tự viết log, đo thời gian, phân quyền hoặc khởi tạo transaction.

### 3.2. Compiler biết annotation và runtime có thể không biết

`@Override` được trình biên dịch dùng để kiểm tra quan hệ override; chương trình thông thường không cần tìm nó bằng reflection. `@SuppressWarnings` cũng chủ yếu điều chỉnh việc phát warning khi biên dịch. Các annotation runtime do ứng dụng tự định nghĩa có hợp đồng khác: phải có **người tiêu thụ metadata**.

Vì vậy, không nên chọn `RUNTIME` cho mọi annotation “để chắc chắn”. Chọn retention theo **giai đoạn thực sự sử dụng metadata** và xem xét khả năng tương thích khi thay đổi annotation công khai.

## 4. Ví dụ hoàn chỉnh: đọc chính sách và thực thi tại một điểm gọi

Ví dụ dưới đây tách rõ metadata và mã thực thi. Có thể lưu thành file `RuntimeAnnotationBoundaryDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Objects;

enum Role {
    USER, ADMIN
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresRole {
    Role value();
}

final class InvoiceService {
    @RequiresRole(Role.ADMIN)
    public void approve(long invoiceId) {
        System.out.println("Approved invoice " + invoiceId);
    }
}

public final class RuntimeAnnotationBoundaryDemo {
    // Một điểm gọi do ứng dụng kiểm soát.
    static void approveThroughGuard(
            InvoiceService service, Role actorRole, long invoiceId)
            throws NoSuchMethodException {

        Objects.requireNonNull(service, "service");
        Objects.requireNonNull(actorRole, "actorRole");

        Method method = InvoiceService.class.getMethod(
                "approve", long.class);

        // Bước 1: đọc siêu dữ liệu.
        RequiresRole requirement =
                method.getAnnotation(RequiresRole.class);

        // Bước 2: diễn giải hợp đồng. Ở điểm gọi bắt buộc có chính sách,
        // thiếu annotation là lỗi cấu hình, không mặc định cho phép.
        if (requirement == null) {
            throw new IllegalStateException("Missing role policy");
        }

        // Bước 3: thực thi quyết định truy cập.
        if (actorRole != requirement.value()) {
            throw new SecurityException("Access denied");
        }

        // Bước 4: chỉ gọi nghiệp vụ sau khi qua kiểm tra.
        service.approve(invoiceId);
    }

    public static void main(String[] args)
            throws NoSuchMethodException {

        InvoiceService service = new InvoiceService();

        try {
            approveThroughGuard(service, Role.USER, 101L);
        } catch (SecurityException rejected) {
            System.out.println(rejected.getMessage());
        }

        approveThroughGuard(service, Role.ADMIN, 102L);

        // service.approve(103L);
        // Nếu gọi trực tiếp như trên, annotation không tự kiểm tra quyền.
    }
}
```

Đầu ra dự kiến:

```text
Access denied
Approved invoice 102
```

Ở ví dụ này, đối tượng `RequiresRole` chỉ chứa một giá trị `Role.ADMIN`. Quyết định từ chối đến từ lệnh `throw new SecurityException(...)` trong `approveThroughGuard`. Nếu xóa khối kiểm tra mà giữ annotation, không còn cơ chế cưỡng chế quyền ở đường gọi này.

**Giới hạn của ví dụ:** đây là minh họa cơ chế, không phải mô hình bảo mật production. `InvoiceService.approve(...)` vẫn có thể bị gọi trực tiếp bởi mã khác. Trong hệ thống thật, mọi đường có khả năng thay đổi dữ liệu nhạy cảm phải đi qua điểm kiểm soát được bảo vệ, hoặc service phải tự kiểm tra quyền dựa trên ngữ cảnh tin cậy. Không nên nhận `actorRole` như một chuỗi hoặc enum tự do do client tự khai báo rồi coi đó là bằng chứng danh tính; role phải được suy ra từ cơ chế xác thực và phân quyền được tin cậy.

### 4.1. Thiết kế thực thi nghiệp vụ ngay trong service

Nếu không thể bảo đảm mọi caller đều đi qua guard, đưa kiểm tra vào service hoặc một cơ chế bắt buộc của tầng nghiệp vụ:

```java
final class ProtectedInvoiceService {
    void approve(long invoiceId, Role authenticatedRole) {
        // authenticatedRole phải có nguồn từ ngữ cảnh xác thực tin cậy.
        if (authenticatedRole != Role.ADMIN) {
            throw new SecurityException("Access denied");
        }
        System.out.println("Approved invoice " + invoiceId);
    }
}
```

Ở đây **logic kiểm tra nằm trong mã thực thi**, hoạt động dù có annotation hay không. Nếu kết hợp annotation với interceptor/framework, vẫn phải bảo đảm mọi đường gọi thực sự chịu cùng chính sách.

## 5. Reflection đọc những gì và không đọc những gì?

Các API trong `java.lang.reflect` và `java.lang.reflect.AnnotatedElement` hỗ trợ tìm metadata của class, method, field, constructor, parameter và những loại phần tử phản chiếu tương ứng.

Một số phương thức thường dùng:

| API | Công dụng | Điểm chú ý |
| --- | --- | --- |
| `element.isAnnotationPresent(A.class)` | Kiểm tra sự hiện diện phù hợp hợp đồng reflection | Không thực thi hành vi của annotation |
| `element.getAnnotation(A.class)` | Lấy một annotation kiểu `A` hoặc `null` | Cần retention `RUNTIME` và đúng phần tử |
| `element.getDeclaredAnnotation(A.class)` | Chỉ xét annotation khai báo trực tiếp trên phần tử | Có khác biệt khi class có annotation thừa kế |
| `element.getAnnotations()` | Lấy các annotation có thể nhìn thấy theo hợp đồng | Không đồng nghĩa “mọi annotation trong mã nguồn” |
| `element.getAnnotationsByType(A.class)` | Lấy các annotation kiểu `A`, gồm hỗ trợ repeatable | Thích hợp khi annotation được phép lặp |
| `method.getParameterAnnotations()` | Lấy annotation gắn trên từng khai báo tham số | Không thay thế metadata ở vị trí `TYPE_USE` |
| `field.getAnnotatedType()` | Truy cập metadata tại kiểu của field | Dùng cho annotation có `TYPE_USE` |

Ví dụ tìm annotation runtime từ phương thức:

```java
Method m = InvoiceService.class.getMethod("approve", long.class);

System.out.println(
    m.isAnnotationPresent(RequiresRole.class)
); // true

RequiresRole policy = m.getAnnotation(RequiresRole.class);
System.out.println(policy.value()); // ADMIN
```

Kết quả đúng với lớp và phương thức được đánh dấu ở phần 4. Tuy nhiên, nhận được `policy.value()` không phải một quyết định cho phép truy cập. Đây mới là **dữ liệu đầu vào** cho quyết định của chương trình.

### 5.1. `getAnnotation()` trả `null` không luôn có nghĩa “không cần quy tắc”

Có thể xảy ra nhiều nguyên nhân khi không tìm được annotation:

- Annotation type không có `RUNTIME` retention.
- Đang tìm sai phần tử, ví dụ tìm trên **class** thay vì **method**.
- Annotation nằm trên **method của interface** nhưng đang tìm trên method implementation.
- Phương thức bị override và annotation không được gắn lại.
- Framework đang dùng một lớp proxy hoặc phương thức cầu nối khác với phương thức bạn tra cứu.
- Annotation là repeatable và cần cách truy xuất phù hợp bằng `getAnnotationsByType`.

Khi quy tắc là bắt buộc, **không nên tự động coi “không đọc thấy metadata” là “cho phép”**. Phải có hợp đồng rõ: thiếu metadata là lỗi cấu hình, hay phương thức thực sự không yêu cầu chính sách?

### 5.2. Metadata kiểu và metadata khai báo là hai nơi khác nhau

`@Target(ElementType.TYPE_USE)` cho phép gắn annotation lên **vị trí sử dụng kiểu**, ví dụ kiểu generic hoặc kiểu trả về. Nó không tự biến metadata thành một annotation gắn trên `Field` theo nghĩa declaration.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface ReviewedType {
}

class ProductRow {
    java.util.List<@ReviewedType String> labels;
}
```

Để đọc `@ReviewedType` trên phần tử kiểu `String`, phải đi qua `AnnotatedType` và loại con phù hợp như `AnnotatedParameterizedType`; không thể suy ra rằng `getAnnotation(ReviewedType.class)` gọi trên `Field labels` sẽ trả về annotation ấy.

Annotation type-use thường được công cụ kiểm tra kiểu hoặc các thư viện metadata sử dụng. Sự hiện diện của nó không làm JVM tự động kiểm tra nullability hoặc validation khi truy cập dữ liệu.

## 6. Kế thừa và override: annotation không tự lan theo mọi cách

Một nguồn lỗi phổ biến là nghĩ rằng mọi annotation ở class cha hoặc method của interface đều tự xuất hiện trên class con khi dùng reflection.

### 6.1. `@Inherited` chỉ có phạm vi riêng

`@Inherited` hỗ trợ một số lần tìm annotation **ở mức class** thông qua superclass. Nó không khiến annotation được kế thừa từ interface và không áp dụng cơ chế đó cho annotation gắn ở phương thức.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Region {
    String value();
}

@Region("apac")
class BaseApi {
}

class ChildApi extends BaseApi {
}
```

```java
System.out.println(
    ChildApi.class.getAnnotation(Region.class).value()
); // apac

System.out.println(
    ChildApi.class.getDeclaredAnnotation(Region.class)
); // null: ChildApi không khai báo trực tiếp.
```

Nếu thay superclass bằng một interface có annotation, `@Inherited` không tự làm annotation ấy xuất hiện trên lớp implement theo hợp đồng reflection chuẩn. Framework có thể có quy tắc riêng để tìm trên interface.

### 6.2. Annotation trên method không tự “override theo” method

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Audited {
}

class ParentHandler {
    @Audited
    public void handle() {
    }
}

class ChildHandler extends ParentHandler {
    @Override
    public void handle() {
    }
}
```

```java
java.lang.reflect.Method childMethod =
        ChildHandler.class.getMethod("handle");

System.out.println(childMethod.isAnnotationPresent(Audited.class));
// false: method override không được gắn @Audited.
```

Bộ quét metadata tự viết cần xác định chính sách của nó: chỉ công nhận annotation gắn trực tiếp trên method thực thi, hay đi tìm annotation trên method tương ứng trong superclass/interface? **Reflection chuẩn không tự áp một quy tắc kế thừa method annotation tổng quát.**

Khi annotation phục vụ chính sách bắt buộc, quy tắc định vị method và thừa kế phải được kiểm thử riêng. Việc dựa vào “framework chắc sẽ tự tìm” dễ tạo ra một đường thực thi sai chính sách.

## 7. Proxy, interceptor và đường gọi bỏ qua xử lý annotation

Nhiều framework biến annotation thành hành vi bằng cách bọc lời gọi:

```text
Caller
  -> Proxy / Interceptor
      -> Đọc hoặc tra metadata đã lưu
      -> Áp dụng chính sách (validate, transaction, authorization...)
      -> Gọi phương thức thật
```

Ví dụ một framework có thể đọc `@Transactional` rồi mở transaction trước khi gọi phương thức; framework khác có thể dùng `@Cacheable` để truy vấn cache. Các annotation này không phải từ khóa thực thi của ngôn ngữ Java; tác dụng đến từ **thành phần cung cấp framework** và cấu hình được bật.

Điểm cần kiểm tra trong từng framework:

- **Lời gọi nào được đi qua proxy/interceptor?** Lời gọi trực tiếp đến đối tượng gốc có thể đi vòng qua nó.
- **Self-invocation:** trong cơ chế proxy phổ biến, một phương thức gọi một phương thức khác qua `this` có thể bỏ qua interceptor. Cơ chế weaving hoặc cách triển khai khác có thể có hành vi khác.
- **Method visibility và loại phương thức:** public/private/final/static có thể được xử lý khác tùy công nghệ proxy và framework.
- **Annotation được đọc ở đâu?** Interface, implementation, superclass hay method cụ thể?
- **Thời điểm đọc:** lúc khởi tạo bean, lần đầu gọi hay mỗi lần gọi? Có cache metadata không?
- **Phạm vi hiệu lực:** chỉ với đối tượng được framework quản lý hay cả đối tượng tạo bằng `new`?

Không suy luận từ tên `@Transactional`, `@Validated` hoặc `@Cacheable` rằng mọi phương thức mang tên ấy luôn có hành vi mong muốn. Cần kiểm tra **documentation đúng phiên bản và cấu hình framework** cùng với kiểm thử ở ranh giới vào thực tế.

## 8. Annotation không thay thế logic kiểm tra và bất biến nghiệp vụ

Có những quy tắc nên nằm trong code nghiệp vụ hoặc domain model thay vì chỉ được biểu diễn bằng metadata, nhất là:

1. **Bất biến dữ liệu:** số tiền không âm, tồn kho không thể trừ quá mức, trạng thái phải chuyển hợp lệ.
2. **Phân quyền quan trọng:** yêu cầu xác thực và kiểm tra quyền tại mọi lối vào dữ liệu nhạy cảm.
3. **Tính toàn vẹn giao dịch:** những cập nhật phải được thực thi atomically theo ranh giới transaction đúng.
4. **Điều kiện theo trạng thái runtime:** chính sách thay đổi theo đối tượng, thời điểm, tenant, cấu hình hoặc người dùng.
5. **Quy tắc cần có kiểm thử trực tiếp:** kết quả đầu vào/đầu ra và ngoại lệ phải kiểm chứng được mà không phụ thuộc một bộ quét metadata không rõ cấu hình.

Ví dụ quy tắc dữ liệu bắt buộc:

```java
public final class TransferService {
    public void transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        // Thực thi giao dịch qua cơ chế giao dịch đáng tin cậy.
    }
}
```

Có thể bổ sung annotation để framework xử lý validation đầu vào hoặc hiển thị tài liệu, nhưng **kiểm tra cốt lõi trong tầng nghiệp vụ vẫn cần được bảo đảm** khi có đường gọi không đi qua framework.

Cũng không nên đưa dữ liệu thay đổi theo từng request vào giá trị annotation vì phần tử annotation thông thường cần giá trị thích hợp **tại thời điểm biên dịch**. Annotation mô tả quy tắc tĩnh; thành phần thực thi mới kết hợp metadata với trạng thái runtime.

## 9. Một mô hình thực tế: annotation để mô tả, policy engine để quyết định

Giả sử có nhiều loại tác vụ:

```java
enum Operation {
    CREATE, APPROVE, CANCEL
}
```

Hệ thống có thể dùng annotation chỉ để **gán metadata định danh** cho handler:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface HandlesOperation {
    Operation value();
}
```

```java
final class OrderHandler {
    @HandlesOperation(Operation.APPROVE)
    public void approve(long orderId) {
        System.out.println("Approved " + orderId);
    }
}
```

Để xây dựng cơ chế hoàn chỉnh, cần thêm các bước độc lập:

| Bước | Công việc của thành phần xử lý | Ví dụ lỗi cần phát hiện |
| --- | --- | --- |
| Khám phá | Chọn đúng class/method có annotation, theo phạm vi khai báo | Quét nhầm method ở interface và bỏ sót implementation |
| Kiểm tra cấu hình | Xác thực metadata không trùng, thiếu hoặc mâu thuẫn | Hai handler cùng khai báo xử lý `APPROVE` |
| Đăng ký | Xây bảng ánh xạ operation → handler | Không có handler cho operation bắt buộc |
| Xác thực dữ liệu | Xác định người gọi, đầu vào và trạng thái nghiệp vụ | Dữ liệu giả mạo, `orderId` không hợp lệ |
| Áp dụng chính sách | Kiểm tra quyền và quy tắc domain | Gọi handler khi trạng thái không được phép |
| Thực thi | Gọi đúng method trong ranh giới phù hợp | Gọi nhầm method hoặc bỏ qua transaction |
| Quan sát và kiểm thử | Ghi log, metric và xác nhận các luồng thành công/thất bại | “Có annotation” nhưng request thực tế không đi qua engine |

Bản thân `@HandlesOperation` chỉ hỗ trợ bước **mô tả**. Có thể dùng registry tường minh thay cho quét annotation nếu hệ thống nhỏ, cần luồng xử lý dễ theo dõi hoặc cần kiểm soát tính đúng đắn ở compile time.

Với những tác vụ yêu cầu an toàn cao, nên **fail closed** khi metadata chính sách bắt buộc bị thiếu hoặc không hợp lệ. “Không tìm thấy annotation” không được ngầm biến thành “không cần kiểm tra” trừ khi đó thực sự là hợp đồng rõ ràng và đã được xem xét.

## 10. Xử lý lỗi reflection và hiệu năng tra cứu

Khi dùng reflection, các điều kiện lỗi không chỉ là “annotation có hay không”:

- `getMethod(...)` ném `NoSuchMethodException` nếu tên/chữ ký không khớp.
- `getAnnotation(...)` có thể trả `null` nếu annotation không hiện diện theo quy tắc reflection.
- Nếu metadata runtime nhắc đến kiểu không còn khả dụng, việc đọc phần tử annotation có thể phát sinh các ngoại lệ liên quan đến kiểu hoặc phiên bản.
- Khi truy cập member không public hoặc hoạt động giữa các module, quy tắc access của Java Platform Module System vẫn được áp dụng. Retention runtime **không cấp quyền truy cập riêng**.
- Nếu reflection trực tiếp gọi method qua `Method.invoke`, lỗi từ method được bọc theo hợp đồng `InvocationTargetException`; cần phân biệt lỗi thực thi nghiệp vụ với lỗi tra cứu metadata.

Trong framework cần quét nhiều class, metadata có thể được đọc lúc khởi động rồi lưu vào một registry/descriptor đã kiểm tra. Khi cache:

- Khóa phải xác định đúng `Method`, `Class`, class loader hoặc phạm vi liên quan.
- Tránh giữ tham chiếu tới class loader cũ khi ứng dụng hỗ trợ reload.
- Nếu chia sẻ cache giữa các luồng, dùng cấu trúc và cơ chế công bố dữ liệu an toàn.
- Đừng cache **quyết định phân quyền theo người gọi** như thể nó là metadata tĩnh của method. Metadata `@RequiresRole(ADMIN)` có thể cố định, nhưng role thật của từng người gọi phải được kiểm tra ở từng yêu cầu liên quan.

Tối ưu metadata lookup không quan trọng hơn tính đúng đắn của điểm cưỡng chế chính sách. Chỉ tối ưu sau khi xác định nơi thực tế chiếm thời gian.

## 11. Lặp lại và vị trí annotation: cần chọn API reflection phù hợp

### 11.1. Annotation lặp lại

Java hiện đại hỗ trợ `@Repeatable`:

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

@Label("api")
@Label("internal")
class Endpoint {
}
```

```java
Label[] tags = Endpoint.class.getAnnotationsByType(Label.class);
System.out.println(tags.length); // 2
```

Nếu công cụ của bạn chỉ kiểm tra `getAnnotation(Label.class)`, nó có thể không thu thập đúng tập metadata lặp. Dùng `getAnnotationsByType` cho quy tắc cần đọc nhiều annotation cùng loại, rồi xác định logic gộp chính sách theo hợp đồng.

### 11.2. Annotation đặt tại vị trí sử dụng kiểu

Metadata `TYPE_USE` xuất hiện trên cách dùng kiểu, không nhất thiết là annotation của khai báo trường/phương thức:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Reviewed {
}

class Ticket {
    java.util.List<@Reviewed String> tags;
}
```

Nếu cần đọc annotation của `String` trong `List<String>`, phải duyệt qua API `AnnotatedType`/`AnnotatedParameterizedType` ở đúng vị trí. Gọi `Ticket.class.getDeclaredField("tags").getAnnotation(Reviewed.class)` không tương đương việc đọc annotation ở type argument.

Điều này cũng cho thấy một nguyên tắc chung: **metadata có vị trí chính xác trong mô hình kiểu**. Một framework chỉ quét class-level hoặc method-level annotation không mặc nhiên hiểu mọi annotation type-use.

## 12. Kiểm thử cơ chế thực thi, không chỉ kiểm thử metadata

Một bài kiểm tra như sau chỉ chứng minh annotation hiện diện:

```java
Method method = InvoiceService.class.getMethod("approve", long.class);

if (!method.isAnnotationPresent(RequiresRole.class)) {
    throw new AssertionError("Missing annotation");
}
```

Nó **chưa** chứng minh người dùng không có quyền sẽ bị chặn. Khi quy tắc liên quan đến phân quyền, validation, transaction hoặc ghi log, cần kiểm thử thêm hành vi:

| Nhóm kiểm thử | Câu hỏi cần xác nhận |
| --- | --- |
| Metadata | Annotation có retention đúng, giá trị đúng và nằm đúng vị trí? |
| Điều hướng | Lời gọi từ entry point thật có đi qua thành phần xử lý chính sách? |
| Trường hợp cho phép | Người dùng/ngữ cảnh hợp lệ được thực thi chính xác? |
| Trường hợp từ chối | Người dùng/ngữ cảnh sai bị ngăn **trước** khi có side effect? |
| Thiếu cấu hình | Nếu annotation bắt buộc vắng mặt, hệ thống báo lỗi hay fail closed? |
| Đường gọi phụ | Gọi nội bộ, scheduler, message consumer, test utility có đi qua cùng chính sách? |
| Phương thức kế thừa/proxy | Metadata được tìm đúng trên method/class thực thi? |
| Đồng thời và transaction | Chính sách có được áp dụng ổn định khi có lỗi hoặc nhiều yêu cầu cùng lúc? |

Trong ví dụ `approveThroughGuard`, các kiểm tra cần thiết tối thiểu là:

1. Role `USER` bị từ chối, service không in dòng `Approved ...`.
2. Role `ADMIN` được cho phép.
3. Thiếu `@RequiresRole` ở nơi chính sách là bắt buộc phải phát hiện lỗi cấu hình.
4. Một lời gọi trực tiếp đến `InvoiceService.approve` **có thể bỏ qua** guard minh họa; thiết kế production phải loại bỏ hoặc kiểm soát đường này.

Đó là lý do các bài test chỉ quét annotation bằng reflection dễ tạo **cảm giác đã được bảo vệ** trong khi đường chạy thực tế không áp dụng policy.

## 13. Sai lầm phổ biến và cách sửa

| Nhầm lẫn | Thực tế/cách xử lý |
| --- | --- |
| “Có `@Retention(RUNTIME)` là quy tắc tự chạy.” | Retention chỉ quyết định khả năng đọc metadata bằng reflection. |
| “Method gắn `@RequiresRole` sẽ tự từ chối người không có quyền.” | Phải có guard/interceptor/service kiểm tra quyền và bao phủ mọi đường gọi. |
| “Dùng `getAnnotation` tìm được metadata là kiểm thử bảo mật đã xong.” | Cần kiểm thử hành vi cho phép/từ chối tại entry point. |
| “Annotation không tìm thấy nghĩa là không cần kiểm tra.” | Nếu chính sách bắt buộc, thiếu annotation phải được phát hiện theo hướng fail closed. |
| “`@Inherited` áp dụng cho cả method và interface.” | `@Inherited` có quy tắc riêng ở class qua superclass. |
| “Annotation trên method interface luôn hiện trên method implementation.” | Reflection tiêu chuẩn không tự áp quy tắc kế thừa đó; framework có thể tìm theo chính sách riêng. |
| “Framework proxy chắc chắn chặn được lời gọi qua `this`.” | Một số cơ chế proxy bỏ qua self-invocation; cần kiểm tra công nghệ thực tế. |
| “Annotation chứa mã quyền nên có thể tin giá trị role từ client.” | Danh tính và quyền của caller phải đến từ cơ chế xác thực tin cậy. |
| “Annotation `TYPE_USE` tìm được bằng `Field.getAnnotation`.” | Đọc đúng `AnnotatedType` và thành phần kiểu tương ứng. |
| “Annotation lặp đọc được hết bằng `getAnnotation`.” | Dùng `getAnnotationsByType` khi muốn thu thập toàn bộ annotation lặp. |
| “Đổi retention sang runtime là đủ cho annotation processor hoặc bytecode tool.” | Chọn retention/consumer theo giai đoạn; xử lý metadata vẫn là trách nhiệm của công cụ. |
| “Dựa vào annotation để lưu trạng thái thay đổi theo request.” | Giá trị annotation là metadata tĩnh; trạng thái runtime thuộc logic/config/runtime context. |

## 14. Bài tập vận dụng

### Bài 1. Phân biệt metadata với chính sách

Cho:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Verified {
}

class PaymentService {
    @Verified
    void send(long amount) {
        System.out.println("Sent " + amount);
    }
}
```

Câu hỏi:

1. Lời gọi `new PaymentService().send(-10)` có bị Java tự ngăn không?
2. Có thể dùng reflection tìm `@Verified` ở runtime không?
3. Cần thay đổi gì nếu muốn bảo đảm `amount > 0` ở mọi đường gọi?

**Đáp án:** (1) Không; code trên vẫn in dữ liệu. (2) Có nếu tra cứu đúng `Method` và dùng `RUNTIME` retention. (3) Đặt kiểm tra trong phương thức hoặc tại mọi điểm thực thi bắt buộc, kèm kiểm thử các đường gọi. Tên annotation không tạo điều kiện kiểm tra.

### Bài 2. Annotation ở interface

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Trace {
}

interface Processor {
    @Trace
    void run();
}

class ProcessorImpl implements Processor {
    @Override
    public void run() {
    }
}
```

Hỏi:

- `Processor.class.getMethod("run").isAnnotationPresent(Trace.class)` trả gì?
- `ProcessorImpl.class.getMethod("run").isAnnotationPresent(Trace.class)` trả gì?

**Đáp án:** Lần đầu trả `true` vì annotation gắn trực tiếp vào method của interface; lần hai trả `false` vì annotation method không tự kế thừa sang method implementation. Bộ quét/framework muốn gộp thông tin từ interface phải thực hiện chính sách tra cứu riêng.

### Bài 3. Reflection tìm thấy nhưng cơ chế bị vòng qua

Một controller gọi service qua proxy có áp dụng kiểm tra `@RequiresRole`; một scheduler khác tạo `new InvoiceService()` rồi gọi trực tiếp `approve`. Tại sao annotation không đủ bảo vệ scheduler?

**Đáp án:** Proxy/controller là nơi mã kiểm tra quyền được thực thi, còn scheduler gọi đối tượng khác và không đi qua thành phần đó. Cần đặt kiểm tra ở điểm bắt buộc dùng chung, bảo vệ mọi đường cập nhật hoặc chủ động phân chia những đường system task được tin cậy với hợp đồng rõ ràng. Chỉ gắn annotation ở phương thức không đảm bảo các đường gọi đều bị chặn.

### Bài 4. Chọn retention phù hợp

Hệ thống có hai annotation:

- `@GenerateMapper` chỉ được annotation processor đọc khi biên dịch.
- `@RuntimeRoute` được router đọc qua reflection khi ứng dụng khởi động.

**Đáp án:** `@GenerateMapper` có thể dùng `SOURCE` nếu chỉ cần trong giai đoạn xử lý mã nguồn; `@RuntimeRoute` cần `RUNTIME` để reflection đọc được. Cả hai vẫn cần thành phần xử lý riêng; retention không thay thế hành động tạo mã hoặc điều hướng request.

## 15. Checklist thiết kế và review

Trước khi đưa một annotation runtime vào luồng nghiệp vụ, hãy trả lời các câu hỏi sau:

1. **Ý nghĩa metadata:** Annotation mô tả chính sách nào, phần tử và giá trị mặc định có rõ ràng không?
2. **Vị trí và retention:** `@Target`, `@Retention` có phù hợp cách xử lý không?
3. **Consumer:** Thành phần nào đọc annotation, lúc nào, bằng API nào?
4. **Điểm cưỡng chế:** Logic nào thực sự chặn hoặc biến đổi hành vi, và xảy ra trước side effect hay không?
5. **Bao phủ đường gọi:** HTTP, batch, scheduler, message consumer, gọi nội bộ và test utility có cùng quy tắc không?
6. **Thiếu annotation:** Khi bắt buộc có policy, hệ thống fail closed hay có thể rơi vào default cho phép?
7. **Quy tắc tra cứu:** Có kế thừa, override, interface, proxy, method bridge hoặc annotation lặp không?
8. **Ngữ cảnh runtime:** Người gọi, tenant, quyền, transaction và dữ liệu nghiệp vụ được kiểm tra từ nguồn đáng tin cậy như thế nào?
9. **Kiểm thử:** Có test cho cả cho phép, từ chối, lỗi cấu hình và đường gọi bypass không?
10. **Vận hành:** Có log/metric phù hợp để phát hiện chính sách không được thực thi hoặc cấu hình sai không?

Để code dễ bảo trì, hãy coi annotation là **một hợp đồng metadata được diễn giải có chủ đích**, không phải “một phép màu” làm Java tự đổi hành vi. Khi cơ chế xử lý đủ rõ, annotation giúp giảm lặp cấu hình và nhất quán quy tắc; khi thiếu cơ chế ấy, nó chỉ là thông tin đính kèm.

## 16. Tài liệu tham khảo

- [Java Language Specification `9.6 — Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): cú pháp annotation type, các meta-annotation và quy tắc giá trị.
- [Java Language Specification `9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): vị trí sử dụng và ngữ nghĩa annotation.
- [Java SE 25 API — `Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): retention policy của một annotation type.
- [Java SE 25 API — `Inherited`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Inherited.html): quy tắc thừa kế annotation ở mức class.
- [Java SE 25 API — `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): hợp đồng các phương thức `getAnnotation`, `getDeclaredAnnotation`, `getAnnotationsByType`.
- [Java SE 25 API — `Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): reflection đối với phương thức và lời gọi `invoke`.

**Ghi nhớ:** Annotation runtime giúp **đọc siêu dữ liệu**, còn việc thực thi quy tắc nghiệp vụ là trách nhiệm của **thành phần xử lý tại đường gọi thực tế**. Hãy kiểm tra đúng nơi metadata được lưu, xác định điểm cưỡng chế, thiết kế lỗi cấu hình theo hướng an toàn và kiểm thử cả hành vi lẫn khả năng đi vòng qua cơ chế.
