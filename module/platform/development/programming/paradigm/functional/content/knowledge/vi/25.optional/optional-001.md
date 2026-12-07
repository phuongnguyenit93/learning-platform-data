# Optional biểu diễn kết quả có thể vắng mặt và giới hạn sử dụng

Trong một chương trình, không phải lúc nào ta cũng tìm được giá trị cần thiết. Một tài khoản có thể chưa khai báo email; phép tìm kiếm người dùng theo mã có thể không có kết quả; một danh sách có thể không có phần tử đầu tiên. Nếu API trả `null` để báo “không có”, người gọi rất dễ quên kiểm tra rồi nhận `NullPointerException` ở một vị trí xa nguyên nhân.

Từ Java 8, `java.util.Optional<T>` cung cấp một cách biểu diễn **tường minh** cho kết quả **có giá trị `T` hoặc không có giá trị**. Đây là một **bộ chứa tối đa một giá trị** (zero-or-one container), có các phép biến đổi `map`, `flatMap`, `filter` và cơ chế cung cấp giá trị dự phòng. `Optional` gắn với tư duy lập trình hàm vì giúp **xử lý sự vắng mặt bằng hợp thành phép tính**, thay vì liên tục rẽ nhánh bằng `null`.

Tuy nhiên, `Optional` không phải giải pháp cho mọi vấn đề: nó không lưu **lý do lỗi**, không tự làm dữ liệu bất biến sâu, không biến callback có I/O thành hàm thuần, không tự quản lý bất đồng bộ và không có nghĩa nên bọc mọi field, tham số hay collection trong `Optional`.

Bài thuộc chương **Optional** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là nắm đúng mô hình dữ liệu, khả năng hợp thành và giới hạn sử dụng trong Java, đồng thời liên hệ với **pure function, Functor/Monad, lazy evaluation, tác dụng phụ và thiết kế API nghiệp vụ**.

**Phiên bản:** Nội dung nền dùng **Java 8+**. Những API được bổ sung sau đó sẽ ghi phiên bản cụ thể: `ifPresentOrElse`, `or`, `stream` từ Java 9; `orElseThrow()` không đối số từ Java 10; `isEmpty()` từ Java 11. Các đoạn mã là những ví dụ độc lập; khi một đoạn dùng kiểu đã khai báo ở phần trước hoặc mô tả ý tưởng, bài sẽ nói rõ.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **vắng mặt hợp lệ**, `null`, **đầu vào sai**, **thất bại kỹ thuật** và **lỗi nghiệp vụ**.
2. Tạo `Optional` bằng `empty`, `of`, `ofNullable` và nhận ra những trường hợp gây `NullPointerException`.
3. Đọc kết quả an toàn bằng `orElse`, `orElseGet`, `orElseThrow`, `ifPresent` mà không lạm dụng `get`.
4. Hiểu chính xác **thời điểm đánh giá** của giá trị dự phòng và các tác dụng phụ đi kèm.
5. Hợp thành phép tính bằng `map`, `flatMap`, `filter`, tránh tạo `Optional<Optional<T>>` không cần thiết.
6. Tích hợp `Optional` với Java Stream, `OptionalInt` và các API trả kết quả tìm kiếm.
7. Giải thích khi nào `Optional` có ích cho kiểu trả về và khi nào `Result`/exception/collection rỗng/kiểu domain là lựa chọn thích hợp hơn.
8. Nêu giới hạn của `Optional` đối với null, lỗi, serialization, identity, hiệu năng, trạng thái mutable và I/O.
9. Kiểm thử được cả nhánh có giá trị, vắng mặt, callback không được gọi và dữ liệu biên.

## 1. Vấn đề của `null`: thiếu giá trị là một khả năng của hợp đồng

Xét một hàm tìm email theo mã người dùng:

```java
String findEmail(String userId) {
    // Ví dụ minh họa: có thể trả null khi không tìm thấy.
    return null;
}
```

Người dùng API phải tự nhớ rằng `null` mang ý nghĩa “không có”:

```java
String email = findEmail("u-404");

// Sai nếu email == null:
// System.out.println(email.toLowerCase());
```

Một cách an toàn nhưng lặp đi lặp lại:

```java
String email = findEmail("u-404");

if (email != null) {
    System.out.println(email.toLowerCase());
} else {
    System.out.println("Không có email");
}
```

Vấn đề không chỉ là cú pháp dài. Chữ ký `String findEmail(...)` **không nói rõ** sự vắng mặt là một kết quả hợp lệ hay là bug của implementation.

Khi dùng `Optional`:

```java
import java.util.Optional;

Optional<String> findEmail(String userId) {
    return Optional.empty();
}
```

Người gọi thấy ngay hợp đồng kiểu:

```text
findEmail : UserId → Optional<Email>
```

Nghĩa là người gọi cần **quyết định cách xử lý trường hợp không có email**, thay vì mặc định một `String` luôn tồn tại.

**Không có nghĩa compiler kiểm tra toàn bộ nghiệp vụ:** Java vẫn có thể nhận `null` tại runtime, dùng raw type hoặc implementation sai. `Optional` chỉ giúp **nêu khả năng vắng mặt trong kiểu trả về**.

## 2. Mô hình dữ liệu: có hoặc không có, không phải “đối tượng nullable”

Hãy hình dung `Optional<T>` như một kiểu có hai khả năng:

```text
Optional<T>
  ├─ Empty
  └─ Present(value: T)
```

Ở mức giả mã kiểu tổng (*sum type*):

```text
Maybe<T> = None | Some(T)
```

Java không định nghĩa `Optional` bằng đúng cú pháp union ở trên, nhưng mô hình đó hữu ích để suy luận: hoặc có một giá trị hợp lệ, hoặc không có.

```mermaid
flowchart TD
    A["Optional<T>"] --> B{"Có giá trị?"}
    B -->|Có| C["Present: T"]
    B -->|Không| D["Empty"]
    C --> E["map / flatMap / filter"]
    D --> F["Bỏ qua phép biến đổi giá trị"]
    E --> G["Optional kết quả"]
    F --> G
```

Những điều **`Optional` không tự biểu diễn**:

- Vì sao một giá trị bị thiếu: không tìm thấy, không có quyền, chưa nhập, chưa tải?
- Giá trị có đúng quy tắc nghiệp vụ hay không.
- Nhiều giá trị cùng lúc.
- Một tác vụ bất đồng bộ chưa hoàn thành.
- Trạng thái “đang tải” hoặc “lỗi mạng”.
- Trạng thái **đã cung cấp một giá trị `null` một cách cố ý** tách biệt với “không cung cấp”.

Mô hình `Optional<T>` về bản chất có **hai trạng thái ở cấp kết quả**, nên dùng đúng khi sự vắng mặt **không cần thông tin bổ sung**.

## 3. Ba factory quan trọng: `empty`, `of`, `ofNullable`

Đây là ba cách tạo Optional chuẩn từ Java 8:

```java
import java.util.Optional;

class CreateOptional {
    static void demo() {
        Optional<String> absent = Optional.empty();
        Optional<String> present = Optional.of("Java");
        Optional<String> maybe = Optional.ofNullable(null);

        System.out.println(absent.isPresent());  // false
        System.out.println(present.isPresent()); // true
        System.out.println(maybe.isPresent());   // false
    }
}
```

| Cách tạo | Đầu vào | Kết quả | Khi nào dùng |
| --- | --- | --- | --- |
| `Optional.empty()` | Không có | Optional rỗng | Chủ động báo không tìm thấy/không có |
| `Optional.of(value)` | `value != null` | Optional có giá trị | Đã biết chắc khác null |
| `Optional.of(null)` | `null` | **Ném `NullPointerException`** | Không dùng |
| `Optional.ofNullable(value)` | Khác null | Optional có giá trị | Dữ liệu đầu vào có thể null |
| `Optional.ofNullable(null)` | `null` | Optional rỗng | Chuyển quy ước nullable sang Optional |

### `of` là cách khẳng định tiền điều kiện

```java
String name = "An";
Optional<String> result = Optional.of(name);
```

`Optional.of(name)` diễn đạt rằng **name không được null**. Nếu giả định sai, chương trình phát hiện bằng exception, thay vì coi đó là “không có bình thường”.

Nếu dữ liệu từ API cũ có thể null:

```java
String legacyValue = legacyLookup(); // Phương thức giả định.
Optional<String> result =
    Optional.ofNullable(legacyValue);
```

`ofNullable` giúp đặt một **ranh giới chuyển đổi** từ API nullable sang API Optional. Nhưng nếu `null` của API cũ thực sự có nghĩa **dữ liệu hỏng**, không nên tự động biến nó thành vắng mặt hợp lệ.

### Không bao giờ trả `null` để biểu thị Optional rỗng

Sai:

```java
Optional<String> lookup(String id) {
    return null;
}
```

Đúng với trường hợp không tìm thấy:

```java
Optional<String> lookup(String id) {
    return Optional.empty();
}
```

