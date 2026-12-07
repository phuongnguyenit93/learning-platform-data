# or, orElseThrow và thiết kế nhánh thay thế hoặc thất bại

Một thao tác tra cứu trong Java không phải lúc nào cũng tìm thấy giá trị: người dùng có thể chưa đặt ngôn ngữ hiển thị, kho lưu trữ không có cấu hình riêng, hoặc mã giảm giá không tồn tại. Kiểu `Optional<T>` cho phép biểu diễn **có giá trị** hay **không có giá trị** ngay trong chữ ký, thay vì bắt mọi nơi đoán ý nghĩa của `null`. Khi một giá trị không có mặt, bước kế tiếp cần được thiết kế có chủ đích: **thử một nguồn khác**, **dùng một mặc định**, **trả tiếp trạng thái thiếu**, hay **thất bại bằng một lỗi rõ ràng**.

Trong Java, `Optional.or(...)` và `Optional.orElseThrow(...)` phục vụ **hai quyết định khác nhau**:

- `or`: nếu Optional hiện tại rỗng, **thử một nhánh dự phòng cũng trả Optional**. Kết quả cuối vẫn mang kiểu `Optional<T>`; không tìm được ở mọi nhánh vẫn có thể là `Optional.empty()`.
- `orElseThrow`: nếu Optional rỗng, **kết thúc nhánh bằng ngoại lệ**. Nếu có giá trị, trả `T`; nếu không có, không có giá trị trả về bình thường.

Sự khác biệt này quan trọng hơn việc thuộc tên phương thức. Một giá trị **được phép thiếu** không nên biến thành lỗi một cách tùy tiện; ngược lại, một giá trị **bắt buộc** không nên bị thay bằng dữ liệu giả để code “đi tiếp”. Bài học thuộc chương **Optional** của module **FUNCTIONAL_PROGRAMMING**, kết nối lựa chọn nhánh với hàm bậc cao, tính lười của callback `Supplier`, hợp thành, tác dụng phụ và thiết kế lỗi ở ranh giới.

Các ví dụ dùng **Java 17** và API chuẩn `java.util.Optional`. `Optional.or` có từ Java 9; `Optional.orElseThrow()` không đối số có từ Java 10, còn overload nhận nhà cung cấp ngoại lệ đã có từ Java 8. Đoạn mã có ghi chú “minh họa” có thể cần đặt trong một phương thức/khai báo cùng ngữ cảnh để biên dịch; các ví dụ lớp hoàn chỉnh có phương thức `main` có thể dùng độc lập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Optional<T>` như mô hình **có/không có** giá trị, không phải kiểu bao cho mọi lỗi hệ thống.
2. Đọc đúng chữ ký và ngữ nghĩa của `or(Supplier<? extends Optional<? extends T>>)`.
3. Phân biệt `or`, `orElse`, `orElseGet` và hai dạng `orElseThrow` theo **kiểu kết quả**, thời điểm đánh giá và hợp đồng thất bại.
4. Thiết kế các chuỗi nguồn dự phòng có thứ tự, không chạy tác vụ dự phòng khi giá trị đã tồn tại.
5. Chọn đúng ranh giới để biến trạng thái không tìm thấy thành ngoại lệ hoặc thành lỗi có kiểu.
6. Không biến lỗi kết nối, lỗi xác thực, dữ liệu sai hoặc timeout thành `Optional.empty()` một cách thiếu căn cứ.
7. Kết hợp `map`, `flatMap`, `filter` và `or` mà không tạo `Optional<Optional<T>>` không cần thiết.
8. Kiểm thử nhánh chính, dự phòng, thất bại, tính lười và các ngoại lệ do callback phát sinh.
9. Đánh giá các vấn đề đồng thời, hiệu năng, độ rõ ràng và tránh side effect ẩn khi áp dụng các nhánh dự phòng.

## 1. Trước hết: “không tìm thấy” khác “không thực hiện được”

Giả sử ta tra cứu ngôn ngữ giao diện của một người dùng:

```java
import java.util.Optional;

Optional<String> preferredLanguage = Optional.empty();
```

`Optional.empty()` có thể là **một kết quả hợp lệ**: người dùng chưa lưu tùy chọn, và giao diện được phép chọn ngôn ngữ mặc định. Nhưng có những tình huống rất khác:

- Cơ sở dữ liệu truy vấn thành công và xác nhận **không có cấu hình riêng**.
- Máy chủ database đang **mất kết nối**, nên không biết có cấu hình riêng hay không.
- Dữ liệu trả về có **mã ngôn ngữ sai định dạng**, cần báo lỗi hoặc kiểm tra lại.
- Người dùng **không có quyền** xem cấu hình của đối tượng.

Chỉ trường hợp đầu tiên tự nhiên tương ứng với trạng thái **không có giá trị**. Những trường hợp còn lại là lỗi truy cập, lỗi dữ liệu hoặc vi phạm hợp đồng.

Mô hình tối giản:

```text
Đọc dữ liệu từ nguồn
        |
        +-- Thành công, có giá trị --------> Optional.of(value)
        |
        +-- Thành công, không có giá trị --> Optional.empty()
        |
        +-- Không đọc được / sai dữ liệu --> Kênh lỗi riêng
```

Kênh lỗi riêng có thể là một ngoại lệ được phân loại hoặc một kiểu `Result<Error, Optional<Value>>` nếu hệ thống dùng lỗi như dữ liệu. `Optional` chỉ mô tả **một chiều vắng mặt**, không tự ghi lại **vì sao** một thao tác thất bại.

Đây là tiền đề của mọi quyết định dùng `or` và `orElseThrow`: chỉ áp dụng chúng sau khi đã xác định **“rỗng” có nghĩa gì** ở nghiệp vụ.

## 2. Nhắc lại hợp đồng `Optional<T>`

`Optional<T>` của Java là một bộ chứa có **0 hoặc 1 giá trị không phải `null`**. Không thể tạo `Optional.of(null)`; nó ném `NullPointerException`. `Optional.ofNullable(x)` cho `empty` khi `x == null`.

```java
import java.util.Optional;

class OptionalBasics {
    public static void main(String[] args) {
        Optional<String> found = Optional.of("vi");
        Optional<String> missing = Optional.empty();
        Optional<String> fromNullable = Optional.ofNullable(null);

        System.out.println(found.isPresent());       // true
        System.out.println(missing.isPresent());     // false
        System.out.println(fromNullable.isPresent()); // false
    }
}
```

Đừng nhầm `Optional<String>` với `String`:

| Kiểu | Đặc tính | Ý nghĩa trong thiết kế |
| --- | --- | --- |
| `String` | Có thể là giá trị tham chiếu `null` nếu không được kiểm soát | Người nhận phải dựa vào hợp đồng/validation |
| `Optional<String>` | Trạng thái có hoặc không có `String` được mô tả tường minh | Thích hợp cho truy vấn có quyền trả “không tìm thấy” |
| `Result<Error,String>` hoặc ngoại lệ | Diễn đạt thành công/thất bại có lý do | Thích hợp khi lỗi cần được phân biệt |
| `Result<Error,Optional<String>>` | Phân biệt lỗi truy cập, không tìm thấy, có giá trị | Phù hợp khi cả ba tình huống đều quan trọng |

Không phải mọi field trong chương trình đều nên dùng `Optional`. Trong nhiều API Java, `Optional` chủ yếu hữu ích làm **kiểu trả về**. Với trường dữ liệu, tham số và đối tượng dùng ORM/serialization, cần cân nhắc hợp đồng thư viện, hiệu năng và biểu diễn domain phù hợp.

### 2.1. Hàm trả `Optional` minh bạch hơn trả `null`

```java
import java.util.Map;
import java.util.Optional;

class LanguageRepository {
    private final Map<String, String> languages = Map.of(
        "u-1", "vi",
        "u-2", "en"
    );

    Optional<String> findLanguage(String userId) {
        return Optional.ofNullable(languages.get(userId));
    }
}
```

Đây là một repository **trong bộ nhớ**: `Map.get` trả `null` khi không có mapping, và ví dụ thống nhất `null` thành `Optional.empty()`. Với database thật, **lỗi truy vấn không được chuyển tự động thành empty**; cần giữ kênh lỗi riêng.

## 3. So sánh các phương thức chọn nhánh thường gặp

Nhìn vào **kiểu kết quả** trước khi chọn phương thức:

| Phương thức | Khi có giá trị | Khi rỗng | Kiểu kết quả |
| --- | --- | --- | --- |
| `or(supplierOfOptional)` | Giữ Optional hiện tại | Gọi supplier để nhận Optional khác | `Optional<T>` |
| `orElse(value)` | Trả giá trị hiện tại | Trả đối số `value` | `T` |
| `orElseGet(supplier)` | Trả giá trị hiện tại | Gọi supplier để nhận `T` | `T` |
| `orElseThrow()` | Trả giá trị hiện tại | Ném `NoSuchElementException` | `T` nếu thành công |
| `orElseThrow(exceptionSupplier)` | Trả giá trị hiện tại | Gọi supplier rồi ném ngoại lệ | `T` nếu thành công |

Sơ đồ chọn kết quả:

```text
             Optional<T> current
                     |
             Có giá trị không?
                /         \
              Có           Không
              |             |
         Dùng giá trị    Chọn chính sách:
                        or          -> Optional<T> khác
                        orElse      -> T mặc định
                        orElseGet   -> T từ Supplier<T>
                        orElseThrow -> exception
```

**Trọng tâm của bài:** `or` diễn đạt **thử nhánh thay thế nhưng vẫn chấp nhận có thể thiếu**; `orElseThrow` diễn đạt **tới ranh giới này bắt buộc phải có kết quả**, nếu thiếu thì thất bại. Cả hai có thể xuất hiện trong một pipeline có chủ đích.

## 4. `or`: nhánh dự phòng cũng trả `Optional`

Chữ ký rút gọn theo API Java:

```java
// Phương thức instance thuộc Optional<T>:
Optional<T> or(
    Supplier<? extends Optional<? extends T>> supplier
)
```

`Supplier` là functional interface với phương thức `get()` không nhận tham số. Ở đây supplier **phải trả một Optional không null**; nếu không có dữ liệu ở nhánh dự phòng, nó có thể trả `Optional.empty()`.

### 4.1. Khi Optional chính có dữ liệu

```java
import java.util.Optional;

