# Khi nào cần một kiểu ngữ cảnh hoặc thư viện hàm bên ngoài?

Một chương trình Java theo phong cách hàm có thể bắt đầu rất đơn giản: các hàm thuần, `record` bất biến, `Function`/`Predicate`, `Stream`, `Optional` và các lớp của `java.util.concurrent`. Nhưng khi luồng nghiệp vụ phát triển, mã có thể xuất hiện nhiều điều kiện lồng nhau, lỗi phải truyền qua hàng loạt hàm, cấu hình cần chuyển qua nhiều tầng, hoặc các tác dụng phụ cần được điều phối có kiểm soát. Khi đó, nhóm phát triển thường đứng trước một lựa chọn:

> **Tiếp tục dùng Java chuẩn, tạo một kiểu ngữ cảnh nhỏ của riêng hệ thống, hay sử dụng một thư viện lập trình hàm bên ngoài?**

Đây không phải cuộc thi xem ai viết nhiều monad hơn. Mỗi kiểu ngữ cảnh và thư viện đều đưa vào **một hợp đồng, một cách suy luận và một chi phí vận hành**. Một lựa chọn tốt phải làm cho quy tắc nghiệp vụ rõ ràng hơn, biểu diễn được thất bại một cách chính xác và đơn giản hóa các phép hợp thành thường xuyên — mà không làm người bảo trì phải học một ngôn ngữ riêng chỉ để đọc một lời gọi API.

Bài thuộc chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**. Phạm vi của module là nắm tư duy hàm ở mức mô hình ngôn ngữ: hàm thuần, bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, suy luận về tác dụng phụ và các khái niệm Functor/Monad. Vì vậy, bài tập trung vào **tiêu chí ra quyết định thiết kế**, không giả định rằng mọi dự án Java phải chuyển toàn bộ sang một framework FP.

Các ví dụ độc lập được viết cho **Java 17** với API chuẩn của JDK. Tên thư viện bên ngoài chỉ được dùng để phân loại lựa chọn và thảo luận trade-off, không coi API/phiên bản cụ thể là bất biến; trước khi áp dụng vào hệ thống, nhóm phải kiểm tra tài liệu, compatibility và chính sách hỗ trợ của phiên bản thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **context** là gì và vì sao `Optional<T>`, `Result<T,E>`, `CompletableFuture<T>` hoặc `Reader<Env,T>` không chỉ là “một lớp bọc”.
- Phân biệt **giá trị thiếu**, **thất bại có kiểu**, **tích lũy lỗi**, **phụ thuộc môi trường**, **trạng thái tường minh**, **hiệu ứng trì hoãn**, **bất đồng bộ** và **dòng nhiều phần tử**.
- Nhìn vào một luồng nghiệp vụ và chọn kiểu mô hình hóa **đơn giản nhất nhưng đủ diễn đạt**.
- Nhận diện thời điểm `Optional`/exception/`CompletableFuture`/`Stream` của Java chuẩn đã đủ.
- Thiết kế một kiểu `Result<T,E>` tối thiểu, đúng ngữ nghĩa `map` và `flatMap`.
- Giải thích vì sao **fail-fast** khác với **validation tích lũy lỗi độc lập**.
- Dùng hàm nhận environment thay vì che phụ thuộc trong singleton hoặc biến toàn cục.
- Phân biệt **mô tả một tác dụng phụ** với **thực thi tác dụng phụ**, và nắm giới hạn của `Supplier` thông thường.
- Đánh giá thư viện ngoài theo **năng lực, interoperability, tính đúng đắn, bảo trì, độ phức tạp, giấy phép, kiểm thử, hiệu năng và vận hành**.
- Lập kế hoạch adoption dần dần, giới hạn nơi rò rỉ kiểu thư viện và xác định điều kiện ngừng dùng.

**Tiêu chí thành công:** chọn được kiểu/ thư viện cho một case study cụ thể kèm lý do, hợp đồng lỗi và kế hoạch kiểm thử; không chỉ trả lời “dùng Monad vì FP”.

## 2. “Ngữ cảnh” là gì?

Một giá trị thuần thường được mô tả bằng:

\[
f:A\rightarrow B
\]

Chẳng hạn `calculateSubtotal: OrderLine -> Money`. Nhưng nhiều hàm thực tế không đơn thuần trả một `B`. Chúng có thể:

- **Không có kết quả**: `Optional<B>`.
- **Thành công hoặc lỗi**: `Result<B,E>`.
- **Chưa hoàn thành**: `CompletableFuture<B>`.
- **Có nhiều kết quả**: `Stream<B>`.
- **Phụ thuộc môi trường**: `Environment -> B`.
- **Kèm trạng thái mới**: `State<S,B>` theo một mô hình tường minh.
- **Đại diện một tác vụ có thể thực thi về sau**: một kiểu hiệu ứng/IO.

Ta có thể viết gần đúng:

\[
f:A\rightarrow F<B>
\]

Trong đó `F` biểu diễn **một quy tắc bổ sung bao quanh kết quả**: thiếu giá trị, lỗi, tính toán bị hoãn, trạng thái, v.v.

### Không phải wrapper nào cũng có cùng nghĩa

| Kiểu/hình dạng | Người gọi cần hiểu |
| --- | --- |
| `Optional<Customer>` | Có hoặc không có khách hàng |
| `Result<Customer,LookupError>` | Có khách hàng hoặc một lỗi được mô hình hóa |
| `CompletableFuture<Customer>` | Kết quả có thể hoàn thành về sau hoặc thất bại bất đồng bộ |
| `Stream<Customer>` | Một chuỗi các phần tử được xử lý theo pipeline |
| `Function<Config,Customer>` | Phải cung cấp cấu hình khi muốn tính giá trị |
| `State<Inventory,Receipt>` | Có một giá trị và trạng thái tiếp theo theo quy ước |

Điểm cốt lõi là **hợp đồng của các phép kết hợp**. Với `Optional`, `flatMap` lan truyền trạng thái thiếu. Với `Result`, `flatMap` lan truyền lỗi. Với `Future`, phép kết hợp phải tôn trọng thời điểm hoàn tất và lỗi bất đồng bộ. Các kiểu ấy không thể thay tùy tiện cho nhau chỉ vì có cùng phương thức tên `map`.

## 3. Bốn câu hỏi trước khi thêm một abstraction

Trước khi tạo `Result`, `Reader`, `State` hoặc kéo thư viện ngoài vào dự án, hãy trả lời:

1. **Vấn đề lặp lại là gì?** Có nhiều chỗ truyền lỗi thủ công, cùng một cơ chế retry, hay chỉ một hàm hơi dài?
2. **Ngữ nghĩa có nhất quán không?** “Thiếu dữ liệu” có thực sự là điều bình thường ở tất cả điểm gọi không? Lỗi nào có thể retry?
3. **Java chuẩn đã giải quyết được bao nhiêu?** `Optional`, records, sealed types, exceptions, `Stream`, `CompletableFuture`, `try-with-resources`?
4. **Ai phải hiểu và vận hành abstraction đó?** Team, người mới, library consumers, hệ thống quan sát và phiên bản Java?

Một abstraction đáng giá khi nó làm giảm **chi phí nhận thức toàn hệ thống**, không chỉ giảm độ dài của một biểu thức.

### Dấu hiệu đáng cân nhắc

- Hàng chục phương thức đang lặp `if (error != null) return error;`.
- Lỗi parse/validate/permission/timeout bị dồn hết vào `null` hoặc `RuntimeException` không phân loại.
- Cấu hình/đồng hồ/user context được đọc ngầm từ các singleton khó test.
- Nhiều quy trình tương tự cần cùng chiến lược hợp thành và kiểm thử luật.
- Team đã cần các tính năng mạnh như cancellation, backpressure hoặc resource safety xuyên nhiều tác vụ.

### Dấu hiệu chưa cần

- Một chương trình nhỏ có hai bước tính toán thuần.
- Một giá trị có thể thiếu và `Optional` đã truyền đạt đủ.
- Thao tác I/O tuần tự ít, rõ ràng với `try-with-resources` và exception có kiểu.
- Không có nhu cầu kết hợp kiểu mới ở nhiều nơi.
- Team chưa có khả năng duy trì hoặc kiểm thử chính abstraction được đề xuất.

## 4. Java 17 chuẩn đã cung cấp những gì?

| Nhu cầu | Công cụ JDK | Điểm mạnh | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| Dữ liệu bất biến theo giá trị | `record`, `List.copyOf` | Giảm boilerplate, dễ so sánh | Record không tự bảo đảm bất biến sâu |
| Một trong nhiều trạng thái | `sealed interface` + records | Kiểu trạng thái rõ, kiểm tra bằng compiler | Cần tự viết cách hợp thành |
| Giá trị có thể thiếu | `Optional<T>` | `map`, `flatMap`, `orElseGet` | Không biểu diễn nguyên nhân thiếu |
| Chuỗi phần tử | `Stream<T>` / primitive streams | `map`, `filter`, `collect` | Stream thường chỉ dùng một lần; không là collection |
| Hàm bậc cao | `Function`, `Predicate`, `Consumer` | Composition cơ bản | Thiếu kiểu ngữ nghĩa miền và lỗi có kiểu |
| Task tương lai | `CompletableFuture<T>` | Hợp thành async, lỗi, executor | Cancellation không tự dừng mọi I/O |
| Luồng reactive mức giao thức | `java.util.concurrent.Flow` | Khái niệm publisher/subscriber | API thấp tầng, thiếu nhiều operator tiện dụng |
| Resource safety đồng bộ | `AutoCloseable`, `try-with-resources` | Đóng tài nguyên ở mọi nhánh | Không tự mô hình lifecycle bất đồng bộ |
| Thời gian được tiêm | `Clock`, `Instant` | Có thể thử nghiệm xác định | Caller vẫn phải truyền đúng |

**Không nhất thiết đồng bộ mọi phong cách trong một project.** Một service có thể dùng `Optional` ở repository, sealed errors ở domain boundary, `CompletableFuture` ở một client async, và vòng lặp Java thường ở phần còn lại.

## 5. Dùng `Optional<T>` khi sự vắng mặt là một kết quả hợp lệ

Giả sử người dùng có thể chưa thiết lập nickname. Đó không phải lỗi:

~~~java
import java.util.Optional;

record Profile(String userId, Optional<String> nickname) {}

static String displayNickname(Profile profile) {
    return profile.nickname()
        .filter(name -> !name.isBlank())
        .orElse("Chưa đặt biệt danh");
}
~~~

`Optional` phù hợp vì **không có nickname là trạng thái nghiệp vụ bình thường**, và caller chỉ cần biết có/không có giá trị.

### Trường hợp không nên nhét mọi thứ vào Optional

~~~java
Optional<Customer> findCustomer(String id);
~~~

Nếu phương thức trả empty khi **ID không tồn tại**, hợp lý. Nếu cũng trả empty khi **database timeout** hoặc **row bị lỗi**, caller sẽ không phân biệt được:

~~~text
Không có bản ghi  ≠  DB không truy cập được  ≠  Bản ghi sai định dạng
~~~

Lỗi hạ tầng phải được báo qua exception hoặc kiểu lỗi tường minh theo hợp đồng. Một kiểu `Result<Optional<Customer>,LookupError>` có thể diễn đạt cả hai chiều:

- `Ok(Optional.of(customer))`: tìm thấy.
- `Ok(Optional.empty())`: truy vấn thành công nhưng không thấy.
- `Err(error)`: không thể thực hiện truy vấn đúng hợp đồng.

Tuy nhiên, kiểu lồng này có thêm độ phức tạp. Nếu caller không cần phân biệt chi tiết lỗi, một API `Optional<Customer>` cộng exception hạ tầng được tài liệu hóa có thể **đơn giản hơn mà vẫn chính xác**.

### `orElse` khác `orElseGet`

