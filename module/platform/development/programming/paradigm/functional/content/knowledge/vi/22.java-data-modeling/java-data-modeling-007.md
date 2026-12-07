# Xây dựng kiểu tùy chọn hoặc kết quả lỗi bằng record và sealed interface

## 1. Vì sao nên mô hình hóa “có thể thiếu” và “có thể lỗi” thành kiểu dữ liệu?

Trong một ứng dụng Java, không phải phép tính nào cũng trả được giá trị mong muốn. Tìm một tài khoản có thể **không tìm thấy**; parse một số có thể **không hợp lệ**; kiểm tra đơn hàng có thể **bị từ chối** với mã lỗi cụ thể. Một cách viết quen thuộc là trả `null` hoặc ném ngoại lệ:

```java
static Integer parseQuantity(String text) {
    try {
        return Integer.valueOf(text);
    } catch (NumberFormatException ex) {
        return null;
    }
}
```

Cách này ngắn nhưng có những hạn chế: `null` không cho biết lý do, nơi gọi dễ quên kiểm tra, và chữ ký `Integer` không thể hiện rõ khả năng thiếu giá trị. Dùng exception cho mọi lỗi kiểm tra hợp lệ có thể khiến luồng nghiệp vụ bình thường phụ thuộc vào cơ chế ngoại lệ.

Trong Functional Programming, ta có thể coi **trạng thái thành công, vắng mặt và thất bại là dữ liệu**. Hai kiểu tổng quát hữu ích là:

- **`Option<T>`:** có giá trị `T` hoặc không có giá trị.
- **`Result<T,E>`:** thành công với `T` hoặc thất bại với lỗi có kiểu `E`.

```text
Option<T>
  ├── Some<T>(value)
  └── None<T>()

Result<T,E>
  ├── Ok<T,E>(value)
  └── Err<T,E>(error)
```

Từ Java 17, chúng ta có thể dùng **`record`** và **`sealed interface`** để biểu diễn các lựa chọn này một cách tường minh:

- `record` biểu diễn dữ liệu có cấu trúc, tự tạo constructor, accessor, `equals`, `hashCode` và `toString`.
- `sealed interface` giới hạn những kiểu được phép trực tiếp triển khai interface, làm các nhánh của mô hình trở nên **đóng và có thể liệt kê**.
- Generic type cho phép dùng cùng mô hình với nhiều kiểu giá trị và lỗi.
- `map`, `flatMap` và `fold` kết nối các bước theo kiểu hàm, tránh kiểm tra nhánh lặp lại.

Bài này thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**, hướng tới tư duy lập trình hàm ở cấp mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, Functor/Monad và sự tách biệt tác dụng phụ. Ví dụ chính dùng **Java 17 trở lên**; khi nhắc tới pattern matching trong `switch`, chúng ta ghi rõ yêu cầu Java 21.

### Sau bài học bạn cần làm được

1. Tạo một kiểu `Option<T>` và `Result<T,E>` **đóng về số nhánh**, có constructor giữ bất biến.
2. Dùng `fold` để xử lý đủ các trường hợp, rồi xây `map` và `flatMap` với kiểu an toàn.
3. Phân biệt lỗi nghiệp vụ, giá trị thiếu, `null` và exception.
4. Thiết kế mã lỗi bằng record/enum, không đánh mất thông tin khi biến đổi.
5. Biết record bất biến ở mức **các field** chứ không mặc nhiên bất biến sâu.
6. Áp dụng vào một quy trình parse, xác thực và lập báo giá không cần I/O.
7. Hiểu giới hạn của Generic, Pattern Matching, Java `Optional` và xử lý bất đồng bộ.
8. Viết kiểm thử bảo vệ luật Functor/Monad và các điều kiện biên.

## 2. Đại số kiểu dữ liệu: kiểu tổng thay cho trạng thái ngầm

Kiểu `Result<T,E>` là một **sum type** (*kiểu tổng*): một giá trị thuộc **đúng một** trong hai khả năng.

```text
Result<T,E> = Ok(T) + Err(E)
```

Dấu cộng ở đây không phải phép cộng số học. Nó biểu diễn một lựa chọn giữa các nhánh.

Một record chứa cả giá trị và lỗi theo kiểu “tất cả đều nullable” dễ tạo các trạng thái mâu thuẫn:

```java
record WeakOutcome<T>(
    T value,
    String error
) {}
```

Đối tượng này có thể là:

- `value != null` và `error == null`: có vẻ thành công.
- `value == null` và `error != null`: có vẻ thất bại.
- `value == null` và `error == null`: không rõ ý nghĩa.
- `value != null` và `error != null`: vừa thành công vừa lỗi?

Với sum type, cấu trúc dữ liệu hướng người dùng tới **một nhánh cụ thể**:

```text
Result<Order, Problem>
    ├── Ok<Order, Problem>(order)
    └── Err<Order, Problem>(problem)
```

Bởi vậy, ta tránh việc một object chứa cùng lúc “có dữ liệu thành công” và “có lỗi” mà không có quy tắc rõ.

### 2.1. Khái niệm product type trong từng nhánh

Một `record` như:

```java
record Problem(String field, String code) {}
```

gói **cả hai trường** thành một giá trị. Đây là cách nhìn của **product type**: một giá trị gồm nhiều thành phần.

Kết hợp product type ở các nhánh với sum type ở tầng ngoài giúp diễn đạt:

```text
Result<Order, Problem>

= lựa chọn giữa
  ├── Order(sku, quantity)
  └── Problem(field, code)
```

Mô hình làm rõ ý nghĩa của dữ liệu trước khi viết điều kiện điều khiển luồng.

## 3. `record` và `sealed interface` đem lại những gì?

### 3.1. Record: dữ liệu có cấu trúc, không phải mọi loại bất biến

```java
record Customer(String id, String email) {}

Customer customer =
    new Customer("C-001", "c@example.test");

System.out.println(customer.id());
System.out.println(customer.email());
```

Record tự cung cấp accessor `id()`, `email()`, constructor chuẩn, `equals`/`hashCode` theo thành phần và `toString`. Các component field của record là `private final`. Ta không thể gán lại chúng sau khi được khởi tạo.

Tuy nhiên, nếu thành phần là `List` hoặc một object mutable, record **không tự sao chép sâu hoặc đóng băng** object đó. Phần này sẽ được xử lý riêng ở mục về bất biến.

### 3.2. Sealed interface: giới hạn các nhánh được phép

```java
sealed interface Choice
    permits Choice.Yes, Choice.No {

    record Yes() implements Choice {}
    record No() implements Choice {}
}
```

Chỉ những kiểu được liệt kê trong `permits` mới được phép **trực tiếp** triển khai `Choice`. Với ví dụ này, `Yes` và `No` là record nên mặc định final; mã ngoài không thể thêm một nhánh thứ ba chỉ bằng cách `implements Choice`.

Trong Java, một lớp trực tiếp kế thừa/triển khai sealed type phải khai báo một trong các trạng thái thích hợp `final`, `sealed` hoặc `non-sealed`; record vốn mặc định final nên không cần thêm từ khóa.

### 3.3. Giới hạn của sealed type

Sealed interface bảo đảm **tập nhánh trực tiếp được đóng** theo khai báo. Nếu một nhánh cho phép `non-sealed` thì từ đó có thể mở thêm nhánh kế thừa. Vì thế không thể suy “mọi sealed interface trên thế giới chỉ có đúng vài lớp runtime” mà không xét từng nhánh được phép.

Trong hai mô hình của bài này, chúng ta chọn **mọi nhánh là record final**, nên tập biến thể thực tế được kiểm soát chặt.

## 4. Cài đặt hoàn chỉnh `Option<T>` với hai record

Ta chọn một hợp đồng rõ: `Some` **không nhận `null`**, còn `None` diễn tả không có giá trị. Thay vì dùng `null` làm dấu hiệu, kiểu sẽ buộc người đọc phân biệt nhánh.

### 4.1. Tệp `Option.java` (Java 17)

```java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

public sealed interface Option<T>
    permits Option.Some, Option.None {

    // Phân nhánh theo kiểu: thiếu hoặc có giá trị.
    <R> R fold(
        Supplier<? extends R> onNone,
        Function<? super T, ? extends R> onSome
    );

    // Biến đổi nội dung, giữ nguyên trạng thái có/không.
    default <U> Option<U> map(
        Function<? super T, ? extends U> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            Option::none,
            value -> Option.some(mapper.apply(value))
        );
    }

    // Nối bước cũng trả về Option, tránh Option<Option<U>>.
    default <U> Option<U> flatMap(
        Function<? super T, ? extends Option<U>> next
    ) {
        Objects.requireNonNull(next, "next");

        return fold(
            Option::none,
            value -> Objects.requireNonNull(
                next.apply(value),
                "flatMap result"
            )
        );
    }

    default boolean isPresent() {
        return fold(() -> false, value -> true);
    }

    default T orElse(T fallback) {
        return fold(() -> fallback, Function.identity());
    }

    default T orElseGet(Supplier<? extends T> fallback) {
        Objects.requireNonNull(fallback, "fallback");
        return fold(fallback, Function.identity());
    }

    static <T> Option<T> some(T value) {
        return new Some<>(value);
    }

    static <T> Option<T> none() {
        return new None<>();
    }

    static <T> Option<T> fromNullable(T value) {
        return value == null ? none() : some(value);
    }

    record Some<T>(T value) implements Option<T> {
        public Some {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Supplier<? extends R> onNone,
            Function<? super T, ? extends R> onSome
        ) {
            Objects.requireNonNull(onNone, "onNone");
            Objects.requireNonNull(onSome, "onSome");
            return onSome.apply(value);
        }
    }

    record None<T>() implements Option<T> {
        @Override
        public <R> R fold(
            Supplier<? extends R> onNone,
            Function<? super T, ? extends R> onSome
        ) {
            Objects.requireNonNull(onNone, "onNone");
            Objects.requireNonNull(onSome, "onSome");
            return onNone.get();
        }
    }
}
```