class OrWhenPresent {
    public static void main(String[] args) {
        Optional<String> primary = Optional.of("vi");

        Optional<String> resolved = primary.or(() -> {
            System.out.println("Reading fallback...");
            return Optional.of("en");
        });

        System.out.println(resolved.orElseThrow()); // vi
        // Không in "Reading fallback..."
    }
}
```

Vì `primary` đã có giá trị, **supplier không được gọi**. Nếu supplier tạo truy vấn database, việc không gọi nó có thể tiết kiệm I/O, nhưng vẫn cần nhớ rằng bản thân truy vấn database không trở thành pure function chỉ vì nằm trong lambda.

### 4.2. Khi Optional chính rỗng

```java
import java.util.Optional;

class OrWhenEmpty {
    public static void main(String[] args) {
        Optional<String> primary = Optional.empty();

        Optional<String> resolved = primary.or(
            () -> Optional.of("en")
        );

        System.out.println(resolved); // Optional[en]
    }
}
```

Kết quả của `or` vẫn là **`Optional<String>`**, không phải `String`. Nếu nhánh dự phòng cũng không có dữ liệu:

```java
Optional<String> resolved = Optional.<String>empty()
    .or(Optional::empty);

System.out.println(resolved); // Optional.empty
```

Đây là khác biệt then chốt với `orElse`: `or` **không bắt buộc tạo ra một `T`**. Nó giúp mô tả các nguồn thay thế mà không phải tạo giá trị mặc định giả.

### 4.3. Supplier phải trả Optional **không null**

```java
import java.util.Optional;

class BadOrSupplier {
    public static void main(String[] args) {
        Optional<String> none = Optional.empty();

        // Đừng làm thế này:
        // none.or(() -> null); // NullPointerException.

        Optional<String> legitimateAbsence = none.or(
            Optional::empty
        );
        System.out.println(legitimateAbsence); // Optional.empty
    }
}
```

Nếu supplier trả `null`, `Optional.or` ném `NullPointerException` **khi phải chạy supplier**, không tự biến `null` thành `Optional.empty()`. Nếu chính đối tượng `Supplier` được truyền vào là `null`, `or` cũng vi phạm hợp đồng và có thể ném `NullPointerException` ngay khi gọi. Tránh lạm dụng `null` như một tín hiệu thứ ba cho API đã có Optional.

## 5. Chuỗi `or`: thử nhiều nguồn có thứ tự ưu tiên

Giả sử ứng dụng tìm giao diện ngôn ngữ theo quy tắc:

1. Ưu tiên ngôn ngữ người dùng tự chọn.
2. Nếu chưa có, dùng ngôn ngữ đã thiết lập ở tổ chức.
3. Nếu vẫn chưa có, dùng ngôn ngữ mặc định của ứng dụng.

Các nguồn có thể biểu diễn bằng hàm trả Optional:

```java
import java.util.Map;
import java.util.Optional;

class LanguageSettings {
    private static final Map<String, String> USER =
        Map.of("u-1", "vi");
    private static final Map<String, String> ORGANIZATION =
        Map.of("org-1", "en");

    static Optional<String> fromUser(String userId) {
        return Optional.ofNullable(USER.get(userId));
    }

    static Optional<String> fromOrganization(String organizationId) {
        return Optional.ofNullable(ORGANIZATION.get(organizationId));
    }

    static Optional<String> fromApplication() {
        return Optional.of("en-US");
    }

    static Optional<String> chooseLanguage(
        String userId,
        String organizationId
    ) {
        return fromUser(userId)
            .or(() -> fromOrganization(organizationId))
            .or(LanguageSettings::fromApplication);
    }

    public static void main(String[] args) {
        System.out.println(chooseLanguage("u-1", "org-1"));
        // Optional[vi]

        System.out.println(chooseLanguage("u-unknown", "org-1"));
        // Optional[en]

        System.out.println(chooseLanguage("u-unknown", "org-unknown"));
        // Optional[en-US]
    }
}
```

Đây là **chuỗi dự phòng có thứ tự**:

```text
fromUser(id)
    |
    +-- present --> dùng giá trị đó; bỏ qua các nguồn khác
    |
    +-- empty --> fromOrganization(orgId)
                         |
                         +-- present --> dùng giá trị tổ chức
                         |
                         +-- empty --> fromApplication()
                                            |
                                            +-- present --> dùng mặc định
                                            |
                                            +-- empty --> vẫn có thể thiếu
```

Thêm một nhánh mới rất rõ:

```java
return fromUser(userId)
    .or(() -> fromOrganization(organizationId))
    .or(LanguageSettings::fromApplication);
```

Tất cả nhánh có thể **không cung cấp** giá trị nếu ứng dụng cho phép. Lúc đó chỉ có bên gọi mới quyết định có biến sự vắng mặt còn lại thành lỗi hay không.

### 5.1. `or` có phải đồng thời thử cả ba nguồn?

**Không.** Các supplier được yêu cầu theo thứ tự và chỉ chạy khi kết quả trước đang rỗng. Đây là một phép **lựa chọn dựa trên sự vắng mặt**, không phải một cơ chế thực thi song song.

Nếu phải gọi nhiều dịch vụ mạng đồng thời để giảm độ trễ, cần mô hình bất đồng bộ khác, ví dụ `CompletableFuture` với hợp đồng về ưu tiên, timeout và xử lý lỗi. `Optional.or` là phép toán đồng bộ trong Java; nó không tạo thread hay quản lý scheduling.

### 5.2. Quy tắc ưu tiên là một quyết định nghiệp vụ

Đổi thứ tự `fromUser` và `fromOrganization` có thể thay đổi ngôn ngữ được chọn. Nếu policy ưu tiên lựa chọn cá nhân, một cuộc “refactor cho đẹp” đảo nhánh có thể làm sai nghiệp vụ dù code vẫn biên dịch.

Khi test, nên kiểm tra **nguồn nào được phép gọi** khi nguồn trước đã có kết quả, không chỉ kiểm tra chuỗi cuối cùng.

## 6. `orElse`: giá trị dự phòng được **tính trước lời gọi**

Xét:

```java
import java.util.Optional;

class OrElseEager {
    static String expensiveDefault() {
        System.out.println("Computing default");
        return "en";
    }

    public static void main(String[] args) {
        Optional<String> preferred = Optional.of("vi");

        String language = preferred.orElse(expensiveDefault());
        System.out.println(language); // vi

        // Vẫn in "Computing default".
    }
}
```

Tại sao? Java đánh giá các **đối số truyền vào phương thức** trước khi thực thi phương thức. Biểu thức `expensiveDefault()` được chạy **dù Optional đã có giá trị**, bởi `orElse` nhận **một giá trị `T`**, không nhận một callback để chạy khi thiếu.

Đây không phải một “lỗi” của `orElse`. Nếu giá trị thay thế đã có sẵn và tính toán rẻ:

```java
String language = preferred.orElse("en");
```

thì `orElse` hoàn toàn dễ hiểu, phù hợp. Vấn đề chỉ xuất hiện khi biểu thức dự phòng **đắt, có tác dụng phụ hoặc không được chạy trừ khi cần**.

### 6.1. Phản mẫu: ghi dữ liệu dự phòng trong `orElse`

```java
Optional<String> cached = Optional.of("vi");

// Sai ý định nếu createAndSaveDefault() ghi cơ sở dữ liệu:
// String lang = cached.orElse(createAndSaveDefault());
```

Hàm ghi dữ liệu sẽ chạy **trước khi** `orElse` quyết định có cần giá trị mặc định không. Đây có thể gây bản ghi thừa, thao tác trùng hoặc tác dụng phụ không mong muốn.

Nếu việc tạo giá trị chỉ cần xảy ra khi thiếu, dùng `orElseGet` hoặc `or` theo **kiểu kết quả và chính sách nghiệp vụ**.

## 7. `orElseGet`: lười tạo ra **giá trị `T`**, không phải Optional

`orElseGet(Supplier<? extends T>)` nhận một callback để tạo **giá trị T** khi Optional rỗng:

```java
import java.util.Optional;

class OrElseGetLazy {
    static String expensiveDefault() {
        System.out.println("Computing default");
        return "en";
    }

    public static void main(String[] args) {
        Optional<String> preferred = Optional.of("vi");

        String first = preferred.orElseGet(
            OrElseGetLazy::expensiveDefault
        );
        System.out.println(first); // vi
        // Không in "Computing default".

        String second = Optional.<String>empty()
            .orElseGet(OrElseGetLazy::expensiveDefault);
        System.out.println(second); // en
        // Lần này in "Computing default".
    }
}
```

So sánh trực tiếp:

| Cách viết | Supplier/giá trị trả về từ nhánh dự phòng | Trả về cho bên gọi |
| --- | --- | --- |
| `opt.or(() -> Optional.of("en"))` | `Optional<String>` | `Optional<String>` |
| `opt.orElse("en")` | `String` đã có | `String` |
| `opt.orElseGet(() -> "en")` | `String` tạo khi thiếu | `String` |

`orElseGet` cũng không **bắt buộc** supplier trả giá trị khác null ở cấp API: nếu nó trả `null`, kết quả nhận được có thể là `null`, dù điều ấy thường gây rắc rối khi hợp đồng ứng dụng mong một `T` hợp lệ. Trái lại, `or` yêu cầu supplier trả **đối tượng Optional không null**.

**Quy tắc chọn:**

- Muốn **thử một nguồn có thể tiếp tục không có dữ liệu** → `or`.
- Muốn **tạo một giá trị mặc định duy nhất khi thiếu** → `orElseGet`.
- Đã có sẵn giá trị mặc định rẻ và rõ nghĩa → `orElse`.

## 8. `orElseThrow()`: không có giá trị thì thất bại mặc định

Nếu một bước **không thể tiếp tục** khi giá trị rỗng, `orElseThrow()` không đối số biểu diễn quyết định đó:

```java
import java.util.Optional;

