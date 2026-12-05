# `@Documented` và tài liệu API trong Java

Khi một thư viện Java công bố API cho các nhóm phát triển khác sử dụng, **tài liệu API** cần giải thích không chỉ tên phương thức và tham số, mà còn những cam kết hoặc lưu ý gắn với API đó. Annotation là cách gắn metadata có cấu trúc vào khai báo Java. Tuy nhiên, **không phải annotation tùy chỉnh nào cũng tự xuất hiện trong tài liệu Javadoc**.

`@Documented` là một **meta-annotation** thuộc gói `java.lang.annotation`, dùng để đánh dấu **kiểu annotation** mà thông tin sử dụng của nó nên được đưa vào tài liệu API được tạo bằng công cụ như Javadoc. Tính năng này có từ Java 5 và vẫn được dùng trong Java hiện đại, đặc biệt khi xây dựng API công khai, framework và thư viện nội bộ có tài liệu tự động.

Bài thuộc chương **Annotation** của module `JAVA_VERSION_JAVA5`. Trọng tâm là cách hoạt động và sử dụng `@Documented` đúng mục đích, cách phối hợp với `@Retention` và `@Target`, cùng những giới hạn cần hiểu khi xây dựng tài liệu API.

## 1. `@Documented` giải quyết vấn đề gì?

Giả sử một thư viện định nghĩa annotation `@StableApi` để thông báo rằng một lớp hoặc phương thức được duy trì theo chính sách tương thích của thư viện. Một đối tượng sử dụng thư viện muốn biết phương thức nào được đánh dấu ổn định; họ thường mở Javadoc thay vì đọc toàn bộ mã nguồn.

Nếu **kiểu annotation** `StableApi` được khai báo với `@Documented`, công cụ Javadoc tiêu chuẩn có thể đưa annotation đó vào phần mô tả khai báo API đã gắn annotation, trong phạm vi các phần tử đang được tạo tài liệu.

Ngược lại, nếu định nghĩa `StableApi` **không có** `@Documented`, việc gắn `@StableApi` vẫn là mã Java hợp lệ; tuy nhiên annotation đó không được đưa vào Javadoc như một annotation được yêu cầu ghi tài liệu theo cơ chế này.

```java
import java.lang.annotation.Documented;

@Documented
public @interface StableApi {
}
```

Ở đây `@Documented` đặt trên **khai báo kiểu annotation** `StableApi`; không đặt trực tiếp trên phương thức nghiệp vụ. Khi một phương thức dùng `@StableApi`, Javadoc xử lý thông tin đó theo metadata của kiểu `StableApi`.

**Phân biệt:** `@Documented` không tự tạo mô tả chức năng, không kiểm tra tính ổn định của API và không làm cho phương thức có thể gọi được từ bên ngoài. Nó chỉ là tín hiệu cho công cụ tài liệu về cách trình bày annotation.

## 2. Cú pháp đầy đủ của một annotation dùng để công bố metadata API

Ba meta-annotation thường xuất hiện cùng nhau nhưng có **vai trò khác nhau**:

| Meta-annotation | Câu hỏi mà nó trả lời | Ý nghĩa |
| --- | --- | --- |
| `@Documented` | Có nên đưa annotation này vào tài liệu API? | Cho công cụ tạo Javadoc biết nên hiển thị những lần sử dụng annotation |
| `@Target` | Annotation được đặt ở đâu? | Hạn chế các vị trí hợp lệ như lớp, phương thức, trường dữ liệu |
| `@Retention` | Metadata được giữ tới giai đoạn nào? | Quy định chỉ ở source, trong class file, hoặc có thể đọc lúc chạy qua reflection |

Ví dụ định nghĩa có thể sử dụng trong thư viện Java hiện đại:

**Tệp `StableApi.java`**

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Đánh dấu API mà thư viện công bố hỗ trợ ổn định theo
 * chính sách tương thích được mô tả trong tài liệu dự án.
 *
 * <p>Đây là thông tin hợp đồng dành cho người sử dụng API;
 * annotation tự nó không kiểm tra hay thực thi chính sách.
 */