**Quy ước quan trọng:** Phương thức `fold` trong cả hai nhánh kiểm tra callback khác null, nhưng **chỉ chạy callback tương ứng với nhánh hiện tại**. Vì thế `Option.none().map(f)` không gọi `f` và `orElseGet` chỉ gọi supplier khi giá trị vắng mặt.

### 4.2. Vì sao các record là kiểu lồng nhau?

Trong ví dụ, `Some` và `None` được khai báo là member type của `Option`. Ta có thể gọi `Option.Some<T>` và `Option.None<T>`, trong khi chỉ xuất bản một tệp `Option.java`.

Các record member type là **implicitly static**. Chúng không giữ một đối tượng `Option` bao ngoài, và có thể mang tham số kiểu của chính chúng như `<T>`. Việc dùng tên lồng cũng khiến miền giá trị được nhóm rõ dưới `Option`.

### 4.3. Dùng factory thay cho tạo record trực tiếp

```java
Option<Integer> found = Option.some(42);
Option<Integer> missing = Option.none();

System.out.println(found);   // Some[value=42]
System.out.println(missing); // None[]

System.out.println(found.isPresent());   // true
System.out.println(missing.isPresent()); // false
```

Các factory `some`/`none` tập trung chính sách tạo dữ liệu; người gọi không cần biết constructor chi tiết trong hầu hết trường hợp. Tuy nhiên, do record `Some`/`None` là kiểu public lồng trong public interface, người gọi cũng có thể trực tiếp tạo chúng. Nếu muốn khóa mọi đường tạo đối tượng ở một API thực tế, cần thiết kế visibility và cấu trúc file thích hợp; sealed interface **không tự khiến constructor public của record trở thành private**.

### 4.4. Kiểm tra `null` một cách có chủ đích

```java
Option<String> a = Option.fromNullable("hello");
Option<String> b = Option.fromNullable(null);

// a là Some("hello").
// b là None.

// Option.some(null) ném NullPointerException.
```

Hợp đồng không-null giúp tránh trạng thái `Some(null)` có thể gây khó hiểu: đó là “có giá trị null” hay “không có giá trị”? Ở đây ta chủ ý **chỉ dùng `None` để diễn tả thiếu dữ liệu**.

Nếu một miền nghiệp vụ thật sự cần phân biệt “giá trị là null” với “không có giá trị”, cần một kiểu mô hình hóa khác, không lén bỏ kiểm tra null trong `Some`.

## 5. `Option.map` và `Option.flatMap` diễn tả điều gì?

### 5.1. `map` nhận phép biến đổi thông thường

```java
Option<String> raw = Option.some("  Java  ");

Option<String> normalized = raw.map(
    text -> text.trim().toLowerCase()
);

System.out.println(normalized);
// Some[value=java]
```

`map` chỉ chuyển nội dung ở `Some`; với `None`, trạng thái thiếu được giữ nguyên.

```java
Option<Integer> none = Option.none();

Option<Integer> doubled =
    none.map(value -> value * 2);

// doubled là None[]; callback không chạy.
```

### 5.2. Nếu callback tự trả `Option`

Giả sử một bước chỉ chấp nhận chuỗi không rỗng:

```java
static Option<String> nonBlank(String text) {
    String value = text.trim();

    return value.isEmpty()
        ? Option.none()
        : Option.some(value);
}
```

Gọi `map` trên một callback trả Option tạo hai lớp:

```java
Option<String> raw = Option.some("  hello  ");

Option<Option<String>> nested = raw.map(
    text -> nonBlank(text)
);
```

Nếu mục tiêu là nối phép tính có thể không có giá trị, dùng `flatMap`:

```java
Option<String> result = raw.flatMap(
    text -> nonBlank(text)
);

// Some[value=hello]
```

Công thức:

```text
map:
    Option<A> + (A → B)
       → Option<B>

flatMap:
    Option<A> + (A → Option<B>)
       → Option<B>
```

`flatMap` giữ một lớp Option, không tự loại bỏ mọi lớp ngữ cảnh khác như `Result<Option<T>,E>`. Những lớp đó có thể cùng cần thiết cho nghiệp vụ.

### 5.3. `fold` là phép xử lý đầy đủ hai nhánh

```java
Option<String> maybeEmail = Option.none();

String display = maybeEmail.fold(
    () -> "Chưa có email",
    email -> "Email: " + email
);

System.out.println(display); // Chưa có email
```

Khác với `orElse`, `fold` cho phép hai nhánh trả kết quả theo **hai phép tính khác nhau**. Nó cũng giúp implement các phép `map`/`flatMap` mà không phải ép kiểu generic hoặc kiểm tra `instanceof` thủ công ở mỗi nơi gọi.

## 6. Vì sao `fold` hữu ích trên Java 17?

Trong Java 17, records và sealed interfaces đều là tính năng chuẩn. Nhưng **pattern matching cho `switch` trên sealed hierarchy** chỉ trở thành tính năng chuẩn trong Java 21. Nếu muốn mã nguồn chạy trên Java 17 không bật preview, `fold` là một cách xử lý các nhánh an toàn, dễ kiểm tra.

```java
static String label(Option<Integer> option) {
    return option.fold(
        () -> "không có giá trị",
        number -> "giá trị: " + number
    );
}
```

Không cần những phép cast không an toàn. `fold` chuyển điều kiện phân nhánh thành một **hàm bậc cao**: hai nhánh được truyền vào như các callback có kiểu.

### 6.1. Xử lý bằng `instanceof` có giới hạn generic

Java 17 có pattern matching cho `instanceof`:

```java
static String describe(Option<?> value) {
    if (value instanceof Option.Some<?> some) {
        return "Some: " + some.value();
    }

    return "None";
}
```

Tại runtime, generic parameter `T` bị **type erasure**. Vì thế trong phép kiểm tra kiểu với một giá trị generic chưa biết, `Option.Some<?>` là dạng phù hợp; không thể tùy tiện dùng `instanceof Option.Some<String>` để kiểm tra tham số kiểu của một object ở runtime.

Nếu cố cast thủ công từ `Some<?>` sang `Some<T>` ở mọi nơi, dễ tạo cảnh báo unchecked và bug. Tập trung logic phân nhánh vào `fold` giúp người gọi không phải lặp những cast ấy.

### 6.2. Java 21: `switch` theo nhánh sealed

Từ Java 21, pattern matching cho `switch` cho phép cách viết trực tiếp hơn:

```java
// Ví dụ yêu cầu Java 21 trở lên:
static String describe(Option<?> option) {
    return switch (option) {
        case Option.Some<?> some ->
            "Có: " + some.value();
        case Option.None<?> none ->
            "Không có";
    };
}
```

Vì tập nhánh của `Option` là sealed và các record được liệt kê, compiler có cơ sở để kiểm tra tính bao phủ. `null` vẫn là trường hợp riêng nếu tham chiếu đầu vào có thể null: `sealed` **không tự ngăn một biến kiểu `Option<?>` nhận null**. Với hợp đồng không-null, kiểm tra ở ranh giới hoặc sử dụng các trường hợp xử lý null phù hợp.

**Phân biệt phiên bản:** Không chép đoạn `switch` này vào dự án Java 17 không bật preview rồi giả định nó biên dịch. Những ví dụ triển khai chính trong bài vẫn dùng `fold` và phù hợp Java 17.

## 7. Cài đặt hoàn chỉnh `Result<T,E>`

`Option` chỉ nói có/không. Để biết **vì sao** một thao tác không thành công, dùng `Result<T,E>`, trong đó `E` có thể là String, enum hoặc record có cấu trúc.

### 7.1. Tệp `Result.java` (Java 17)

```java
import java.util.Objects;
import java.util.function.Function;

public sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <R> R fold(
        Function<? super E, ? extends R> onError,
        Function<? super T, ? extends R> onSuccess
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            Result::err,
            value -> Result.ok(mapper.apply(value))
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        Objects.requireNonNull(next, "next");

        return fold(
            Result::err,
            value -> Objects.requireNonNull(
                next.apply(value),
                "flatMap result"
            )
        );
    }

    default <F> Result<T, F> mapError(
        Function<? super E, ? extends F> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            error -> Result.err(mapper.apply(error)),
            Result::ok
        );
    }

    default boolean isOk() {
        return fold(error -> false, value -> true);
    }

    static <T, E> Result<T, E> ok(T value) {
        return new Ok<>(value);
    }

    static <T, E> Result<T, E> err(E error) {
        return new Err<>(error);
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(onError, "onError");
            Objects.requireNonNull(onSuccess, "onSuccess");
            return onSuccess.apply(value);
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(onError, "onError");
            Objects.requireNonNull(onSuccess, "onSuccess");
            return onError.apply(error);
        }
    }
}
```

Hợp đồng của ví dụ:

- `Ok` và `Err` không chứa `null`.
- `Result.ok(value)` biểu diễn thành công.
- `Result.err(error)` biểu diễn lỗi có giá trị.
- `map` biến đổi nhánh `Ok` và giữ nhánh `Err`.
- `flatMap` nối bước trả Result cùng loại lỗi `E`; nhánh Err không gọi callback.
- `mapError` đổi kiểu lỗi, không đổi giá trị thành công.
- `fold` buộc nơi gọi cung cấp cách xử lý cả hai nhánh.

Chúng ta cố ý chọn kiểu trả của `flatMap` là `Result<U,E>` với cùng `E`. Một thư viện FP có thể xây phiên bản linh hoạt hợp nhất `E1` và `E2`, nhưng đổi lại cần chữ ký phức tạp hơn. Ví dụ này ưu tiên quan hệ kiểu dễ theo dõi.