class RequiredValue {
    public static void main(String[] args) {
        String available = Optional.of("vi").orElseThrow();
        System.out.println(available); // vi

        // Optional.<String>empty().orElseThrow();
        // Ném NoSuchElementException.
    }
}
```

Với `Optional.empty()`, overload không đối số ném `NoSuchElementException`. Đây là ngoại lệ unchecked, thường thích hợp cho code có **điều kiện tiên quyết** đã được khẳng định hoặc một trường hợp thiếu mà bên gọi không cần một loại lỗi nghiệp vụ tùy chỉnh.

Tuy nhiên, với nghiệp vụ thực tế, **không tìm thấy người dùng** và **không tìm thấy cấu hình hệ thống bắt buộc** có thể cần các đường xử lý khác nhau. Một `NoSuchElementException` chung có thể không mang đủ ngữ cảnh nếu dùng đại trà.

### 8.1. Đừng dùng `get()` thay cho hợp đồng rõ

```java
Optional<String> lang = Optional.of("vi");

String a = lang.get();
String b = lang.orElseThrow();
```

Cả hai đều trả giá trị khi có và ném `NoSuchElementException` khi rỗng. Nhưng `orElseThrow()` diễn đạt rõ **ý định rỗng thì thất bại** hơn `get()`. Việc “lấy bằng mọi giá” là một quyết định phải có ngữ cảnh, không nên biến thành thói quen với mọi Optional.

### 8.2. Lỗi không phải là giá trị thay thế

`orElseThrow` **không** trả về `Optional.empty()`, `null` hay một giá trị mặc định. Nó ngắt luồng trả kết quả bình thường bằng ngoại lệ khi thiếu. Nếu nghiệp vụ cho phép “không tìm thấy” là kết quả bình thường, hãy **giữ Optional** hoặc chọn một chính sách dự phòng phù hợp.

## 9. `orElseThrow(exceptionSupplier)`: tạo lỗi theo miền tại đúng lúc cần

Overload nhận supplier:

```java
// Chữ ký ý tưởng của Optional<T>:
<X extends Throwable> T orElseThrow(
    Supplier<? extends X> exceptionSupplier
) throws X;
```

Khi Optional có giá trị, supplier **không chạy**. Khi rỗng, supplier được gọi để tạo ngoại lệ và ngoại lệ được ném.

Ví dụ chọn ngoại lệ nghiệp vụ:

```java
import java.util.Map;
import java.util.Optional;

class UserNotFoundException extends RuntimeException {
    UserNotFoundException(String userId) {
        super("User not found: " + userId);
    }
}

class UserDirectory {
    private static final Map<String, String> USERS =
        Map.of("u-1", "An", "u-2", "Bình");

    static Optional<String> findName(String userId) {
        return Optional.ofNullable(USERS.get(userId));
    }

    static String requireName(String userId) {
        return findName(userId).orElseThrow(
            () -> new UserNotFoundException(userId)
        );
    }

    public static void main(String[] args) {
        System.out.println(requireName("u-1")); // An

        // requireName("u-missing");
        // Ném UserNotFoundException("User not found: u-missing").
    }
}
```

Ở đây phần tìm kiếm trả Optional vì **truy vấn có thể không thấy**. Lớp `requireName` xác định một **hợp đồng nghiêm ngặt**: bên gọi yêu cầu một tên thực sự tồn tại, không được thiếu. Việc tạo ngoại lệ nằm tại **ranh giới chuyển từ dữ liệu tùy chọn sang giá trị bắt buộc**.

### 9.1. Ngoại lệ có ngữ cảnh, không phải mọi lỗi đều một loại

`NoSuchElementException` có thể đủ cho một phép tính nội bộ đơn giản; còn các hệ thống lớn thường cần mã lỗi/ngoại lệ theo miền như:

```java
final class MissingConfigurationException extends RuntimeException {
    MissingConfigurationException(String key) {
        super("Missing required configuration: " + key);
    }
}
```

Loại lỗi phù hợp giúp adapter bên ngoài biết có nên trả HTTP 404, báo cấu hình sai, yêu cầu người dùng nhập lại hay ghi nhận sự cố hệ thống. **Không được mặc định ánh xạ mọi `orElseThrow` thành HTTP 500** hay ngược lại mọi ngoại lệ thành HTTP 404; thông điệp giao thức cần căn cứ vào chính sách ứng dụng.

### 9.2. Supplier không được trả null

```java
import java.util.Optional;

Optional<String> empty = Optional.empty();

// Phản mẫu: supplier được gọi nhưng không tạo ngoại lệ thật.
// empty.orElseThrow(() -> null); // NullPointerException.
```

Nếu supplier trả `null` khi nhánh thất bại được sử dụng, Java không có ngoại lệ miền để ném và sẽ phát sinh `NullPointerException`. Đừng dùng `null` như một ngoại lệ “không có lỗi”.

### 9.3. Supplier là **lazy**, khác tự tạo ngoại lệ làm đối số

```java
import java.util.Optional;

class LazyError {
    static IllegalStateException createException() {
        System.out.println("Creating error");
        return new IllegalStateException("Required value missing");
    }

    public static void main(String[] args) {
        Optional<String> available = Optional.of("ok");

        String result = available.orElseThrow(
            LazyError::createException
        );
        System.out.println(result); // ok
        // Không in "Creating error".
    }
}
```

Chính nhà cung cấp **chỉ được đánh giá khi thiếu**. Điều này tránh công việc vô ích và cho phép mã lỗi/đối tượng ngoại lệ chứa ngữ cảnh đúng tại nơi ra quyết định.

## 10. Kết hợp `or` và `orElseThrow` theo ranh giới

Một mẫu hữu ích là **thử tất cả nguồn hợp lệ**, sau đó **bắt buộc có giá trị** khi nghiệp vụ thực sự cần:

```java
import java.util.Optional;

class RequiredLanguage {
    static Optional<String> userLanguage(String userId) {
        return Optional.empty();
    }

    static Optional<String> organizationLanguage(String orgId) {
        return Optional.of("en");
    }

    static String languageRequired(String userId, String orgId) {
        return userLanguage(userId)
            .or(() -> organizationLanguage(orgId))
            .orElseThrow(
                () -> new IllegalStateException(
                    "No usable language for request"
                )
            );
    }

    public static void main(String[] args) {
        System.out.println(languageRequired("u-1", "org-1")); // en
    }
}
```

Đọc từ trái sang phải:

```text
userLanguage(userId)
     |
     +-- present --> String đã tìm được
     |
     +-- empty --> organizationLanguage(orgId)
                         |
                         +-- present --> String đã tìm được
                         |
                         +-- empty --> ném IllegalStateException
```

**Ý nghĩa:** nếu nguồn người dùng không có cấu hình, thử tổ chức; nếu tổ chức cũng không có, đó là **lỗi cấu hình bắt buộc** của ca sử dụng. Nếu ứng dụng còn có một giá trị mặc định cố định, có thể dùng `orElse("en-US")` thay cho ngoại lệ, **nếu chính sách cho phép**.

Từng bước biểu đạt một quyết định khác:

- `or`: **fallback vẫn có quyền không tìm thấy**.
- `orElseThrow`: **không còn quyền thiếu** tại điểm này.

Đặt `orElseThrow` quá sớm, trước khi thử nguồn dự phòng hợp lệ, sẽ làm mất khả năng fallback. Đặt nó quá muộn, sau khi đã tạo tác dụng phụ phụ thuộc giá trị bắt buộc, có thể gây lỗi khó kiểm soát.

### 10.1. Không phải mọi fallback đều nên trở thành default

Giả sử hệ thống xử lý mã tài khoản người dùng. Nếu tài khoản mục tiêu không tồn tại, **tự chuyển sang một tài khoản mặc định** có thể là lỗi nghiêm trọng về quyền truy cập và tính đúng nghiệp vụ.

```java
// Phản mẫu trong xử lý tài nguyên bắt buộc phải đúng ID:
// Account account = findAccount(requestedId)
//     .orElseGet(this::defaultAccount);
```

Nếu hợp đồng yêu cầu tài khoản **đúng `requestedId`**, nên dùng lỗi “không tìm thấy”, không thay bằng tài khoản khác. Chỉ dùng fallback khi các nguồn có **ý nghĩa thay thế tương đương** được chính sách cho phép.

## 11. `map`, `flatMap`, `filter` và `or` trong một pipeline

`Optional` có thể được xem như một ngữ cảnh chứa tối đa một giá trị:

- `map` biến giá trị có mặt bằng `Function<T,R>` và giữ ngữ cảnh Optional.
- `flatMap` nối một hàm `T → Optional<R>`, tránh tạo Optional lồng nhau.
- `filter` loại giá trị không thỏa `Predicate<T>`, tạo trạng thái rỗng nếu điều kiện sai.
- `or` chọn **Optional dự phòng** khi toàn bộ kết quả trước đang rỗng.

### 11.1. Bắt đầu bằng phép biến đổi đơn giản

```java
import java.util.Optional;

class NameMapping {
    public static void main(String[] args) {
        Optional<String> rawName = Optional.of("  An ");

        Optional<Integer> length = rawName
            .map(String::strip)
            .map(String::length);

        System.out.println(length); // Optional[2]
    }
}
```

`map` chỉ chạy mapper khi Optional có giá trị. Nếu mapper trả `null`, `Optional.map` biến kết quả thành `Optional.empty()` theo hợp đồng API. Không nên dựa vào điều này để **âm thầm xóa lỗi dữ liệu**, nhất là khi `null` biểu thị callback đã vi phạm hợp đồng.

### 11.2. Khi bước biến đổi cũng trả Optional, dùng `flatMap`

```java
import java.util.Optional;

class ParsePositive {
    static Optional<Integer> parsePositive(String text) {
        if (text == null) return Optional.empty();
        try {
            int parsed = Integer.parseInt(text);
            return parsed > 0
                ? Optional.of(parsed)
                : Optional.empty();
        } catch (NumberFormatException error) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        Optional<String> source = Optional.of("12");

        Optional<Optional<Integer>> nested =
            source.map(ParsePositive::parsePositive);

        Optional<Integer> flat =
            source.flatMap(ParsePositive::parsePositive);

        System.out.println(nested); // Optional[Optional[12]]
        System.out.println(flat);   // Optional[12]
    }
}
```

**Quan trọng:** `parsePositive` ở đây có chính sách rõ rằng “không parse được hoặc không dương” **được biểu diễn như không có giá trị**. Với biểu mẫu cần giải thích “sai định dạng” khác “thiếu trường”, một kiểu `Result<ParseError,Integer>` phù hợp hơn; không được áp dụng đoạn code này một cách máy móc để nuốt lỗi nghiệp vụ.

### 11.3. Kiểm tra rồi thử nhánh khác

```java
import java.util.Optional;