@Documented
@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface StableApi {
    /** Phiên bản đầu tiên áp dụng chính sách ổn định. */
    String since();
}
```

**Tệp `StringRules.java`**

```java
/**
 * Các thao tác kiểm tra chuỗi đầu vào của thư viện.
 */
@StableApi(since = "1.2")
public final class StringRules {
    private StringRules() {
    }

    /**
     * Kiểm tra chuỗi có ít nhất một ký tự không phải khoảng trắng.
     *
     * @param text chuỗi cần kiểm tra; cho phép null
     * @return true nếu chuỗi không rỗng sau khi loại khoảng trắng đầu/cuối
     * @since 1.2
     */
    @StableApi(since = "1.2")
    public static boolean hasText(String text) {
        return text != null && !text.trim().isEmpty();
    }
}
```

Khi sinh Javadoc với doclet chuẩn, người đọc thấy `@StableApi(since="1.2")` gắn với khai báo lớp `StringRules` và phương thức `hasText`. Chuỗi `since` là **giá trị của phần tử annotation**, còn thẻ Javadoc `@since 1.2` nằm trong comment của phương thức. Chúng phục vụ những mục đích liên quan nhưng **không đồng nhất** và không tự đồng bộ với nhau.

Để hai tệp ví dụ biên dịch được, đặt chúng trong cùng package hoặc thêm `package` và import tương ứng theo tổ chức dự án. Ví dụ trên dùng package mặc định để tập trung vào cơ chế annotation; trong dự án thực, nên sử dụng package có tên.

## 3. Tài liệu Javadoc thể hiện điều gì?

Với hai tệp nguồn trên, có thể tạo tài liệu HTML bằng công cụ `javadoc` được cung cấp trong JDK:

```bash
javadoc -d api-docs StableApi.java StringRules.java
```

Lệnh này **minh họa cách tạo tài liệu**; bài học không yêu cầu chạy lệnh. Thư mục `api-docs` là nơi nhận kết quả HTML. Khi dự án có nhiều package, công cụ build như Maven hoặc Gradle thường cấu hình tác vụ tạo Javadoc cho toàn bộ API.

Thông tin hiển thị phụ thuộc vào **phạm vi sinh tài liệu** và **doclet/công cụ**. Với Javadoc tiêu chuẩn:

- Nếu một lớp/phương thức được đưa vào tài liệu và dùng annotation có `@Documented`, việc sử dụng annotation có thể xuất hiện bên cạnh khai báo của phần tử đó.
- Các comment Javadoc như mô tả chức năng, `@param`, `@return`, `@throws` và `@since` được trình bày theo cơ chế riêng, độc lập với `@Documented`.
- Phương thức `private` không tự nhiên xuất hiện trong tài liệu API công khai chỉ vì nó được gắn annotation có `@Documented`. Phạm vi truy cập của phần tử và tùy chọn của công cụ sinh tài liệu vẫn có hiệu lực.
- `@Documented` không có nghĩa **mọi công cụ tài liệu bên thứ ba** đều trình bày annotation giống Javadoc tiêu chuẩn. Với pipeline tùy chỉnh, cần kiểm tra kết quả của công cụ đang sử dụng.

Vì vậy, khi xuất bản một thư viện, hãy **kiểm tra bản Javadoc được sinh ra** và đọc nó như người dùng API. Việc metadata hợp lệ trong source không bảo đảm bản tài liệu cuối cùng đáp ứng tất cả kỳ vọng về trình bày.

## 4. `@Documented` không đồng nghĩa với `@Retention(RUNTIME)`

Một trong những nhầm lẫn quan trọng nhất là cho rằng annotation được hiển thị trong Javadoc thì mặc nhiên phải được lưu đến runtime.

**`@Documented` quyết định việc đưa annotation vào tài liệu; `@Retention` quyết định vòng đời lưu giữ metadata trong Java.** Hai quyết định này độc lập.

| Retention | Tồn tại trong mã nguồn? | Có trong class file để các công cụ xử lý? | Truy xuất bằng reflection lúc chạy? | Có thể kết hợp `@Documented`? |
| --- | --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Có | Không được lưu sau khi biên dịch | Không | Có |
| `RetentionPolicy.CLASS` | Có | Có | Không qua API reflection annotation thông thường | Có |
| `RetentionPolicy.RUNTIME` | Có | Có | Có | Có |

Javadoc tạo tài liệu từ **source** nên một annotation có `@Documented` và `@Retention(SOURCE)` vẫn có thể được hiển thị trong tài liệu khi sinh từ mã nguồn. Không cần chọn `RUNTIME` chỉ để Javadoc thấy annotation.

Ví dụ một marker dành riêng cho tài liệu:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.SOURCE)
public @interface ApiNote {
    String value();
}
```