### 7.2. Thử nhanh các nhánh

```java
Result<Integer, String> good = Result.ok(8);
Result<Integer, String> bad = Result.err("invalid_number");

Result<Integer, String> doubled =
    good.map(n -> n * 2);

Result<Integer, String> unchanged =
    bad.map(n -> n * 2);

System.out.println(doubled);
// Ok[value=16]

System.out.println(unchanged);
// Err[error=invalid_number]
```

Chỉ trường hợp `Ok` chạy phép nhân. Giá trị `Err` được giữ qua `map`.

### 7.3. Xử lý lỗi theo kiểu trả về chung

```java
static String toMessage(Result<Integer, String> result) {
    return result.fold(
        error -> "Lỗi: " + error,
        value -> "Thành công: " + value
    );
}
```

`fold` trả một `String` trong cả hai nhánh. Nếu cần một HTTP response hoặc view model, có thể thay `String` bằng kiểu kết quả thích hợp, miễn hai callback trả chung một loại `R`.

## 8. `Result.map`, `flatMap` và `mapError`

### 8.1. `map` cho phép biến đổi kết quả thành công

```java
Result<Integer, String> parsed = Result.ok(12);

Result<String, String> label =
    parsed.map(n -> "quantity=" + n);

// Ok[value=quantity=12]
```

Callback `n -> ...` là hàm thuần nếu chỉ dựa trên `n`; việc dùng `map` không tự bảo đảm purity nếu callback thực hiện I/O hoặc sửa trạng thái dùng chung.

### 8.2. `flatMap` nối bước có thể thất bại

```java
static Result<Integer, String> requireEven(int n) {
    return n % 2 == 0
        ? Result.ok(n)
        : Result.err("not_even");
}

static Result<Integer, String> half(int n) {
    return Result.ok(n / 2);
}

Result<Integer, String> result =
    Result.<Integer, String>ok(8)
        .flatMap(n -> requireEven(n))
        .flatMap(n -> half(n));

// Ok[value=4]
```

Nếu dùng `map` để gọi `requireEven`, kết quả sẽ là `Result<Result<Integer,String>,String>` — hai lớp Result lồng nhau.

### 8.3. `mapError` chuyển từ lỗi kỹ thuật sang lỗi miền

```java
record ApiProblem(String code, String message) {}

Result<Integer, String> raw =
    Result.err("invalid_quantity");

Result<Integer, ApiProblem> described =
    raw.mapError(code ->
        new ApiProblem(code, "Số lượng không hợp lệ")
    );

// Err[error=ApiProblem[...]]
```

`mapError` không chạy khi kết quả là `Ok`. Nó giúp điều chỉnh **cấu trúc lỗi**, nhưng đừng dùng nó để mất thông tin cần cho logging, retry hoặc phản hồi người dùng.

### 8.4. Luật không cho phép hoán đổi thứ tự nghiệp vụ

`map` và `flatMap` có các quy luật hợp thành khi instance hợp lệ và callback thuần. Nhưng điều đó không nói được đổi chỗ **kiểm tra số lượng** với **trừ tồn kho**. Hàm có tác dụng phụ vẫn phải được điều phối theo đúng thứ tự và chính sách giao dịch.

## 9. Thiết kế kiểu lỗi có cấu trúc

Dùng `String` làm `E` rất dễ bắt đầu, nhưng với hệ thống lớn ta cần lỗi có kiểu, có mã và ngữ cảnh.

```java
record Problem(
    String field,
    String code
) {
    Problem {
        java.util.Objects.requireNonNull(field);
        java.util.Objects.requireNonNull(code);
    }
}
```

Ví dụ:

```java
Problem invalidQuantity =
    new Problem("quantity", "invalid_positive_integer");

Problem missingProduct =
    new Problem("sku", "unknown_product");
```

Ưu điểm của record lỗi:

- Có thể so sánh nội dung bằng `equals`.
- Có thể phân biệt lỗi theo `field` và `code`.
- Không cần parse chuỗi message để quyết định nghiệp vụ.
- Dễ thêm tọa độ dòng CSV, mã yêu cầu hoặc thông tin phục vụ UI ở một kiểu mới.

### 9.1. Mã lỗi ổn định khác thông điệp hiển thị

Không nên dùng nguyên câu tiếng Việt làm định danh lỗi:

```text
"Bạn chưa nhập số lượng"   ← dễ thay đổi khi sửa nội dung UI

"invalid_quantity"         ← mã ổn định cho logic
```

Có thể để tầng hiển thị biến `Problem.code` thành nội dung theo ngôn ngữ, trong khi kiểm thử và điều phối làm việc với code.

### 9.2. Enum hay record?

Nếu chỉ có một tập lỗi cố định và không cần thông tin bổ sung:

```java
enum ValidationCode {
    MISSING_SKU,
    INVALID_QUANTITY,
    OUT_OF_STOCK
}
```

Nếu cần vị trí và thông tin động:

```java
record ValidationIssue(
    ValidationCode code,
    String field,
    int rowNumber
) {}
```

Hai cách kết hợp được. `Result<T,ValidationIssue>` cho biết **loại lỗi** và **ngữ cảnh lỗi** mà không cần ngoại lệ để truyền qua nhiều bước.

### 9.3. Tại sao không dùng `Throwable` làm mọi loại lỗi?

Có sự khác nhau giữa:

- **Lỗi nghiệp vụ dự kiến:** người dùng nhập sai số lượng, sản phẩm không tồn tại, thiếu quyền.
- **Lỗi môi trường:** mất mạng, timeout, database unavailable.
- **Lỗi lập trình:** vi phạm invariant, dereference không hợp lệ, bug implementation.

Có thể biểu diễn một số lỗi môi trường bằng `Result` nếu ứng dụng muốn quản lý chúng như dữ liệu. Nhưng không nên ép **mọi Throwable** thành một lỗi nghiệp vụ chung và che mất bug. Cần quy định ranh giới chuyển exception, loại lỗi được xử lý và nơi log/giám sát.

## 10. Case study: từ yêu cầu thô đến báo giá thuần

Ta kết hợp hai cấu trúc với một quy trình có thật:

```text
RawOrder
   │ validateOrder
   ▼
Result<Order, Problem>
   │ flatMap(quoteOrder)
   ▼
Result<Quote, Problem>
```

Đầu vào là dữ liệu chưa được kiểm tra. Kết quả là một báo giá có thể dùng hoặc một mã lỗi có cấu trúc.

### 10.1. Các record miền nghiệp vụ

```java
import java.util.Objects;

record RawOrder(String sku, String quantity) {}

record Order(String sku, int quantity) {
    Order {
        Objects.requireNonNull(sku, "sku");

        if (!sku.matches("[A-Z0-9-]+") || quantity <= 0) {
            throw new IllegalArgumentException("Invalid Order");
        }
    }
}

record Product(
    String sku,
    long unitPriceVnd,
    int available
) {
    Product {
        Objects.requireNonNull(sku, "sku");

        if (
            !sku.matches("[A-Z0-9-]+") ||
            unitPriceVnd < 0 ||
            available < 0
        ) {
            throw new IllegalArgumentException("Invalid Product");
        }
    }
}

record Quote(
    String sku,
    int quantity,
    long totalVnd
) {
    Quote {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0 || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid Quote");
        }
    }
}
```

`RawOrder` có thể chứa `null` hoặc dữ liệu sai vì mô tả đầu vào chưa được kiểm tra. `Order`, `Product` và `Quote` là **dữ liệu miền đã hợp lệ**, constructor bảo vệ các invariant quan trọng.

Việc cho constructor ném `IllegalArgumentException` khi vi phạm invariant không mâu thuẫn với việc **validation bình thường** trả `Result.err`. Ta xác thực dữ liệu thô trước, rồi mới xây kiểu miền; exception của constructor đại diện cho **lỗi lập trình hoặc vi phạm hợp đồng** nếu nơi gọi không tuân thủ quy trình.

### 10.2. Parse số lượng với lỗi có kiểu

```java
static Result<Integer, Problem> parseQuantity(String raw) {
    if (
        raw == null ||
        !raw.matches("[1-9][0-9]*")
    ) {
        return Result.err(
            new Problem("quantity", "invalid_positive_integer")
        );
    }

    try {
        return Result.ok(Integer.parseInt(raw));
    } catch (NumberFormatException exception) {
        // Chuỗi gồm chữ số nhưng vượt miền int.
        return Result.err(
            new Problem("quantity", "out_of_range")
        );
    }
}
```

Hàm parse này chỉ chấp nhận chuỗi thập phân dương không có số 0 ở đầu. Đây là **chính sách ví dụ**; ứng dụng khác có thể cho phép khoảng trắng hoặc định dạng khác.

### 10.3. Kiểm tra SKU rồi tạo Order

```java
static Result<Order, Problem> validateOrder(RawOrder raw) {
    if (raw == null) {
        return Result.err(
            new Problem("request", "missing_request")
        );
    }

    if (
        raw.sku() == null ||
        !raw.sku().matches("[A-Z0-9-]+")
    ) {
        return Result.err(
            new Problem("sku", "invalid_sku")
        );
    }

    return parseQuantity(raw.quantity())
        .map(quantity -> new Order(raw.sku(), quantity));
}
```

`map` dùng được ở bước tạo Order vì `new Order(...)` trả **một giá trị Order**, không phải Result. Nếu parse thất bại, callback không chạy.

Lỗi `quantity` vượt phạm vi sẽ được giữ nguyên cùng `field/code`. Constructor `Order` kiểm tra lại invariant để bảo vệ đối tượng nếu có mã khác cố tạo trực tiếp.

### 10.4. Tìm sản phẩm, kiểm tồn và tính tổng