class ApprovedName {
    static Optional<String> preferredName() {
        return Optional.of("   ");
    }

    static Optional<String> legalName() {
        return Optional.of("Nguyễn An");
    }

    static String displayName() {
        return preferredName()
            .map(String::strip)
            .filter(value -> !value.isEmpty())
            .or(ApprovedName::legalName)
            .orElse("Người dùng");
    }
}
```

Diễn giải:

1. `preferredName` tồn tại nhưng chỉ có khoảng trắng.
2. `map(String::strip)` biến chuỗi thành `""`.
3. `filter` loại giá trị rỗng theo **chính sách tên hiển thị**.
4. `or` thử `legalName`, và nếu có sẽ dùng tên đó.
5. `orElse` cung cấp nhãn chung nếu cả hai tên đều không dùng được.

Điểm cần quyết định: việc lọc bằng `filter` làm cho **“có nhưng không hợp lệ”** trở thành **“không có”**. Đây chỉ là cách thiết kế tốt nếu nghiệp vụ **cố ý cho phép fallback** khi tên hiển thị rỗng. Với dữ liệu định danh, việc âm thầm biến sai dữ liệu thành thiếu có thể che lỗi; khi ấy cần nhánh lỗi có kiểu thay vì `filter`.

## 12. Java API và phiên bản: tránh dùng nhầm overload

| API | Phiên bản Java xuất hiện | Kết quả |
| --- | --- | --- |
| `Optional.orElse(T)` | Java 8 | `T` |
| `Optional.orElseGet(Supplier<? extends T>)` | Java 8 | `T` |
| `Optional.orElseThrow(Supplier<? extends X>)` | Java 8 | `T` hoặc ném `X` |
| `Optional.or(Supplier<? extends Optional<? extends T>>)` | Java 9 | `Optional<T>` |
| `Optional.ifPresentOrElse(Consumer, Runnable)` | Java 9 | `void` |
| `Optional.stream()` | Java 9 | `Stream<T>` |
| `Optional.orElseThrow()` | Java 10 | `T` hoặc `NoSuchElementException` |
| `Optional.isEmpty()` | Java 11 | `boolean` |

Một số mẹo tránh nhầm:

```java
import java.util.Optional;

Optional<String> opt = Optional.empty();

Optional<String> stillOptional =
    opt.or(() -> Optional.of("fallback"));

String unwrapped =
    opt.orElseGet(() -> "fallback");

String required =
    opt.orElseThrow(() -> new IllegalArgumentException("missing"));
```

Ba biến có kiểu **khác nhau** ở điểm quan trọng: `stillOptional` là Optional; `unwrapped` và `required` là String khi phương thức kết thúc bình thường.

`ifPresentOrElse` **không** phải một biến thể của `orElse` trả giá trị. Nó nhận **hai hành động** (`Consumer` khi có, `Runnable` khi rỗng) và trả `void`. Hữu ích cho điều phối hiệu ứng, nhưng không phải công cụ để tạo một giá trị có thể tiếp tục hợp thành:

```java
Optional.of("vi").ifPresentOrElse(
    value -> System.out.println("Found: " + value),
    () -> System.out.println("Missing")
);
```

Trong phần lõi biến đổi dữ liệu, nên ưu tiên pipeline trả giá trị/kiểu lỗi rõ ràng hơn là dựng một biến mutable ngoài lambda rồi dùng `ifPresentOrElse` để gán.

## 13. Một ví dụ miền hoàn chỉnh: tìm biểu mẫu thông báo hợp lệ

Giả sử hệ thống có ba mức biểu mẫu (*template*) để gửi thông báo:

1. Biểu mẫu riêng của người dùng.
2. Biểu mẫu của tổ chức.
3. Biểu mẫu mặc định của sản phẩm.

Ca sử dụng có hai yêu cầu độc lập:

- Nếu một mức **không có bản ghi**, được phép chuyển sang mức tiếp theo.
- Nếu một bản ghi **có mặt nhưng sai dữ liệu**, không được âm thầm dùng biểu mẫu khác; phải báo một lỗi cấu hình để người vận hành sửa.

Vì thế, ta phải **phân biệt trường hợp thiếu với trường hợp không hợp lệ**, thay vì dùng `filter(valid)::or(fallback)` cho tất cả.

### 13.1. Thiết kế đối tượng giá trị có bất biến

```java
import java.util.Objects;

record Template(String subject, String body) {
    Template {
        Objects.requireNonNull(subject, "subject");
        Objects.requireNonNull(body, "body");

        subject = subject.strip();
        if (subject.isEmpty() || body.isBlank()) {
            throw new IllegalArgumentException(
                "Template subject/body must not be blank"
            );
        }
    }
}
```

Khi một `Template` đã được tạo thành công qua constructor này, nó có **tiêu đề không rỗng** và **nội dung không trắng hoàn toàn**. Một bản ghi sai không được tạo thành Template hợp lệ. Đây là bất biến có thể kiểm tra chỉ từ dữ liệu của đối tượng, không cần I/O.

### 13.2. Repository minh họa trong bộ nhớ

```java
import java.util.Map;
import java.util.Optional;

final class TemplateStore {
    private final Map<String, Template> personal;
    private final Map<String, Template> organization;
    private final Optional<Template> global;

    TemplateStore(
        Map<String, Template> personal,
        Map<String, Template> organization,
        Optional<Template> global
    ) {
        this.personal = Map.copyOf(personal);
        this.organization = Map.copyOf(organization);
        this.global = java.util.Objects.requireNonNull(global);
    }

    Optional<Template> forUser(String userId) {
        return Optional.ofNullable(personal.get(userId));
    }

    Optional<Template> forOrganization(String orgId) {
        return Optional.ofNullable(organization.get(orgId));
    }

    Optional<Template> globalDefault() {
        return global;
    }
}
```

Đây là nguồn **trong bộ nhớ**; nó được tạo từ `Template` hợp lệ và sử dụng map không cho sửa thông qua API kết quả. Trong chương trình thật, adapter database phải **decode và validate** dữ liệu trước khi đưa nó vào `Template`; nếu dữ liệu hỏng hoặc kết nối lỗi, phải phát ra **lỗi** thay vì trả `Optional.empty()`.

### 13.3. Phân biệt hàm tìm kiếm và hàm yêu cầu bắt buộc

```java
import java.util.Optional;

class TemplateNotFoundException extends RuntimeException {
    TemplateNotFoundException(String userId, String organizationId) {
        super(
            "No template for user " + userId +
            " or organization " + organizationId
        );
    }
}

final class TemplateResolver {
    private TemplateResolver() {}

    static Optional<Template> findTemplate(
        TemplateStore store,
        String userId,
        String organizationId
    ) {
        return store.forUser(userId)
            .or(() -> store.forOrganization(organizationId))
            .or(store::globalDefault);
    }

    static Template requireTemplate(
        TemplateStore store,
        String userId,
        String organizationId
    ) {
        return findTemplate(store, userId, organizationId)
            .orElseThrow(
                () -> new TemplateNotFoundException(
                    userId, organizationId
                )
            );
    }
}
```

`findTemplate` giữ kênh **có hoặc không có**; `requireTemplate` xác lập ranh giới **bắt buộc**. Hai phương thức có thể được dùng bởi các ca sử dụng khác nhau:

```java
import java.util.Map;
import java.util.Optional;

class TemplateDemo {
    public static void main(String[] args) {
        TemplateStore store = new TemplateStore(
            Map.of("u-1", new Template("Xin chào", "Nội dung riêng")),
            Map.of("org-1", new Template("Tin tổ chức", "Nội dung chung")),
            Optional.of(new Template("Mặc định", "Nội dung mặc định"))
        );

        Template personal = TemplateResolver.requireTemplate(
            store, "u-1", "org-1"
        );
        System.out.println(personal.subject()); // Xin chào

        Template organizational = TemplateResolver.requireTemplate(
            store, "u-unknown", "org-1"
        );
        System.out.println(organizational.subject()); // Tin tổ chức

        Template global = TemplateResolver.requireTemplate(
            store, "u-unknown", "org-unknown"
        );
        System.out.println(global.subject()); // Mặc định
    }
}
```

Các snippet từ 13.1 đến 13.3 tạo thành **một ví dụ chung**; đặt các lớp, record trong cùng package để biên dịch. Không có cơ sở dữ liệu thật ở đây: ta đang tập trung vào **quy tắc lựa chọn nhánh**. Nếu đưa I/O vào adapter, hàm lựa chọn ở trên không phải toàn bộ phép tính thuần khiết nữa; hiệu ứng cần được tách hoặc mô hình hóa bằng các port.

### 13.4. Khi nguồn không có dữ liệu và khi nguồn gặp lỗi

Giả sử bản ghi cá nhân đang bị lỗi cấu trúc và không thể tạo `Template`. Một cách xử lý sai là:

```java
// Phản mẫu: che lỗi dữ liệu thành không có mẫu:
// try {
//     return Optional.of(decodeTemplate(rawRecord));
// } catch (Exception any) {
//     return Optional.empty();
// }
```

Vì nguồn trả dữ liệu hỏng, hệ thống **đã tìm thấy một bản ghi** nhưng **không xử lý được bản ghi đó**. Đó không phải trường hợp “chưa đặt template cá nhân”. Nếu tự chuyển thành `empty`, nhánh dự phòng được gọi và lỗi dữ liệu bị che giấu.

Thiết kế tốt hơn: để decoder ném một ngoại lệ có loại rõ hoặc trả `Result<TemplateDecodeError, Template>`; lớp điều phối phân loại lỗi và dừng hoặc báo lỗi vận hành. Chỉ khi truy vấn thành công **và không có bản ghi** mới trả `Optional.empty()`.

## 14. Đừng nhầm dự phòng với cơ chế phục hồi mọi lỗi

Xét một repository làm việc với mạng:

```java
import java.util.Optional;