Một phương thức có kiểu trả `Optional<T>` **phải tuân hợp đồng**: trả một đối tượng Optional không null, để caller không phải kiểm tra **hai tầng thiếu giá trị**.

## 4. Đọc trạng thái với `isPresent` và `isEmpty`

Trong Java 8:

```java
Optional<String> value = Optional.of("FP");

System.out.println(value.isPresent()); // true
```

`isPresent()` trả `true` khi chứa giá trị. Nếu có một tình huống buộc phải rẽ nhánh:

```java
if (value.isPresent()) {
    System.out.println("Có dữ liệu");
} else {
    System.out.println("Thiếu dữ liệu");
}
```

Từ **Java 11**, có `isEmpty()`:

```java
if (value.isEmpty()) {
    System.out.println("Không có dữ liệu");
}
```

`isEmpty()` tương đương phủ định `isPresent()`, nhưng tên có thể giúp đọc nhánh thiếu giá trị dễ hơn.

### Vì sao `isPresent` không phải đích đến của thiết kế?

Rất nhiều code chuyển từ:

```java
if (value != null) {
    use(value);
}
```

thành:

```java
if (optional.isPresent()) {
    use(optional.get());
}
```

Mẫu này không nhất thiết sai nếu đã kiểm tra đúng, nhưng nó **giữ nguyên phong cách kiểm tra rồi lấy thủ công**, dễ dẫn đến `get()` ở vị trí không có kiểm tra. Thường nên dùng `map`, `ifPresent`, `orElseGet` hoặc `orElseThrow` để **gắn việc xử lý với trạng thái Optional**.

`Optional` có ích nhất khi giúp người đọc **thấy cả nhánh thiếu dữ liệu trong cùng một biểu thức có kiểu**.

## 5. Vì sao không nên mặc định gọi `get()`?

`get()` lấy giá trị bên trong **khi có**:

```java
Optional<String> present = Optional.of("hello");
String text = present.get(); // "hello"
```

Nhưng:

```java
Optional<String> absent = Optional.empty();

// Ném NoSuchElementException:
// String text = absent.get();
```

`get()` **không phải phép lấy giá trị an toàn tổng quát**. Nó chỉ đúng khi caller đã chứng minh giá trị chắc chắn tồn tại, và vẫn dễ làm mã khó bảo trì.

Từ góc nhìn hàm thuần, ta thường muốn một phương thức xử lý **cả hai trường hợp**:

```java
String displayName = optionalName.orElse("Khách");
```

hoặc chủ động đổi sự vắng mặt thành exception ở ranh giới cần dữ liệu bắt buộc:

```java
String name = optionalName.orElseThrow(
    () -> new IllegalArgumentException("Tên bắt buộc")
);
```

Những cách trên nói rõ **chính sách khi thiếu**. `get()` chỉ đưa quyết định đó ra ngoài và có nguy cơ bị quên.

**Lưu ý:** API vẫn có `get()`; không phải mọi lần dùng đều gây lỗi. Vấn đề là **dùng làm thói quen khi chưa chứng minh được trạng thái**.

## 6. `orElse`: trả giá trị dự phòng, nhưng đối số được đánh giá sớm

`orElse(T other)` trả giá trị bên trong nếu có, còn nếu Optional rỗng thì trả `other`.

```java
Optional<String> name = Optional.empty();

String display = name.orElse("Khách");
System.out.println(display); // Khách
```

Nhưng có một quy tắc Java quan trọng: **đối số phương thức được đánh giá trước khi gọi phương thức**.

```java
import java.util.Optional;

class EagerFallback {
    static String expensiveFallback() {
        System.out.println("Đang tính fallback");
        return "Tính xong";
    }

    static void demo() {
        Optional<String> present = Optional.of("Có sẵn");

        String result = present.orElse(expensiveFallback());
        // In "Đang tính fallback" dù Optional đã có giá trị.

        System.out.println(result); // Có sẵn
    }
}
```

Tức là:

```text
present.orElse(expensiveFallback())
```

**vẫn gọi `expensiveFallback()`** tại thời điểm đánh giá đối số, dù giá trị trả về của hàm dự phòng không được chọn.

### Khi nào `orElse` phù hợp?

- Giá trị mặc định là **hằng**.
- Đã có sẵn một object nhẹ, không cần tạo mới.
- Không có side effect hoặc chi phí đáng kể để tạo fallback.

Ví dụ:

```java
int pageSize = optionalSize.orElse(20);
String label = optionalLabel.orElse("N/A");
```

Ở đây `optionalSize` và `optionalLabel` là các biến Optional tương ứng đã có trong phạm vi chương trình.

**Không nên** dùng `orElse` trực tiếp với phép tính tốn kém, đọc file, ghi log có ý nghĩa nghiệp vụ hoặc gọi API để tạo fallback, nếu chỉ muốn thực hiện những việc đó khi Optional rỗng.

## 7. `orElseGet`: tạo fallback khi thực sự cần

`orElseGet(Supplier<? extends T> supplier)` dùng một **hàm không tham số** để tạo giá trị khi Optional rỗng.

```java
import java.util.Optional;

class LazyFallback {
    static String expensiveFallback() {
        System.out.println("Tính fallback");
        return "Dự phòng";
    }

    static void demo() {
        Optional<String> present = Optional.of("Sẵn có");
        Optional<String> absent = Optional.empty();

        String a = present.orElseGet(
            LazyFallback::expensiveFallback
        );
        // Không in "Tính fallback".

        String b = absent.orElseGet(
            LazyFallback::expensiveFallback
        );
        // In "Tính fallback" đúng lúc cần.

        System.out.println(a); // Sẵn có
        System.out.println(b); // Dự phòng
    }
}
```

So sánh:

| Đặc điểm | `orElse(value)` | `orElseGet(supplier)` |
| --- | --- | --- |
| Dạng đầu vào | Giá trị `T` | Hàm `() -> T` |
| Khi đánh giá fallback | Biểu thức đối số được tính **trước lời gọi** | Supplier được gọi **chỉ khi rỗng** |
| Phù hợp | Hằng, giá trị có sẵn | Tính toán tốn kém, tạo object, gọi nguồn dự phòng |
| Có thể gây hiệu ứng không? | Có, qua biểu thức tạo `value` | Có, khi supplier được thực thi |
| Nếu Optional có giá trị | Dùng giá trị bên trong | **Không** gọi supplier |

### `orElseGet` không làm tác dụng phụ trở nên thuần

```java
Optional<String> cached = Optional.empty();

String result = cached.orElseGet(() -> {
    System.out.println("Đọc nguồn dự phòng");
    return loadFromRemoteService(); // API giả định có I/O.
});
```

Đoạn trên có tác dụng phụ **khi Optional rỗng**. `orElseGet` chỉ thay đổi **thời điểm thực hiện**, không biến `loadFromRemoteService()` thành hàm thuần.

Nếu nguồn dự phòng có thể thất bại, cần định nghĩa rõ liệu exception sẽ được truyền ra, được xử lý thành một kiểu lỗi, hay retry ở tầng điều phối. Đừng biến mọi lỗi mạng thành một chuỗi dự phòng giả hợp lệ.

### Lưu ý về null từ supplier

`Optional.orElseGet` không bọc giá trị trả về của supplier thành một Optional mới. Nếu supplier trả `null`, kết quả cuối của `orElseGet` **có thể là `null`**. Vì vậy:

```java
Optional<String> absent = Optional.empty();

String text = absent.orElseGet(() -> null);
// text == null; Optional không tự chặn null của fallback.
```

Hãy đặt hợp đồng **không trả null** cho supplier nếu caller cần kết quả không nullable.

## 8. `orElseThrow`: bắt buộc có giá trị ở ranh giới thích hợp

Đôi khi không có giá trị là một **lỗi đối với use case cụ thể**. Ví dụ một command yêu cầu ID người dùng tồn tại trước khi xử lý.

Trong Java 8:

```java
import java.util.Optional;

class RequiredValue {
    static String requireName(Optional<String> name) {
        return name.orElseThrow(
            () -> new IllegalArgumentException(
                "Tên người dùng là bắt buộc"
            )
        );
    }
}
```

Lời gọi `orElseThrow(supplier)` chỉ yêu cầu tạo exception **khi Optional rỗng**. Điều này khác với việc dùng `orElse` để luôn khởi tạo một object exception nào đó.

Từ **Java 10**, có thêm `orElseThrow()` **không đối số**:

```java
String value = optional.orElseThrow();
// Nếu rỗng: ném NoSuchElementException.
```

Không nên dùng no-arg `orElseThrow()` trong mã cần tương thích Java 8.

### Exception hay giá trị lỗi?

Hãy phân biệt:

- **Vắng mặt dự kiến**: trả `Optional.empty()`.
- **Caller bắt buộc phải có giá trị**: có thể dùng `orElseThrow` ở ranh giới quyết định.
- **Nhiều kiểu lỗi nghiệp vụ**: có thể cần `Result<T,E>` hoặc sealed/union-style model.
- **Lỗi kỹ thuật I/O**: cần chiến lược exception, retry, timeout hoặc kiểu lỗi ở tầng thích hợp.