```java
import java.util.Map;

static Result<Quote, Problem> quoteOrder(
    Order order,
    Map<String, Product> catalog
) {
    Product product = catalog.get(order.sku());

    if (product == null) {
        return Result.err(
            new Problem("sku", "unknown_product")
        );
    }

    if (order.quantity() > product.available()) {
        return Result.err(
            new Problem("quantity", "out_of_stock")
        );
    }

    try {
        long total = Math.multiplyExact(
            product.unitPriceVnd(),
            (long) order.quantity()
        );

        return Result.ok(
            new Quote(order.sku(), order.quantity(), total)
        );
    } catch (ArithmeticException exception) {
        return Result.err(
            new Problem("totalVnd", "amount_overflow")
        );
    }
}
```

Hàm giả định `catalog` là snapshot đã hợp lệ, không bị các luồng khác sửa trong lúc tính. `Math.multiplyExact` đảm bảo không âm thầm nhận kết quả `long` đã tràn số.

**Chú ý:** Kiểm tra tồn kho trên dữ liệu snapshot **không phải giao dịch giữ hàng**. Khi thực sự đặt hàng, cần cập nhật có điều kiện, transaction hoặc cơ chế nhất quán riêng ở tầng I/O.

### 10.5. Nối pipeline bằng `flatMap`

```java
Map<String, Product> catalog = Map.of(
    "BOOK", new Product("BOOK", 120_000L, 5),
    "PEN", new Product("PEN", 15_000L, 20)
);

RawOrder input = new RawOrder("BOOK", "2");

Result<Quote, Problem> outcome =
    validateOrder(input)
        .flatMap(order -> quoteOrder(order, catalog));

System.out.println(outcome);
// Ok[value=Quote[sku=BOOK, quantity=2, totalVnd=240000]]
```

Các tình huống khác:

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| `RawOrder("BOOK","2")` | `Ok(Quote("BOOK",2,240000))` |
| `RawOrder("BOOK","0")` | `Err(Problem("quantity","invalid_positive_integer"))` |
| `RawOrder("MISSING","1")` | `Err(Problem("sku","unknown_product"))` |
| `RawOrder("BOOK","9")` | `Err(Problem("quantity","out_of_stock"))` |
| `RawOrder(null,"2")` | `Err(Problem("sku","invalid_sku"))` |

Nếu `validateOrder` thất bại, callback `quoteOrder` **không chạy**, giống hành vi fail-fast của Result Monad. Nếu sản phẩm không tồn tại, bước kiểm tra tồn kho và phép nhân không được thực hiện.

### 10.6. Có cần biến mọi điều kiện thành `flatMap` không?

Không. Bên trong `quoteOrder`, các câu lệnh `if` rõ ràng, được định kiểu, không có I/O và trả Result ở các nhánh lỗi. Việc cố chia mỗi `if` thành một Monad mới có thể làm bài toán đơn giản khó đọc hơn.

**Thiết kế tốt** là dùng các abstraction khi chúng giảm mã kiểm tra lặp lại hoặc nêu đúng ý định, không phải tránh tuyệt đối cú pháp mệnh lệnh.

## 11. Chọn `Option` hay `Result` theo thông tin cần giữ

Xem ba tình huống tìm khách hàng:

1. Khách hàng tồn tại.
2. Truy vấn thành công nhưng không tìm thấy.
3. Truy vấn thất bại vì không có quyền hoặc mất kết nối.

`Option<Customer>` biểu diễn hai trạng thái đầu (có/không), nhưng không đủ cho trạng thái thứ ba nếu cần biết nguyên nhân lỗi.

`Result<Customer, Problem>` có thể trả `Err("not_found")` hoặc `Err("forbidden")`. Tuy nhiên có nơi muốn “không tìm thấy” là kết quả bình thường của truy vấn, không phải lỗi.

Khi đó dùng kiểu lồng:

```text
Result<Option<Customer>, Problem>
    ├── Ok(Some(customer))  : tìm thấy
    ├── Ok(None)            : truy vấn thành công nhưng không có
    └── Err(problem)        : truy vấn thất bại
```

### 11.1. Ví dụ truy vấn trên dữ liệu đã có

```java
record Customer(String id, String name) {}

static Option<Customer> findCustomer(
    java.util.List<Customer> customers,
    String id
) {
    for (Customer customer : customers) {
        if (customer.id().equals(id)) {
            return Option.some(customer);
        }
    }

    return Option.none();
}
```

`findCustomer` là hàm thuần theo giả định danh sách và các Customer là snapshot không thay đổi. Nó không cần diễn đạt một “lỗi không tìm thấy” nếu đó là trạng thái bình thường.

### 11.2. Map qua hai lớp

Giả sử truy vấn trả `Result<Option<Customer>,Problem>`. Ta muốn chuyển khách hàng thành tên mà vẫn giữ nguyên trạng thái thành công/lỗi/thiếu:

```java
Result<Option<Customer>, Problem> found =
    Result.ok(
        Option.some(new Customer("C-01", "Lan"))
    );

Result<Option<String>, Problem> names =
    found.map(optionalCustomer ->
        optionalCustomer.map(Customer::name)
    );

// Ok(Some("Lan"))
```

Hai lần `map` không loại bỏ lớp Result hoặc Option, vì mỗi lớp mang **ý nghĩa khác nhau**. Không nên biến mọi lỗi thành `None` để “đơn giản” nếu ứng dụng cần phân biệt không tìm thấy và không có quyền.

### 11.3. Thứ tự lớp không thể hoán đổi tùy ý

`List<Option<T>>` diễn tả danh sách có phần tử thiếu. `Option<List<T>>` diễn tả **có hoặc không có cả danh sách**.

Tương tự, `Result<Option<T>,E>` khác `Option<Result<T,E>>`: kiểu thứ hai có thể biểu diễn **chưa có kết quả để xét**, sau đó mới xét thành công/lỗi. Chọn thứ tự ngữ cảnh theo trạng thái nghiệp vụ thực sự cần.

## 12. Định luật Functor cho `map`

Bất kỳ abstraction nào được gọi là Functor cần thỏa hai quy luật dưới quan hệ tương đương thích hợp.

### 12.1. Identity

```text
map(identity, fa) = fa
```

Ví dụ với Option:

```java
Option<Integer> value = Option.some(10);

Option<Integer> same =
    value.map(java.util.function.Function.identity());

// same có nội dung tương đương value.
```

### 12.2. Composition

Với `f: A → B` và `g: B → C`:

```text
map(g, map(f, fa)) = map(g ∘ f, fa)
```

```java
Option<Integer> value = Option.some(5);

Option<Integer> separate =
    value.map(n -> n + 1)
         .map(n -> n * 2);

Option<Integer> combined =
    value.map(n -> (n + 1) * 2);

// Cả hai là Some(12).
```

Điều kiện thực dụng: callback nên thuần và không tạo exception hay thay đổi trạng thái ngoài gây khác biệt khi refactor.

**Giới hạn về object identity:** Hai record có cùng nội dung có thể là hai object khác tham chiếu. Nên dùng `equals` để kiểm tra giá trị theo hợp đồng, không dùng `==` để kiểm tra luật Functor.

## 13. Ba luật Monad cho `flatMap`

Với `M` là `Option` hoặc `Result`, `of` là `some`/`ok` và `flatMap` được định nghĩa theo nhánh.

### 13.1. Left identity

```text
flatMap(of(a), f) = f(a)
```

```java
java.util.function.Function<Integer, Option<Integer>> f =
    n -> n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();

Option<Integer> left =
    Option.some(8).flatMap(f);

Option<Integer> right = f.apply(8);

// Hai phía đều là Some(4).
```

### 13.2. Right identity

```text
flatMap(m, of) = m
```

```java
Option<Integer> value = Option.some(7);

Option<Integer> same =
    value.flatMap(Option::some);

// Hai phía tương đương về nội dung.
```

### 13.3. Associativity

```text
flatMap(flatMap(m,f),g)
    =
flatMap(m, a -> flatMap(f(a),g))
```

```java
java.util.function.Function<Integer, Option<Integer>> halve =
    n -> n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();

java.util.function.Function<Integer, Option<String>> label =
    n -> Option.some("value=" + n);

Option<Integer> start = Option.some(8);

Option<String> left =
    start.flatMap(halve).flatMap(label);

Option<String> right =
    start.flatMap(n -> halve.apply(n).flatMap(label));

// Cả hai là Some("value=4").
```

Các luật nói về **cách nhóm** phép nối, không cho phép đảo thứ tự bước xác thực, truy vấn và lưu. Result có thể dừng sớm vì một bước trả Err; đây là ngữ nghĩa của phép nối, không phải cơ chế transaction.

## 14. Java record không tự tạo bất biến sâu

Record làm các trường component trở thành final, nhưng không đảm bảo **đối tượng mà trường trỏ tới** là immutable.

```java
import java.util.ArrayList;
import java.util.List;

record Team(String id, List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));

Team team = new Team("T-01", source);

source.add("Binh");

System.out.println(team.members());
// [An, Binh]
```

`team` không được gán lại component `members`, nhưng List bên trong thay đổi qua alias `source`.

### 14.1. Bảo vệ cấu trúc mảng bằng compact constructor

```java
record SafeTeam(String id, List<String> members) {
    SafeTeam {
        java.util.Objects.requireNonNull(id, "id");
        members = List.copyOf(members);
    }
}
```

`List.copyOf` tạo một danh sách không cho sửa cấu trúc và tách việc thêm/xóa sau đó khỏi danh sách nguồn. Nó **không chấp nhận phần tử null** và không sao chép sâu các object phần tử.

```java
List<String> source = new ArrayList<>(List.of("An"));
SafeTeam safe = new SafeTeam("T-01", source);

source.add("Binh");

System.out.println(safe.members()); // [An]

// safe.members().add("Chi"); // UnsupportedOperationException
```