interface RemoteDirectory {
    Optional<String> findUserLabel(String userId);
}
```

Chữ ký này có thể dùng khi implementation **ném lỗi truy vấn** dưới dạng ngoại lệ và chỉ dùng Optional cho kết quả tìm kiếm thành công. Nhưng người đọc cần hợp đồng rõ:

- Nếu tìm thấy, trả `Optional.of(label)`.
- Nếu truy vấn thành công và không tìm thấy, trả `Optional.empty()`.
- Nếu timeout, bị từ chối quyền hoặc không kết nối được, **không được mặc định trả empty**; phải báo lỗi theo kênh riêng.

### 14.1. Phản mẫu làm mất thông tin

```java
// Sai nếu bỏ qua mọi lỗi kết nối:
// Optional<String> findUserLabel(String userId) {
//     try {
//         return remoteApi.lookup(userId);
//     } catch (RuntimeException error) {
//         return Optional.empty();
//     }
// }
```

Nếu gọi:

```java
// findUserLabel("u-1")
//     .or(() -> backup.findUserLabel("u-1"))
//     .orElseThrow(...)
```

thì mất kết nối ở nguồn chính sẽ bị hiểu thành **không tìm thấy**. Điều này đôi khi là chính sách khả dụng được chủ động lựa chọn (*degraded mode*), nhưng cần quyết định công khai: dữ liệu dự phòng có thể cũ, quyền truy cập có thể khác và ứng dụng có cần thông báo nguồn không đáng tin hay không?

Nếu nghiệp vụ yêu cầu **chính xác dữ liệu của nguồn chính**, fallback sau lỗi mạng không tự an toàn.

### 14.2. Biểu diễn ba trường hợp bằng một kiểu kết quả

Nếu cần phân biệt cả ba trường hợp mà không dùng ngoại lệ cho lỗi dự kiến, có thể định nghĩa:

```java
import java.util.Optional;

record ReadFailure(String code) {}

sealed interface FetchResult<T>
    permits FetchResult.Success, FetchResult.Failure {

    record Success<T>(Optional<T> value)
        implements FetchResult<T> {}

    record Failure<T>(ReadFailure reason)
        implements FetchResult<T> {}
}
```

Ví dụ kết quả:

```java
FetchResult<String> found =
    new FetchResult.Success<>(Optional.of("vi"));

FetchResult<String> missing =
    new FetchResult.Success<>(Optional.empty());

FetchResult<String> unavailable =
    new FetchResult.Failure<>(
        new ReadFailure("REMOTE_TIMEOUT")
    );
```

Hợp đồng rõ:

```text
FetchResult<String>
  |
  +-- Success(Optional.of("vi")) --> Có dữ liệu
  |
  +-- Success(Optional.empty())  --> Thành công, không tìm thấy
  |
  +-- Failure(ReadFailure)       --> Đọc dữ liệu thất bại
```

Với kiểu này, ta không thể **gọi trực tiếp `Optional.or` trên toàn bộ `FetchResult`**, vì `or` chỉ xử lý tình huống rỗng của Optional. Muốn có chính sách “thử nguồn B khi nguồn A không tìm thấy, nhưng báo lỗi nếu A bị timeout”, ta cần một hàm điều phối **phân biệt nhánh kết quả**:

```java
import java.util.function.Supplier;

final class FetchFallback {
    private FetchFallback() {}

    static <T> FetchResult<T> fallbackOnAbsence(
        FetchResult<T> first,
        Supplier<FetchResult<T>> second
    ) {
        java.util.Objects.requireNonNull(first, "first");

        if (first instanceof FetchResult.Failure<?>) {
            return first; // Không biến lỗi thành thiếu dữ liệu.
        }

        if (first instanceof FetchResult.Success<?> success
            && success.value().isPresent()) {
            return first; // Đã có giá trị.
        }

        return java.util.Objects.requireNonNull(
            second.get(),
            "fallback result"
        );
    }
}
```

Đây là một ví dụ thiết kế **lỗi như dữ liệu**, không phải một hàm cần tồn tại trong `java.util.Optional`. Nó cho thấy **chính sách fallback phải biết ngữ nghĩa lỗi**, còn `Optional.or` cố ý chỉ giải quyết một chiều “có/không”.

### 14.3. Không phải mọi lỗi đều nên retry

Một timeout có thể là lỗi tạm thời; một lỗi phân quyền `403` thường không được “thử tiếp một nguồn khác” để vượt kiểm soát truy cập. Một dữ liệu sai schema có thể yêu cầu sửa nguồn, không phải retry vô hạn.

Chính sách hợp lý phân biệt:

| Trường hợp | Hành động thường cần cân nhắc |
| --- | --- |
| Truy vấn thành công, không tìm thấy | Fallback theo thứ tự ưu tiên nếu được phép |
| Truy vấn thành công, có giá trị | Dùng ngay; không gọi nguồn dự phòng |
| Timeout tạm thời | Retry/báo lỗi/circuit breaker theo chính sách, **không mặc định empty** |
| Lỗi phân quyền | Dừng và xử lý bảo mật |
| Bản ghi có nhưng sai schema | Báo lỗi dữ liệu/điều tra, không tự coi như vắng mặt |
| Giá trị bắt buộc nhưng tất cả nguồn đều không có | `orElseThrow` hoặc trả lỗi có kiểu ở ranh giới phù hợp |

## 15. Checked exception trong `orElseThrow` và supplier

Java có hai nhóm ngoại lệ chính trong hợp đồng kiểu: checked exception cần khai báo/xử lý và unchecked exception như `RuntimeException`.

`Optional.orElseThrow` phiên bản nhận supplier được định nghĩa với kiểu tổng quát:

```java
// Chữ ký rút gọn:
<X extends Throwable> T orElseThrow(
    Supplier<? extends X> exceptionSupplier
) throws X;
```

Vì có `throws X`, phương thức này có thể ném **checked exception** nếu callback tạo một checked exception:

```java
import java.io.FileNotFoundException;
import java.util.Map;
import java.util.Optional;

class ConfigurationReader {
    static Optional<String> find(String key) {
        return Optional.ofNullable(
            Map.of("language", "vi").get(key)
        );
    }

    static String required(String key)
        throws FileNotFoundException {

        return find(key).orElseThrow(
            () -> new FileNotFoundException(
                "Missing configuration key: " + key
            )
        );
    }
}
```

Đây là minh họa về **cơ chế kiểu checked exception**; `FileNotFoundException` chỉ hợp lý theo nghiệp vụ nếu đúng là cần diễn đạt thiếu tài nguyên/file. Với cấu hình trong bộ nhớ, có thể dùng một loại ngoại lệ miền riêng, thay vì đặt tên ngoại lệ không đúng sự cố.

### 15.1. Khác biệt giữa supplier tạo ngoại lệ và supplier thực hiện I/O

Ở `orElseThrow`, supplier chỉ cần **tạo đối tượng ngoại lệ**; nó không cần đọc file hoặc mạng. Nếu muốn fallback bằng việc đọc file mà chính hành động đọc có thể ném checked `IOException`, thì lambda truyền thẳng vào `or`/`orElseGet` không được phép ném checked exception vượt quá chữ ký `Supplier.get()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

class CheckedFallback {
    static Optional<String> readMaybe(Path path)
        throws IOException {
        if (Files.notExists(path)) return Optional.empty();
        return Optional.of(Files.readString(path));
    }

    static Optional<String> choose(Path primary, Path backup)
        throws IOException {
        Optional<String> first = readMaybe(primary);

        if (first.isPresent()) {
            return first;
        }

        // Gọi trực tiếp để được phép khai báo IOException:
        return readMaybe(backup);
    }
}
```

Đoạn trên cố ý dùng `if` thay cho `first.or(() -> readMaybe(backup))` vì biểu thức trong lambda có thể ném checked `IOException` mà `Supplier.get()` không khai báo. Có các lựa chọn khác như adapter chuyển lỗi thành `Result` hoặc `UncheckedIOException` theo hợp đồng đã thiết kế, nhưng **không được nuốt `IOException` để ép callback vừa chữ ký**.

**Lưu ý về race condition:** `Files.notExists(path)` rồi `Files.readString(path)` không phải một thao tác nguyên tử; file có thể bị xóa hoặc thay thế giữa hai bước. Ví dụ chủ yếu minh họa checked exception, không phải giải pháp hoàn chỉnh cho phân biệt file vắng và lỗi I/O. Với ứng dụng thật cần thiết kế đường đọc hợp đồng hơn, thường thử mở/đọc rồi phân loại `NoSuchFileException` phù hợp.

## 16. Bất đồng bộ: `Optional.or` không phải phương thức của `CompletableFuture`

`Optional.or` là một lựa chọn **đồng bộ**: supplier chỉ được gọi khi Optional rỗng. Nếu nguồn trả `CompletableFuture<Optional<T>>`, không thể gọi `or` trực tiếp trên `CompletableFuture` mà không xử lý ngữ cảnh bất đồng bộ.

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

class AsyncLookup {
    static CompletableFuture<Optional<String>> primary() {
        return CompletableFuture.completedFuture(Optional.empty());
    }

    static CompletableFuture<Optional<String>> backup() {
        return CompletableFuture.completedFuture(Optional.of("en"));
    }

    static CompletableFuture<Optional<String>> choose() {
        return primary().thenCompose(found ->
            found.isPresent()
                ? CompletableFuture.completedFuture(found)
                : backup()
        );
    }

    public static void main(String[] args) {
        System.out.println(choose().join()); // Optional[en]
    }
}
```

`thenCompose` nối phép tính bất đồng bộ tiếp theo mà không tạo `CompletableFuture<CompletableFuture<...>>`. Nó chạy nhánh `backup()` **chỉ sau khi** `primary()` hoàn tất **bình thường với Optional.empty()**.

Nếu `primary()` **hoàn tất ngoại lệ**, callback của `thenCompose` không được gọi theo luồng thành công; tương lai kết quả giữ trạng thái lỗi, thay vì tự hiểu là không tìm thấy. Nếu ứng dụng muốn fallback **sau một số lỗi nhất định**, phải dùng chính sách khác như `handle`/`exceptionallyCompose` với phân loại lỗi, và chú ý khả năng dữ liệu dự phòng bị cũ.

### 16.1. Chuyển sang giá trị bắt buộc sau khi chọn xong

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> required = AsyncLookup.choose()
    .thenApply(optional -> optional.orElseThrow(
        () -> new IllegalStateException("No language available")
    ));