`orElseThrow` không tự xác định lỗi nào là đúng về nghiệp vụ; caller phải chọn thông điệp và loại exception theo hợp đồng.

## 9. `ifPresent`: thực hiện một hành động khi có giá trị

`ifPresent(Consumer<? super T> action)` nhận một **callback trả `void`**:

```java
import java.util.Optional;

class PrintIfPresent {
    static void demo() {
        Optional<String> email =
            Optional.of("an@example.test");

        email.ifPresent(System.out::println);
        // In an@example.test.
    }
}
```

Khi rỗng, callback **không chạy**.

```java
Optional<String> absent = Optional.empty();

absent.ifPresent(value -> {
    System.out.println("Không được chạy");
});
```

Điểm quan trọng: `ifPresent` **không trả Optional để hợp thành tiếp**. Nó trả `void`. Thường phù hợp khi mục đích là **thực hiện một hành động ở ranh giới**, như ghi log hoặc cập nhật UI.

Nếu muốn **biến đổi dữ liệu**, nên ưu tiên `map`:

```java
Optional<Integer> length =
    email.map(String::length);
```

thay vì cố lấy kết quả qua một biến mutable ngoài lambda:

```java
// Không khuyến nghị:
// AtomicReference<Integer> result = new AtomicReference<>();
// email.ifPresent(s -> result.set(s.length()));
```

Cách thứ hai tạo trạng thái chia sẻ không cần thiết, khó suy luận và không đem lại lợi ích so với `map`.

## 10. `ifPresentOrElse`: xử lý cả hai nhánh (Java 9+)

Từ **Java 9**, có:

```java
optional.ifPresentOrElse(
    value -> use(value),
    () -> onMissing()
);
```

Một ví dụ độc lập:

```java
import java.util.Optional;

class BothBranches {
    static void demo() {
        Optional<String> email = Optional.empty();

        email.ifPresentOrElse(
            value -> System.out.println("Email: " + value),
            () -> System.out.println("Chưa có email")
        );
    }
}
```

Các callback **chỉ được gọi theo nhánh tương ứng**, không thực thi cả hai:

- Có giá trị: chạy `Consumer<T>` ở tham số thứ nhất.
- Rỗng: chạy `Runnable` ở tham số thứ hai.

Đây là lựa chọn tốt khi cần **hành động** cho cả hai nhánh. Nếu muốn **tạo một giá trị**, `map`/`orElseGet` thường dễ suy luận hơn.

**Cẩn thận:** biểu thức **tạo** hai callback vẫn là đối số của một phương thức Java và được đánh giá khi gọi `ifPresentOrElse`. Việc **thực thi thân callback** mới phụ thuộc nhánh. Tương tự, đừng nhầm việc xây closure với việc chạy nó.

## 11. `map`: biến đổi giá trị nếu có

`map` nhận một hàm chuyển đổi `T -> U` và trả `Optional<U>`:

```java
import java.util.Optional;

class Mapping {
    static void demo() {
        Optional<String> name = Optional.of("Java");

        Optional<Integer> length = name.map(String::length);

        System.out.println(length.orElse(0)); // 4
    }
}
```

Ý nghĩa:

```text
Optional<T> + (T -> U)
        ↓
Optional<U>
```

Nếu Optional rỗng, mapper **không chạy**:

```java
Optional<String> empty = Optional.empty();

Optional<Integer> length = empty.map(text -> {
    System.out.println("Không được chạy");
    return text.length();
});

System.out.println(length.isPresent()); // false
```

### `map` với mapper trả null

Một chi tiết cần nhớ: `Optional.map` tạo kết quả giống cách gọi `ofNullable` trên giá trị mapper trả về. Nếu mapper trả `null`, kết quả là Optional rỗng:

```java
Optional<String> present = Optional.of("abc");

Optional<String> mapped = present.map(s -> null);

System.out.println(mapped.isPresent()); // false
```

Đây là **ngữ nghĩa cụ thể của Java Optional**, không có nghĩa mọi cấu trúc Functor đều tự động coi `null` là “không có”.

### Mapper nên thuần nếu muốn suy luận theo FP

```java
Optional<String> normalized = rawName
    .map(String::trim)
    .map(String::toLowerCase);
```

Với `rawName` là `Optional<String>`, các phép `trim` và `toLowerCase` trả giá trị mới (theo mô hình `String` bất biến) và không cần thay đổi trạng thái bên ngoài.

Với phương thức phụ thuộc locale, quy tắc chuyển chữ thường có thể thay đổi theo ngôn ngữ; trong dữ liệu máy cần chính sách chuẩn hóa rõ, chẳng hạn dùng `Locale.ROOT` khi phù hợp:

```java
import java.util.Locale;

Optional<String> normalized = rawName
    .map(String::trim)
    .map(s -> s.toLowerCase(Locale.ROOT));
```

## 12. `map` khác `flatMap`: tránh `Optional<Optional<T>>`

Giả sử một hàm tìm số điện thoại trả Optional:

```java
import java.util.Optional;

static Optional<String> findPhone(String userId) {
    if ("u-1".equals(userId)) {
        return Optional.of("0900000000");
    }
    return Optional.empty();
}
```

Nếu dùng `map` cho một hàm đã trả Optional:

```java
Optional<String> userId = Optional.of("u-1");

Optional<Optional<String>> nested =
    userId.map(MyClass::findPhone);
```

`MyClass` ở đây là lớp giả định chứa phương thức tĩnh `findPhone`. Kết quả có **hai tầng Optional**.

Tại sao?

```text
map:
  Optional<A> × (A -> B) -> Optional<B>

Nếu B = Optional<C>:
  Optional<Optional<C>>
```

Với `flatMap`, một tầng được “làm phẳng”:

```java
Optional<String> phone =
    userId.flatMap(MyClass::findPhone);
```

Kiểu:

```text
flatMap:
  Optional<A> × (A -> Optional<B>) -> Optional<B>
```

### Luồng xử lý của `flatMap`

```mermaid
flowchart TD
    A["Optional<UserId>"] --> B{"Có UserId?"}
    B -->|Không| C["Optional.empty"]
    B -->|Có| D["findPhone(id)"]
    D --> E["Optional<Phone>"]
    C --> F["Kết quả Optional<Phone>"]
    E --> F
```

**Quy tắc đơn giản:**

- Dùng **`map`** khi mapper trả **giá trị thường `B`**.
- Dùng **`flatMap`** khi mapper trả **`Optional<B>`**.

### `flatMap` và null

Khác `map`, `flatMap` mong mapper trả **một đối tượng Optional không null**. Nếu mapper được chạy rồi trả `null`, `flatMap` ném `NullPointerException`; không chuyển một Optional null thành `empty`.

```java
Optional<String> x = Optional.of("hello");

// Ném NullPointerException:
// x.flatMap(s -> null);
```

Nếu API cũ trả giá trị nullable, hãy chuyển đổi tại ranh giới:

```java
Optional<String> result = x.flatMap(
    s -> Optional.ofNullable(legacyLookup(s))
);
```

Trong đó `legacyLookup(s)` là phương thức giả định trả `String` hoặc `null`, và quy ước `null` thực sự có nghĩa “không có”.

## 13. Hợp thành nhiều bước có thể vắng mặt

Giả sử cần lấy tên miền email từ một người dùng, trong đó user có thể không tồn tại, email có thể chưa khai báo và chuỗi email có thể không đúng định dạng tối thiểu.

Ta tạo kiểu dữ liệu đơn giản (Java 8):

```java
import java.util.Optional;

final class User {
    private final String id;
    private final String email; // Dữ liệu cũ có thể null.

    User(String id, String email) {
        this.id = id;
        this.email = email;
    }

    String id() {
        return id;
    }

    Optional<String> email() {
        return Optional.ofNullable(email);
    }
}
```

Một repository minh họa:

```java
import java.util.Map;
import java.util.Optional;

final class UserRepository {
    private final Map<String, User> users;

    UserRepository(Map<String, User> users) {
        this.users = users;
    }

    Optional<User> findById(String id) {
        return Optional.ofNullable(users.get(id));
    }
}
```

Một hàm chuyển email thành tên miền, trả Optional vì phép phân tích có thể không có kết quả:

```java
import java.util.Optional;

static Optional<String> domainOf(String email) {
    int at = email.indexOf('@');

    if (at <= 0 || at == email.length() - 1) {
        return Optional.empty();
    }

    return Optional.of(email.substring(at + 1));
}
```

Đây chỉ là **kiểm tra tối thiểu phục vụ ví dụ**, không phải trình phân tích hoặc bộ xác thực địa chỉ email đầy đủ theo tiêu chuẩn.

Chuỗi hợp thành:

```java
Optional<String> domain = repository.findById("u-1")
    .flatMap(User::email)
    .flatMap(MyClass::domainOf)
    .map(s -> s.toLowerCase(java.util.Locale.ROOT));
```

`repository` là `UserRepository` đã khởi tạo; `MyClass` là lớp giả định chứa phương thức `domainOf`. Nếu không có user, thiếu email hoặc `domainOf` trả empty, các bước tiếp theo **không chạy**.

Đọc luồng:

```text
findById(id)              : Optional<User>
flatMap(User::email)      : Optional<String>
flatMap(domainOf)         : Optional<String>
map(normalize)            : Optional<String>
```

Đây là giá trị của **Monad/flatMap** trong thực hành: nối các phép tính phụ thuộc dữ liệu mà một bước có thể ngừng luồng tính vì **thiếu giá trị**.

**Giới hạn:** kiểu kết quả cuối chỉ nói có/không có domain. Nó **không phân biệt** không tìm thấy user, user thiếu email hay email sai định dạng. Nếu các lý do đó cần được hiển thị/ghi nhận riêng, hãy dùng một mô hình lỗi phong phú hơn.

## 14. `filter`: giữ hoặc bỏ một giá trị theo điều kiện

`Optional.filter(Predicate<? super T> predicate)` kiểm tra giá trị nếu có. Nếu predicate trả `true`, giữ nguyên Optional; nếu `false`, trả empty.

```java
import java.util.Optional;

class Filtering {
    static void demo() {
        Optional<Integer> quantity = Optional.of(5);

        Optional<Integer> valid =
            quantity.filter(n -> n >= 1 && n <= 10);

        System.out.println(valid.orElse(-1)); // 5

        Optional<Integer> invalid =
            quantity.filter(n -> n > 10);

        System.out.println(invalid.isPresent()); // false
    }
}
```

`filter` không chạy predicate nếu Optional đã rỗng.

```java
Optional<String> empty = Optional.empty();

Optional<String> stillEmpty = empty.filter(s -> {
    System.out.println("Không chạy");
    return s.length() >= 3;
});
```

### Xếp thứ tự điều kiện an toàn

Vì Optional có giá trị sẽ **không chứa null** ở bên trong, các phương thức như `String::length` không gặp null do chính Optional cung cấp. Nhưng **giá trị có thể rỗng**, không hợp lệ hay có trường con null.

```java
Optional<String> nonBlank = raw
    .map(String::trim)
    .filter(s -> !s.isEmpty());
```

Ở đây `raw` là Optional chuỗi đã có. Nếu chuỗi chỉ chứa khoảng trắng, kết quả sau trim trở thành `""`, rồi filter loại bỏ.

**Quan trọng:** `filter` chuyển “không thỏa điều kiện” thành **không có giá trị**. Nếu cần trả thông báo “số lượng vượt hạn mức” hay “email sai định dạng”, dùng `filter` một mình sẽ **làm mất nguyên nhân**. Hãy cân nhắc `Result`, `Either` hoặc kiểu lỗi domain.

## 15. `or`: thay bằng một Optional dự phòng (Java 9+)

Từ Java 9, `Optional.or(Supplier<? extends Optional<? extends T>>)` (hình thức khái niệm) cho phép **giữ kết quả dạng Optional**, nhưng dùng nguồn khác nếu rỗng.

```java
import java.util.Optional;

class OptionalAlternative {
    static Optional<String> fromPrimary() {
        return Optional.empty();
    }

    static Optional<String> fromBackup() {
        System.out.println("Đọc nguồn dự phòng");
        return Optional.of("backup");
    }

    static void demo() {
        Optional<String> value = fromPrimary()
            .or(OptionalAlternative::fromBackup);

        System.out.println(value.orElse("N/A")); // backup
    }
}
```

Nếu `fromPrimary()` đã có giá trị, supplier `fromBackup` **không được gọi**.

Phân biệt ba phương thức:

| Phương thức | Đầu vào dự phòng | Kiểu kết quả | Khi dùng |
| --- | --- | --- | --- |
| `orElse(T)` | `T` đã tính | `T` | Giá trị dự phòng đơn giản |
| `orElseGet(Supplier<T>)` | Hàm tạo `T` | `T` | Tính dự phòng khi cần |
| `or(Supplier<Optional<T>>)` Java 9+ | Hàm tạo Optional | `Optional<T>` | Đổi sang nguồn có thể vẫn thiếu |

Ví dụ `or` diễn đạt **fallback chain** tốt khi cả nguồn chính và nguồn dự phòng đều có thể không có:

```java
Optional<String> selected = readCache()
    .or(() -> readLocalDatabase())
    .or(() -> readRemoteService());
```

Trong snippet này, `readCache`, `readLocalDatabase`, `readRemoteService` là các hàm giả định trả `Optional<String>` theo hợp đồng không-null. Nếu chúng gọi I/O, pipeline này **không thuần**; `or` chỉ giúp điều phối **đánh giá nguồn dự phòng khi cần**.

Nếu supplier của `or` được chạy rồi trả `null` thay vì `Optional`, Java sẽ ném `NullPointerException`. Đừng trả `null` để thay cho `Optional.empty()`.

## 16. `Optional.stream()`: kết nối với Stream (Java 9+)

Từ Java 9, `Optional<T>.stream()` tạo một Stream có **0 hoặc 1 phần tử**:

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<String> a = Optional.of("Java");
Optional<String> b = Optional.empty();

System.out.println(a.stream().count()); // 1
System.out.println(b.stream().count()); // 0
```

Rất hữu ích khi một nguồn có **nhiều Optional** và ta chỉ muốn các giá trị hiện diện:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

class StreamOfOptionals {
    static void demo() {
        List<Optional<String>> values = Arrays.asList(
            Optional.of("A"),
            Optional.empty(),
            Optional.of("B")
        );

        List<String> present = values.stream()
            .flatMap(Optional::stream)
            .collect(Collectors.toList());

        System.out.println(present); // [A, B]
    }
}
```

Giải thích:

```text
List<Optional<String>>
  -> stream các Optional
  -> mỗi Optional thành Stream<String> 0 hoặc 1 phần tử
  -> flatMap nối các stream nhỏ
  -> List<String>
```

Trong **Java 8**, chưa có `Optional.stream()`. Một cách khác:

```java
import java.util.Collections;
import java.util.stream.Collectors;

List<String> present = values.stream()
    .flatMap(opt -> opt
        .map(Collections::singletonList)
        .orElseGet(Collections::emptyList)
        .stream()
    )
    .collect(Collectors.toList());
```

Đây là ví dụ dùng collection trung gian để minh họa; tùy bài toán, có thể dùng:

```java
List<String> present = values.stream()
    .filter(Optional::isPresent)
    .map(Optional::get)
    .collect(Collectors.toList());
```

Cách thứ hai an toàn **trong pipeline cụ thể** vì đã lọc các Optional có giá trị trước khi gọi `get`, nhưng dễ bị dùng sai khi tách hoặc đổi thứ tự các bước. Với Java 9+, `flatMap(Optional::stream)` thường biểu đạt ý định rõ ràng hơn.

**Khác biệt cần nhớ:** `Optional.stream()` không tạo `Stream<Optional<T>>`; nó tạo `Stream<T>` có tối đa một phần tử.

## 17. `OptionalInt`, `OptionalLong`, `OptionalDouble`

Generic Java thông thường dùng **reference types**, nên `Optional<Integer>` có thể kéo theo boxing/unboxing cho giá trị `int`.

JDK cung cấp ba biến thể cho kiểu nguyên thủy:

```java
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.OptionalDouble;

class PrimitiveOptionals {
    static void demo() {
        OptionalInt age = OptionalInt.of(21);
        OptionalLong count = OptionalLong.empty();
        OptionalDouble score = OptionalDouble.of(9.5);

        System.out.println(age.getAsInt()); // 21
        System.out.println(count.orElse(0L)); // 0
        System.out.println(score.orElse(0.0)); // 9.5
    }
}
```

Những kiểu này tránh phải dùng trực tiếp `Optional<Integer>` cho một số tình huống xử lý primitive.

| Kiểu | Giá trị chứa | Phương thức đọc khi có | Ví dụ |
| --- | --- | --- | --- |
| `OptionalInt` | `int` | `getAsInt()` | Kết quả `IntStream.max()` |
| `OptionalLong` | `long` | `getAsLong()` | Kết quả `LongStream.findFirst()` |
| `OptionalDouble` | `double` | `getAsDouble()` | Kết quả `DoubleStream.average()` |

Ví dụ với Stream:

```java
import java.util.Arrays;
import java.util.OptionalInt;

class MaxScore {
    static void demo() {
        OptionalInt max = Arrays.stream(new int[] {4, 7, 3})
            .max();

        System.out.println(max.orElse(-1)); // 7
    }
}
```

Nếu mảng rỗng, `max()` trả `OptionalInt.empty()`. Không cần chọn một **giá trị đặc biệt** như `-1` ngay trong thuật toán tìm cực đại; caller mới quyết định chính sách khi vắng mặt.