Nếu `members` chứa `MutableMember` thay vì String, cả nguồn và snapshot có thể vẫn tham chiếu đến **cùng MutableMember**. Muốn bất biến sâu, cần thiết kế kiểu phần tử bất biến hoặc sao chép phù hợp.

### 14.2. Áp dụng cho `Option.some` và `Result.ok`

Hai factory trong bài **chỉ kiểm tra null**; chúng không tự sao chép hoặc đóng băng giá trị:

```java
List<String> mutable = new ArrayList<>(List.of("A"));

Option<List<String>> wrapped =
    Option.some(mutable);

mutable.add("B");

// Some bên trong vẫn giữ chính List đã thay đổi.
```

Nếu muốn hợp đồng snapshot cho trường hợp này:

```java
Option<List<String>> snapshot =
    Option.some(List.copyOf(mutable));
```

Nhưng lưu ý: chỉ có **snapshot cấu trúc danh sách**. Với các phần tử mutable, còn cần biện pháp tương ứng.

**Tóm lại:** “Kiểu record bất biến” có thể được hiểu là **không gán lại component field**, không đồng nghĩa bất biến xuyên suốt đồ thị object trong heap.

## 15. `sealed` không thay thế validation

Các phương thức factory và constructor bảo vệ invariant khác nhau.

- `sealed`: kiểm soát **tập kiểu con**.
- `record`: cung cấp cấu trúc dữ liệu và accessor.
- `Objects.requireNonNull`: cấm một thành phần null.
- Validation nghiệp vụ: kiểm tra số lượng, SKU, phạm vi tiền, trạng thái tài khoản.
- Quyền sở hữu/snapshot: bảo đảm dữ liệu không bị sửa qua alias.

Ví dụ một `Some` chứa Order có số lượng âm sẽ bị constructor `Order` ngăn nếu dùng mô hình Order ở phần trước. Nhưng `Some<T>` **không biết** mọi invariant của mọi `T`, và cũng không nên tự kiểm tra nghiệp vụ của tất cả loại dữ liệu.

Đây là một lý do quan trọng để **phân tầng trách nhiệm**: record miền bảo vệ cấu trúc hợp lệ; Result diễn tả khả năng validation thất bại; service/lõi nghiệp vụ nối các bước theo thứ tự cần thiết.

## 16. Generic variance và giới hạn của Java type system

`Option<T>` và `Result<T,E>` là các generic type. Java generics mặc định **invariant**:

```java
Option<Integer> ints = Option.some(1);

// Không biên dịch:
// Option<Number> numbers = ints;
```

Dù `Integer extends Number`, ta không có quy tắc `Option<Integer> extends Option<Number>`.

### 16.1. Sử dụng wildcard để nhận kiểu phù hợp

```java
static void printPresent(
    Option<? extends Number> value
) {
    String text = value.fold(
        () -> "missing",
        number -> "number=" + number
    );

    System.out.println(text);
}

printPresent(Option.some(12));
printPresent(Option.some(3.5));
```

`Option<? extends Number>` cho phép đọc một giá trị dưới góc nhìn Number. Tuy nhiên, wildcard không có nghĩa bạn có thể đặt tùy ý Number vào mọi container của nó.

### 16.2. Vì sao chữ ký callback dùng `? super T` và `? extends U`?

Trong `map`:

```java
Function<? super T, ? extends U>
```

- `? super T` cho phép callback nhận một kiểu cha của `T`, vì hàm tiêu thụ giá trị T.
- `? extends U` cho phép callback trả một kiểu con phù hợp với `U`, vì hàm sản sinh giá trị U.

Đây là một ứng dụng của nguyên tắc **PECS**: Producer Extends, Consumer Super. Chọn wildcard hợp lý giúp API linh hoạt hơn mà vẫn bảo toàn kiểu.

### 16.3. Type erasure ở runtime

Không thể dùng `instanceof Option.Some<String>` như một phép xác định chính xác tham số kiểu String của một object tại runtime, vì generic type parameter không còn ở mức runtime như kỳ vọng đó. Dùng wildcard/pattern phù hợp hoặc giữ xử lý nhánh ở `fold`.

### 16.4. Chữ ký `Result.flatMap` cố ý chưa hợp nhất loại lỗi

Hàm:

```java
<U> Result<U, E> flatMap(
    Function<? super T, ? extends Result<U, E>> next
)
```

đòi bước sau dùng cùng kiểu lỗi `E`. Nếu một bước trả `Result<U,DatabaseError>` còn bước đầu trả `Result<T,ValidationError>`, chúng không tự khớp.

Có các hướng thiết kế:

1. **Chuẩn hóa lỗi** về một kiểu miền chung như `Problem` trước khi nối.
2. Dùng `mapError` để đổi lỗi của bước phụ sang kiểu chung.
3. Tạo một abstraction phức tạp hơn nếu thực sự cần hợp nhất nhiều loại lỗi.

Trong bài này chọn **một kiểu lỗi chung có cấu trúc** để giữ pipeline dễ đọc.

## 17. So sánh `Option<T>` tự xây với `java.util.Optional<T>`

Java đã có `Optional<T>` trong thư viện chuẩn:

```java
import java.util.Optional;

Optional<String> builtIn =
    Optional.ofNullable(null);

Optional<String> normalized =
    Optional.of("  Java  ")
        .map(String::trim)
        .filter(text -> !text.isBlank());
```

Không nhất thiết tự tạo `Option` cho ứng dụng Java thực tế. `Optional` đã có nhiều phương thức như `map`, `flatMap`, `filter`, `orElse`, `orElseGet` và `ifPresent`.

| Tiêu chí | `Optional<T>` chuẩn | `Option<T>` trong bài |
| --- | --- | --- |
| Mục đích | Có/không một giá trị | Có/không một giá trị |
| Thuộc JDK | Có | Tự định nghĩa |
| Hiển thị cấu trúc Some/None | Không cho người dùng tự mở các nhánh kiểu như ví dụ | Có hai record sealed |
| `map` với mapper trả null | Kết quả thành `Optional.empty()` | Constructor `Some` ném NPE |
| `ofNullable` | Có | `fromNullable` tương đương chính sách chuyển null |
| `fold` kiểu hai callback tổng quát | Không có đúng tên này | Có trong API |
| Tích hợp thư viện Java | Rộng | Tùy team và hệ sinh thái |

**Chi tiết ngữ nghĩa quan trọng:** `Optional.map` xem kết quả mapper là nullable và cho empty nếu mapper trả null, còn `Option.map` của bài chủ ý từ chối null bằng constructor `Some`.

### 17.1. Khi nào đáng tạo kiểu riêng?

Một kiểu `Option` tự xây có thể hữu ích khi:

- Muốn học cách mô hình hóa sum type và các định luật của Functor/Monad.
- Có chuẩn domain/library riêng thống nhất nhiều loại kết quả.
- Muốn kiểu nhánh có tên, dùng sealed hierarchy và pattern matching.
- Cần một số phép toán/khả năng thể hiện không có trong `Optional`.

Nếu nhu cầu chỉ là “có thể không có giá trị” và không cần chính sách đặc biệt, **ưu tiên đánh giá `Optional` có sẵn trước**. Tự viết thêm một loại Option rồi chuyển qua lại với Optional ở mọi nơi có thể tăng gánh nặng API mà không đem lại lợi ích.

## 18. Java có kiểu `Result` chuẩn trong JDK không?

Java 17/21 không cung cấp một generic `Result<T,E>` kiểu `Ok/Err` chuẩn trong `java.util` tương đương với mô hình của bài. Cơ chế ngoại lệ (`try/catch`, checked/unchecked exception) là công cụ ngôn ngữ đã có từ lâu. Thư viện bên thứ ba có thể có kiểu tương tự `Either`, `Try` hoặc `Result` với hợp đồng riêng.

Nếu chọn viết Result trong dự án, cần định nghĩa rõ:

- Có cho phép `Ok(null)` không?
- Có cho phép `Err(null)` không?
- `map`/`flatMap` xử lý exception trong callback thế nào?
- Lỗi có được tích lũy hay dừng sớm?
- Những API nào phải chuyển checked exception thành lỗi có kiểu?
- Có cần tính bất biến sâu hoặc serialization?
- Có dùng type parameter cho cả success/error và chính sách variance không?

**Không nên coi một kiểu có tên Result ở mọi thư viện là giống hệt nhau.** Hãy đọc hợp đồng của implementation đang sử dụng.

## 19. `Result` không tự bắt ngoại lệ

Xét:

```java
Result<Integer, String> value = Result.ok(5);

Result<Integer, String> transformed =
    value.map(n -> {
        if (n == 5) {
            throw new IllegalStateException("boom");
        }
        return n * 2;
    });
```

Ở đây `IllegalStateException` **thoát ra ngoài như exception**, chứ không tự trở thành `Err("boom")`. Điều đó đúng với implementation `map` của bài: nó gọi mapper và dùng giá trị trả về.

Nếu một thao tác có khả năng thất bại là **một phần nghiệp vụ bình thường**, viết callback trả Result rồi dùng `flatMap`, hoặc tạo adapter chuyển một số loại exception thành lỗi có kiểu:

```java
static Result<Integer, Problem> safeParseInt(
    String input
) {
    try {
        return Result.ok(Integer.parseInt(input));
    } catch (NumberFormatException ex) {
        return Result.err(
            new Problem("value", "invalid_integer")
        );
    }
}
```

Chỉ bắt đúng loại lỗi dự kiến. Không nên `catch (Throwable)` rồi biến mọi lỗi thành “dữ liệu không hợp lệ”, vì như vậy che khuất cả lỗi nghiêm trọng và bug chương trình.

### 19.1. Checked exception cần một ranh giới rõ

Nếu callback của `Function<T,R>` gọi API khai báo `throws IOException`, Java buộc xử lý hoặc chuyển đổi checked exception; chữ ký `Function.apply` không khai báo `throws IOException`.