~~~java
Optional<String> maybeName = Optional.of("An");

String a = maybeName.orElse(expensiveFallback());
String b = maybeName.orElseGet(
    () -> expensiveFallback()
);
~~~

`expensiveFallback` là hàm minh họa do caller cung cấp. Biểu thức đối số của `orElse` được đánh giá **trước lời gọi**, kể cả khi Optional có giá trị; `orElseGet` chỉ gọi supplier khi empty. Nếu fallback có I/O, tính toán nặng hoặc hiệu ứng phụ, khác biệt quan trọng.

## 6. Khi cần lỗi có kiểu: `Result<T,E>` hoặc `Either<E,T>`

Một luồng xử lý có thể phân biệt những lỗi nghiệp vụ có thể dự kiến:

~~~text
parse amount    → InvalidNumber
validate amount → NegativeAmount
check policy    → NotEligible
reserve item    → OutOfStock
~~~

Thay vì ném các exception chung chung rồi mong caller nhận diện qua chuỗi message, có thể trả **một trong hai trường hợp**:

\[
Result<T,E> = Ok(T)\;|\;Err(E)
\]

Ở mức khái niệm, `Either<Left,Right>` cũng là một kiểu tổng; nhiều thư viện quy ước nhánh bên phải là thành công và bên trái là lỗi. **Đó là quy ước của API**, không phải một sự thật toán học bắt buộc.

### Hợp đồng `map` và `flatMap`

| Đầu vào | `map(f)` | `flatMap(g)` |
| --- | --- | --- |
| `Ok(x)` | `Ok(f(x))` | `g(x)`, khi `g` trả Result |
| `Err(e)` | `Err(e)` | `Err(e)` |

`flatMap` hữu ích khi bước tiếp theo **có thể thất bại**, vì không tạo `Result<Result<T,E>,E>` lồng vào nhau.

Một kiểu `Result` chỉ nên được bổ sung khi nó thật sự cải thiện cách caller diễn giải lỗi hoặc hợp thành nhiều bước. Nếu dự án chỉ có một điểm xử lý lỗi exception rất rõ, tự xây cả hệ thống Result có thể không mang lại lợi ích.

## 7. Cài `Result<T,E>` tối thiểu bằng Java 17

Java 17 cho phép dùng `sealed interface` và `record` để diễn đạt một kiểu tổng. Ta định nghĩa `map`/`flatMap` trên chính hai biến thể, tránh bắt caller lặp kiểm tra trạng thái:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <U> Result<U, E> map(
        Function<? super T, ? extends U> f
    );

    <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> f
    );

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Ok<>(
                Objects.requireNonNull(f.apply(value), "mapped value")
            );
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return Objects.requireNonNull(
                f.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Err<>(error);
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Err<>(error);
        }
    }
}
~~~

Các record không nhận null. Đây là **một quyết định thiết kế có chủ ý**: `Ok(null)` không được coi là giá trị hợp lệ. Nếu miền cần nullable success, hãy dùng một mô hình cụ thể hoặc `Optional` bên trong thành công.

### Vì sao trả lại lỗi mà không gọi mapper?

Nếu trạng thái đã là `Err`, một bước phụ thuộc kết quả thành công **không thể thực hiện**. Vì thế `flatMap` bỏ qua mapper, giữ nguyên lỗi. Đó là **fail-fast**, không phải tích lũy lỗi.

### Chưa phải thư viện production hoàn chỉnh

Kiểu này chưa có `mapError`, `fold` để xử lý cả hai biến thể, conversions, serialization, cancellation, resource management hoặc hỗ trợ tập hợp nhiều lỗi. Mục tiêu là hiểu **hợp đồng ngữ nghĩa tối thiểu**, không đề xuất đưa mã mẫu vào mọi dự án như một framework tự viết.

## 8. Dùng `Result` để hợp thành parse → validate → calculate

Một ví dụ đầu vào đơn giản:

~~~java
record InputError(String code, String message) {}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
~~~

Các hàm biến đổi có thể thất bại:

~~~java
static Result<Integer, InputError> parseQuantity(
    String text
) {
    if (text == null) {
        return new Result.Err<>(
            new InputError("REQUIRED", "quantity is missing")
        );
    }

    try {
        return new Result.Ok<>(
            Integer.parseInt(text.trim())
        );
    } catch (NumberFormatException ex) {
        return new Result.Err<>(
            new InputError("NOT_INTEGER", "quantity must be integer")
        );
    }
}

static Result<Quantity, InputError> requirePositive(
    int quantity
) {
    if (quantity <= 0) {
        return new Result.Err<>(
            new InputError("NOT_POSITIVE", "quantity must be positive")
        );
    }
    return new Result.Ok<>(new Quantity(quantity));
}

static Result<Long, InputError> calculateSubtotal(
    Quantity quantity,
    long priceCents
) {
    if (priceCents < 0) {
        return new Result.Err<>(
            new InputError("NEGATIVE_PRICE", "price must be nonnegative")
        );
    }
    try {
        return new Result.Ok<>(
            Math.multiplyExact(
                (long) quantity.value(), priceCents
            )
        );
    } catch (ArithmeticException ex) {
        return new Result.Err<>(
            new InputError("OVERFLOW", "subtotal exceeds long range")
        );
    }
}
~~~

Ghép các bước:

~~~java
static Result<Long, InputError> priceLine(
    String quantityText,
    long priceCents
) {
    return parseQuantity(quantityText)
        .flatMap(DesignExample::requirePositive)
        .flatMap(quantity ->
            calculateSubtotal(quantity, priceCents)
        );
}
~~~

`DesignExample` là **tên class minh họa** bao quanh những phương thức `static` trên. Chuỗi hợp thành giữ **lỗi đầu tiên** ở bước parse, validation hoặc tính số tiền; không tự gọi các bước sau khi đã có `Err`.

| Input | Kết quả theo hợp đồng |
| --- | --- |
| `"2"` và `50_000L` cent | `Ok(100_000L)` |
| `"abc"` và `50_000L` | `Err(NOT_INTEGER)` |
| `"0"` và `50_000L` | `Err(NOT_POSITIVE)` |
| `"2"` và `-1L` | `Err(NEGATIVE_PRICE)` |
| `"2"` và `Long.MAX_VALUE` | `Err(OVERFLOW)` |

**Điều cần quan sát:** các kiểu `Result` làm lỗi dễ kiểm thử, nhưng yêu cầu truyền cùng `E` qua những bước có lỗi khác nhau. Ở hệ thống lớn, cần một sealed error hierarchy, mapping ở boundary hoặc loại tham số lỗi rộng đủ diễn đạt các trường hợp. Tránh biến mọi lỗi thành `String` tùy ý chỉ để cho type checker hài lòng.

## 9. Fail-fast không phải tích lũy mọi lỗi: khi nào cần Validation?

Form đăng ký có thể cần kiểm tra ba trường **độc lập**: email, tuổi và địa chỉ. Nếu cả ba đều sai, người dùng thường muốn nhìn thấy **ba lỗi cùng lúc**. Chuỗi `Result.flatMap` fail-fast thường chỉ cho lỗi đầu tiên.

~~~text
Fail-fast:
  parse email thất bại ──► Err(email) ──► dừng

Validation tích lũy:
  validate email  ─┐
  validate age    ├──► Errors[email, age, address]
  validate address┘
~~~

Một mô hình `Validation<T,E>` thường dùng `Valid(T)` hoặc `Invalid(NonEmptyList<E>)` và một phép kết hợp độc lập kiểu Applicative.

### Phân biệt phụ thuộc tuần tự với kiểm tra độc lập

- **Phụ thuộc:** không thể tính đơn giá cuối khi parse quantity chưa thành công → `flatMap` fail-fast hợp lý.
- **Độc lập:** email và địa chỉ đều có thể kiểm tra từ form gốc → tích lũy cả hai lỗi hợp lý.
- **Pha trộn:** parse mỗi trường rồi gom lỗi trường; khi tạo entity hợp lệ, mới chạy chính sách nghiệp vụ phụ thuộc nhiều trường.

Chọn `Validation` không phải để gom mọi exception một cách mù quáng. Lỗi DB timeout hoặc lỗi bảo mật có thể cần **dừng xử lý**, khác với lỗi trường input mà người dùng có thể sửa.

## 10. Gom lỗi độc lập mà chưa cần thư viện ngoài

Trước khi thêm một thư viện Validation, Java chuẩn có thể diễn đạt khá rõ một form đơn giản:

~~~java
import java.util.ArrayList;
import java.util.List;

record FieldError(String field, String code) {}

record Registration(String email, int age, String address) {}

record RegistrationCheck(
    Registration value,
    List<FieldError> errors
) {
    RegistrationCheck {
        errors = List.copyOf(errors);
        if (value != null && !errors.isEmpty()) {
            throw new IllegalArgumentException(
                "successful validation cannot have errors"
            );
        }
        if (value == null && errors.isEmpty()) {
            throw new IllegalArgumentException(
                "failed validation must have errors"
            );
        }
    }
}

static RegistrationCheck validateRegistration(
    String email,
    int age,
    String address
) {
    List<FieldError> errors = new ArrayList<>();

    if (email == null || !email.contains("@")) {
        errors.add(new FieldError("email", "INVALID"));
    }
    if (age < 18) {
        errors.add(new FieldError("age", "TOO_YOUNG"));
    }
    if (address == null || address.isBlank()) {
        errors.add(new FieldError("address", "REQUIRED"));
    }

    if (!errors.isEmpty()) {
        return new RegistrationCheck(null, errors);
    }
    return new RegistrationCheck(
        new Registration(email, age, address),
        List.of()
    );
}
~~~

Đây là **ví dụ tự chứa về chính sách lỗi**, không phải trình kiểm tra email đầy đủ theo mọi tiêu chuẩn. Nó dùng mutation cục bộ của `ArrayList` để tích lũy lỗi, rồi trả bản sao bất biến. Không có shared state hay I/O trong hàm.

### Khi nào cần hẳn `Validation<T,E>`?

Khi nhiều đối tượng khác nhau đều cần:

- Kết hợp các kiểm tra độc lập theo cùng quy tắc.
- Biểu diễn một hoặc nhiều lỗi **không rỗng** khi thất bại.
- Chuyển kết quả từ nhiều trường vào một constructor nhiều đối số.
- Tái sử dụng `map`, `ap`, `mapN` hoặc một phép `zip` có ngữ nghĩa tích lũy.
- Viết property tests cho quy luật kết hợp và thứ tự lỗi.

Đến lúc đó, một kiểu `Validation` đã được thiết kế và kiểm thử tốt — có thể từ thư viện ngoài — giúp tránh rất nhiều nhánh if, tránh thiếu một lỗi và thống nhất xử lý lỗi.

### Không dùng “list lỗi” để giấu sự thất bại không phục hồi

Nếu hệ thống không thể lấy dữ liệu vì lỗi hạ tầng, việc tự ghi `FieldError("database","FAILED")` vào một form có thể **làm sai ý nghĩa**: user không thể tự sửa lỗi này. Nên phân loại lỗi theo bên chịu trách nhiệm sửa, khả năng retry và yêu cầu transaction.

## 11. Reader: biến phụ thuộc môi trường thành input

Một service có thể cần `Clock`, ngưỡng chiết khấu và chính sách hiển thị. Cách khó kiểm thử:

~~~java
// Phản ví dụ: ngưỡng và đồng hồ bị ẩn ở global state.
static boolean eligible(Order order) {
    return order.totalCents() >= GlobalConfig.discountThreshold()
        && Instant.now().isBefore(GlobalConfig.campaignEndsAt());
}
~~~

`GlobalConfig` ở đây là tên minh họa cho phụ thuộc toàn cục. Hai lời gọi có cùng `order` vẫn có thể cho kết quả khác vì global config hoặc thời gian thay đổi.