```java
public class InventoryApi {
    /** Trả về số mặt hàng hiện có trong kho. */
    @ApiNote("Giá trị trả về không âm")
    public int getAvailableCount() {
        return 0;
    }
}
```

`@ApiNote` có thể xuất hiện trong Javadoc nhưng không thể lấy bằng reflection lúc chạy, vì đã khai báo `SOURCE`. Muốn dùng annotation để đăng ký endpoint, kiểm tra cấu hình hay áp dụng logic bằng reflection, cần chọn `RUNTIME` **và** viết cơ chế đọc/xử lý annotation tương ứng.

Nếu không khai báo `@Retention`, kiểu annotation mặc định có retention là **`CLASS`**. Nên ghi rõ `@Retention` với các annotation tạo ra như một phần hợp đồng API để người bảo trì hiểu chủ đích.

## 5. `@Target` xác định vị trí có thể xuất hiện trong API

Một annotation chỉ xuất hiện tại những vị trí mà `@Target` cho phép. Việc thêm `@Documented` **không mở rộng** các vị trí đó.

```java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface AuditedOperation {
    String category();
}
```

Khai báo trên hợp lệ ở phương thức:

```java
class PaymentService {
    @AuditedOperation(category = "payment")
    public void submitPayment() {
        // Triển khai nghiệp vụ.
    }
}
```

Đặt `@AuditedOperation` trên khai báo lớp sẽ bị trình biên dịch từ chối vì `@Target` chỉ cho phép `METHOD`.

Các target thường hữu ích trong tài liệu API gồm:

| `ElementType` | Vị trí khai báo | Ví dụ mục đích |
| --- | --- | --- |
| `TYPE` | Lớp, interface, enum, annotation type | Đánh dấu loại API hoặc phạm vi hợp đồng |
| `METHOD` | Phương thức | Cam kết hoặc điều kiện sử dụng phương thức |
| `CONSTRUCTOR` | Constructor | Điều kiện khởi tạo đối tượng |
| `FIELD` | Trường dữ liệu | Metadata của trường công khai khi cần thiết |
| `PARAMETER` | Tham số phương thức/constructor | Metadata cho tham số |
| `TYPE_USE` | Vị trí sử dụng kiểu (Java 8+) | Metadata gắn với kiểu tại vị trí sử dụng |

Các target như `TYPE_USE` có cơ chế hiển thị và công cụ phân tích riêng; đừng giả định rằng annotation type-use sẽ được mọi doclet trình bày theo cùng cách với annotation trên khai báo phương thức. Hãy kiểm tra tài liệu sinh ra khi dùng annotation trên kiểu.

## 6. `@Documented` và `@Inherited` là hai khái niệm độc lập

`@Inherited` là một meta-annotation khác, quy định **một trường hợp kế thừa annotation khi truy vấn metadata lúc chạy trên lớp con**. Nó không đồng nghĩa với việc đưa annotation vào tài liệu API.

| Khả năng | `@Documented` | `@Inherited` |
| --- | --- | --- |
| Ảnh hưởng trực tiếp đến Javadoc tiêu chuẩn | Có, đề nghị ghi các lần dùng annotation | Không phải mục đích chính |
| Ảnh hưởng đến reflection trên lớp con | Không | Có, trong giới hạn nhất định |
| Có làm annotation tự xuất hiện trên các phương thức override? | Không | Không |
| Có thay thế `@Retention(RUNTIME)`? | Không | Không; reflection cần retention thích hợp |