Có thể:

1. Xử lý tại lớp I/O, trả `Result<T,IoProblem>`.
2. Dùng một functional interface riêng có `throws` nếu hợp đồng đòi.
3. Dùng `UncheckedIOException` với quy tắc xử lý rõ.

Chọn chính sách theo mục tiêu kiểm thử và vận hành, không chỉ để ép lambda biên dịch.

## 20. Xử lý nhiều phần tử: `List<Result<T,E>>` hay `Result<List<T>,E>`?

Với danh sách chuỗi cần parse:

```java
java.util.List<String> texts =
    java.util.List.of("12", "bad", "7");

java.util.List<Result<Integer, Problem>> outcomes =
    texts.stream()
        .map(text -> safeParseInt(text))
        .toList();
```

Kết quả kiểu `List<Result<Integer,Problem>>` giữ kết quả **từng phần tử**. Nếu bước nghiệp vụ yêu cầu “mọi phần tử đều hợp lệ thì mới có cả List số”, cần chuyển sang:

```text
List<Result<T,E>>
    → Result<List<T>,E>
```

Phép chuyển này thường được gọi là **`sequence`**. Khi callback vừa biến đổi vừa thu kết quả, đó là **`traverse`**.

### 20.1. Fail-fast ở cấp danh sách

Một cách đơn giản với Java 17 là duyệt tuần tự và `return` ngay khi gặp lỗi. Có thể viết bằng `fold` và một holder cục bộ, nhưng tránh làm mất tính rõ ràng của luật:

```java
static <A, B, E> Result<java.util.List<B>, E> traverse(
    java.util.List<A> input,
    java.util.function.Function<A, Result<B, E>> mapper
) {
    java.util.List<B> output = new java.util.ArrayList<>();

    for (A item : input) {
        Result<B, E> next = mapper.apply(item);

        // Trích kết quả theo hai nhánh mà không unchecked cast.
        java.util.Optional<B> value = next.fold(
            error -> java.util.Optional.empty(),
            java.util.Optional::of
        );

        if (value.isEmpty()) {
            // Lấy lỗi qua fold; nhánh thành công không được chạy.
            E error = next.fold(
                e -> e,
                ignored -> {
                    throw new IllegalStateException(
                        "Unreachable success branch"
                    );
                }
            );

            return Result.err(error);
        }

        output.add(value.get());
    }

    return Result.ok(java.util.List.copyOf(output));
}
```

Implementation minh họa hai nhánh thông qua `fold`, không ép kiểu unchecked. Tuy nhiên nó hơi vòng vèo vì `fold` đang trả một giá trị chung, trong khi thuật toán cần dừng sớm. Trong dự án thật có thể:

- Cung cấp một visitor chuyên biệt trong API Result.
- Dùng Java 21 pattern `switch` trên sealed variants.
- Dùng một thư viện hỗ trợ `traverse`.
- Viết hàm chuyên biệt rõ ràng nếu không cần tổng quát hóa.

Điểm chính là **hợp đồng fail-fast**, không phải buộc mọi bài toán phải viết theo cùng một API generic.

### 20.2. Tích lũy tất cả lỗi không giống fail-fast

Nếu 1.000 dòng CSV có nhiều lỗi, việc dừng ở lỗi đầu tiên có thể làm người dùng sửa nhiều lượt. Khi đó hãy trả một báo cáo:

```java
record IndexedProblem(
    int rowNumber,
    Problem problem
) {}

record BatchReport<T>(
    java.util.List<T> successes,
    java.util.List<IndexedProblem> failures
) {
    BatchReport {
        successes = java.util.List.copyOf(successes);
        failures = java.util.List.copyOf(failures);
    }
}
```

Một bộ gom có thể lưu cả hai nhóm, hoặc trả `Result<List<T>,List<IndexedProblem>>` nếu chính sách “có bất kỳ lỗi nào thì cả lô thất bại”.

Khi cần **thu tất cả lỗi độc lập**, thường dùng một cấu trúc kiểu **Validation với Applicative** có phép kết hợp lỗi (ví dụ nối danh sách) thay vì chỉ dựa vào `Result.flatMap` fail-fast. Đặc biệt, không thể tích lũy lỗi từ một phép tính mà **đầu vào phụ thuộc đã không được tạo**; cần phân biệt các bước có thể chạy độc lập và các bước phải nối tuần tự.

## 21. Kết quả bất đồng bộ: `CompletableFuture<Result<T,E>>`

Trong Java, `CompletableFuture<T>` biểu diễn một kết quả có thể đến sau. Khi kết hợp với Result:

```text
CompletableFuture<Result<T,E>>
```

ta có **hai lớp ngữ cảnh**:

1. CompletableFuture có thể hoàn thành bình thường hoặc exceptionally.
2. Khi completed normally, Result có thể là Ok hoặc Err.

### 21.1. Biến đổi kết quả mà giữ lỗi nghiệp vụ

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Result<Integer, Problem>> future =
    CompletableFuture.completedFuture(
        Result.ok(42)
    );

CompletableFuture<Result<String, Problem>> labeled =
    future.thenApply(result ->
        result.map(n -> "value=" + n)
    );

// Khi join(): Ok("value=42").
```

Nếu Result bên trong là Err, `map` giữ lỗi; nếu CompletableFuture hoàn thành exceptionally, callback thành công của `thenApply` **không chạy**.

### 21.2. `Result.err` không đồng nghĩa CompletableFuture failed

```java
CompletableFuture<Result<Integer, Problem>> businessError =
    CompletableFuture.completedFuture(
        Result.err(new Problem("sku", "not_found"))
    );

CompletableFuture<Result<Integer, Problem>> transportError =
    CompletableFuture.failedFuture(
        new java.io.IOException("network")
    );
```

`businessError` là CompletableFuture hoàn thành **bình thường** với giá trị Result lỗi. `transportError` là CompletableFuture hoàn thành **bất thường**. Chúng khác nhau về cách xử lý, retry và quan sát.

Nếu muốn chuẩn hóa lỗi hạ tầng thành Result, cần một ranh giới `handle`/`exceptionally` hoặc `try/catch` với chính sách rõ. Không tự coi mọi exceptional completion là một Problem.validation, vì có thể mất nguyên nhân hạ tầng.

### 21.3. `thenApply` khác `thenCompose`

`thenApply` là phép ánh xạ từ một giá trị `T` sang `U`. Nếu callback trả CompletableFuture thì có thể tạo future lồng. `thenCompose` dùng để nối một bước **cũng trả future**.

```java
CompletableFuture<Integer> first =
    CompletableFuture.completedFuture(5);

CompletableFuture<Integer> doubled =
    first.thenCompose(n ->
        CompletableFuture.completedFuture(n * 2)
    );

// Khi join(): 10
```

Đây là ví dụ về hợp thành ngữ cảnh bất đồng bộ. **Không cần** xây một Monad tổng quát để dùng đúng `thenCompose`; hãy ưu tiên công cụ chuẩn của Java khi hợp đồng phù hợp.

## 22. Ranh giới pure function và I/O

`Option` và `Result` là các giá trị dữ liệu; chúng không tự làm I/O thuần. Một hàm gọi repository, database, clock hoặc mạng vẫn có hiệu ứng dù trả Result.

Một kiến trúc thường hữu ích:

```text
HTTP / CLI / Scheduler
         │
         ▼
Điều phối I/O
  - đọc dữ liệu
  - chuẩn hóa lỗi hạ tầng
  - tạo snapshot đáng tin cậy
         │
         ▼
Functional core
  - parseQuantity
  - validateOrder
  - quoteOrder
  - Option / Result / record
         │
         ▼
Điều phối I/O
  - lưu hoặc từ chối yêu cầu
  - ghi log / gửi phản hồi
```

Các hàm nghiệp vụ trong ví dụ lấy input cố định và trả giá trị mới hoặc lỗi có cấu trúc. Chúng không sửa Map đầu vào, không gửi sự kiện và không sử dụng trạng thái toàn cục.

Nếu sau đó phải thực sự **trừ tồn kho**, hãy làm ở một giao dịch hoặc API có tính nhất quán phù hợp. Việc Result trả Err **không hoàn tác** side effect đã thực hiện trước đó.

### 22.1. Không đưa I/O vào callback `map` nếu muốn suy luận đại số

```java
// Callback này có side effect:
Result<Integer, Problem> logged =
    Result.<Integer, Problem>ok(5)
        .map(n -> {
            System.out.println("processing " + n);
            return n * 2;
        });
```

Mã chạy được, nhưng việc ghi log đã phụ thuộc thời điểm `map` thực thi; nếu refactor hoặc thêm cache, cần xét lại ngữ nghĩa. Nếu cần mô hình hóa thông tin audit trong lõi, có thể trả một record chứa **giá trị và sự kiện dự kiến**, rồi lớp I/O thực hiện ghi nhận.

## 23. Mô hình hóa trạng thái nghiệp vụ bằng sealed hierarchy

`Option` và `Result` là ví dụ về một pattern lớn hơn: **dùng sealed interface để biểu diễn các trạng thái hợp lệ của hệ thống**.

Ví dụ đơn hàng:

```java
sealed interface OrderStatus
    permits OrderStatus.Pending,
            OrderStatus.Paid,
            OrderStatus.Cancelled {

    record Pending() implements OrderStatus {}

    record Paid(String transactionId)
        implements OrderStatus {
        Paid {
            java.util.Objects.requireNonNull(transactionId);
        }
    }

    record Cancelled(String reason)
        implements OrderStatus {
        Cancelled {
            java.util.Objects.requireNonNull(reason);
        }
    }
}
```

Khi một trạng thái mang thêm dữ liệu, record riêng giúp giữ invariant: `Paid` phải có transaction ID, `Cancelled` có lý do. Một object chứa `boolean paid`, `boolean cancelled`, `String transactionId` có thể cho phép trạng thái mâu thuẫn nếu không thiết kế rất cẩn thận.

### 23.1. Tách trạng thái khỏi chuyển trạng thái

Một hàm thuần có thể nhận `OrderStatus` và action, rồi trả Result của trạng thái mới:

```text
transition:
    (OrderStatus, Command)
        → Result<OrderStatus, TransitionProblem>