### Giới hạn của các biến thể primitive

`OptionalInt`, `OptionalLong`, `OptionalDouble` **không cung cấp đầy đủ bộ API `map`/`flatMap` generic giống `Optional<T>`**. Khi cần các phép biến đổi phức tạp hoặc kết quả có kiểu tham chiếu khác, ta có thể:

- Dùng `IntStream`, `LongStream`, `DoubleStream` phù hợp.
- Chuyển sang Optional boxed với ý thức về chi phí.
- Viết một bước xử lý tường minh.

Không kết luận rằng `OptionalInt` **luôn nhanh hơn** trong mọi workload; việc cấp phát, boxing, JIT và escape analysis làm hiệu năng thực tế phụ thuộc ngữ cảnh. Chỉ tối ưu khi đo được bottleneck.

## 18. `Optional` khác `List`: không có và có nhiều là hai mô hình

Về mặt tập dữ liệu, `Optional<T>` mô tả **0 hoặc 1 giá trị**, còn `List<T>` mô tả **0, 1 hoặc nhiều giá trị**, có thứ tự và có thể trùng.

```text
Optional<User> : tìm tối đa một User
List<User>     : tìm một danh sách User
```

Ví dụ:

```java
Optional<User> findById(String id);
List<User> findAllByRole(String role);
```

Hai chữ ký trên là ví dụ API, không phải code triển khai.

### Vì sao `Optional<List<T>>` thường cần xem lại?

Giả sử hàm tìm nhiều đơn hàng của người dùng. Nếu **không có đơn hàng** là kết quả bình thường, có thể trả:

```java
List<Order> orders = findOrdersByUser(userId);
```

và dùng `Collections.emptyList()` cho kết quả rỗng.

Nếu trả `Optional<List<Order>>`, ta có thể tạo **hai trạng thái rỗng**:

```text
Optional.empty()
Optional.of(emptyList())
```

Đôi khi hai trạng thái **có ý nghĩa thật** — ví dụ “không thực hiện truy vấn” khác “đã truy vấn và không có kết quả”. Nhưng nếu nghiệp vụ không phân biệt, wrapper Optional làm API khó sử dụng hơn.

**Quy tắc lựa chọn:** dùng **collection rỗng** cho “truy vấn hợp lệ có 0 kết quả”, và dùng Optional bên ngoài collection chỉ khi “không có chính collection ấy” có ngữ nghĩa độc lập cần biểu diễn.

## 19. `Optional` khác `Result`: thiếu giá trị không cho biết lỗi gì

Đây là giới hạn quan trọng nhất của `Optional`.

Giả sử tìm đơn hàng theo ID có các khả năng:

1. Tìm thấy đơn.
2. Không tìm thấy.
3. Không có quyền truy cập.
4. Dịch vụ lưu trữ không khả dụng.
5. Tham số ID sai định dạng.

`Optional<Order>` chỉ diễn đạt được **tìm thấy / không có**, không chứa thông tin về những loại thất bại còn lại.

Trong các hệ kiểu có *sum type*, có thể mô hình hóa:

```text
Result<Order, LookupError>
  = Ok(Order)
  | Err(NotFound)
  | Err(Forbidden)
  | Err(DatabaseUnavailable)
  | Err(InvalidId)
```

Trong Java 8, có thể mô phỏng bằng interface và các lớp kết quả riêng:

```java
interface LookupResult<T> {}

final class Found<T> implements LookupResult<T> {
    final T value;

    Found(T value) {
        this.value = value;
    }
}

final class NotFound<T> implements LookupResult<T> {}

final class Forbidden<T> implements LookupResult<T> {}
```

Đây mới là **một phần** của mô hình lỗi, chưa có đầy đủ constructor, validation hay các loại lỗi kỹ thuật. Nó minh họa rằng `Optional` không thể tự phân biệt `NotFound` với `Forbidden`.

### Đừng nuốt lỗi kỹ thuật thành empty

Một anti-pattern nguy hiểm:

```java
Optional<User> findUser(String id) {
    try {
        return Optional.ofNullable(database.find(id));
    } catch (Exception ex) {
        return Optional.empty(); // Che mọi lỗi DB thành "không thấy".
    }
}
```

Trong snippet minh họa, `database` là phụ thuộc giả định.

Khi DB ngừng hoạt động, client tưởng rằng user **không tồn tại**. Điều này có thể gây quyết định nghiệp vụ sai, ví dụ tạo lại user trùng hoặc phủ nhận quyền của người dùng.

Hướng tốt hơn:

- Chỉ trả `Optional.empty()` khi **thực sự không tìm thấy theo hợp đồng**.
- Để lỗi ngoài dự kiến đi qua cơ chế exception có kiểm soát, hoặc trả một kiểu lỗi **có nhãn**.
- Chỉ chuyển lỗi thành “không có” khi đó là **chính sách được xác nhận**, không phải cách tránh viết xử lý lỗi.

## 20. `Optional` không có nghĩa là dữ liệu hợp lệ

`Optional.of(value)` chỉ nói **value khác null**; nó không kiểm tra tuổi, tiền, định dạng email hoặc tồn kho.

```java
Optional<Integer> quantity = Optional.of(-7);
```

Đây là Optional **có giá trị**, dù số lượng âm có thể sai quy tắc nghiệp vụ.

Ta có thể dùng:

```java
Optional<Integer> valid = quantity
    .filter(n -> n >= 1 && n <= 10);
```

Nhưng nếu kết quả rỗng, không biết do `quantity` vốn absent hay do bị loại bởi `filter`. Với dữ liệu đầu vào cần thông báo chính xác, nên dùng một hàm **validation trả lỗi có cấu trúc**.

Ví dụ:

```java
enum QuantityError {
    MISSING,
    NOT_POSITIVE,
    EXCEEDS_LIMIT
}
```

Có thể kết hợp `Optional` ở **ranh giới đọc giá trị có thể thiếu** với kiểu lỗi khác cho **bước kiểm tra quy tắc**. Điều này đúng tinh thần FP: mỗi abstraction chỉ mang **đúng loại thông tin** mà nó được thiết kế để biểu diễn.

### `Optional.empty` không phải Boolean `false`

Với `Optional<Boolean>`:

```java
Optional<Boolean> granted = Optional.of(false);
Optional<Boolean> unknown = Optional.empty();
```

Ba trạng thái `true`, `false`, `empty` có thể khác nhau. Không được tự hiểu `empty` luôn tương đương `false` nếu chính sách quyền yêu cầu phân biệt **bị từ chối** với **chưa biết**.

Nếu trạng thái “chưa biết” có ý nghĩa nghiệp vụ lớn, một kiểu riêng như `GRANTED`, `DENIED`, `UNKNOWN` có thể rõ hơn và tránh nhầm với cách xử lý fallback.

## 21. Field, constructor parameter, DTO và API: có nên dùng `Optional` ở mọi nơi?

`Optional` được thiết kế chủ yếu cho **kiểu trả về** của phương thức trong trường hợp không có kết quả là hợp lệ, không phải để **bọc mọi thứ có thể null**.

### Dùng tốt ở ranh giới trả về

```java
interface UserDirectory {
    Optional<User> findById(String id);
}
```

Người gọi thấy khả năng không tìm thấy ngay trong chữ ký.

### Cân nhắc khi dùng trong field

```java
final class UserProfile {
    private final Optional<String> nickname;

    UserProfile(Optional<String> nickname) {
        this.nickname = nickname;
    }
}
```

Mẫu này **có thể viết và chạy**, nhưng đặt câu hỏi:

- Field này có thật sự cần là `Optional` hay nên mô hình hóa bằng **kiểu domain** có invariant rõ?
- Cả `nickname == null` và `Optional.empty()` có thể tồn tại nếu constructor không kiểm soát đầu vào.
- Framework persistence/serialization có hiểu `Optional` không?
- Có cần tương thích với thư viện JavaBeans/JPA/JSON và quy ước của dự án không?
- Việc bọc Optional ở mọi field có tăng boilerplate mà không thêm ý nghĩa không?

Ví dụ, với JPA và JSON serialization, hỗ trợ Optional **phụ thuộc framework, phiên bản và module chuyển đổi**; không nên tự cho rằng nó được lưu hay phát ra đúng theo hợp đồng mong muốn.

### Tham số phương thức dạng Optional cũng cần cân nhắc

```java
void sendEmail(Optional<String> subject) { ... }
```

Ở call site, caller phải viết `Optional.of(...)` hoặc `Optional.empty()`; đồng thời API phải quyết định nếu caller lại truyền **tham chiếu Optional null**. Đôi khi một overload, một object yêu cầu có kiểu hoặc hai phương thức có tên rõ ràng sẽ dễ dùng hơn.

**Không có luật “cấm mọi Optional field/parameter”.** Điều quan trọng là dùng khi nó **tăng tính rõ ràng của trạng thái**, không đẩy việc bọc/giải bọc vô nghĩa qua nhiều lớp.