### Bắt đầu bằng input tường minh, chưa cần Reader

~~~java
import java.time.Instant;

record PricingConfig(
    long discountThresholdCents,
    Instant campaignEndsAt
) {}

record Order(long totalCents) {}

static boolean eligibleAt(
    Order order,
    PricingConfig config,
    Instant checkedAt
) {
    return order.totalCents() >=
            config.discountThresholdCents()
        && checkedAt.isBefore(config.campaignEndsAt());
}
~~~

Đây là một hàm thuần tương đối đơn giản. Đa số codebase **không cần** tạo `Reader` chỉ để bỏ hai đối số.

### Khi nhiều bước cùng nhận environment

Ta có thể xem một `Reader<Env,A>` như:

\[
Reader<Env,A>\cong Env\rightarrow A
\]

Trong Java, hình dạng gần nhất là `Function<Env,A>`:

~~~java
import java.util.function.Function;

record Environment(
    PricingConfig pricingConfig,
    Instant checkedAt
) {}

Function<Environment, Boolean> isEligibleFor(
    Order order
) {
    return env -> eligibleAt(
        order, env.pricingConfig(), env.checkedAt()
    );
}
~~~

**Reader không bắt buộc có side effect.** Nó là **một phép tính chờ environment**; nếu environment gồm giá trị bất biến và việc truy cập không có I/O, phép tính có thể thuần.

### Khi Reader có ích

- Nhiều phép tính thuần cùng cần một môi trường chung.
- Muốn hợp thành các phép tính mà không truyền `env` thủ công ở mọi lớp.
- Cần thay môi trường trong test hoặc các cấu hình khác.
- Cần áp dụng biến đổi local configuration cho **một nhánh** của phép tính.

### Khi Reader tạo thêm gánh nặng

- Có một hoặc hai dependency; tham số thông thường rõ hơn.
- Environment là “túi thần kỳ” chứa đủ mọi service, khiến phụ thuộc thực **khó nhìn thấy hơn**.
- Reader dùng để che HTTP/DB I/O rồi giới thiệu mọi hàm là pure.
- Lớp nghiệp vụ có thể chỉ cần constructor injection đơn giản.

**Quy tắc:** làm dependency tường minh trước. Chỉ thêm Reader nếu việc **hợp thành nhiều phép tính phụ thuộc cùng môi trường** mang lại lợi ích lặp lại.

## 12. State: truyền trạng thái tường minh, không đồng nghĩa mutation bí mật

Hãy xét bộ đếm ID đơn giản. Một hàm cập nhật biến global:

~~~java
// Phản ví dụ: trạng thái ẩn, có rủi ro concurrency.
static int nextId() {
    return ++GlobalCounter.current;
}
~~~

Một cách thuần là nhận trạng thái cũ và trả **trạng thái mới cùng giá trị**:

\[
step:S\rightarrow (S,A)
\]

~~~java
record Step<S, A>(S nextState, A value) {}

static Step<Integer, String> allocateLabel(int nextNumber) {
    int following = Math.addExact(nextNumber, 1);
    return new Step<>(
        following,
        "item-" + nextNumber
    );
}
~~~

~~~java
Step<Integer, String> first = allocateLabel(10);
Step<Integer, String> second =
    allocateLabel(first.nextState());

System.out.println(first.value());       // item-10
System.out.println(second.value());      // item-11
System.out.println(second.nextState());  // 12
~~~

Chưa cần tạo `State<S,A>` tổng quát nếu code chỉ có vài bước như thế này.

### State monad ở mức khái niệm

Một `State<S,A>` có thể đại diện cho:

\[
S\rightarrow (A,S)
\]

Với `flatMap`, ta có thể lấy trạng thái mới từ bước trước làm đầu vào bước sau, tránh phải truyền `nextState` bằng tay qua chuỗi dài.

### Khi nào có lợi?

- Mô phỏng thuật toán có nhiều bước cập nhật trạng thái tường minh.
- Parser/generator cần giữ position hoặc seed.
- Thuật toán thuần cần quản lý state chuyển tiếp nhưng không muốn mutable global.
- Muốn kiểm thử mỗi bước theo cặp *(value, nextState)*.

### Khi nào không phù hợp?

- Muốn quản lý transaction DB hoặc đồng bộ concurrent state thực: State monad **không thay thế transaction/lock/atomic update**.
- Trạng thái chỉ có một biến trong một phương thức đơn giản.
- Team khó đọc chain `State.flatMap` hơn một vòng lặp với biến cục bộ.

**State là mô hình truyền trạng thái, không phải cam kết thread safety.**

## 13. Writer: kết quả kèm mô tả phụ

Một phép tính có thể tạo thêm **thông tin mô tả**: lý do ra quyết định, trace logic hoặc danh sách command để thực hiện về sau.

~~~java
import java.util.List;

record DecisionTrace(String rule, String explanation) {}

record WithTrace<T>(
    T value,
    List<DecisionTrace> traces
) {
    WithTrace {
        traces = List.copyOf(traces);
    }
}

static WithTrace<Boolean> checkDiscount(
    long subtotalCents
) {
    boolean eligible = subtotalCents >= 100_000L;
    return new WithTrace<>(
        eligible,
        List.of(new DecisionTrace(
            "MINIMUM_SUBTOTAL",
            eligible ? "eligible" : "below threshold"
        ))
    );
}
~~~

Kết quả và trace đều là **dữ liệu bất biến**, chưa thực hiện logging ra file/console. Một kiểu `Writer<W,A>` tổng quát có thể mô tả cách gộp trace ở nhiều phép tính bằng một phép kết hợp `W` có luật nhất quán.

### Khi cần Writer?

- Nhiều bước thuần đều tạo cùng loại trace/audit command.
- Cần gộp các mô tả theo thứ tự và kiểm tra luật gộp.
- Muốn tách **quyết định** khỏi **gửi audit/log ra hạ tầng**.

### Khi không cần?

- Một test cần trả thêm một chuỗi giải thích.
- `List<String>` đơn giản và đủ rõ.
- Công việc là **logging vận hành** cần correlation IDs, sampling, masking, structured logging: nên đặt ở tầng hạ tầng, không nhất thiết nhét vào Writer.

**Trace kiểu dữ liệu không phải log đã được ghi thành công.** Nếu trace chứa thông tin nhạy cảm hoặc command cần độ tin cậy cao, vẫn cần cơ chế lưu/phát ở boundary.

## 14. IO/effect: mô tả một hành động khác với thực hiện nó

Lấy ví dụ:

~~~java
String text = Files.readString(path);
~~~

Phương thức gọi ở đây **thực hiện I/O ngay**, có thể ném `IOException`. Một kiểu IO trong một số thư viện hàm có thể mô tả một hành động dưới dạng **giá trị**, cho phép kết hợp, quản lý lỗi và thực thi ở một boundary xác định.

### Có thể mô phỏng ý tưởng trì hoãn bằng Supplier

~~~java
import java.util.function.Supplier;

Supplier<String> deferredMessage = () -> {
    System.out.println("effect executed");
    return "hello";
};

// Chưa chạy phần thân lambda.
String first = deferredMessage.get();  // In ra một lần
String second = deferredMessage.get(); // Lại in ra
~~~

`Supplier` tạo một **thunk**: tác vụ chưa chạy cho đến lúc gọi `get`. Nhưng **đừng nhầm `Supplier<T>` với một effect system đầy đủ**.

Nó không tự hỗ trợ:

- Quản lý tài nguyên bằng bracket có hợp đồng rõ.
- Checked exception trong chữ ký `Supplier.get()`.
- Cancellation, retry, timeout và concurrency có ngữ nghĩa thống nhất.
- Kiểm soát nhiều lần thực thi hoặc memoization.
- Truy vết các hiệu ứng theo chính sách runtime.

### Khi kiểu IO/effect bắt đầu mang giá trị

Trong một ứng dụng có nhiều lời gọi bất đồng bộ và tài nguyên, nhóm có thể muốn mô tả:

~~~text
Read configuration
   ↓
Acquire connection
   ↓
Read customer
   ↓
Validate domain
   ↓
Write result
   ↓
Release resource dù success/failure/cancel
~~~

Nếu rất nhiều luồng cần **cùng hợp đồng lỗi/cancellation/resource safety** và cách ghép xuyên suốt, một thư viện effect được thiết kế tốt có thể mang lại tính nhất quán hơn so với tự kết hợp `Supplier`, `Future`, `try/finally` và callback rời rạc.

Tuy nhiên, **phí học và sự khác biệt với Java thông thường** cũng có thể lớn. Một backend CRUD đơn giản thường chưa cần effect runtime riêng.

## 15. `CompletableFuture<T>`: ngữ cảnh kết quả bất đồng bộ

Với Java 17, nhiều nhu cầu bất đồng bộ đã có lời giải tiêu chuẩn:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

static CompletableFuture<CustomerView> loadViewAsync(
    String customerId,
    CustomerClient client,
    Executor ioExecutor
) {
    return CompletableFuture
        .supplyAsync(
            () -> client.load(customerId),
            ioExecutor
        )
        .thenApply(CustomerView::fromCustomer);
}
~~~

Đây là **ví dụ API**: `CustomerClient`/`CustomerView` là các kiểu ứng dụng chưa định nghĩa trong đoạn độc lập. Nó biểu diễn một adapter có **lời gọi chặn** được chuyển sang executor chuyên dụng; `supplyAsync` **không biến `client.load` thành nonblocking I/O**.

### `thenApply` và `thenCompose`

~~~java
CompletableFuture<Customer> customerFuture =
    customerService.fetchAsync(id);

CompletableFuture<CustomerView> viewFuture =
    customerFuture.thenApply(CustomerView::fromCustomer);

CompletableFuture<OrderSummary> summaryFuture =
    customerFuture.thenCompose(
        customer -> orderService.summaryAsync(customer.id())
    );
~~~

`thenApply` dùng khi hàm chuyển đổi trả giá trị; `thenCompose` dùng khi hàm trả **một future** và cần tránh `CompletableFuture<CompletableFuture<T>>`.

### Hợp đồng lỗi là phần bắt buộc

- Future có thể hoàn thành thành công hoặc thất bại.
- `join()` có thể ném `CompletionException` khi task lỗi.
- `orTimeout(...)` làm future hoàn tất lỗi timeout nhưng **không bảo đảm tác vụ I/O bên dưới đã bị hủy**.
- `CompletableFuture.cancel(true)` không có cơ chế tự interrupt computation đang chạy chỉ vì tham số `true`.
- `thenApplyAsync`/`thenComposeAsync` cần xem executor và chính sách thread; nếu không chỉ định, tác vụ có thể sử dụng tài nguyên thực thi mặc định.

### Khi không cần thư viện reactive

Nếu một ứng dụng có vài tác vụ bất đồng bộ đơn lẻ, cần ghép 2–3 bước và không xử lý một dòng dài nhiều phần tử với backpressure, `CompletableFuture` có thể **hoàn toàn đủ**.

## 16. Stream và reactive stream không phải một khái niệm

`Stream<T>` thường diễn đạt một pipeline nhiều phần tử:

~~~java
long totalCents = items.stream()
    .filter(Item::eligible)
    .mapToLong(Item::payableCents)
    .sum();
~~~

Trong ví dụ, `Item` là một record/interface miền có `eligible()` và `payableCents()`. Pipeline dùng một nguồn dữ liệu cục bộ và terminal operation trả kết quả khi tính xong.

Các thư viện reactive (ví dụ **Project Reactor** và **RxJava**) có những abstraction cho dòng sự kiện có thể bất đồng bộ, với operator kết hợp, điều phối execution, lỗi và — tùy loại Publisher/Observable — cơ chế điều tiết dữ liệu.

### Những khác biệt phải nắm