```

Hợp đồng này không ngầm cập nhật database. Đó là phép **biến đổi trạng thái như dữ liệu**, làm cơ sở để kiểm thử chuyển trạng thái và bảo vệ các bất biến.

### 23.2. Sealed hierarchy và khả năng mở rộng

Ưu điểm của tập trạng thái đóng là compiler và người đọc biết những nhánh hợp lệ. Đổi lại, thêm một trạng thái mới có thể yêu cầu cập nhật các hàm xử lý toàn bộ trạng thái và API serialization. Đây thường là **điểm mạnh** khi trạng thái phải được xem xét đầy đủ, nhưng cần quản lý phiên bản ở các hệ thống phân tán.

Không phải mọi dữ liệu nên biến thành sealed hierarchy. Với những loại dữ liệu plugin có tập biến thể mở, một interface không sealed hoặc cơ chế extension có thể phù hợp hơn.

## 24. Thiết kế Result theo nhu cầu: dùng một kiểu hay nhiều kiểu?

### 24.1. Một kiểu Result dùng chung

`Result<T,E>` tổng quát giúp tái sử dụng `map`/`flatMap`, giảm các mẫu kiểm tra lỗi lặp lại và làm luồng dữ liệu rõ ràng. Phù hợp khi dự án có nhiều phép xử lý có thể lỗi với cùng luật dừng sớm.

### 24.2. Một kiểu kết quả miền cụ thể

Đôi khi API chỉ cần hai hoặc ba trạng thái có ý nghĩa riêng:

```java
sealed interface PaymentDecision
    permits PaymentDecision.Approved,
            PaymentDecision.Declined {

    record Approved(String authorizationId)
        implements PaymentDecision {}

    record Declined(String reasonCode)
        implements PaymentDecision {}
}
```

Kiểu miền cụ thể có thể đọc tốt hơn `Result<Authorization, String>` nếu người gọi cần hiểu rõ sự khác biệt giữa **được chấp thuận** và **bị từ chối** trong nghiệp vụ thanh toán.

### 24.3. Tránh tạo abstraction quá rộng

Tạo một “UniversalResult<T,E,M,S,...>” mang đồng thời metadata, trạng thái HTTP, retry, message, transaction ID và mọi chính sách lỗi có thể khiến người gọi khó hiểu. Chỉ trích phần chung khi **những biến thể hiện tại thực sự chia sẻ hợp đồng**; giữ các dữ liệu miền có tên rõ.

Một mục tiêu quan trọng của thiết kế bằng hàm là **giữ tính tổng quát vừa đủ** mà không che giấu những quyết định nghiệp vụ.

## 25. Chi phí runtime và đánh đổi thiết kế

Record và sealed interface giúp diễn đạt mô hình dữ liệu, nhưng chúng không xóa mọi chi phí runtime:

- Mỗi `Some`, `Ok` và `Err` thường là một object mang thành phần; JVM có thể tối ưu một số trường hợp nhưng không nên mặc định mọi allocation được loại bỏ.
- Generic type sử dụng boxed type cho primitive (`Integer`, `Long`) trong nhiều trường hợp.
- Một pipeline lồng `Option` và `Result` có thể tạo nhiều wrapper.
- Record `equals`/`hashCode` phụ thuộc các thành phần; nếu thành phần mutable, hành vi equality có thể thay đổi khi object bên trong đổi.
- `List.copyOf` có thể cấp phát hoặc tái sử dụng một cấu trúc bất biến phù hợp theo hợp đồng; không nên dựa vào identity hoặc chi tiết tối ưu cụ thể.
- `sealed` cung cấp thông tin cho compiler và JVM nhưng không bảo đảm một mức tăng hiệu năng cụ thể.

Hãy ưu tiên **hợp đồng dữ liệu đúng và rõ ràng**. Chỉ tối ưu bằng benchmark đại diện sau khi thấy chi phí thật. Đừng thay Sum type bằng `null` hoặc cờ rời rạc chỉ vì dự đoán allocation là nút thắt.

## 26. Kiểm thử đúng các nhánh và các luật

### 26.1. Các trường hợp cơ bản của Option

```java
Option<Integer> some = Option.some(5);
Option<Integer> none = Option.none();

// Dùng equals của record để so sánh nội dung:
boolean one = some.map(n -> n * 2)
    .equals(Option.some(10));

boolean two = none.map(n -> n * 2)
    .equals(Option.none());

boolean three = Option.fromNullable(null)
    .equals(Option.none());

// Cả ba đều true.
```

Không nên kiểm tra bằng `==` vì `new Some<>(...)` và `new None<>(...)` có thể là object khác nhau dù tương đương về dữ liệu.

### 26.2. Các trường hợp cơ bản của Result

```java
Result<Integer, String> ok = Result.ok(5);
Result<Integer, String> err = Result.err("invalid");

boolean mappedOk = ok.map(n -> n + 1)
    .equals(Result.ok(6));

boolean keptError = err.map(n -> n + 1)
    .equals(Result.err("invalid"));

// Cả hai đều true.
```

### 26.3. Kiểm thử short-circuit không gọi callback khi lỗi

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

Result<Integer, String> input = Result.err("bad");

Result<Integer, String> output = input.flatMap(value -> {
    calls.incrementAndGet();
    return Result.ok(value + 1);
});

// Kỳ vọng:
// calls.get() == 0
// output.equals(Result.err("bad"))
```

Trong test, `AtomicInteger` chỉ dùng làm công cụ quan sát số lời gọi. Nó **không phải bằng chứng callback thuần**; đây là một test kiểm tra hợp đồng dừng sớm.

### 26.4. Luật identity và composition

Với `Function.identity()`, phép `map` giữ nội dung. Với các hàm thuần `f` và `g`, hai lượt map tương đương một lượt map bằng hợp thành. Nên kiểm thử với:

- `Some` và `None`.
- `Ok` và `Err`.
- Hàm trả giá trị khác kiểu (`Integer → String`).
- Danh sách lớn hoặc biên dữ liệu đã được xác thực.
- Kết quả chứa object có equality theo giá trị phù hợp.

Các luật cần xem theo **tương đương dữ liệu**, không chỉ tham chiếu. Nếu callback có side effect hoặc có thể trả null ngoài hợp đồng, không áp dụng luật mà bỏ qua hiệu ứng.

### 26.5. Kiểm thử constructor và null policy

```java
// Kỳ vọng ném NullPointerException:
// Option.some(null);
// Result.ok(null);
// Result.err(null);

// Kỳ vọng trả None:
// Option.fromNullable(null);
```

Đây là những bất biến của implementation trong bài. Nếu dự án chọn chính sách khác, phải viết lại contract test tương ứng.

## 27. Các lỗi thường gặp khi dùng record và sealed interface

### Lỗi 1 — Nghĩ record làm bất biến mọi thứ

`record Payload(List<String> data)` vẫn có thể giữ danh sách mutable. Dùng snapshot/kiểu phần tử bất biến khi hợp đồng yêu cầu.

### Lỗi 2 — Coi sealed nghĩa là không thể có null

`Option<?> value = null` vẫn là phép gán Java hợp lệ. Sealed chỉ quản lý tập lớp triển khai, không cấm tham chiếu null.

### Lỗi 3 — Tự cast từ `Some<?>` sang `Some<T>` khắp chương trình

Generic type bị erasure. Dùng `fold`, wildcard hoặc pattern phù hợp, không dựa vào unchecked cast để xử lý mọi nhánh.

### Lỗi 4 — Trả `Ok(null)` mà không có hợp đồng

Trong implementation này `Ok(null)` bị từ chối. Nếu muốn biểu diễn không có kết quả, dùng `Option`/`None`; nếu muốn nullable là dữ liệu hợp lệ, cần thiết kế khác.

### Lỗi 5 — Dùng `map` khi callback trả Result

`map` có thể tạo `Result<Result<U,E>,E>`. Nếu cần nối bước có thể lỗi, dùng `flatMap`.

### Lỗi 6 — Tưởng `flatMap` tự tích lũy mọi lỗi

Implementation `Result.flatMap` là fail-fast: ở nhánh Err không gọi bước tiếp. Muốn thu mọi lỗi kiểm tra độc lập, cần Validation/Applicative hoặc báo cáo tích lũy riêng.

### Lỗi 7 — Chuyển mọi exception thành một lỗi nghiệp vụ

Không nên che lỗi lập trình và lỗi môi trường thành `Problem("request","invalid")`. Chỉ chuyển các lỗi dự kiến tại đúng ranh giới.

### Lỗi 8 — Biến mọi trường hợp thiếu thành “không có quyền”

`None` không chứa nguyên nhân. Không được tùy ý gán một lỗi cụ thể nếu không có bằng chứng nguyên nhân.

### Lỗi 9 — Dùng `Result` như một transaction

Trả Err không tự rollback thao tác ghi dữ liệu đã thực hiện. Tác dụng phụ, retry và idempotency cần thiết kế riêng.

### Lỗi 10 — Dùng cú pháp Java 21 trong dự án Java 17

Pattern matching `switch` chuẩn hóa ở Java 21, không phải Java 17. Dùng `fold`/`instanceof` nếu dự án giữ Java 17 không bật preview.

### Lỗi 11 — Chạy pipeline trên Map mutable bị sửa đồng thời