## 22. Identity và equality: `Optional` là value-based class

`Optional` là một **value-based class** theo tài liệu JDK. Chúng ta nên dùng nó theo **giá trị** chứ không theo **danh tính tham chiếu**.

Không nên:

```java
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();

// Không dựa vào:
// a == b
```

Hai Optional rỗng được coi là tương đương theo giá trị, nhưng không nên giả định Java cam kết trả về **cùng một object singleton** trong mọi tình huống.

Dùng `equals` khi cần so sánh nội dung:

```java
Optional<String> a = Optional.of("FP");
Optional<String> b = Optional.of("FP");

System.out.println(a.equals(b)); // true

Optional<String> x = Optional.empty();
Optional<String> y = Optional.empty();

System.out.println(x.equals(y)); // true
```

### Tránh đồng bộ hóa theo Optional

Các thao tác nhạy cảm với identity như `==`, `System.identityHashCode` hoặc dùng đối tượng Optional làm **monitor để `synchronized`** không phù hợp với ý tưởng value-based. Tài liệu JDK cảnh báo rằng identity-sensitive operations với value-based class có thể cho hành vi khó lường; một số hình thức có thể được compiler cảnh báo.

```java
// Không dùng Optional làm khóa đồng bộ:
// synchronized (optional) { ... }
```

Nếu cần khóa, dùng một **đối tượng khóa được quản lý rõ ràng**, không dựa trên đối tượng giá trị để đại diện trạng thái thiếu/có.

### `Optional` không phải một kiểu serialize mặc định

`java.util.Optional` **không triển khai `Serializable`** như một hợp đồng chung mà ứng dụng nên mặc định dựa vào. Một object chứa field Optional không nên được xem là có thể serialize bằng Java serialization hoặc JSON chỉ vì các field khác có thể serialize. Cần chọn mô hình DTO và cơ chế chuyển đổi phù hợp.

## 23. Optional và trạng thái mutable: wrapper không đóng băng object

`Optional` không tự sửa dữ liệu nguồn, nhưng **giá trị bên trong có thể mutable**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

class MutableContents {
    static void demo() {
        List<String> names = new ArrayList<>();
        names.add("A");

        Optional<List<String>> optional =
            Optional.of(names);

        names.add("B");

        System.out.println(optional.get()); // [A, B]
    }
}
```

`Optional` chứa **tham chiếu tới cùng List**, không phải bản sao.

Điều đó ảnh hưởng đến tư duy hàm thuần: nếu caller dùng `optional.map(List::size)` ở hai thời điểm khác nhau nhưng list đã thay đổi, kết quả có thể khác dù tham chiếu Optional là cùng một giá trị.

### Khi cần snapshot

Có thể chủ động chụp bản sao cấu trúc dữ liệu trước khi bọc:

```java
List<String> snapshot =
    java.util.Collections.unmodifiableList(
        new ArrayList<>(names)
    );

Optional<List<String>> stable =
    Optional.of(snapshot);
```

Nhưng ngay cả một unmodifiable list cũng có thể giữ các phần tử object **mutable**. Để bất biến sâu, cần mô hình hóa/copy những phần tử thích hợp.

**Optional là kiểu diễn đạt vắng mặt, không phải kiểu bảo đảm bất biến sâu hay thread safety.**

## 24. `Optional` và phép toán hàm: liên hệ Functor, Monad

Trong FP, một **Functor** hỗ trợ ánh xạ một hàm `A -> B` lên giá trị trong ngữ cảnh `F<A>` để nhận `F<B>`. Với Optional:

```text
map : Optional<A> × (A -> B) -> Optional<B>
```

Ví dụ:

```java
Optional<Integer> value = Optional.of(5);

Optional<Integer> squared =
    value.map(n -> n * n);
```

Với kiểu hàm `A -> Optional<B>`, phép `flatMap` cho phép nối bước phụ thuộc giá trị:

```text
flatMap :
    Optional<A> × (A -> Optional<B>)
    -> Optional<B>
```

Dạng này gần với thao tác **bind** của Monad. Nó tránh `Optional<Optional<B>>`, và một `empty` ở bất kỳ bước nào **lan truyền** tới kết quả cuối mà không cần nhánh `if` lặp lại.

### Các luật ở mức ý tưởng

Với những hàm thuần, có kết quả hợp lệ và không phá ràng buộc null của Optional, ta mong những tính chất như:

**Identity cho map:**

\[
map(id, optional) \simeq optional
\]

**Left identity cho flatMap:**

\[
flatMap(Optional.of(a), f)\simeq f(a)
\]

**Right identity:**

\[
flatMap(optional, Optional::of)\simeq optional
\]

với các đầu vào **có giá trị không null** và các điều kiện hợp đồng phù hợp.

Dấu `≃` ở đây nói về **tương đương giá trị/quan sát thích hợp**, không đòi phải cùng object `==`.

### Giới hạn thực tế của `map` khi callback trả `null`

Java Optional có quy tắc **`map` biến kết quả null thành empty**. Điều đó có thể khiến một số phép viết lại theo luật Functor truyền thống **không tương đương** nếu ta cho phép hàm trong phép hợp thành trả hoặc nhận null tùy ý.

Ví dụ:

```java
import java.util.Optional;
import java.util.function.Function;

class NullAndComposition {
    static void demo() {
        Function<String, String> f = s -> null;
        Function<String, String> g =
            s -> s == null ? "fallback" : s;

        Optional<String> left = Optional.of("A")
            .map(f)
            .map(g);

        Optional<String> right = Optional.of("A")
            .map(f.andThen(g));

        System.out.println(left);  // Optional.empty
        System.out.println(right); // Optional[fallback]
    }
}
```

Tại sao?

- `map(f)` thấy `null` rồi **chuyển thành empty**, nên `g` không chạy.
- `f.andThen(g)` là một **hàm Java thông thường**: `g` vẫn nhận `null` từ `f` và trả `"fallback"`, sau đó Optional mới bọc kết quả.

Vì vậy khi áp dụng luật hàm trừu tượng với Java Optional, phải **nêu miền và giả định về callback**: ưu tiên các hàm thuần không trả null và không yêu cầu đầu vào null. Không thể chỉ nhìn chữ ký generic rồi kết luận mọi luật đều đúng trên tất cả callback Java.

### Type class/HKT không phải bắt buộc để dùng Optional

Java không có higher-kinded type native để viết một `Monad<F>` chung với `F<A>` theo cách của Haskell. Nhưng `Optional` đã có **`map`/`flatMap` cụ thể**, đủ cho đa số bài toán xử lý giá trị có thể vắng mặt. Không cần dựng một lớp `Kind<F,A>` chỉ để gọi một chuỗi `Optional.map()` đơn giản.

## 25. Optional và bất đồng bộ: đừng nhầm “không có” với “chưa xong”

`Optional<T>` cho biết **một kết quả có thể vắng mặt tại thời điểm ta đã có Optional**. Nó **không** mô tả tác vụ đang chạy hoặc callback phải chờ hoàn thành.

Trong Java, có thể kết hợp với `CompletableFuture`:

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> future =
    CompletableFuture.completedFuture(Optional.empty());
```

Đọc kiểu:

```text
CompletableFuture<Optional<T>>
    = công việc bất đồng bộ sẽ hoàn thành
      với kết quả có/không có T.
```

Khác với:

```java
Optional<CompletableFuture<String>> maybeFuture =
    Optional.empty();
```

Đọc kiểu:

```text
Optional<CompletableFuture<T>>
    = có hoặc không có một đối tượng công việc
      bất đồng bộ để chờ.
```

Hai kiểu nói về **hai loại sự vắng mặt ở hai tầng khác nhau**. Không thể đổi thứ tự wrapper tùy tiện mà giữ nguyên ý nghĩa.

### Ngoại lệ của Future không thành Optional.empty

Nếu `CompletableFuture` hoàn thành thất bại, `Optional` ở bên trong **không được tạo ra như một kết quả thành công**. Cần xử lý thất bại tại tầng future bằng chiến lược exception/result riêng.

**Liên hệ với tác dụng phụ:** `Optional.map` chạy đồng bộ khi được gọi trên một Optional có giá trị. Nó không tự tạo cơ chế retry, concurrency, timeout, transaction hoặc lập lịch tác vụ.

## 26. `Optional` với `Map.get`: vắng khóa và giá trị null có thể bị nhập làm một

Một tình huống tinh vi:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