| Tiêu chí | Java `Stream` | Dòng reactive |
| --- | --- | --- |
| Nguồn điển hình | Collection, array, generator | Publisher, sự kiện, I/O async, event stream |
| Kiểu tiêu thụ | Terminal operation | Subscription / signal |
| Backpressure | Không là một giao thức bất đồng bộ áp lực ngược | Một số loại stream hỗ trợ giao thức demand |
| Thời gian | Thường xử lý khi terminal được gọi | Có thể phát dữ liệu theo thời gian |
| Cancellation | Đóng Stream khi có resource, không phải cancel async tự động | Phụ thuộc API subscription/cancellation |
| Lỗi | Exception trong xử lý | Error signal theo giao thức của loại stream |

Không nên nói **mọi loại Rx stream đều có backpressure giống nhau**: chẳng hạn những abstraction khác nhau có chiến lược demand khác nhau. Cần đọc hợp đồng của **kiểu Publisher cụ thể** và version thư viện.

### Khi reactive library đáng cân nhắc

- Nhiều nguồn phát phần tử theo thời gian.
- Cần chuyển đổi, gộp, giới hạn/tạo demand ở pipeline bất đồng bộ.
- Cần xử lý nhiều kết nối I/O đồng thời với giới hạn và backpressure có chủ đích.
- Framework và hạ tầng ứng dụng **đã dùng cùng mô hình reactive**.

### Khi reactive có thể quá mức

- Một API nhận dữ liệu, query DB đồng bộ một lần rồi trả DTO.
- Team thiếu công cụ/kinh nghiệm debug subscription, scheduler, hot/cold signals.
- Việc dùng reactive chỉ để thay một `List.stream().map()` hoặc một `CompletableFuture`.

**Chọn theo mô hình công việc, không theo mong muốn mọi method đều trả một “context” thú vị.**

## 17. Resource safety: ưu tiên hợp đồng đóng tài nguyên trước

Một lý do chính đáng để cân nhắc effect library là **quản lý vòng đời tài nguyên** xuyên luồng bất đồng bộ/cancellation. Nhưng với I/O đồng bộ đơn giản, Java đã có một công cụ rất hiệu quả:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.count();
    }
}
~~~

`try-with-resources` đảm bảo đóng `Stream<String>` từ file ở cuối scope, kể cả khi có exception trong lời gọi. Ở Java, không phải mọi Stream đều cần đóng resource ngoài, nhưng với `Files.lines` thì đóng stream là trách nhiệm quan trọng.

### Một abstraction không thay thế hợp đồng resource

Nếu gói:

~~~java
Supplier<Stream<String>> source = () -> openLines(path);
~~~

`openLines` ở đây là một hàm minh họa, có thể mở tài nguyên nhưng không nêu ai sẽ đóng. Chỉ trả một `Stream` từ `Supplier` **không bảo đảm** tài nguyên được đóng, đặc biệt khi caller quên gọi `close()` hoặc khi cancellation xảy ra.

Một thư viện resource/effect hữu ích khi nó cung cấp **acquire–use–release** có luật rõ cho success, failure và cancellation. Hãy kiểm chứng chính sách ấy bằng test, không suy từ tên kiểu `Resource`.

## 18. Những ngữ cảnh nào không thể ghép trực tiếp?

Giả sử có:

~~~java
Optional<Customer> findCustomer(String id);
CompletableFuture<Order> loadOrderAsync(Customer customer);
Result<Receipt, PaymentError> pay(Order order);
~~~

Một người mới học FP có thể mong ba ngữ cảnh này tự hợp thành như một `flatMap` duy nhất. Nhưng thực tế có nhiều lựa chọn:

- Thứ tự lồng: `CompletableFuture<Result<Optional<Receipt>,PaymentError>>`.
- Cách biểu diễn absence: biến thiếu khách hàng thành `PaymentError.CustomerNotFound`.
- Cách biểu diễn lỗi bất đồng bộ: exception future hay giá trị `Err`?
- Ranh giới task: khi nào I/O bắt đầu, khi nào được hủy?
- Chính sách retry: chỉ lỗi tạm thời, không retry lỗi validation.

### Đừng thiết kế kiểu lồng trước khi quyết định ý nghĩa

Một luồng thực tế có thể hợp lý hơn với:

~~~text
loadCustomer (future)
   │
   ├── not found      → Result.Err(CustomerNotFound)
   ├── unavailable    → Result.Err(UpstreamUnavailable)
   └── customer       → loadOrderAsync
                             │
                             ▼
                       pay via boundary
                             │
                             ▼
                   CompletableFuture<Result<Receipt,Error>>
~~~

Khi nhiều dịch vụ cùng có luồng **future của result**, một helper/transformer hoặc thư viện effect có thể giảm boilerplate. Nhưng cần xác định **thứ tự ngữ cảnh, lỗi và cancellation** trước; thêm một “monad transformer” không tự trả lời câu hỏi nghiệp vụ ấy.

### Phép kết hợp không phải lúc nào cũng giao hoán

`Future<Result<A,E>>` khác `Result<Future<A>,E>` ở thời điểm và vị trí lỗi có thể xảy ra. Tương tự, `List<Optional<A>>` khác `Optional<List<A>>`: một số phần tử thiếu không đồng nghĩa cả danh sách thiếu.

Một kiểu ngữ cảnh chỉ có giá trị khi **cấu trúc của nó đúng với các trạng thái và phép kết hợp mà hệ thống cần mô tả**.

## 19. Các luật Functor, Applicative và Monad giúp đánh giá abstraction

Tại sao nhiều thư viện có những hàm tên `map`, `ap` và `flatMap`? Chúng là những thao tác gắn với các **mẫu cấu trúc đại số**. Luật của chúng là cơ sở để refactor code mà vẫn giữ kết quả.

### Functor: phép biến đổi bên trong ngữ cảnh

Với một kiểu `F<A>` có `map`, ta mong:

\[
map(id,fa)=fa
\]

\[
map(g\circ f,fa)=map(g,map(f,fa))
\]

Trong Java:

~~~java
Optional<Integer> maybe = Optional.of(4);

Optional<Integer> a = maybe
    .map(x -> x + 1)
    .map(x -> x * 2);

Optional<Integer> b = maybe
    .map(x -> (x + 1) * 2);

System.out.println(a.equals(b)); // true
~~~

Điều kiện quan trọng: các hàm được map cần **thuần, có hành vi xác định và tuân thủ miền giá trị của ngữ cảnh**. Đặc biệt, `Optional.map` biến kết quả mapper bằng `null` thành empty, nên phép thay hai lần `map` bằng một lần hợp thành có thể khác khi hàm trung gian trả null và hàm sau có thể xử lý null. Các luật phải được áp dụng với **các hàm hợp lệ cho ngữ cảnh** (ở ví dụ số nguyên là hàm trả giá trị không null). Nếu `f` ghi log, gọi clock hoặc ném lỗi theo thời điểm, “cùng giá trị” cũng không nhất thiết đồng nghĩa cùng mọi hành vi quan sát được.

### Applicative: kết hợp những phép tính độc lập

Một phép `ap` có thể áp dụng một hàm ở trong ngữ cảnh lên giá trị ở trong ngữ cảnh. Ý nghĩa cụ thể phụ thuộc `F`:

- Với Validation tích lũy, có thể gom lỗi của các đầu vào độc lập.
- Với một số effect, có thể biểu diễn những phép tính độc lập rồi kết hợp kết quả.

**Không suy rằng mọi Applicative tự thực thi song song.** *Độc lập về phụ thuộc dữ liệu* và *song song về lịch thực thi* là hai thuộc tính khác nhau.

### Monad: hợp thành các bước phụ thuộc

`flatMap` giúp bước sau dùng kết quả bước trước:

\[
flatMap(pure(a),f)=f(a)
\]

\[
flatMap(m,pure)=m
\]

\[
flatMap(flatMap(m,f),g)=
flatMap(m,x\mapsto flatMap(f(x),g))
\]

Đây là ba luật cơ bản: **left identity**, **right identity** và **associativity**. Khi viết kiểu `Result`/`Reader`/`State` riêng, nhóm nên **kiểm thử các luật ấy** trên miền dữ liệu và quy tắc lỗi thực tế.

### Vì sao luật quan trọng trong quyết định?

Nếu tạo `flatMap` mà nó tùy tiện gửi email, thêm timestamp vào lỗi hay thay đổi thứ tự callback, những phép refactor dựa trên luật có thể làm thay đổi hiệu ứng. Khi đó tên `Monad` dễ tạo **cảm giác an toàn sai**. Một thư viện đáng tin thường có hợp đồng và hệ thống test luật rõ ràng, nhưng vẫn phải kiểm tra **ngữ nghĩa và giới hạn của kiểu cụ thể**.

## 20. Kiểu ngữ cảnh không thay thế mô hình miền

So sánh:

~~~java
Result<Boolean, String> processPayment(Payment payment);
~~~

với:

~~~java
Result<PaymentAuthorization, PaymentFailure>
authorizePayment(PaymentRequest request);
~~~

Chữ ký thứ hai có thể truyền đạt:

- Hành động là **authorize**, không phải capture hay refund.
- Thành công trả một **authorization** có nghĩa.
- Lỗi có thể được phân loại bằng `PaymentFailure`.

Kiểu `Result` giúp mô hình hóa “một trong hai”, nhưng **nội dung của `T` và `E` vẫn quyết định code có dễ hiểu hay không**.

Nếu dùng `Either<String,Object>` khắp nơi, dự án có thể đã đưa thư viện FP vào nhưng **vẫn chưa cải thiện thiết kế miền**.

### Một kiểu domain đôi khi đủ

~~~java
sealed interface TransferDecision
    permits TransferDecision.Approved,
            TransferDecision.Rejected {

    record Approved(String confirmationId)
        implements TransferDecision {}

    record Rejected(String reasonCode)
        implements TransferDecision {}
}
~~~

Với một use case chỉ có hai trạng thái cụ thể, sealed type này có thể rõ hơn `Result<TransferReceipt,TransferError>` nếu không có nhu cầu dùng `map`/`flatMap` xuyên nhiều nơi.

**Đừng tạo ngữ cảnh tổng quát chỉ vì một kiểu miền đã có hai biến thể.** Khả năng hợp thành tái sử dụng phải là một lợi ích thực sự, không phải một lời hứa lý thuyết.

## 21. Ba mức lựa chọn: JDK → kiểu miền → thư viện ngoài

Một quy trình ra quyết định thường hợp lý là:

~~~text
Vấn đề đã có API JDK rõ nghĩa?
    ├── Có ──► ưu tiên JDK; đo/kiểm thử thiếu sót thực tế
    └── Không
         │
         ▼
Chỉ một miền/use case cần biểu diễn thêm?
    ├── Có ──► sealed result / record / helper nhỏ trong miền
    └── Không
         │
         ▼
Cùng mẫu hợp thành lặp xuyên nhiều module?
    ├── Không ──► giữ giải pháp đơn giản
    └── Có
         │
         ▼
Thư viện hiện có có đúng hợp đồng và chi phí chấp nhận được?
    ├── Có ──► thử nghiệm nhỏ, kiểm thử, rồi adoption từng phần
    └── Không ──► cân nhắc abstraction nội bộ được giới hạn
~~~

Sơ đồ này không phải luật cứng. Nếu kiến trúc/hệ sinh thái đang **đã sử dụng một thư viện chuẩn trong tổ chức** và team có kinh nghiệm, việc dùng sớm có thể tiết kiệm công sức. Ngược lại, một dependency duy nhất kéo theo chi phí pháp lý/vận hành lớn có thể không xứng đáng cho vài helper.

### Tiêu chí lựa chọn quan trọng nhất

**Tính đúng ngữ nghĩa phải đứng trước tiết kiệm cú pháp.** Nếu `Validation` gom lỗi sai, thư viện hay kiểu tự viết đều không đáng dùng. Nếu `IO` làm khó dừng tác vụ và giải phóng connection, cú pháp chain ngắn chưa phải ưu thế.