```

Ở đây ngoại lệ được ném trong stage sẽ khiến `CompletableFuture` hoàn tất ngoại lệ. Bên gọi `join()` sẽ nhận `CompletionException` tương ứng; cần xử lý lỗi bất đồng bộ theo hợp đồng ứng dụng.

**Không trộn hai khái niệm:** `Optional.or` quyết định dựa trên **sự vắng mặt của giá trị**; `CompletableFuture` biểu diễn **tính toán sẽ hoàn tất về sau hoặc thất bại**. Muốn kết hợp, phải quyết định chính sách cho cả hai chiều.

## 17. Đồng thời và trạng thái có thể thay đổi giữa các nguồn

Một chuỗi `or` thường mô tả “tra A, nếu không có thì tra B”. Nếu dữ liệu nằm ở hai nguồn có trạng thái thay đổi theo thời gian, kết quả không nhất thiết là ảnh chụp nhất quán của toàn bộ hệ thống.

Ví dụ:

```text
10:00:00.000  Đọc nguồn cá nhân -> không có
10:00:00.010  Người dùng vừa cập nhật cấu hình cá nhân
10:00:00.020  Đọc nguồn tổ chức -> "en"

Kết quả pipeline -> "en"
Nhưng tại thời điểm trả kết quả, cá nhân đã có "vi".
```

Đây không phải vi phạm ngữ nghĩa `Optional.or`: nó làm đúng theo **những kết quả được nguồn trả trong từng bước**. Nhưng đối với nghiệp vụ cần snapshot nhất quán, phải có transaction, versioning hoặc một hợp đồng thời điểm đọc rõ ràng.

### 17.1. Fallback và idempotency

Nếu nhánh dự phòng chỉ **đọc**, rủi ro chủ yếu là dữ liệu cũ/không nhất quán. Nếu nhánh dự phòng **tạo và ghi** tài nguyên, rủi ro còn gồm tạo trùng, ghi hai lần hoặc chạy tác dụng phụ không mong muốn khi hai request đồng thời cùng thấy empty.

```java
// Phản mẫu nếu hai request đều "không tìm thấy" rồi cùng tạo bản ghi:
// Optional<UserConfig> config = findConfig(userId)
//     .or(() -> Optional.of(createAndSaveConfig(userId)));
```

`or` đảm bảo supplier không chạy **trong một lần gọi khi Optional đã có giá trị**, nhưng không đồng bộ các request khác nhau. Nếu cần “chỉ tạo một bản ghi cho userId”, phải dùng constraint, transaction, upsert có điều kiện hoặc cơ chế idempotency tại tầng ghi.

### 17.2. Tính lười không đồng nghĩa không có tác dụng phụ

Một callback `() -> remoteApi.lookup(...)` chỉ **trì hoãn I/O**, không loại bỏ I/O. Để có pure function khi có thể, hãy truyền **kết quả đọc sẵn** vào hàm ra quyết định:

```java
import java.util.Optional;

final class PureChoice {
    static Optional<String> choose(
        Optional<String> personal,
        Optional<String> organization
    ) {
        // Hai dữ kiện đã có: không đọc external state.
        return personal.or(() -> organization);
    }
}
```

Với hai Optional đầu vào không bị thay đổi, hàm `choose` cho kết quả xác định mà không cần repository. Nếu không muốn đọc tổ chức khi cá nhân đã có dữ liệu, lớp điều phối có thể chịu trách nhiệm **lựa chọn có I/O theo yêu cầu**, còn quy tắc ưu tiên vẫn được mô tả bằng một hàm kiểm thử độc lập.

## 18. Hiệu năng và cách viết dễ đọc

Không cần dùng `or` ở mọi vị trí chỉ vì API hỗ trợ nó. Những lựa chọn này có chi phí và độ rõ ràng khác nhau:

| Nhu cầu | Cách biểu diễn thường hợp lý | Lưu ý |
| --- | --- | --- |
| Mặc định là một literal rẻ | `orElse("vi")` | Không cần tạo supplier |
| Mặc định phải tính toán hoặc I/O | `orElseGet(this::createDefault)` | Chỉ chạy khi thiếu; kiểm soát hiệu ứng |
| Nguồn khác cũng có thể không có | `or(this::findBackup)` | Kết quả vẫn là Optional |
| Bắt buộc có sau các nguồn hợp lệ | `orElseThrow(this::missingError)` | Loại lỗi cần đúng ngữ nghĩa |
| Đường xử lý nhiều nhánh và có lỗi có kiểu | `if`/`switch` trên `Result`/kiểu phân biệt | Dễ rõ hơn chuỗi Optional phức tạp |
| Cần truy vấn checked exception | `if` tường minh hoặc adapter kết quả | `Supplier.get()` không khai báo checked exception |

### 18.1. Đừng tối ưu bằng suy đoán

Một lambda/method reference được truyền cho `or` có chi phí tạo và lời gọi theo mô hình thực thi, nhưng compiler/JVM có thể tối ưu. Không nên khẳng định `or` luôn nhanh/chậm hơn một `if` mà không đo trong workload thật. Quan trọng hơn thường là **giảm I/O không cần thiết** và tránh gọi supplier dự phòng khi giá trị chính đã tồn tại.

### 18.2. Tách biểu thức nếu chuỗi quá dài

Một chuỗi nhiều nguồn có kiểm tra, chuẩn hóa và xử lý lỗi xen kẽ có thể khó đọc:

```java
Optional<String> selected = first()
    .map(String::strip)
    .filter(s -> !s.isBlank())
    .or(() -> second())
    .or(() -> third());
```

Không nhất thiết phải cố nhét toàn bộ vào một biểu thức. Đặt tên `normalizedPersonal`, `organizationLanguage` hoặc viết helper `chooseAllowedLanguage` với một hợp đồng rõ sẽ giúp người đọc thấy **tại sao có fallback** và **lúc nào phải báo lỗi**.

### 18.3. Không dùng `Optional` để che hợp đồng null không rõ

Một API như `Optional<String> load()` nhưng có lúc trả `null` thay vì `Optional.empty()` là **vi phạm hợp đồng**. Nếu người gọi phải viết:

```java
// Phản mẫu: có nguy cơ load() trả null
// Optional<String> actual = Optional.ofNullable(load())
//     .flatMap(java.util.function.Function.identity());
```

để phòng thủ, nên sửa **chính API nguồn** hoặc adapter, không rải những bước chữa lỗi phức tạp khắp các tầng.

## 19. Kiểm thử: xác minh giá trị, nhánh được gọi và loại lỗi

Với `or` và `orElseThrow`, chỉ kiểm tra “kết quả cuối đúng” đôi khi chưa đủ: một nhánh dự phòng có thể được gọi sai gây I/O thừa nhưng vẫn cho cùng kết quả. Hãy kiểm tra **tính lười** và **thứ tự gọi**.

### 19.1. Có giá trị thì không gọi fallback

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class OptionalOrTests {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void presentSkipsFallback() {
        AtomicInteger calls = new AtomicInteger();

        Optional<String> result = Optional.of("vi").or(() -> {
            calls.incrementAndGet();
            return Optional.of("en");
        });

        check(result.orElseThrow().equals("vi"), "Wrong result");
        check(calls.get() == 0, "Fallback must not run");
    }

    static void missingCallsFallbackOnce() {
        AtomicInteger calls = new AtomicInteger();

        Optional<String> result = Optional.<String>empty().or(() -> {
            calls.incrementAndGet();
            return Optional.of("en");
        });

        check(result.orElseThrow().equals("en"), "Wrong fallback");
        check(calls.get() == 1, "Fallback must run once");
    }

    public static void main(String[] args) {
        presentSkipsFallback();
        missingCallsFallbackOnce();
        System.out.println("PASS");
    }
}
```

`AtomicInteger` ở đây chỉ là **công cụ ghi nhận số lần gọi trong test**. Callback có tác dụng phụ để quan sát; đó không phải gợi ý dùng counter mutable trong pure domain logic.

### 19.2. Kiểm tra thứ tự nhánh dự phòng

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

class OrderTests {
    public static void main(String[] args) {
        List<String> called = new ArrayList<>();

        Optional<String> result = Optional.<String>empty()
            .or(() -> {
                called.add("organization");
                return Optional.empty();
            })
            .or(() -> {
                called.add("application");
                return Optional.of("vi");
            })
            .or(() -> {
                called.add("never");
                return Optional.of("unused");
            });

        if (!result.equals(Optional.of("vi"))) {
            throw new AssertionError("Wrong result");
        }
        if (!called.equals(List.of("organization", "application"))) {
            throw new AssertionError("Wrong fallback order: " + called);
        }
    }
}
```

Khi nguồn thứ hai đã trả giá trị, nguồn thứ ba không được gọi. Với API gọi database/HTTP thật, đây là một bất biến hành vi quan trọng về **thứ tự ưu tiên và chi phí**.

### 19.3. Kiểm tra `orElseThrow` chỉ tạo lỗi khi rỗng

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

class ThrowTests {
    public static void main(String[] args) {
        AtomicInteger errorsConstructed = new AtomicInteger();

        String value = Optional.of("ok").orElseThrow(() -> {
            errorsConstructed.incrementAndGet();
            return new IllegalStateException("missing");
        });

        if (!"ok".equals(value) || errorsConstructed.get() != 0) {
            throw new AssertionError("Error supplier ran too early");
        }

        try {
            Optional.<String>empty().orElseThrow(() -> {
                errorsConstructed.incrementAndGet();
                return new IllegalStateException("missing");
            });
            throw new AssertionError("Expected missing exception");
        } catch (IllegalStateException expected) {
            if (!"missing".equals(expected.getMessage())) {
                throw new AssertionError("Wrong exception");
            }
        }

        if (errorsConstructed.get() != 1) {
            throw new AssertionError("Error supplier must run once");
        }
    }
}
```

### 19.4. Ma trận test các trạng thái

| Đầu vào / tình huống | Kết quả mong đợi |
| --- | --- |
| `Optional.of("vi").or(...)` | Giữ `vi`; không gọi supplier |
| `Optional.empty().or(() -> Optional.of("en"))` | `Optional[en]` |
| Nhiều nguồn đều empty | Kết quả vẫn empty cho tới khi bên gọi quyết định xử lý |
| Supplier của `or` trả `null` | `NullPointerException` khi supplier cần được đánh giá |
| `Optional.of("vi").orElse(expensive())` | `expensive()` **được tính** trước khi vào `orElse` |
| `Optional.of("vi").orElseGet(expensiveSupplier)` | Không gọi supplier |
| `Optional.empty().orElseGet(...)` | Gọi supplier và trả `T` |
| `Optional.of("vi").orElseThrow(...)` | Trả `vi`; không tạo ngoại lệ |
| `Optional.empty().orElseThrow()` | `NoSuchElementException` |
| `Optional.empty().orElseThrow(() -> new DomainError(...))` | Ném đúng loại `DomainError` |
| Nguồn chính lỗi kết nối | Không mặc định đi vào `or` như một Optional.empty |
| Nguồn chính có bản ghi nhưng sai schema | Báo lỗi dữ liệu, không tự chuyển thành rỗng |
| Fallback có quyền nhưng thiếu dữ liệu | Có thể thử nguồn tiếp hoặc kết thúc empty |
| Fallback là thao tác ghi dưới cạnh tranh | Cần test transaction/idempotency ngoài phép chọn Optional |