class MapLookup {
    static void demo() {
        Map<String, String> map = new HashMap<>();
        map.put("present-null", null);

        Optional<String> a =
            Optional.ofNullable(map.get("missing"));

        Optional<String> b =
            Optional.ofNullable(map.get("present-null"));

        System.out.println(a.isPresent()); // false
        System.out.println(b.isPresent()); // false
    }
}
```

`Map.get(key)` trả `null` khi:

- Không có ánh xạ cho khóa.
- Có ánh xạ nhưng giá trị được lưu là `null` (với map cho phép null).

`Optional.ofNullable` **không phân biệt hai trường hợp đó**. Nếu nghiệp vụ cần phân biệt:

```java
boolean keyExists = map.containsKey("present-null");
String value = map.get("present-null");
```

Khi đó nên xây **kiểu kết quả phù hợp** biểu diễn `KeyMissing` và `KeyPresent(null)` nếu thực sự cần hai trạng thái ấy.

**Không nên dùng Optional như chiếc hộp “có chứa `null`”**. Theo hợp đồng chuẩn, Optional có giá trị nghĩa là bên trong có một tham chiếu **khác null**.

## 27. Thời gian chạy và chi phí: `Optional` không tự bảo đảm nhanh

Một `Optional<T>` có thể được tạo thành một wrapper object ở runtime, dù JIT có thể tối ưu bớt cấp phát trong nhiều tình huống. Đối với phép tính giá trị lớn, sự rõ ràng của API thường đáng giá hơn một phép kiểm tra `null` thủ công ngắn.

Tuy nhiên:

- Tạo hàng triệu Optional trong một vòng lặp đường đi nóng có thể tạo chi phí nếu tối ưu runtime không loại bỏ được.
- `Optional<Integer>` có thể kéo theo boxing khi xử lý `int`.
- Chuỗi `map`, `flatMap` với nhiều lambda có thể khiến quá trình debug phức tạp hơn nếu quá sâu.
- `OptionalInt`/`OptionalLong`/`OptionalDouble` là lựa chọn cần cân nhắc cho primitive.
- `orElse(expensive())` có thể làm phí tài nguyên vì **fallback được tính sớm**.
- `Optional` không phải bộ đệm/memoization, không giữ kết quả I/O cho những lần gọi khác.

Không có kết luận “Optional luôn chậm” hoặc “Optional nhanh hơn null” đúng cho mọi chương trình. Nếu hiệu năng là ràng buộc, hãy **đo workload thực tế** bằng công cụ benchmark phù hợp và kiểm tra allocation/profiling thay vì suy đoán từ số wrapper.

### Không dùng Optional để che một tập dữ liệu lớn

Một `Optional<List<T>>` có thể chứa danh sách lớn, nhưng bản thân Optional không giúp dữ liệu đó lazy hoặc giảm bộ nhớ. Ngữ nghĩa “không có danh sách” cũng nên được đặt câu hỏi như phần trước.

## 28. Ví dụ xuyên suốt: tra cứu người dùng và dựng tên hiển thị

Ta xây một ví dụ Java 8 tự chứa: tìm người dùng từ một kho dữ liệu trong bộ nhớ. Nếu tìm thấy, dùng tên hiển thị đã chuẩn hóa, nếu tên không có hoặc chỉ chứa khoảng trắng thì dùng fallback **chỉ khi cần**.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class Account {
    private final String id;
    private final String displayName;

    Account(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    String id() {
        return id;
    }

    Optional<String> displayName() {
        return Optional.ofNullable(displayName);
    }
}

final class AccountDirectory {
    private final Map<String, Account> accounts;

    AccountDirectory(Map<String, Account> accounts) {
        this.accounts = new HashMap<>(accounts);
    }

    Optional<Account> findById(String id) {
        return Optional.ofNullable(accounts.get(id));
    }
}

public final class OptionalDemo {
    static String fallbackName(String id) {
        return "Khách-" + id;
    }

    static String display(
        AccountDirectory directory,
        String id
    ) {
        return directory.findById(id)
            .flatMap(Account::displayName)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .orElseGet(() -> fallbackName(id));
    }

    public static void main(String[] args) {
        Map<String, Account> data = new HashMap<>();
        data.put("u1", new Account("u1", "  An  "));
        data.put("u2", new Account("u2", "  "));

        AccountDirectory directory =
            new AccountDirectory(data);

        System.out.println(display(directory, "u1"));
        // An

        System.out.println(display(directory, "u2"));
        // Khách-u2

        System.out.println(display(directory, "u3"));
        // Khách-u3
    }
}
```

Phân tích:

1. `findById` trả `Optional<Account>` vì không phải ID nào cũng có tài khoản.
2. `flatMap(Account::displayName)` lấy `Optional<String>` **không tạo Optional lồng**.
3. `map(String::trim)` chuẩn hóa tên **nếu tên có tồn tại**.
4. `filter(s -> !s.isEmpty())` coi tên trống sau trim là không sử dụng được.
5. `orElseGet` chỉ tạo tên dự phòng khi thiếu tài khoản hoặc tên không hợp lệ theo quy tắc ví dụ.

Sơ đồ:

```mermaid
flowchart TD
    A["findById(id)"] --> B{"Có Account?"}
    B -->|Không| F["fallbackName(id)"]
    B -->|Có| C["Account.displayName()"]
    C --> D{"Có String?"}
    D -->|Không| F
    D -->|Có| E["trim và kiểm tra không rỗng"]
    E -->|Rỗng| F
    E -->|Hợp lệ| G["Dùng tên chuẩn hóa"]
    F --> H["Tên hiển thị"]
    G --> H
```

**Giới hạn của mô hình mẫu:**

- `AccountDirectory` dùng bản sao cấu trúc của `Map` khi dựng, nhưng các `Account` bên trong là những tham chiếu; ví dụ sử dụng class immutable để giảm rủi ro.
- Đây chỉ là **tra cứu trong bộ nhớ**, không có lỗi mạng/DB, quyền truy cập hoặc đồng bộ dữ liệu.
- Một hệ thống thật phải xử lý dữ liệu đầu vào `id` theo hợp đồng, trạng thái DB, quyền xem hồ sơ, logging và lỗi kỹ thuật ở ranh giới thích hợp.
- `fallbackName` ở ví dụ là thuần vì chỉ phụ thuộc `id`; nếu gọi HTTP để lấy tên dự phòng, việc thực hiện có thể có tác dụng phụ.

## 29. Những lỗi thiết kế thường gặp

| Cách hiểu hoặc cách viết | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `Optional.of(nullableValue)` | Ném `NullPointerException` nếu null | Dùng `ofNullable` **nếu null nghĩa là vắng mặt** |
| `return null` từ hàm trả Optional | Vi phạm hợp đồng hai trạng thái | Trả `Optional.empty()` |
| `optional.get()` không kiểm tra | Có thể ném `NoSuchElementException` | `orElse`, `orElseGet`, `orElseThrow`, `map` |
| `isPresent()` rồi `get()` ở mọi nơi | Quay lại phong cách null-check | Ưu tiên tổ hợp khi rõ nghĩa |
| `orElse(expensive())` | Tính fallback dù không dùng | `orElseGet(() -> expensive())` |
| `map(x -> findOptional(x))` | Tạo `Optional<Optional<T>>` | Dùng `flatMap` |
| `flatMap(x -> null)` | Ném `NullPointerException` | Mapper phải trả Optional không null |
| `filter` để biểu diễn mọi lỗi | Mất lý do bị từ chối | `Result`/kiểu lỗi |
| Bao mọi exception thành `empty` | Che lỗi DB/I/O hoặc lỗi lập trình | Phân biệt không tìm thấy và lỗi |
| `Optional<List<T>>` khi list rỗng đã đủ nghĩa | Hai cách biểu diễn không có dữ liệu | Trả list rỗng nếu phù hợp |
| Dùng Optional trong mọi DTO/field | Có thể gây phiền cho serialization/persistence | Xét hợp đồng API/framework |
| So sánh `Optional` bằng `==` | Phụ thuộc identity không được cam kết | So sánh theo `equals` |
| Coi Optional là immutable sâu | Giá trị bên trong có thể mutable | Bất biến/defensive copy |
| Coi Optional là kết quả async | Không có trạng thái tiến trình | Dùng `CompletableFuture`, `Task` hoặc abstraction tương ứng |
| Coi `Optional.empty` giống `false` | Mất phân biệt thiếu/không được phép | Dùng kiểu domain khi cần |
| Coi `Optional.ofNullable` là validation | Không kiểm tra dữ liệu nghiệp vụ | Tách validation |

### Một anti-pattern trong code xử lý quyền

```java
Optional<Boolean> allowed = checkPermission(user);

boolean granted = allowed.orElse(false);
```

Đây có thể là một chính sách **fail closed** thích hợp trong một số trường hợp; nhưng nó cũng **gộp “không xác minh được quyền” với “đã xác minh và từ chối”**. Nếu phải ghi audit hoặc thông báo rõ tình trạng lỗi hạ tầng, cần phân biệt các trường hợp trước khi quyết định phản hồi.

Không có một lời giải chung; điều quan trọng là **chính sách được nêu tường minh**, không vô tình phát sinh từ một default.

## 30. Bài tập và lời giải mẫu

### Bài 1. Tạo Optional đúng cách

Cho:

```java
String raw = null;
```

Hãy tạo Optional mà không ném ngoại lệ, rồi xác định `isPresent()`.