## 22. Nhóm thư viện bên ngoài nên biết, không cần dùng tất cả

Trong hệ sinh thái Java, có những thư viện phục vụ nhu cầu khác nhau:

| Nhóm nhu cầu | Ví dụ thư viện/dòng giải pháp | Thường dùng để làm gì? |
| --- | --- | --- |
| Functional values, collections, control types | **Vavr** | `Option`, `Either`, `Try`, `Validation` và cấu trúc bất biến theo API của thư viện |
| Reactive stream và composition | **Project Reactor** | `Mono`, `Flux`, operators, điều phối các pipeline reactive |
| Reactive programming khác | **RxJava** | Các kiểu nguồn và operator reactive có ngữ nghĩa theo loại |
| Query/stream helper | **jOOλ** | Công cụ bổ sung cho thao tác/lược đồ sequence và một số API hàm |
| FP tích hợp sâu hơn | Các thư viện hàm khác phù hợp version/runtime | Có thể cung cấp effect, transformer, functional data types |

Danh sách mang tính **minh họa loại giải pháp**, không phải bảng xếp hạng hay khẳng định compatibility/giấy phép của các phiên bản hiện tại. Trước khi chốt dependency, hãy xem tài liệu và hoạt động duy trì **ở phiên bản định dùng**.

### Hai cảnh báo cần nhớ

1. Không nên chọn **Reactor** chỉ vì cần `Either` có kiểu; nó giải quyết một nhóm vấn đề khác.
2. Không nên chọn **Vavr** chỉ vì muốn chạy HTTP bất đồng bộ với backpressure; một control type và một runtime reactive không thể xem là cùng loại sản phẩm.

Một dự án có thể dùng **một thư viện cho một nhu cầu cụ thể**, không bắt buộc áp dụng mọi kiểu mà thư viện cung cấp.

## 23. “Làm được gì?” chưa đủ: phải đánh giá chi phí trọn vòng đời

Đánh giá một thư viện gồm nhiều chiều:

| Tiêu chí | Câu hỏi thực tế |
| --- | --- |
| **Đúng ngữ nghĩa** | Có đúng chính sách lỗi, lazy/eager, null và thứ tự thao tác của dự án? |
| **Interop với Java** | Có dễ đổi qua records, `Optional`, `CompletableFuture`, collections, exceptions? |
| **Độ phức tạp API** | Người mới có thể đọc và debug trong IDE không? |
| **Phạm vi dependency** | Cần thư viện ở domain core hay chỉ integration boundary? |
| **Mức độ kiểm thử** | Có test luật và test lỗi/cancellation/resource đúng kỳ vọng? |
| **Hoạt động duy trì** | Bản phát hành, bản vá bảo mật và lịch hỗ trợ có phù hợp? |
| **JDK/framework compatibility** | Có hỗ trợ Java 17 và framework/runtime đang dùng? |
| **Giấy phép** | License và chính sách sử dụng của tổ chức cho phép không? |
| **Vận hành** | Stack trace, metrics, tracing, scheduler, thread model có quan sát được không? |
| **Hiệu năng/tài nguyên** | Allocation, GC, throughput, latency dưới workload thực ra sao? |
| **Đào tạo** | Team có đủ người review, debug và hỗ trợ on-call? |
| **Khả năng thoát** | Nếu ngừng thư viện, có thể thay ở boundary nào và chi phí bao nhiêu? |

### Chi phí còn nằm ở tương lai

Một thư viện có thể giúp bỏ 50 dòng boilerplate hôm nay nhưng:

- Bắt domain objects phụ thuộc vào một kiểu generic khó serialize.
- Khi nâng framework, cần nâng toàn bộ chain API.
- Debug lỗi async qua nhiều scheduler khó hơn stack đồng bộ.
- Làm tài liệu API cho consumer không dùng thư viện phức tạp.
- Đòi người trực sự cố hiểu cancellation/backpressure.

**Chi phí thiết kế phải tính cả đọc hiểu, thay đổi, on-call, migration và rủi ro dependency**, không chỉ số dòng.

## 24. Đánh giá thư viện theo loại vấn đề, không theo độ nổi tiếng

Giả sử nhóm có ba vấn đề:

**Vấn đề A:** Mọi form đều cần gom lỗi độc lập. Một thư viện Validation có cách kết hợp rõ, error list có luật, và interop tốt có thể rất phù hợp.

**Vấn đề B:** Dịch vụ cần quản lý hàng chục nghìn kết nối streaming, phân phối theo demand và xử lý cancellation. Một mô hình reactive tích hợp với framework có thể phù hợp hơn tự ghép callback rời rạc.

**Vấn đề C:** Một batch job có ba `Optional` nối tiếp. Java chuẩn với `flatMap` có thể là phương án rõ và rẻ nhất.

### Sử dụng thử nghiệm có giới hạn

Đừng áp dụng thư viện vào cả codebase ngay khi một proof of concept trông ngắn hơn:

1. Chọn **một luồng nghiệp vụ thật** có đủ trường hợp thành công/lỗi.
2. Viết phiên bản JDK hoặc kiểu miền đơn giản làm baseline.
3. Viết phiên bản với thư viện ứng viên.
4. So correctness, khả năng hiểu, test, trace và chi phí resource.
5. Đánh giá phạm vi kiểu thư viện **rò rỉ vào API khác**.
6. Ghi quyết định và điều kiện **không tiếp tục** nếu chi phí vượt lợi ích.

Proof of concept chỉ có happy path không thể chứng minh thiết kế error/cancellation/cleanup là tốt.

## 25. Adapter và boundary chống rò rỉ dependency

Nếu lõi nghiệp vụ không cần biết một thư viện ngoài, hãy cân nhắc dùng **kiểu miền ở boundary**:

~~~text
          Domain core
    CustomerLookupResult
             │
             ▼
      Integration adapter
             │
      chuyển kết quả ↔
             │
             ▼
   Vavr / Reactor / JDBC / HTTP
~~~

Một service có thể dùng thư viện trong implementation, nhưng public API miền trả `CustomerLookupResult` hoặc các record ổn định. Điều này giúp giảm phạm vi migration nếu thư viện thay đổi.

### Khi để kiểu thư viện trên public API là hợp lý?

- Ứng dụng đã thống nhất **cùng mô hình ở toàn bộ stack**.
- Consumer của API đều biết và chấp nhận dependency.
- Operator của thư viện là **phần hợp đồng cần thiết**, ví dụ một publisher reactive thật sự phải truyền cho caller.
- Đội đã đánh giá compatibility và có chính sách versioning.

### Khi nên chặn tại adapter?

- Core domain cần ổn định lâu và có nhiều consumer.
- Một ứng dụng có nhiều framework hoặc service khác ngôn ngữ.
- Hệ thống được phân tầng mạnh, domain cần dễ unit test không khởi động runtime.
- Một thư viện chỉ dùng để gọi vài API hoặc convert collections.

**Không cần cực đoan:** cố bọc mọi kiểu thư viện sau 5 lớp abstraction cũng có thể tạo boilerplate. Bọc những chỗ **phạm vi phụ thuộc và rủi ro đổi implementation** có giá trị đáng kể.

## 26. Interoperability: chuyển kiểu nhiều lần cũng là chi phí

Một pipeline có thể trông như:

~~~text
JDK Optional<Customer>
      ↓
Vavr Option<Customer>
      ↓
Reactor Mono<Customer>
      ↓
CompletableFuture<Customer>
      ↓
Domain Result<Customer, Error>
~~~

Mỗi chuyển đổi tạo câu hỏi:

- Empty tương ứng với lỗi, absence hay completion không có giá trị?
- Exception có được giữ nguyên cause và stack trace?
- Cancellation từ caller có lan xuống nguồn không?
- Dữ liệu phát ra lúc nào? Hành động có bị chạy lại khi subscribe?
- Resource được đóng ở đâu?
- Null có được cho phép không?

### Quy tắc thực dụng

**Chọn một mô hình chính cho mỗi boundary.** Convert khi có lý do về compatibility, không convert chỉ để sử dụng một operator mà thư viện khác đã có.

Nếu luôn cần `Optional ↔ Option` qua hàng chục tầng, đó là tín hiệu rằng **phạm vi thư viện chưa được thiết kế rõ**.

### Kiểm thử adapters chuyển đổi

| Input | Điều cần giữ |
| --- | --- |
| Có giá trị | Đúng giá trị và kiểu |
| Không có giá trị | Đúng nghĩa absence, không tạo lỗi giả |
| Exception có cause | Không xóa nguyên nhân hữu ích |
| Task bị cancel | Không báo giả là thành công |
| Stream có resource | Đóng đúng theo lifecycle |
| Lỗi dữ liệu ngoài | Phân loại đúng, không âm thầm bỏ qua |

**Một phép convert sai có thể xóa toàn bộ giá trị của type safety phía trên nó.**

## 27. Runtime, cancellation và tài nguyên không được suy từ toán tử

Những từ `map`, `flatMap` và `zip` xuất hiện ở rất nhiều API, nhưng **điều gì thực sự chạy và khi nào** có thể khác:

~~~text
Optional.map(f)          → áp dụng ngay nếu có giá trị
Stream.map(f)            → lazy; chạy khi terminal operation duyệt
CompletableFuture.thenApply(f)
                         → callback khi stage hoàn tất
ReactivePublisher.map(f) → theo subscription/signals của framework
Reader.map(f)           → tạo phép tính đợi Environment
~~~

Vì thế, khi đánh giá thư viện ngoài phải kiểm tra:

- **Eager hay lazy?** Khi định nghĩa pipeline, khi subscribe, khi chạy hay khi có signal?
- **Cold hay hot?** Nguồn có khởi động lại khi có subscriber mới không?
- **Concurrency:** Những operator có chạy trên executor/scheduler nào?
- **Cancellation:** Tín hiệu hủy đi đến đâu? Có dừng external I/O không?
- **Resource:** Acquire và release diễn ra khi nào và trong nhánh lỗi nào?
- **Retry:** Có thể gây trùng hiệu ứng không? Có idempotency key?
- **Backpressure:** Demand và buffer có giới hạn ra sao?

Không nên dùng tên operator để đoán câu trả lời. **Tài liệu API và thử nghiệm trên implementation/version cụ thể** mới quyết định hành vi vận hành.

## 28. Hiệu năng: abstraction không miễn phí, nhưng đoán trước cũng dễ sai

Một số kiểu ngữ cảnh tạo thêm object hoặc lambda:

~~~java
Result<Long, InputError> value =
    new Result.Ok<>(100_000L);
~~~

Nhưng performance thực tế phụ thuộc JIT, allocation escape, boxing, dữ liệu đầu vào và bộ nhớ đệm. Không thể kết luận “mỗi `flatMap` làm chậm 10%” từ cú pháp.

### Cần đo đúng điều gì?

| Loại nhu cầu | Dữ liệu đo |
| --- | --- |
| Parser/validation rất nóng | Throughput, `ns/op`, B/op, tỷ lệ lỗi |
| Service API đồng bộ | End-to-end latency, p95/p99, CPU, GC, DB wait |
| Reactive I/O | In-flight, queue/buffer, backpressure, latency, rejection |
| Resource effect | Số connection/file handle còn mở sau failure/cancel |
| Batch stream | Thời gian cả batch, peak memory, allocation rate |

Hãy viết **correctness tests** trước, rồi dùng JMH hoặc load test theo mức workload. Một `Result` giúp giảm bug lỗi nghiệp vụ có thể xứng đáng với một lượng allocation nhỏ; một hệ thống ultra-low-latency có thể cần khảo sát khác. **Tối ưu là quyết định theo ràng buộc thực, không theo định kiến về FP hay OOP.**