Ví dụ annotation được kế thừa khi truy vấn lớp:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface ComponentCategory {
    String value();
}
```

```java
@ComponentCategory("service")
class BaseService {
}

class OrderService extends BaseService {
}

class Demo {
    public static void main(String[] args) {
        ComponentCategory category =
            OrderService.class.getAnnotation(ComponentCategory.class);
        System.out.println(category.value()); // service
    }
}
```

`OrderService` không khai báo trực tiếp `@ComponentCategory` nhưng lời gọi `getAnnotation` có thể tìm annotation qua lớp cha nhờ `@Inherited`. Cơ chế này **chỉ áp dụng khi truy vấn annotation trên các lớp**, không có ý nghĩa tổng quát cho method/field và không khiến annotation trên interface tự động kế thừa qua lớp triển khai.

`@Documented` ở ví dụ trên liên quan đến tài liệu Javadoc; việc truy vấn annotation kế thừa là kết quả của `@Inherited` kết hợp `@Retention(RUNTIME)`. Cũng cần tránh suy rằng việc lớp con không viết trực tiếp annotation sẽ luôn khiến Javadoc hiển thị annotation trên trang lớp con: tài liệu sinh ra và reflection là hai cơ chế khác nhau.

## 7. Annotation có `@Documented` khác gì comment Javadoc?

Một annotation có thể cung cấp metadata **có cấu trúc**, ví dụ `@StableApi(since="1.2")`. Comment Javadoc cung cấp **diễn giải bằng ngôn ngữ tự nhiên**, ví dụ mục đích của phương thức, cách truyền tham số, ngoại lệ và những giới hạn quan trọng.

```java
/**
 * Chuẩn hóa mã đơn hàng để lưu trữ.
 *
 * <p>Đầu vào không được là null hoặc chuỗi trống. Phương thức loại bỏ
 * khoảng trắng đầu/cuối rồi chuyển chữ cái sang dạng in hoa.
 *
 * @param code mã đơn hàng từ người dùng
 * @return mã đã chuẩn hóa
 * @throws IllegalArgumentException nếu mã không hợp lệ
 * @since 1.2
 */