Hàm thuần trên dữ liệu snapshot cần input ổn định. Một `Map` bị ghi đồng thời có thể làm kết quả thay đổi hoặc vi phạm giả định, dù hàm bên trong không gọi `put`.

### Lỗi 12 — Tạo kiểu generic quá trừu tượng cho nghiệp vụ nhỏ

Một record miền có tên rõ có thể tốt hơn framework HKT tùy biến khi chỉ có một vài luồng kiểm tra. Đánh đổi theo nhu cầu thực tế và khả năng đọc của nhóm phát triển.

## 28. Bài tập thực hành

### Bài 1 — Nhận diện sum type và product type

Giải thích vì sao `Result<T,E>` là lựa chọn giữa hai nhánh, còn `Problem(field,code)` là một giá trị có hai thành phần. Trình bày cách chúng kết hợp để mô hình hóa lỗi xác thực.

### Bài 2 — Hoàn thiện `Option.map`

Từ `Option.java` trong bài, bỏ phần triển khai `map` rồi viết lại qua `fold`. Kiểm tra:

```java
Option.some(5).map(n -> n * 3);
// Some(15)

Option.<Integer>none().map(n -> n * 3);
// None
```

Vì sao callback không được gọi trong nhánh None?

### Bài 3 — Phân biệt `map` và `flatMap`

Cho:

```java
static Option<Integer> halfIfEven(int n) {
    return n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();
}
```

So sánh kiểu và kết quả của:

```java
Option.some(8).map(n -> halfIfEven(n));
Option.some(8).flatMap(n -> halfIfEven(n));
```

Đáp án định hướng: lần đầu có hai lớp Option; lần sau có một lớp.

### Bài 4 — Thiết kế `Result<Order,Problem>`

Viết hàm kiểm tra một request có SKU, số lượng và ngày giao dự kiến. Phân biệt input thô, record miền hợp lệ và lỗi có mã/field. Không để constructor miền chấp nhận trạng thái sai.

### Bài 5 — Dùng `mapError`

Một hàm trả `Result<Integer,String>` với các mã lỗi kỹ thuật. Chuyển thành `Result<Integer,Problem>` bằng `mapError` và giải thích vì sao nhánh Ok vẫn giữ nguyên giá trị.

### Bài 6 — Xử lý đầy đủ hai nhánh với `fold`

Viết hàm:

```java
static String display(
    Result<Quote, Problem> outcome
) {
    // Trả "OK: ..." hoặc "ERR: ..." bằng fold.
}
```

Không dùng `get` không an toàn hoặc unchecked cast.

### Bài 7 — Record chứa `List` mutable

Tạo record có trường `List<String> tags`. Chứng minh thay đổi danh sách gốc có thể ảnh hưởng record. Viết compact constructor sử dụng `List.copyOf`; nêu giới hạn nếu phần tử là object mutable.

### Bài 8 — Java 17 và Java 21

Cài đặt hàm hiển thị Option bằng `fold` để chạy trên Java 17. Sau đó viết `switch` pattern matching cho Java 21, xử lý Some/None và giải thích tính exhaustive của sealed hierarchy.

### Bài 9 — Chọn đúng kiểu kết quả cho tìm kiếm

Thiết kế API truy vấn người dùng có ba trạng thái: tìm thấy, không tìm thấy, truy vấn thất bại. So sánh `Option<User>`, `Result<User,Problem>` và `Result<Option<User>,Problem>`.

### Bài 10 — Fail-fast và accumulate-all

Một CSV có ba dòng sai; hãy so sánh:

- `List<Result<Row,Problem>>`.
- `Result<List<Row>,Problem>` theo chính sách dừng sớm.
- `Result<List<Row>,List<Problem>>` với quy tắc thu mọi lỗi.
- Báo cáo lưu cả các dòng hợp lệ và lỗi.

Chỉ rõ cách giữ số dòng và điều kiện **không ghi dữ liệu nếu còn lỗi**.

### Bài 11 — Đồng bộ và trạng thái

Một hàm tính báo giá nhận một `Map` sản phẩm mutable được cập nhật bởi luồng khác. Phân tích vì sao hàm không còn có đầu vào ổn định và đề xuất snapshot/hợp đồng transaction thích hợp.

### Bài 12 — Ranh giới exception

Một repository có thể ném `IOException`, trong khi xác thực số lượng có thể trả `Result.err`. Phác thảo lớp điều phối chuyển lỗi dự kiến thành kiểu miền mà không che `NullPointerException` do bug.

### Bài 13 — Kiểm thử luật Monad

Với `m = Option.some(8)`, `f = halfIfEven`, `g(n) = Option.some("v=" + n)`, viết test cho left identity, right identity và associativity bằng `equals`.

### Bài 14 — Thiết kế hierarchy trạng thái đơn hàng

Tạo sealed interface `OrderStatus` có nhánh Pending, Paid(transactionId) và Cancelled(reason). Bổ sung hàm chuyển trạng thái trả `Result<OrderStatus,TransitionProblem>`. Xác định những chuyển trạng thái bị từ chối.

### Bài 15 — Đánh đổi tạo kiểu riêng hay dùng JDK

Đội ngũ chỉ cần biểu diễn một trường địa chỉ phụ có thể trống. Có nên dùng `Optional<Address>` hay tự xây `Option<Address>`? Phân tích nhu cầu, tương thích API, chi phí conversion và các phép biến đổi cần dùng.

## 29. Câu hỏi tự đánh giá

1. Vì sao `null` và exception không phải lúc nào cũng là cách phù hợp để biểu diễn lỗi nghiệp vụ?
2. `Option<T>` và `Result<T,E>` khác nhau về thông tin giữ lại ra sao?
3. Record giúp tạo dữ liệu có cấu trúc qua những phương thức nào?
4. `sealed interface` giới hạn điều gì, và giới hạn nào không được bảo đảm?
5. Vì sao nhánh record của sealed interface là lựa chọn thuận tiện?
6. Java 17 hỗ trợ record và sealed interface ở trạng thái nào?
7. Pattern matching trong `switch` trở thành tính năng chuẩn ở Java nào?
8. `fold` làm rõ hai nhánh của Option/Result thế nào?
9. Khi `Option.none().map(f)` chạy, `f` có được gọi không?
10. Tại sao `flatMap` khác `map` nếu callback trả lại Option hoặc Result?
11. Vì sao `Result.flatMap` của bài yêu cầu cùng loại lỗi `E`?
12. `mapError` giúp làm gì, và nhánh Ok được xử lý thế nào?
13. Tại sao `Result.err` không tự bắt exception từ callback?
14. Khi nào `Result<Option<A>,E>` là mô hình chính xác hơn `Option<A>`?
15. Tại sao một record chứa `List` chưa chắc bất biến sâu?
16. `List.copyOf` bảo đảm điều gì và không bảo đảm điều gì?
17. Java generic invariant nghĩa là gì đối với `Option<Integer>` và `Option<Number>`?
18. Vì sao dùng wildcard `? extends` và `? super` trong callback của `map`?
19. Type erasure ảnh hưởng phép `instanceof` với generic type thế nào?
20. `Optional.map` xử lý callback trả `null` khác `Option.map` của bài ở đâu?
21. Kiểu Result tự xây khác cơ chế exception chuẩn ở Java thế nào?
22. `List<Result<A,E>>` khác `Result<List<A>,E>` ở đâu?
23. Khi nào fail-fast phù hợp, và khi nào cần tích lũy mọi lỗi?
24. Vì sao Result không thay thế transaction/rollback?
25. `CompletableFuture<Result<T,E>>` có bao nhiêu lớp ngữ cảnh?
26. Sự khác nhau giữa CompletableFuture completed exceptionally và Result.Err là gì?
27. Trong một lõi nghiệp vụ thuần, tại sao cần kiểm soát snapshot đầu vào?
28. Tại sao equality theo nội dung có ý nghĩa hơn `==` cho record trong các test?
29. Nếu thêm nhánh mới vào sealed hierarchy, những nơi xử lý exhaustive cần được xem xét ra sao?
30. Điều gì quyết định nên dùng `Optional` sẵn có hay tạo một kiểu Option riêng?

## 30. Kết luận: diễn đạt trạng thái hợp lệ bằng kiểu

Với Java 17 trở lên, `record` và `sealed interface` cung cấp một nền tảng rõ ràng để mô hình hóa hai tình huống phổ biến:

```text
Option<T>
   Some(value) | None

Result<T,E>
   Ok(value)   | Err(error)
```

`record` cho phép tạo các nhánh chứa dữ liệu với accessor và equality theo nội dung; `sealed interface` giới hạn tập nhánh có thể triển khai. `fold` giúp xử lý đủ các nhánh trên Java 17; `map` và `flatMap` giúp biến đổi và nối các bước theo kiểu hàm. Khi cần lỗi có cấu trúc, `Result<T,E>` lưu được lý do thay vì buộc mọi nơi dựa vào `null` hoặc thông điệp exception.

Nhưng **hệ kiểu không tự bảo đảm mọi bất biến**: record không deep-immutable, sealed không cấm tham chiếu null, generic bị type erasure, callback có thể ném exception hoặc tạo tác dụng phụ, và Result không quản lý transaction. Những giới hạn đó phải được xử lý bằng constructor, chính sách null, quyền sở hữu dữ liệu, validation, thiết kế API và ranh giới I/O phù hợp.

**Năng lực cốt lõi của Functional Programming trong mô hình dữ liệu Java** là biến các trạng thái đáng quan tâm thành **những kiểu dữ liệu rõ nghĩa, có thể hợp thành và có thể kiểm thử**, thay vì trải logic kiểm tra lỗi rời rạc khắp chương trình. Hãy bắt đầu từ nhu cầu nghiệp vụ, tận dụng `Optional` khi đủ dùng, và chỉ tạo `Option`/`Result` riêng khi hợp đồng và lợi ích thực sự rõ ràng.