## 29. Case study: chọn mô hình xử lý một đơn đặt hàng

Một hệ thống bán hàng nhận yêu cầu:

~~~text
quantityText, productId, customerId
~~~

Luồng xử lý:

~~~text
HTTP request
   │
   ▼
Parse các trường thô
   │
   ▼
Validate dữ liệu độc lập
   │
   ▼
Load product/customer
   │
   ▼
Kiểm tra chính sách và tính giá
   │
   ▼
Reserve inventory
   │
   ▼
Persist order / publish event
   │
   ▼
HTTP response
~~~

Không nên dùng một kiểu ngữ cảnh duy nhất để che mọi tình huống. Hãy phân loại từng đoạn.

| Giai đoạn | Ngữ nghĩa | Phương án khởi đầu hợp lý |
| --- | --- | --- |
| Parse `quantityText` | Chuỗi → số hoặc lỗi cú pháp | `Result<Integer,ParseError>` hoặc exception ở boundary |
| Kiểm tra email + địa chỉ | Nhiều lỗi độc lập | Danh sách `FieldError`; sau này cân nhắc Validation |
| Tìm product | Có thể không tồn tại | `Optional<Product>` kèm lỗi hạ tầng, hoặc Result có nhánh riêng |
| Tính giá | Hàm thuần từ dữ liệu đã hợp lệ | Hàm thường + records bất biến |
| Đọc cấu hình chính sách | Dependency rõ | Tham số/constructor injection; Reader nếu chuỗi nhiều bước cần |
| Reserve inventory | I/O và cạnh tranh trạng thái | Port/adapter, transaction/idempotency; không chỉ State monad |
| Lưu order | Side effect có thể lỗi | API đồng bộ hoặc async phù hợp, kiểm thử transaction |
| Phát event | Reliability và retry | Outbox/idempotency; không dùng Writer như bằng chứng đã publish |
| Gửi response | Chuyển lỗi/giá trị miền ra status | Một boundary mapper rõ nghĩa |

### Phương án A: chưa dùng thư viện ngoài

Sử dụng Java 17:

~~~text
Controller
  ├── parse/validation -> sealed error types
  ├── service -> pure price calculation
  ├── ports -> repository/payment/inventory
  └── response mapper -> HTTP result
~~~

Đây có thể là lựa chọn tốt nếu nhóm đủ khả năng viết một vài helper, hầu hết flow đồng bộ và không có nhu cầu hợp thành phức tạp.

### Phương án B: thêm thư viện functional data types

Nếu 15–20 use case đều có cùng mẫu `Result`, `Validation`, `mapError`, `traverse` và conversion, một thư viện control types có thể giảm code tự viết và giúp nhóm dùng luật chung.

Điều kiện: **error model vẫn phải là kiểu miền**, interop được thử nghiệm, và nhóm chấp nhận chi phí dependency.

### Phương án C: mô hình reactive/effect

Nếu hầu hết upstream/downstream là API async, dữ liệu đến dưới dạng stream liên tục và cần backpressure/cancellation, một runtime reactive phù hợp có thể giúp mô hình hóa chính xác hơn. Nhưng cần thiết kế lại thread scheduling, resource scopes, retry và monitoring.

**Không thể khẳng định B hoặc C tốt hơn A chỉ từ sơ đồ.** Một quyết định thiết kế phải dựa trên **nhu cầu lặp lại và bằng chứng test/vận hành**.

## 30. Một chương trình Java 17 tự chứa để thử `Result`

Ví dụ này minh họa **không cần dependency ngoài** vẫn có thể mô hình hóa một luồng gồm nhiều bước có lỗi. Lưu bằng tên `ContextChoiceLab.java`.

~~~java
import java.util.Objects;
import java.util.function.Function;

public final class ContextChoiceLab {
    private ContextChoiceLab() {}