### 19.5. Unit test không chứng minh được tính nhất quán I/O

Unit test cho logic chọn nguồn chứng minh **nhánh nào được sử dụng** với các Optional đã cho. Nó không chứng minh database luôn cung cấp snapshot nhất quán, không tạo trùng hoặc không rò rỉ quyền. Những yêu cầu đó cần kiểm thử tích hợp, thiết kế transaction và kiểm thử cạnh tranh theo hạ tầng thật.

## 20. Các luật suy luận và giới hạn của phép fallback

Khi callback **thuần khiết** và trả đúng kiểu, có thể lý giải `or` như toán tử **lấy giá trị có mặt đầu tiên**:

```text
firstPresent(a, b) =
    a, nếu a có giá trị
    b, nếu a không có giá trị
```

Ở đây `a` và `b` là hai `Optional<T>` đã có; biểu thức:

```java
import java.util.Optional;

static <T> Optional<T> firstPresent(
    Optional<T> a,
    Optional<T> b
) {
    return a.or(() -> b);
}
```

### 20.1. Optional rỗng đóng vai trò đơn vị cho lựa chọn

\[
\mathrm{firstPresent}(\mathrm{empty}, a)=a,
\]

\[
\mathrm{firstPresent}(a,\mathrm{empty})=a.
\]

Lý do:

- Nếu bên trái rỗng, chọn bên phải.
- Nếu bên trái có giá trị, giữ bên trái; nếu nó rỗng và bên phải cũng rỗng thì kết quả rỗng.

### 20.2. Phép chọn có tính kết hợp theo kết quả, nhưng không giao hoán

Với các Optional đã là giá trị thuần khiết:

\[
(a\mathbin{\triangleright}b)\mathbin{\triangleright}c
=a\mathbin{\triangleright}(b\mathbin{\triangleright}c),
\]

trong đó `a ▷ b` là “chọn Optional có mặt đầu tiên”. Việc nhóm lại không đổi **giá trị được chọn** khi các đầu vào đã cố định.

Nhưng:

```java
Optional<String> a = Optional.of("user");
Optional<String> b = Optional.of("organization");

System.out.println(a.or(() -> b)); // Optional[user]
System.out.println(b.or(() -> a)); // Optional[organization]
```

Vì vậy phép chọn **không giao hoán**: đổi vị trí có thể đổi kết quả. Thứ tự chính là chính sách ưu tiên.

### 20.3. Supplier có hiệu ứng làm việc tái cấu trúc phức tạp hơn

Với những callback truy vấn mạng, tạo bản ghi hoặc ghi log, không được suy từ một luật tương đương về **giá trị cuối** rằng mọi cách nhóm lại, hoán đổi hoặc đánh giá trước nhánh đều tương đương về **số lần I/O, thứ tự hiệu ứng và lỗi**.

Ví dụ:

```java
Optional<String> primary = Optional.of("vi");

// Chỉ gọi backup() nếu thiếu:
// Optional<String> a = primary.or(() -> backup());

// Đọc backup() trước rồi mới chọn - có thể tạo I/O thừa:
// Optional<String> alreadyRead = backup();
// Optional<String> b = primary.or(() -> alreadyRead);
```

Hai kết quả có thể cùng `Optional[vi]` trong trường hợp nguồn chính có dữ liệu, nhưng phiên bản thứ hai **đã gọi backup vô ích**. Kết luận: luật đại số là công cụ suy luận hữu ích khi tách **pure core** khỏi **imperative shell**, nhưng không xóa đi tác dụng phụ của các supplier thực.

## 21. Những ngộ nhận và phản mẫu thường gặp

| Ngộ nhận / phản mẫu | Cách hiểu đúng |
| --- | --- |
| “`or` trả trực tiếp `T`.” | `or` trả `Optional<T>`; chỉ `orElse`/`orElseGet`/`orElseThrow` mới tháo Optional thành `T` khi thành công. |
| “`orElseThrow` thử nguồn dự phòng.” | Nó không tìm nguồn khác; nó kết thúc bằng ngoại lệ khi rỗng. |
| “`orElse(expensive())` chỉ tính `expensive()` khi thiếu.” | Đối số được tính trước lời gọi; dùng `orElseGet` cho giá trị lười. |
| “`orElseGet` nhận `Optional<T>` như `or`.” | Supplier của `orElseGet` tạo `T`; supplier của `or` tạo `Optional<T>`. |
| “Supplier `or` được phép trả `null`.” | `or` yêu cầu Optional không null; trả `Optional.empty()` nếu thật sự thiếu. |
| “`Optional.empty` bao gồm mọi lỗi của repository.” | Chỉ biểu diễn vắng mặt; lỗi I/O, dữ liệu hỏng, phân quyền cần kênh khác. |
| “Đã có default thì không cần báo lỗi cấu hình.” | Một giá trị sai hoặc bị cấm không tự biến thành thiếu để được fallback. |
| “Có thể dùng tài khoản mặc định khi không tìm đúng tài khoản.” | Fallback phải được nghiệp vụ và bảo mật cho phép; không thay tài nguyên bắt buộc bằng tài nguyên khác. |
| “`orElseThrow()` và `get()` không khác gì nhau về ý định.” | Cùng kiểu kết quả/lỗi mặc định nhưng `orElseThrow()` diễn đạt rõ hợp đồng bắt buộc. |
| “Supplier `orElseThrow` tạo ngoại lệ ngay cả khi có giá trị.” | Nó chỉ được gọi khi Optional rỗng. |
| “Checked exception không thể dùng với `orElseThrow`.” | Overload generic `throws X` cho phép checked exception nếu người gọi khai báo/xử lý. |
| “Supplier của `or` tự được ném checked `IOException`.” | `Supplier.get()` không khai báo checked exception; cần xử lý tại ranh giới. |
| “`Optional.or` tự xử lý `CompletableFuture`.” | Không; phải nối ngữ cảnh async bằng `thenCompose`/`thenApply` và chính sách lỗi. |
| “Fallback lười bảo đảm không bao giờ tạo trùng bản ghi.” | Không; concurrency/idempotency thuộc tầng ghi dữ liệu. |
| “Thử nhiều nguồn không ảnh hưởng chính sách ưu tiên.” | `or` chọn nguồn có mặt **đầu tiên**; thứ tự có thể là yêu cầu nghiệp vụ. |
| “`filter` loại giá trị không hợp lệ luôn đúng.” | Chỉ khi nghiệp vụ cho phép coi “không hợp lệ” là “không dùng được, thử nguồn khác”. |
| “Một lambda có nghĩa là phần xử lý thuần khiết.” | Callback có thể truy cập trạng thái mutable, thời gian, file, mạng và ngoại lệ. |
| “Có Optional là không cần validation.” | Optional không kiểm tra nội dung domain; `Optional.of("-1")` vẫn có mặt. |
| “Gọi `orElseThrow` ở mọi nơi để khỏi xử lý Optional.” | Giữ trạng thái thiếu nếu nó là kết quả bình thường; chỉ buộc có giá trị tại ranh giới đúng. |

## 22. Bài tập thực hành có đáp án

### Bài 1 — đọc kiểu kết quả

Cho:

```java
Optional<String> a = Optional.empty();
Optional<String> b = a.or(() -> Optional.of("en"));
String c = a.orElse("en");
String d = a.orElseGet(() -> "en");
```

Hãy nêu kiểu và giá trị của `b`, `c`, `d`.

**Đáp án:** `b` là `Optional<String>` chứa `"en"`; `c` và `d` đều là `String` có giá trị `"en"`. Khác nhau ở kiểu đầu ra và thời điểm tính giá trị dự phòng.

### Bài 2 — thứ tự fallback có ý nghĩa

Có `Optional.of("vi")` từ người dùng và `Optional.of("en")` từ tổ chức. Nếu ưu tiên người dùng, viết chuỗi `or` ra sao?

**Đáp án:**

```java
Optional<String> chosen = Optional.of("vi")
    .or(() -> Optional.of("en"));
// Optional[vi]
```

Đảo thứ tự sẽ cho `"en"` và sai chính sách ưu tiên.

### Bài 3 — sự khác nhau giữa `orElse` và `orElseGet`

```java
Optional<String> present = Optional.of("existing");
String result = present.orElse(expensive());
```

`expensive()` có chạy không? Làm sao tránh?

**Đáp án:** có, vì Java đánh giá biểu thức đối số trước lời gọi `orElse`. Dùng `present.orElseGet(() -> expensive())` để trì hoãn tới khi thiếu.

### Bài 4 — nguồn dự phòng vẫn có thể thiếu

```java
Optional<String> primary = Optional.empty();
Optional<String> backup = Optional.empty();
```

Viết biểu thức thử cả hai và vẫn trả Optional.

**Đáp án:** `primary.or(() -> backup)` trả `Optional.empty()`, không ném ngoại lệ. Chỉ gọi `orElseThrow` nếu điểm sử dụng yêu cầu giá trị bắt buộc.

### Bài 5 — lỗi do supplier trả `null`

Tại sao `Optional.<String>empty().or(() -> null)` sai, nhưng `Optional.<String>empty().or(Optional::empty)` đúng?

**Đáp án:** `or` yêu cầu supplier tạo **một đối tượng Optional không null**. `Optional.empty()` là trạng thái thiếu hợp lệ, còn `null` vi phạm hợp đồng và gây `NullPointerException`.

### Bài 6 — thay lỗi mặc định bằng lỗi theo miền

Cho `Optional<User> found`, hãy yêu cầu có `User` và ném `UserNotFoundException(userId)` nếu rỗng.

**Đáp án:**

```java
User user = found.orElseThrow(
    () -> new UserNotFoundException(userId)
);
```

Giả định đã khai báo lớp `User` và `UserNotFoundException`. Supplier không chạy khi `found` có giá trị.