@StableApi(since = "1.2")
public static String normalizeOrderCode(String code) {
    if (code == null || code.trim().isEmpty()) {
        throw new IllegalArgumentException("Invalid order code");
    }
    return code.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Trong ví dụ:

- `@StableApi` là metadata có cấu trúc, sử dụng được khi định nghĩa chính sách công bố API.
- `@Documented` trên kiểu `StableApi` cho phép hiện metadata đó trong Javadoc.
- `@param`, `@return`, `@throws` và `@since` là **thẻ của Javadoc comment**, không phải annotation Java.
- Nội dung comment vẫn phải giải thích hợp đồng thực sự của phương thức; `@Documented` không thay thế được việc viết tài liệu.

Với các annotation mang ý nghĩa đặc biệt như `@Deprecated`, công cụ và trình biên dịch có thêm cơ chế riêng theo hợp đồng của annotation đó. Việc tự khai báo `@Documented` trên một annotation tùy chỉnh **không khiến trình biên dịch phát cảnh báo, kiểm tra API ổn định hoặc sinh validation**.

## 8. Khi nào nên thêm `@Documented`?

`@Documented` phù hợp với annotation mà **người sử dụng API cần nhìn thấy** để hiểu cách tương tác với thư viện:

| Nhóm annotation | Có nên dùng `@Documented`? | Lý do |
| --- | --- | --- |
| Phân loại hoặc cam kết API công khai | Thường có | Cho người dùng biết ý nghĩa và phạm vi cam kết |
| Ràng buộc input/output công khai | Thường có | Giúp nhận ra điều kiện cần tuân thủ |
| Đánh dấu lifecycle hoặc khả năng tương thích | Thường có | Metadata hữu ích cho người tích hợp |
| Annotation chỉ phục vụ công cụ build nội bộ | Tùy trường hợp | Nếu không phải hợp đồng bên ngoài, hiển thị có thể không cần thiết |
| Annotation chứa thông tin triển khai nội bộ | Cân nhắc kỹ | Tránh làm tài liệu API rườm rà hoặc lộ chi tiết không thuộc hợp đồng |

Tiêu chí quyết định:

1. **Người đọc Javadoc có cần biết annotation này để dùng API đúng không?** Nếu có, `@Documented` thường hợp lý.
2. **Annotation đã có tên và các phần tử dễ hiểu chưa?** `@Documented` không sửa được tên khó hiểu hoặc ý nghĩa nhập nhằng.
3. **Giá trị annotation có được duy trì như một phần hợp đồng không?** Nếu giá trị xuất hiện trong tài liệu công khai, việc thay đổi nó nên được xem xét trong quy trình quản lý tương thích.
4. **Có tài liệu cho chính kiểu annotation chưa?** Cần Javadoc comment giải thích rõ mục đích, các phần tử, giả định và giới hạn.
5. **Công cụ công bố tài liệu có xử lý annotation đó đúng không?** Cần xem bản HTML thực tế, nhất là với doclet hoặc pipeline tùy chỉnh.

Không nên gắn `@Documented` cho mọi annotation theo thói quen. Tài liệu API tốt tập trung vào thông tin người sử dụng cần để ra quyết định.

## 9. Các lỗi thường gặp

### 9.1. Đặt `@Documented` lên lớp hoặc phương thức nghiệp vụ

**Sai cú pháp:**

```java
// @Documented
// public class PaymentService { }
```

`@Documented` có target `ANNOTATION_TYPE`. Cần đặt nó trên **khai báo `@interface`**, sau đó dùng annotation tự định nghĩa trên lớp hoặc phương thức:

```java
@Documented
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@interface PublicContract {
}

@PublicContract
class PaymentService {
}
```

Đoạn minh họa cần các import tương ứng trong `java.lang.annotation` như ở các ví dụ đầy đủ phía trên.

### 9.2. Chỉ thêm `@Documented` nhưng không giải thích annotation

Một tên `@Policy(level=2)` xuất hiện trong Javadoc có thể vô ích nếu không ai biết `level=2` có nghĩa gì. Hãy viết Javadoc comment ngay trên khai báo `@interface` và cho các phần tử của annotation, sau đó bảo đảm có thể điều hướng tới phần giải thích đó từ tài liệu API.

### 9.3. Cho rằng `@Documented` làm annotation xuất hiện qua reflection

Reflection phụ thuộc vào `@Retention(RUNTIME)` (và cách truy vấn). Một annotation chỉ được lưu ở `SOURCE` hoặc `CLASS` không thể trở thành runtime annotation chỉ nhờ `@Documented`.

Đối chiếu với `@StableApi` từ ví dụ:

```java
boolean visibleAtRuntime =
    StringRules.class
        .getDeclaredMethod("hasText", String.class)
        .isAnnotationPresent(StableApi.class);

System.out.println(visibleAtRuntime); // true: vì RUNTIME retention
```

Điều kiện để `true` ở đây là phương thức có `@StableApi`, kiểu annotation có retention `RUNTIME` và chương trình có quyền truy cập phương thức tương ứng. `@Documented` không tham gia quyết định.

### 9.4. Cho rằng annotation trên lớp tự áp dụng cho mọi phương thức

`@StableApi` đặt trên lớp không có nghĩa mọi phương thức trong lớp **được gắn trực tiếp** annotation đó trong metadata. Nếu hợp đồng cần đánh dấu phương thức riêng, phải đặt annotation đúng trên phương thức hoặc thiết kế quy tắc phân cấp và công cụ xử lý rõ ràng. `@Documented` không thay đổi quy tắc đó.

### 9.5. Dựa vào công cụ tài liệu nhưng không kiểm tra phạm vi xuất bản

Nếu Javadoc chỉ xuất bản các thành viên `public`, một annotation trên thành viên `private` không mặc nhiên xuất hiện trong bản tài liệu đó. Nếu dự án dùng doclet tùy chỉnh, kết quả hiển thị có thể khác. Cần kiểm tra đầu ra HTML, đường dẫn và mức truy cập thực tế của pipeline.

## 10. Bài thực hành: dự đoán điều gì xuất hiện trong Javadoc

Cho hai kiểu annotation sau:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.METHOD)
@interface ApiHint {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface InternalMarker {
}
```

Và khai báo API:

```java
public class ExampleApi {
    /** Chuyển đổi chuỗi đầu vào thành chữ in hoa. */
    @ApiHint("Đầu vào có thể rỗng")
    @InternalMarker
    public String upper(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
```

Hãy trả lời:

1. Annotation nào được đánh dấu để hiển thị trong Javadoc chuẩn?
2. Annotation nào có thể đọc bằng reflection lúc chạy?
3. Nếu bỏ `@Documented` khỏi `ApiHint`, phương thức `upper` có thay đổi hành vi không?
4. Nếu yêu cầu cả hai annotation xuất hiện trong tài liệu API, cần sửa gì?

**Gợi ý đáp án:**

1. `@ApiHint`, vì kiểu annotation được đánh dấu `@Documented`; `SOURCE` retention không cản việc Javadoc đọc source.
2. `@InternalMarker`, vì có `RUNTIME` retention; `@ApiHint` không tồn tại trong class file sau khi biên dịch.
3. Không. `@Documented` là metadata phục vụ tài liệu, không thay đổi thực thi của `upper`.
4. Thêm `@Documented` trên **khai báo kiểu `InternalMarker`**; có thể giữ nguyên `RUNTIME`. Cần bảo đảm phần tử cần hiển thị nằm trong phạm vi Javadoc được sinh ra.

**Lưu ý khi thử chạy ví dụ:** `input == null` hiện sẽ gây `NullPointerException`, và chú thích "Đầu vào có thể rỗng" chỉ nói về chuỗi rỗng (`""`), không nói về `null`. Một metadata hiển thị trong tài liệu chỉ hữu ích khi nội dung của nó **đúng với hành vi thực tế**; `@Documented` không thực hiện kiểm tra tính đúng đắn đó.

## 11. Checklist khi thiết kế annotation có tài liệu API

- Chỉ thêm `@Documented` cho kiểu annotation mà người dùng API cần nhìn thấy; đặt nó trên khai báo `@interface`.
- Chọn `@Target` theo các vị trí sử dụng hợp lệ; đừng giả định annotation ở lớp tự áp dụng cho phương thức.
- Chọn `@Retention` theo yêu cầu phân tích source, xử lý class file hoặc reflection; không chọn `RUNTIME` chỉ vì muốn sinh Javadoc.
- Viết Javadoc comment rõ ràng cho kiểu annotation và từng phần tử có ý nghĩa; phân biệt thẻ `@since` với phần tử annotation tên `since`.
- Bảo đảm annotation không vô tình công bố dữ liệu triển khai nội bộ hoặc tạo ra cam kết API chưa được thống nhất.
- Sinh và xem lại tài liệu bằng pipeline thực tế trước khi xuất bản; kiểm tra phạm vi `public`/`protected` và hành vi doclet.
- Nhớ rằng `@Documented` **không** tự cung cấp validation, cảnh báo trình biên dịch, kế thừa metadata hoặc bảo đảm tương thích.

`@Documented` giúp tài liệu API hiển thị những annotation mang ý nghĩa hợp đồng. Khi kết hợp với tên annotation rõ ràng, retention/target đúng và Javadoc comment chính xác, nó giúp người phát triển hiểu và sử dụng thư viện Java thuận tiện hơn mà vẫn giữ được ranh giới giữa **metadata của ngôn ngữ**, **tài liệu công bố** và **hành vi lúc chạy**.