    sealed interface Result<T, E> permits Ok, Err {
        <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        );
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }

    record Issue(String code) {
        public Issue {
            Objects.requireNonNull(code, "code");
        }
    }

    static Result<Integer, Issue> parseQuantity(String text) {
        if (text == null) {
            return new Err<>(new Issue("REQUIRED"));
        }
        try {
            return new Ok<>(Integer.parseInt(text.trim()));
        } catch (NumberFormatException ex) {
            return new Err<>(new Issue("NOT_INTEGER"));
        }
    }

    static Result<Integer, Issue> requirePositive(Integer q) {
        if (q <= 0) {
            return new Err<>(new Issue("NOT_POSITIVE"));
        }
        return new Ok<>(q);
    }

    static Result<Long, Issue> calculateCents(
        Integer quantity,
        long unitPriceCents
    ) {
        if (unitPriceCents < 0L) {
            return new Err<>(new Issue("NEGATIVE_PRICE"));
        }
        try {
            return new Ok<>(
                Math.multiplyExact(
                    quantity.longValue(), unitPriceCents
                )
            );
        } catch (ArithmeticException ex) {
            return new Err<>(new Issue("OVERFLOW"));
        }
    }

    static Result<Long, Issue> priceLine(
        String quantityText,
        long unitPriceCents
    ) {
        return parseQuantity(quantityText)
            .flatMap(ContextChoiceLab::requirePositive)
            .flatMap(quantity ->
                calculateCents(quantity, unitPriceCents)
            );
    }

    public static void main(String[] args) {
        Result<Long, Issue> valid = priceLine("2", 50_000L);
        Result<Long, Issue> invalid = priceLine("abc", 50_000L);

        if (!valid.equals(new Ok<>(100_000L))) {
            throw new AssertionError("expected success");
        }
        if (!invalid.equals(new Err<>(new Issue("NOT_INTEGER")))) {
            throw new AssertionError("expected parse failure");
        }

        System.out.println(valid);
        System.out.println(invalid);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Chạy trong thư mục có file vừa lưu:

~~~bash
javac --release 17 ContextChoiceLab.java
java ContextChoiceLab
~~~

Kết quả mong đợi về mặt giá trị:

~~~text
Ok[value=100000]
Err[error=Issue[code=NOT_INTEGER]]
ALL CHECKS PASSED
~~~

**Điểm chính của workshop:** một kiểu `Result` nhỏ có thể đủ khi luồng còn đơn giản. Nhưng nếu hệ thống bắt đầu cần error accumulation, generic traverse, mapError, async composition và nhiều luật, việc tiếp tục mở rộng code nội bộ có thể **đắt hơn dùng thư viện đã được kiểm chứng**.

### Khi demo không còn đủ để production

Hệ thống thật cần xét thêm validation độc lập, representation cho lỗi hạ tầng, observability, serialization, exception causes, bảo mật dữ liệu và chính sách mở rộng. **Không sao chép `Issue(String)` làm error schema toàn hệ thống chỉ vì ví dụ biên dịch được.**

## 31. Chiến lược adoption theo từng bước

Một đề xuất “tất cả service chuyển sang thư viện X” có phạm vi lớn và rủi ro cao. Một chiến lược an toàn hơn:

1. **Đặt tên vấn đề:** ba luồng cụ thể đang có boilerplate/lỗi thiết kế gì?
2. **Chốt hợp đồng:** absence, errors, cancellation, resource, concurrency, null policy.
3. **Đo baseline:** số chỗ lặp, độ dài stack trace, tỷ lệ bug và test.
4. **Thử một feature nhỏ:** chọn một module, không đổi nhiều dependency cùng lúc.
5. **Duy trì adapter:** converter ở boundary giữa kiểu miền/JDK và kiểu thư viện.
6. **Viết tests:** luật map/flatMap, lỗi, edge cases, interop, resource.
7. **Review với nhóm:** người không viết PoC có đọc và gỡ lỗi được không?
8. **Đo hiệu năng thực:** nếu nằm trên đường chạy nóng hoặc pipeline async.
9. **Lưu quyết định:** tài liệu tại sao chọn, phạm vi sử dụng, tiêu chí rollback.
10. **Mở rộng sau khi có bằng chứng:** không bắt buộc chuyển đổi mọi use case.

### Quy định rõ “không làm”

Trong quá trình chuyển đổi, một nguyên tắc là **không thay luôn semantics lỗi** chỉ để phù hợp kiểu thư viện. Ví dụ:

~~~text
Trước migration: 404 → Optional.empty
Sau migration: 404 → Err(UpstreamFailure)
~~~

Đây là **thay đổi hợp đồng nghiệp vụ**, không chỉ là refactor API. Nếu muốn đổi, phải có quyết định, cập nhật test và consumer.

### Tránh hỗn hợp không kiểm soát

Một codebase dùng `Optional`, `Option`, `Either`, `Try`, `Result` và `CompletableFuture` ở khắp mọi tầng có thể tăng **chi phí chuyển kiểu** hơn giá trị abstraction. Khi chọn một thư viện, hãy đặt **nguyên tắc sử dụng và vùng sở hữu**.

## 32. Các trường hợp có thể giữ lại Java chuẩn rất lâu

Không dùng thư viện ngoài vẫn có thể là quyết định thiết kế có chất lượng:

### CRUD application đồng bộ

Đọc, validate, ghi dữ liệu với transaction rõ ràng. Domain có thể dùng records và helper thuần; adapter dùng exception có kiểu. `Optional` hợp lý cho lookup; `try-with-resources` hoặc resource management của framework giúp lifecycle.

### Tác vụ batch xử lý một lần

Đọc file → parse → transform → xuất kết quả. Dùng `Stream`, vòng lặp, `Files.lines`, `Collector` và sealed error types khi đủ. Việc áp dụng effect runtime riêng có thể không giải quyết vấn đề mới.

### Thư viện công khai cho nhiều JVM consumers

Giữ API dễ dùng bằng JDK types có thể giảm phụ thuộc của consumer. Nội bộ có thể sử dụng kiểu khác nhưng conversion tại boundary rõ.

### Thuật toán thuần chuyên biệt

Một cây AST dùng `sealed Expr` và `foldExpr` riêng; không cần một hệ higher-kinded types lớn nếu chỉ có năm constructor và vài algebra. Khi thư viện không cung cấp giá trị tái sử dụng đáng kể, code chuyên biệt có thể **dễ bảo trì hơn**.

## 33. Những trường hợp thư viện ngoài có thể tạo lợi thế rõ ràng

### A. Nhiều form có quy tắc lỗi nhất quán

Nếu hàng trăm trường của nhiều form cần `mapN`, validation tích lũy lỗi với thứ tự và policy chung, một thư viện Validation giảm lặp và giúp thống nhất test.

**Điều kiện:** xác định lỗi nào độc lập, lỗi nào phải dừng ngay; không gộp exception I/O vào cùng kiểu form error vô tội vạ.

### B. Một nền tảng reactive đã được chọn

Nếu HTTP server, database driver, messaging và metrics đều vận hành theo mô hình publisher, thư viện reactive có thể giúp nhất quán cancellation, data flow và scheduler. Đưa một service mới vào hệ sinh thái đó thường ít chi phí hơn tự viết một bridge phức tạp.

**Điều kiện:** đội hiểu backpressure, hot/cold, retry, context propagation, khả năng quan sát và giới hạn.

### C. Nhiều effect có yêu cầu resource/cancellation nghiêm ngặt

Nếu application có rất nhiều workflow acquire–use–release, concurrency và cancellation, một effect abstraction với runtime có hợp đồng chặt có thể đáng giá.

**Điều kiện:** kiểm chứng hỗ trợ Java/framework thực tế, model lỗi và tài nguyên, năng lực vận hành. Không nên suy rằng mọi thư viện tự giải quyết transaction DB hoặc exactly-once processing.

### D. Cùng một kiểu dữ liệu đại số được dùng xuyên thư viện

Nếu toàn team đã thành thạo `Either`/`Validation` và dùng nhất quán ở nhiều module, typeclass-style combinators có thể giúp API đáng dự đoán hơn.

**Điều kiện:** không lan truyền kiểu thư viện qua mọi public boundary một cách tình cờ.

## 34. Đánh giá bằng ma trận quyết định, không chỉ bằng sở thích

Một nhóm có thể dùng thang đo `0–3` (0: chưa đáp ứng, 3: rất tốt) cho từng phương án. Đây chỉ là một công cụ **tổ chức thảo luận**, không phải công thức chấm điểm tuyệt đối.

| Tiêu chí | JDK thuần | Kiểu miền nội bộ | Thư viện ngoài |
| --- | --- | --- | --- |
| Phù hợp chính sách lỗi đặc thù | Phụ thuộc helper | Có thể thiết kế trực tiếp | Phụ thuộc interop/mapping |
| Boilerplate của pattern lặp | Có thể nhiều | Trung bình nếu đầu tư | Có thể thấp nhờ combinators |
| Độ quen thuộc với người dùng Java | Thường cao | Cần học kiểu miền | Cần học API và semantics |
| Chi phí dependency ngoài | Không | Không | Có |
| Gánh nặng bảo trì kiểu generic | Ít | Có thể cao nếu tự mở rộng | Chuyển sang đánh giá vendor/community |
| Hỗ trợ workflow async/reactive | `CompletableFuture`/`Flow` cơ bản | Phải tự viết thêm | Có thể mạnh nếu chọn đúng loại |
| Kiểm soát API public | Dễ giữ JDK types | Dễ giữ domain types | Cần adapter/versioning |
| Risk của resource/cancellation | Tùy cách dùng | Tự chịu trách nhiệm | Phải kiểm tra hợp đồng/runtime |

### Một phương án chấm điểm có trọng số

Nếu muốn dùng điểm, có thể quy định:

\[
Score(option)=\sum_i weight_i\times rating_i(option)
\]

Nhưng cần:

1. **Tiêu chí bắt buộc** là hard gate (ví dụ Java 17 compatible, license hợp lệ, không lộ dữ liệu).
2. Thang điểm phải có **bằng chứng** chứ không điền theo cảm tính.
3. Trọng số phản ánh **workload và rủi ro thực tế**, không chỉ niềm yêu thích FP.
4. Được phép kết luận “chưa đủ dữ liệu, làm PoC” thay vì ép ra một người thắng.

Một phương án có điểm cao nhưng **vi phạm license hoặc cancellation contract bắt buộc** vẫn phải bị loại.

## 35. Những sai lầm thường gặp khi chọn kiểu ngữ cảnh

| Nhận định hoặc cách viết | Vấn đề thực sự | Cách làm tốt hơn |
| --- | --- | --- |
| “Mọi hàm phải trả Monad.” | Monad là một abstraction, không phải mục tiêu nghiệp vụ | Dùng kiểu đơn giản khi phù hợp |
| “Chỉ cần `Optional` cho mọi lỗi.” | Absence và failure là hai nghĩa khác nhau | Dùng error type/exception khi cần |
| “Bất kỳ lỗi nào cũng đưa vào `Err(String)`.” | Mất phân loại, khó retry/hiển thị | Sealed error cases, error codes |
| “Có `map` thì chắc chắn là Functor đúng luật.” | Tên phương thức không đảm bảo luật | Test identity/composition |
| “Có `flatMap` thì thư viện tự làm code thuần.” | Callback vẫn có thể I/O hoặc mutate | Đặt boundary hiệu ứng rõ |
| “Validation cũng giống Result, chỉ khác tên.” | Fail-fast và tích lũy lỗi có hợp đồng khác | Chọn theo độc lập giữa các kiểm tra |
| “Tích lũy càng nhiều lỗi càng tốt.” | Lỗi hạ tầng, auth có thể cần dừng ngay | Phân loại lỗi theo trách nhiệm |
| “Reader giúp khỏi cần biết dependency.” | Environment quá rộng có thể che phụ thuộc | Parameter/constructor injection hoặc Reader nhỏ |
| “State monad giúp transaction DB an toàn.” | Truyền state thuần không có isolation/commit | Dùng transaction và concurrency primitives |
| “Writer nghĩa là audit đã ghi.” | Nó có thể chỉ chứa command/trace dưới dạng dữ liệu | I/O ở shell, test persistence riêng |
| “Supplier là IO Monad hoàn chỉnh.” | Không có resource/cancellation/retry contract | Dùng đúng API hoặc effect abstraction khi thật cần |
| “`supplyAsync` biến I/O thành nonblocking.” | Blocking call vẫn giữ executor worker | Async client hoặc I/O executor bounded |
| “`CompletableFuture.cancel(true)` chắc chắn interrupt.” | Không phải bảo đảm của CompletableFuture | Cancellation/timeout theo API nguồn |
| “Reactive luôn nhanh hơn Stream.” | Workload, scheduler, buffer và I/O chi phối | Đo trên tải đại diện |
| “Mọi reactive source đều backpressure như nhau.” | Demand semantics khác theo loại stream | Đọc hợp đồng Publisher/Observable |
| “Chọn Reactor vì muốn `Either`.” | Nhầm nhóm tính năng | Chọn theo nhu cầu thực |
| “Chọn Vavr vì muốn xử lý HTTP streaming.” | Kiểu control và reactive runtime khác nhau | Dùng công cụ đúng vấn đề |
| “Thư viện phổ biến thì khỏi cần kiểm chứng.” | Phiên bản, license, compatibility có thể khác | Review dependency/version/security |
| “Library có `Resource` nghĩa là release luôn đúng.” | Cần xét nhánh lỗi/cancel, multiple acquisition | Integration tests resource lifecycle |
| “Không bao giờ để kiểu thư viện xuất hiện ở API public.” | Có API mà ngữ cảnh reactive chính là hợp đồng | Chọn boundary theo consumer |
| “Bọc mọi thư viện sau 10 adapter.” | Tăng boilerplate và che semantics | Bọc những chỗ có giá trị ổn định |
| “Thêm nhiều layer `Option↔Optional` sẽ linh hoạt hơn.” | Chuyển kiểu có thể xóa nghĩa lỗi/empty/cancel | Giảm conversions và test từng bridge |
| “Số dòng giảm là bằng chứng thiết kế tốt.” | Code khó debug/triển khai vẫn tệ | Đo tổng chi phí hiểu, test, vận hành |
| “Pure function là không ném exception.” | Hàm thuần vẫn có thể có lỗi xác định | Định nghĩa hợp đồng lỗi |
| “Type class giúp tự động chạy song song.” | Luật kết hợp khác lịch thực thi | Đặt concurrency riêng |
| “Hiệu năng của wrapper đoán được từ số `new`.” | JIT/escape/GC thay đổi allocation thật | Profile, benchmark đúng workload |
| “PoC happy path đủ để chọn dependency.” | Thiếu failure/cancel/cleanup/interop | Thử cả trường hợp lỗi và tải |
| “Áp một thư viện cho mọi module để đồng nhất.” | Có thể mang sai abstraction vào domain đơn giản | Chính sách adoption theo use case |
| “Chuyển `404→Err` chỉ là đổi kiểu.” | Có thể đổi hành vi mà caller dựa vào | Migration dựa trên contract |
| “Tự viết thư viện Result chỉ có vài dòng.” | Laws, interop, ergonomics, compatibility tạo chi phí lâu dài | Chỉ tự viết khi scope nhỏ và rõ |

Điều đáng lo nhất không phải dùng thư viện quá mạnh, mà là **đổi cách hiểu hệ thống mà không nhận ra**: lỗi bị đổi thành empty, command bị thực hiện hai lần do retry, hoặc tài nguyên không được đóng khi task bị hủy.

## 36. Bài tập thực hành

Các bài dùng **Java 17**. Với mỗi bài, hãy nêu: **vấn đề, hợp đồng input/output/error, phương án ít phức tạp nhất, lý do bác bỏ phương án khác, test cần thiết**. Khi đề bài đề cập thư viện ngoài, không bắt buộc cài ngay; phần quyết định cần được hoàn tất về mặt thiết kế trước.

### Bài 1 — Phân loại các ngữ cảnh

Ghép mỗi tình huống với một kiểu phù hợp:

1. Nickname có thể chưa được thiết lập.
2. Đọc file cấu hình có thể lỗi permission.
3. Ba trường form đều cần kiểm tra và hiển thị mọi lỗi.
4. Một HTTP request trả kết quả về sau.
5. Một thuật toán cần truyền state bộ đếm.
6. Một phép tính thuần phụ thuộc ngưỡng chiết khấu.

Có được nhiều phương án hợp lệ không? Hãy giải thích tiêu chí chọn thay vì chỉ liệt kê tên kiểu.

### Bài 2 — Khi `Optional` đã đủ

Một service có hàm `findNickname(userId)`. Khi nickname không có, UI hiển thị mặc định. Hãy viết code dùng `Optional` và `orElseGet`. Giải thích tại sao không cần `Either` nếu không có lỗi nghiệp vụ mà caller cần phân biệt.

### Bài 3 — Không che lỗi hạ tầng thành empty

Repository `findCustomerById` có ba trạng thái: tìm thấy, không tìm thấy, DB timeout. Hãy mô hình hóa bằng:

1. `Optional<Customer>` + exception hạ tầng.
2. `Result<Optional<Customer>,LookupError>`.

So ưu/nhược của hai chữ ký và nêu test riêng cho cả ba trường hợp.

### Bài 4 — Luật `Result.map`

Tự viết một `Result<T,E>` tối thiểu, kiểm tra hai luật Functor cho những hàm thuần xử lý số nguyên:

~~~text
map(id, r) == r
map(g ∘ f, r) == map(g, map(f, r))
~~~

Thử cả `Ok` và `Err`. Chọn các hàm trả giá trị không null và không tràn số trong tập thử để luật có tiền đề rõ.

### Bài 5 — Ba luật Monad

Bổ sung `flatMap` vào `Result`. Kiểm tra left identity, right identity và associativity trên một tập input có cả success và error. Không dùng callback ghi log/DB làm hàm thử. Nếu mapper trả null, hợp đồng của Result nên làm gì và vì sao?

### Bài 6 — Parse và validate dependent steps

Một giá trị `quantityText` phải parse thành `int` trước khi kiểm tra dương. Hãy viết pipeline fail-fast bằng `flatMap`. Thử `"abc"`, `"0"`, `"2"` và chứng minh bước tính subtotal không chạy khi đã có lỗi parse.

### Bài 7 — Validation tích lũy

Form có email, age, address. Hãy viết hai phương án:

1. Dùng `Result.flatMap` fail-fast.
2. Gom lỗi từ ba kiểm tra độc lập.

Cho cả ba trường đều sai, so kết quả. Nêu trường hợp không được gom lỗi vì bước sau phụ thuộc một giá trị chưa parse được.

### Bài 8 — Khi không cần Validation library

Một form có đúng hai trường, một lần validate trong toàn codebase. Phân tích chi phí viết sealed `Validation<T,E>` có `mapN` so với một hàm trả `List<FieldError>` và giá trị khi thành công. Đề xuất tiêu chí **khi nào** tái đánh giá quyết định.

### Bài 9 — Dependency injection hay Reader?

Một hàm `isEligibleAt(order,config,now)` được gọi ở ba nơi. Viết bản truyền tham số thường và bản trả `Function<Environment,Boolean>`. Bản nào dễ đọc hơn với quy mô này? Khi 30 phép tính đều dùng cùng environment, câu trả lời có thể khác không?

### Bài 10 — State thuần và concurrency thực

Viết `allocateLabel: int -> Step<int,String>`, nối ba lần và kiểm tra ID không trùng trong một chuỗi tuần tự. Giải thích vì sao cách ấy **không tự cấp ID duy nhất** khi nhiều request khác nhau cùng gọi với trạng thái bắt đầu giống nhau.

### Bài 11 — Writer và command auditing

Viết một phép tính trả `WithTrace<Decision>` cùng danh sách `AuditCommand` bất biến. Kiểm tra nội dung command mà không gửi network. Sau đó thiết kế shell gửi audit: điều gì xảy ra nếu gửi thất bại? Writer có bảo đảm exactly-once không?

### Bài 12 — Supplier không phải effect runtime

Dùng `Supplier<String>` có hành động tăng counter. Gọi `get` hai lần và mô tả kết quả. Sau đó thảo luận nhu cầu bổ sung khi công việc cần **timeout, cancellation và giải phóng connection**. Tại sao một lambda trì hoãn không tự cung cấp những điều đó?

### Bài 13 — Future lồng nhau

Cho `fetchCustomerAsync` trả `CompletableFuture<Customer>` và `fetchOrdersAsync` trả `CompletableFuture<List<Order>>`. Viết pipeline bằng `thenCompose`, so với `thenApply` và giải thích vì sao biến thể sau có thể tạo future lồng nhau.

### Bài 14 — Cancellation và giới hạn tác vụ

Một batch dùng `CompletableFuture.supplyAsync` để gọi JDBC đồng bộ. Hãy nêu executor nên thuộc về ai, queue giới hạn ra sao, timeout ở đâu và vì sao `cancel(true)` không phải cam kết JDBC đã dừng tức thì.

### Bài 15 — Stream hay reactive?

So hai workload:

- Đọc `List<Order>` 500 phần tử, lọc và tạo summary.
- Tiếp nhận nguồn message liên tục, có consumer chậm cần điều tiết lượng message.

Chọn `Stream`/`CompletableFuture`/reactive publisher phù hợp, giải thích backpressure và chi phí vận hành.

### Bài 16 — Resource safety

Viết `countLines(Path)` dùng `Files.lines` và `try-with-resources`. Thảo luận cách test stream được đóng nếu thao tác đọc thất bại. Nếu chuyển sang xử lý async, cần thiết kế lại scope/resource lifecycle thế nào?

### Bài 17 — Thứ tự lồng context

Giải thích sự khác nhau về ngữ nghĩa giữa:

~~~text
Optional<List<Customer>>
List<Optional<Customer>>
CompletableFuture<Result<Customer, Error>>
Result<CompletableFuture<Customer>, Error>
~~~

Viết một ví dụ nghiệp vụ cho từng kiểu, nêu vị trí báo lỗi hoặc thiếu dữ liệu. Không chỉ giải thích bằng cách đọc generic type từ trái qua phải.

### Bài 18 — Thư viện data types hay reactive runtime?

Một team cần tích lũy lỗi form ở 40 use case và một service khác xử lý event stream thời gian thực. Hãy đề xuất **hai đánh giá thư viện riêng**, không ép dùng một thư viện chỉ vì cùng được gọi là “functional”.

### Bài 19 — Proof of concept và thử nghiệm có bằng chứng

Thiết kế PoC so Java 17 thuần với một thư viện `Either`/`Validation` ứng viên. Nêu bộ test bắt buộc: giá trị, lỗi tích lũy, conversion, luật map/flatMap, compatibility, allocations nếu nóng và khả năng debug stack trace.

### Bài 20 — Migration không làm đổi contract

Một API công khai `findCustomer` đang trả `Optional<Customer>` và có exception hạ tầng. Nội bộ chuyển sang `Result`. Hãy thiết kế adapter giữ API bên ngoài như cũ. Với mỗi trạng thái `Ok(Some)`, `Ok(None)` và `Err`, xác định mapping; nêu test chống lỗi đổi `Err` thành empty.

### Bài 21 — Quyết định có dùng thư viện ngoài

Một nhóm gồm bốn lập trình viên, một backend Java 17, 30 endpoint đồng bộ và ba kiểu lỗi đơn giản. Chưa có reactive framework. Hãy đánh giá nhu cầu thư viện FP ngoài bằng ma trận ở mục 34, nêu phương án bắt đầu và điều kiện phải xem xét lại trong tương lai.

### Bài 22 — Tình huống ngược lại

Một nền tảng đã dùng Reactor rộng rãi, có rất nhiều nguồn publisher, yêu cầu propagate cancellation, deadline và request context. Một module mới dùng `CompletableFuture` rồi convert qua lại tại bảy tầng. Đề xuất mô hình giảm conversions, kế hoạch test và boundary hợp lý.

### Bài 23 — Kiểm tra tính hợp lệ của thư viện

Chuẩn bị checklist đánh giá một dependency chưa được duyệt: Java 17, license, bảo trì, security advisories, release policy, documentation, interop, tests, benchmark, observability và cách rollback. Phân biệt **tiêu chí loại ngay** với **tiêu chí có thể chấm điểm**.

### Bài 24 — Viết bản ghi quyết định kiến trúc

Viết một Architecture Decision Record ngắn cho câu hỏi “Dùng sealed Result nội bộ hay thêm thư viện functional data types?” gồm: bối cảnh, phương án, quyết định, lý do, hệ quả, test, tiêu chí đánh giá lại. Không được tuyên bố kết luận bằng một benchmark tưởng tượng.

## 37. Mẫu Architecture Decision Record (ADR)

Một quyết định bền vững nên được viết thành tài liệu ngắn, không chỉ nằm trong một pull request. Ví dụ:

~~~text
ADR: Mô hình hóa lỗi parse/validation cho dịch vụ đặt hàng
Status: Proposed

Context:
  - Java 17, 8 use case xử lý lỗi có kiểu.
  - Đã có Optional và sealed error types.
  - Có yêu cầu phân biệt NOT_FOUND và DB_UNAVAILABLE.

Options:
  A. Exceptions + Optional theo convention hiện tại
  B. Sealed Result<T,OrderError> nhỏ của domain
  C. Thư viện functional data types ngoài

Decision:
  Thử B trong một use case có error cases được mô tả;
  chưa thay API công khai và chưa đưa C thành dependency toàn ứng dụng.

Why:
  Cần nhiều bước fail-fast có lỗi có kiểu.
  Chưa có nhu cầu mapN/traverse trên diện rộng.
  Team đã hiểu sealed hierarchy và Java chuẩn.

Consequences:
  Phải tự test map/flatMap, null policy và interop.
  Khi lỗi tích lũy hoặc helpers lặp qua nhiều module,
  phải xem lại chi phí tự bảo trì.

Validation:
  Unit tests, error mapping tests, three laws,
  contract test API, debug review với người không viết PoC.

Review triggers:
  > 15 use case có code lặp;
  cần Validation tích lũy;
  integration với framework mới thay đổi hợp đồng.
~~~

Các ngưỡng `8`, `15` là **giả định minh họa để ghi quyết định**, không phải tiêu chuẩn áp dụng mọi dự án. Mỗi nhóm tự xác định trigger theo chi phí quan sát thực.

## 38. Checklist trước khi thêm kiểu ngữ cảnh hoặc thư viện FP

1. **Nhu cầu có thật và lặp lại không?** Hay chỉ là sở thích về cú pháp?
2. **Context đang mô tả điều gì?** Absence, failure, validation, environment, state, effect, async hay stream?
3. **Những trường hợp nào không được trộn?** Không tìm thấy vs lỗi hạ tầng, lỗi form vs lỗi hệ thống?
4. **Bước xử lý có phụ thuộc kết quả trước không?** Nếu có, fail-fast/flatMap phù hợp?
5. **Có kiểm tra độc lập cần gom lỗi không?** Nếu có, Validation/applicative đáng cân nhắc?
6. **Java 17 đã có API đủ dùng chưa?** Optional, records, sealed types, Stream, CompletableFuture, try-with-resources?
7. **Một sealed domain type có thể giải quyết vấn đề không?** Có cần thực sự tái sử dụng map/flatMap?
8. **Nếu tự viết Result, đã test luật chưa?** Identity, composition, monad laws, null và lỗi?
9. **Có side effect ẩn trong callback không?** Tên `map` không tự bảo đảm purity.
10. **Có những nguồn thời gian/random/cấu hình ẩn không?** Parameter injection đã đủ chưa, hay cần Reader?
11. **State thuần có bị hiểu nhầm là transaction/concurrency safety không?**
12. **Writer/trace có bị coi là audit đã gửi thành công không?**
13. **Supplier có bị coi là effect runtime đầy đủ không?** Có resource/cancellation/checked error contract?
14. **Async flow có thực sự cần reactive stream không?** Hay chỉ cần CompletableFuture?
15. **Nếu có stream, demand/backpressure và buffer có được định nghĩa không?**
16. **Eager/lazy và hot/cold semantics có rõ không?** Có nguy cơ thực thi lại hiệu ứng?
17. **Lỗi và cancellation có lan qua các conversions không?** Không để lỗi thành empty.
18. **Đã xét resource scope và cleanup khi fail/cancel chưa?**
19. **Thư viện có đúng JDK, framework, license và security policy không?**
20. **Team có thể review/debug/on-call không?** Có training và tài liệu hợp đồng?
21. **Public API có bị khóa vào thư viện không?** Nếu có, đó có phải lựa chọn có chủ đích?
22. **Có quá nhiều lần convert giữa Optional/Option/Mono/Future/Result không?**
23. **Test có phủ luật, lỗi, cancellation, resource và interop không?**
24. **Đã đo workload đúng nếu hiệu năng là lý do chọn không?** Không đoán từ số wrapper.
25. **Có bản PoC so với baseline Java chuẩn không?** Không chỉ happy path.
26. **ADR có nêu lý do và điều kiện đánh giá lại không?**
27. **Có kế hoạch rollback/loại bỏ dependency khi cần không?**
28. **Lợi ích dài hạn có lớn hơn chi phí học tập và bảo trì không?**

## 39. Ghi nhớ

**Kiểu ngữ cảnh không phải phụ kiện bắt buộc của lập trình hàm.** Nó có ý nghĩa khi một chương trình cần mô hình hóa **cách giá trị được tạo, thiếu, thất bại, phụ thuộc, trì hoãn hoặc kết hợp**, và khi các phép hợp thành có luật thống nhất giúp giảm sai sót thật sự.

**Java 17 đã đủ cho rất nhiều trường hợp:** `Optional` cho absence, `record` và `sealed interface` cho mô hình miền, `Stream` cho các pipeline dữ liệu, `CompletableFuture` cho kết quả tương lai, `Clock`/tham số tường minh cho tính thuần, `try-with-resources` cho resource đồng bộ. Một `Result` nhỏ hoặc sealed domain result có thể đủ cho vài luồng lỗi. `Validation`, `Reader`, `State`, `Writer` và những kiểu effect phức tạp hơn chỉ nên được thêm khi **hợp đồng và nhu cầu tái sử dụng chứng minh giá trị**.

**Thư viện ngoài đáng chọn khi giải quyết đúng một nhóm vấn đề lặp lại, có khả năng tương tác tốt và tổng chi phí chấp nhận được.** Control types, reactive streams và effect runtimes có mục tiêu khác nhau; đừng đánh đồng chúng. Luôn xem xét phiên bản Java, khả năng debug, license, vận hành, cancellation, tài nguyên, hiệu năng và phạm vi kiểu thư viện bị lộ ra public API.

Trong **FUNCTIONAL_PROGRAMMING**, hiểu Functor/Applicative/Monad giúp nhận ra các quy tắc hợp thành đúng đắn; nhưng chất lượng thiết kế đến từ việc **chọn abstraction nhỏ nhất đủ diễn đạt ngữ nghĩa nghiệp vụ**, giữ tác dụng phụ ở boundary có thể kiểm thử, và ghi lại bằng chứng để quyết định có thể được đánh giá lại. **Một thiết kế đơn giản, đúng và rõ ràng vẫn tốt hơn một chuỗi toán tử hàm đẹp mắt nhưng làm mờ lỗi và chi phí vận hành.**