### Bài 7 — vì sao không dùng `or` cho lỗi mạng?

Repository A timeout, repository B có dữ liệu cũ. Có nên bắt timeout thành `Optional.empty()` rồi thử B không?

**Đáp án:** chỉ nếu chính sách **degraded mode** cho phép, đã hiểu rủi ro dữ liệu cũ và phân loại lỗi. Mặc định timeout là **không biết** A có dữ liệu hay không, khác với A đọc thành công và không tìm thấy. Không nên che lỗi kết nối thành thiếu dữ liệu.

### Bài 8 — `map` hay `flatMap`?

```java
Optional<String> source = Optional.of("12");
Function<String, Optional<Integer>> parse = MyParser::parse;
```

Giả định `MyParser.parse` trả `Optional<Integer>`. Kiểu `source.map(parse)` và `source.flatMap(parse)` là gì?

**Đáp án:** `map` cho `Optional<Optional<Integer>>`, `flatMap` cho `Optional<Integer>`. Nếu muốn một lớp Optional duy nhất, dùng `flatMap`.

### Bài 9 — giá trị không hợp lệ có được fallback?

Người dùng đã thiết lập tên hiển thị là `"   "`. Ta có thể `map(String::strip).filter(s -> !s.isEmpty()).or(this::legalName)` không?

**Đáp án:** được **nếu** chính sách miền cho phép bỏ tên hiển thị chỉ có khoảng trắng và dùng tên pháp lý. Nếu dữ liệu “có nhưng sai” cần báo để sửa hoặc để kiểm toán, không được âm thầm biến thành Optional.empty().

### Bài 10 — checked exception và `Supplier`

Một phương thức `readBackup() throws IOException` cần được gọi khi Optional rỗng. Tại sao `primary.or(() -> readBackup())` không biên dịch nếu không xử lý checked exception?

**Đáp án:** `Supplier.get()` không khai báo `throws IOException`. Có thể dùng `if (primary.isPresent()) return primary; else return readBackup();` trong phương thức khai báo `throws IOException`, hoặc chuyển sang một loại kết quả có lỗi rõ ràng. Đừng dùng `catch (Exception) { return Optional.empty(); }` để ép code biên dịch.

### Bài 11 — bất đồng bộ

Nguồn A có kiểu `CompletableFuture<Optional<String>>`, nguồn B tương tự. Chỉ cần B nếu A hoàn tất bình thường với empty. Dùng cơ chế nào?

**Đáp án:** `thenCompose` trên tương lai A; bên trong callback, nếu Optional có giá trị thì trả `completedFuture(found)`, nếu rỗng thì gọi nguồn B. Khi A hoàn tất ngoại lệ, cần xử lý theo kênh lỗi của CompletableFuture, không tự coi là missing.

### Bài 12 — thiết kế kiểm thử lazy fallback

Viết test cho `Optional.of("vi").or(supplier)` để bảo đảm supplier không chạy.

**Đáp án gợi ý:**

```java
AtomicInteger calls = new AtomicInteger();
Optional<String> result = Optional.of("vi").or(() -> {
    calls.incrementAndGet();
    return Optional.of("en");
});

if (!result.equals(Optional.of("vi")) || calls.get() != 0) {
    throw new AssertionError("Fallback evaluated unexpectedly");
}
```

### Bài 13 — bắt buộc cấu hình sau nhiều nguồn

Ứng dụng cần một khóa `signingKey`; các nguồn hợp lệ gồm key từ cấu hình service và key từ secret manager. Nếu cả hai không có, ứng dụng **không được tiếp tục ký**. Viết biểu thức chọn và thất bại.

**Đáp án gợi ý:**

```java
String signingKey = configKey()
    .or(() -> secretManagerKey())
    .orElseThrow(
        () -> new IllegalStateException(
            "Required signing key is missing"
        )
    );
```

**Ràng buộc quan trọng:** đây chỉ là **sơ đồ API**; nguồn cấu hình và secret manager thật có thể lỗi I/O hoặc phân quyền. Phải phân biệt những lỗi đó với “truy vấn thành công nhưng không có key”, không log giá trị secret và có chính sách bảo mật rõ ràng. Không bao giờ dùng khóa ký mặc định yếu để tránh ngoại lệ.

### Bài 14 — tránh tạo trùng dữ liệu

Hai request cùng gọi:

```java
findConfig(userId).or(
    () -> Optional.of(createAndSaveConfig(userId))
);
```

Vì sao vẫn có thể tạo trùng?

**Đáp án:** mỗi request có thể đều thấy `empty` trước khi một request khác ghi; `or` chỉ quyết định gọi supplier trong **mỗi lần thực thi riêng lẻ**. Tầng dữ liệu cần uniqueness constraint, transaction, thao tác upsert nguyên tử hoặc cơ chế idempotency. Không dựa vào tính lười của `Supplier` để giải quyết race condition.

### Bài 15 — thiết kế lại một phương thức

Phương thức ban đầu:

```java
String select(String userId) {
    try {
        return findFromDatabase(userId).get();
    } catch (Exception ignored) {
        return "en";
    }
}
```

Nêu tối thiểu ba vấn đề và cách sửa.

**Đáp án:**

1. `get()` ném `NoSuchElementException` khi không có giá trị.
2. `catch (Exception)` nuốt cả lỗi mạng, dữ liệu sai hoặc lỗi lập trình, rồi giả vờ đó là trường hợp thiếu.
3. Không xác định có được dùng ngôn ngữ mặc định hay không, và không có kênh lỗi hệ thống.

Nếu hợp đồng repository phân biệt lỗi I/O bằng kênh riêng và **chỉ Optional.empty mới là không có cấu hình**, có thể viết `return findFromDatabase(userId).orElse("en");`. Nếu giá trị bắt buộc, dùng `orElseThrow` với lỗi phù hợp; không tự mặc định dữ liệu khi hợp đồng không cho phép.

## 23. Checklist thiết kế nhánh thay thế hoặc thất bại

1. **Xác định rõ nghĩa của empty.** “Không tìm thấy” có phải kết quả hợp lệ hay chỉ là triệu chứng dữ liệu/hạ tầng sai?
2. **Tách lỗi khỏi vắng mặt.** Đừng chuyển timeout, lỗi phân quyền, lỗi decode hoặc database exception thành `Optional.empty()` một cách vô điều kiện.
3. **Chọn kiểu kết quả trước:** còn được phép thiếu → `Optional<T>`; cần giá trị ngay → `T` hoặc loại lỗi rõ.
4. **Chọn `or` khi nguồn dự phòng vẫn có thể rỗng.** Supplier phải trả `Optional<? extends T>` **không null**.
5. **Chọn `orElseGet` khi tạo một giá trị `T` dự phòng đắt hoặc có tác dụng phụ.** Không nhầm với supplier tạo Optional.
6. **Chọn `orElse` cho mặc định có sẵn và rẻ.** Nhớ rằng biểu thức đối số được đánh giá trước khi vào phương thức.
7. **Chọn `orElseThrow` khi thiếu là lỗi thật.** Đặt nó tại ranh giới yêu cầu giá trị bắt buộc, sau khi đã thử những nguồn hợp lệ.
8. **Dùng ngoại lệ có ý nghĩa.** Một lỗi không tìm thấy, một lỗi cấu hình bắt buộc và một lỗi hạ tầng không nhất thiết cùng loại.
9. **Giữ đúng thứ tự ưu tiên.** `or` chọn giá trị có mặt đầu tiên; đổi thứ tự có thể đổi hành vi nghiệp vụ.
10. **Không tạo mặc định không an toàn.** Với tài khoản, quyền, khóa bí mật hoặc tài nguyên bắt buộc đúng ID, fallback không được mở đường sử dụng dữ liệu sai.
11. **Phân biệt missing với invalid.** `filter` chỉ biến giá trị sai thành empty nếu chính sách **cố ý** cho phép.
12. **Lập trình hợp thành có ý nghĩa.** Dùng `map` cho biến đổi thường, `flatMap` cho hàm trả Optional, `or` để chọn nguồn khi rỗng.
13. **Xử lý checked exception đúng hợp đồng.** `orElseThrow` có thể ném `X extends Throwable`, nhưng `Supplier.get()` không được tự ném checked IOException.
14. **Khi dùng async, xử lý hai ngữ cảnh.** `CompletableFuture<Optional<T>>` có cả thất bại của tác vụ và sự vắng mặt của giá trị.
15. **Đặt I/O ở ranh giới khi có thể.** Lambda lười vẫn có thể tạo tác dụng phụ; truyền snapshot rõ ràng giúp hàm quyết định dễ test hơn.
16. **Đừng tin fallback giải quyết đồng thời.** Tạo/ghi dữ liệu cần uniqueness, transaction, version check hoặc idempotency theo nghiệp vụ.
17. **Kiểm thử tính lười.** Khi nguồn chính có giá trị, supplier dự phòng và supplier tạo ngoại lệ không được gọi.
18. **Kiểm thử mọi nhánh.** Có giá trị, rỗng, fallback có/rỗng, supplier null, exception type, lỗi I/O, dữ liệu không hợp lệ và thứ tự nguồn.
19. **Không dùng Optional để làm mọi thứ phức tạp hơn.** Một `if` tường minh có thể dễ đọc hơn khi phải phân loại nhiều lỗi hoặc điều phối hành động.
20. **Giữ hợp đồng theo miền.** “Dùng mặc định”, “thử nguồn B” và “báo lỗi” là quyết định nghiệp vụ, không phải lựa chọn thẩm mỹ giữa các method của Java.

**Kết luận:** `Optional.or` và `orElseThrow` mô tả **hai cách xử lý sự vắng mặt khác nhau**. `or` cho phép thử một nguồn khác **mà vẫn giữ khả năng không tìm thấy**; `orElseThrow` đánh dấu điểm mà chương trình **không thể tiếp tục bình thường khi thiếu giá trị**. `orElse` và `orElseGet` bổ sung lựa chọn dùng giá trị mặc định, với khác biệt quan trọng về thời điểm đánh giá. Khi thiết kế đúng ranh giới giữa **có giá trị**, **không có giá trị**, **dữ liệu sai** và **hệ thống thất bại**, ta có thể tận dụng Optional như một công cụ lập trình hàm rõ nghĩa, dễ kiểm thử và không che giấu lỗi hoặc tác dụng phụ.