**Đáp án:**

```java
Optional<String> value = Optional.ofNullable(raw);
System.out.println(value.isPresent()); // false
```

`Optional.of(raw)` sẽ ném `NullPointerException`.

### Bài 2. Vì sao `get()` không an toàn?

```java
Optional<Integer> value = Optional.empty();
int n = value.get();
```

**Đáp án:** Dòng `get()` ném `NoSuchElementException`. Cần chọn chính sách, ví dụ `orElse(0)` nếu `0` là default hợp lệ, hoặc `orElseThrow` nếu thiếu là lỗi.

### Bài 3. `orElse` có gọi fallback không?

```java
Optional<String> value = Optional.of("ready");
String text = value.orElse(expensive());
```

Giả sử `expensive()` ghi log. Có ghi log không?

**Đáp án:** **Có**, vì Java đánh giá biểu thức `expensive()` trước lời gọi `orElse` dù Optional đã chứa `"ready"`.

### Bài 4. Viết lại để tránh fallback sớm

Sửa bài 3 để chỉ gọi `expensive()` khi Optional rỗng.

**Đáp án:**

```java
String text = value.orElseGet(() -> expensive());
```

Hoặc `value.orElseGet(MyClass::expensive)` nếu có kiểu method reference phù hợp.

### Bài 5. `map` trả kiểu gì?

```java
Optional<String> word = Optional.of("lambda");
Optional<Integer> size = word.map(String::length);
```

**Đáp án:** `Optional<Integer>` có giá trị `6`. Nếu `word` rỗng, kết quả cũng rỗng và `String::length` không được gọi.

### Bài 6. `map` hay `flatMap`?

```java
Optional<String> id = Optional.of("u-1");

Optional<Optional<User>> nested =
    id.map(directory::findById);
```

Biết `directory.findById(String)` trả `Optional<User>`. Hãy tạo `Optional<User>` trực tiếp.

**Đáp án:**

```java
Optional<User> user =
    id.flatMap(directory::findById);
```

### Bài 7. `filter` có nói rõ lý do không?

```java
Optional<Integer> quantity =
    Optional.of(15).filter(n -> n <= 10);
```

**Đáp án:** Trả Optional rỗng, nhưng không giữ thông tin cụ thể “vượt giới hạn 10”. Nếu ứng dụng cần lỗi nghiệp vụ chi tiết, hãy dùng kiểu lỗi như `Result<Integer, QuantityError>`.

### Bài 8. Điều gì xảy ra với `flatMap` trả null?

```java
Optional<String> x = Optional.of("abc");
Optional<Integer> y = x.flatMap(s -> null);
```

**Đáp án:** Ném `NullPointerException` vì mapper của `flatMap` phải trả **Optional hợp lệ**, không được `null`.

### Bài 9. `Optional.stream()` trả bao nhiêu phần tử?

```java
Optional.of(5).stream().count();
Optional.<Integer>empty().stream().count();
```

**Đáp án:** `1` và `0`. API này có từ Java 9.

### Bài 10. Thay thế `Optional<List<T>>`

Một API tìm danh sách đơn hàng theo user luôn được gọi hợp lệ, nhưng đôi khi không có đơn. Có cần `Optional<List<Order>>` không?

**Đáp án:** Thường **không cần** nếu “không có đơn” chỉ là kết quả danh sách rỗng. Trả `List<Order>` rỗng là rõ nghĩa hơn. Chỉ thêm Optional khi “không có danh sách” là một trạng thái nghiệp vụ độc lập.

### Bài 11. Không tìm thấy khác lỗi DB

Một repository trả `Optional.empty()` cả khi ID không tồn tại lẫn khi kết nối DB thất bại. Đây có phải thiết kế tốt không?

**Đáp án:** Không nếu người gọi cần phân biệt hai tình huống. Lỗi DB không nên bị che thành “không tìm thấy”. Dùng exception hoặc kiểu lỗi có cấu trúc ở ranh giới hạ tầng; Optional chỉ diễn đạt vắng mặt dự kiến.

### Bài 12. So sánh giá trị Optional

```java
Optional<String> a = Optional.of("A");
Optional<String> b = Optional.of("A");
```

Nên dùng `a == b` hay `a.equals(b)`?

**Đáp án:** Dùng `a.equals(b)` để so sánh **giá trị**. Optional là value-based; không dựa vào identity tham chiếu.

### Bài 13. Khi Optional không giải được ba trạng thái

Một biểu mẫu sửa hồ sơ có thể: **không gửi trường nickname**, **gửi yêu cầu xóa nickname**, hoặc **gửi nickname mới**. Có nên chỉ dùng `Optional<String>` không?

**Đáp án:** Không đủ nếu cần phân biệt ba ý định. `Optional.empty()` chỉ nói “không có giá trị”, không phân biệt “giữ nguyên” với “xóa”. Nên có kiểu thao tác rõ, ví dụ `Unchanged`, `Clear`, `SetName(value)` hoặc một DTO có thông tin presence riêng.

### Bài 14. Phân biệt hai kiểu chứa Optional và Future

```java
CompletableFuture<Optional<User>> a;
Optional<CompletableFuture<User>> b;
```

**Đáp án:** `a` biểu diễn một tác vụ bất đồng bộ sẽ tạo kết quả có thể thiếu user; `b` nói ngay lúc này có hoặc không có một đối tượng tác vụ bất đồng bộ. Hai kiểu không tự thay thế nhau.

## 31. Checklist sử dụng Optional trong thiết kế Java

1. **Vắng mặt có phải kết quả hợp lệ?** Nếu không, có nên báo lỗi thay vì `Optional.empty()`?
2. **Kiểu trả Optional có luôn khác null không?** Nếu code có thể trả null thì hợp đồng đang sai.
3. **Đang tạo từ API nullable?** `ofNullable` chỉ phù hợp nếu null thực sự mang nghĩa “không có”.
4. **Có lạm dụng `get()` không?** Chọn cách lấy giá trị làm rõ chính sách vắng mặt.
5. **Fallback có tốn kém hoặc tác dụng phụ không?** Dùng `orElseGet` hoặc `or` để đánh giá khi cần.
6. **Mapper trả giá trị hay Optional?** Trả giá trị dùng `map`, trả Optional dùng `flatMap`.
7. **Mapper có thể trả null không?** `map` biến thành empty; `flatMap` yêu cầu Optional không null.
8. **`filter` có che lỗi nghiệp vụ không?** Nếu cần lý do từ chối, dùng `Result`/kiểu lỗi.
9. **Có dùng đúng phiên bản Java không?** `or`/`stream` Java 9, no-arg `orElseThrow` Java 10, `isEmpty` Java 11.
10. **Có đang bọc một collection không cần thiết?** Trả collection rỗng khi sự vắng mặt không mang thêm ý nghĩa.
11. **Có cần nhiều hơn hai trạng thái?** Dùng kiểu domain thay vì ép thông tin vào `empty`.
12. **Field/DTO/framework có hỗ trợ Optional không?** Kiểm tra persistence/serialization thay vì giả định.
13. **Có dựa vào identity của Optional không?** Tránh `==` và synchronization; so sánh bằng `equals`.
14. **Đối tượng bên trong có immutable không?** Optional không tự đóng băng object.
15. **Callback có thuần không?** `map`/`flatMap` không tự ngăn I/O, mutation và exception.
16. **Có đang xử lý async không?** Optional không thay thế `CompletableFuture` hoặc kiểu tác vụ.
17. **Nếu gặp lỗi DB/API, có phân biệt với không tìm thấy không?** Đừng che hạ tầng hỏng bằng `empty`.
18. **Kiểm thử đủ nhánh chưa?** Present, empty, null biên, mapper lỗi, supplier không chạy và fallback hợp lệ.
19. **Có thể đọc chuỗi hợp thành dễ không?** Nếu `flatMap` quá dài hoặc nhiều kiểu lỗi, tách hàm có tên rõ.
20. **Có cần đo hiệu năng không?** Đừng tối ưu theo cảm giác; xét primitive Optional và chi phí cấp phát trong đường đi nóng.

**Kết luận:** `Optional<T>` là cách rõ ràng để báo rằng một phép tính hoặc phép tra cứu **có thể không tạo ra giá trị**. Ba factory `empty`, `of`, `ofNullable` mô hình hóa điểm khởi đầu; `map`, `flatMap`, `filter` cho phép hợp thành xử lý dữ liệu; `orElse`, `orElseGet`, `orElseThrow` và các API nhánh giúp caller quyết định chính sách khi thiếu. Nhưng `Optional` không ghi lại **lý do thất bại**, không xác thực nghiệp vụ, không làm dữ liệu bất biến sâu và không tự giải quyết I/O hay bất đồng bộ. Khi giữ đúng ranh giới ấy, nó là một công cụ thực dụng để đưa tư duy **“sự vắng mặt là một khả năng của kiểu”** vào Java mà không cần một framework FP phức tạp.
