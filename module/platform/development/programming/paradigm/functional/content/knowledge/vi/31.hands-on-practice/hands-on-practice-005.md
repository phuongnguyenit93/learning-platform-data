# Tích lũy nhiều lỗi kiểm tra biểu mẫu bằng Applicative

## 1. Bài thực hành: một biểu mẫu sai sáu trường nên báo bao nhiêu lỗi?

Giả sử người dùng điền biểu mẫu đăng ký tài khoản với các trường: tên, email, tuổi, mật khẩu, xác nhận mật khẩu và đồng ý điều khoản. Họ gửi dữ liệu:

```text
name          = " "
email         = "not-an-email"
age           = "17"
password      = "abc"
confirmation  = ""
acceptedTerms = false
```

Một thiết kế *fail-fast* trả về lỗi tên trống rồi dừng. Người dùng sửa tên, gửi lại, nhận lỗi email, rồi tiếp tục sửa từng trường. Trải nghiệm này không phù hợp khi **nhiều trường độc lập có thể được kiểm tra ngay trong cùng một lượt**.

Mục tiêu của bài là tạo kết quả:

```text
name          → required
email         → invalid_format
age           → too_young
password      → too_short
password      → missing_uppercase
password      → missing_digit
confirmation  → required
acceptedTerms → must_accept
```

Tám lỗi cùng được thu thập, có thứ tự rõ ràng và không làm mất thông tin trường nào sai. Sau khi những kiểm tra độc lập đạt, ta thực hiện kiểm tra **phụ thuộc**: mật khẩu xác nhận phải trùng mật khẩu đã được xác thực.

Đây là bài thuộc chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu module là nắm tư duy lập trình hàm: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm. Bài tập cụ thể cho thấy **Applicative** đặc biệt phù hợp khi nhiều phép kiểm tra độc lập cần gom lỗi, còn **Monad/`flatMap`** phù hợp khi bước tiếp theo phụ thuộc giá trị trước.

Bài dùng **Java 17** và **JUnit Jupiter 5**. Mã nguồn tham khảo hoàn chỉnh nằm ở mục 13; các mục trước giải thích tư duy để có thể tự triển khai trước khi xem lời giải.

### Sau bài này, bạn có thể

1. Giải thích vì sao một chuỗi `flatMap` thường chỉ trả lỗi đầu tiên.
2. Thiết kế `Validation<T>` biểu diễn **thành công hoặc danh sách lỗi không rỗng**.
3. Viết `map`, `map2`, `map3` và `ap` theo hướng Applicative.
4. Gộp lỗi từ nhiều trường mà không sửa dữ liệu đầu vào.
5. Chọn cách kết hợp kiểm tra độc lập với kiểm tra phụ thuộc.
6. Duy trì thứ tự, mã lỗi, vị trí trường và chính sách riêng tư.
7. Viết test cho đủ bốn tổ hợp: thành công/thất bại của hai phép kiểm tra.
8. Kiểm thử danh sách lỗi, trường rỗng, giá trị biên và luật hợp thành.
9. Mở rộng sang danh sách dòng biểu mẫu với `traverse`.
10. Biết khi nào nên chuyển validation từ lõi thuần sang tầng I/O.

## 2. Đầu ra mong muốn: lỗi là dữ liệu, không phải log

Kiểm tra biểu mẫu là một phép biến đổi:

```text
RawForm
   │
   ▼
Validation<Registration>
   │
   ├── Success(Registration)
   │
   └── Failure([FormError, FormError, ...])
```

Ta sẽ dùng lỗi có cấu trúc:

```java
record FormError(String field, String code) {}
```

Ví dụ:

```java
new FormError("email", "invalid_format");
new FormError("password", "missing_digit");
```

**Không** dùng chuỗi như `"Mật khẩu abc123 quá yếu"` làm lỗi chuẩn. Lý do:

- Có thể bản địa hóa lời nhắn tiếng Việt/Anh ở tầng UI.
- Test so mã lỗi ổn định, ít phụ thuộc cách diễn đạt.
- Frontend biết đúng trường để hiện cảnh báo.
- Tránh phản chiếu mật khẩu hoặc dữ liệu cá nhân trong thông điệp.
- Có thể nhóm, đếm, ưu tiên lỗi mà không parse text.

**Contract của bài:** `Failure` chứa **ít nhất một lỗi**, mỗi lỗi có `field` và `code` không trống. `Success` chứa giá trị đã qua kiểm tra, không chứa `null`. Danh sách lỗi được sao chép và không cho sửa từ bên ngoài.

## 3. Quy tắc nghiệp vụ của biểu mẫu

Để thực hành chính xác, ta định nghĩa đầy đủ các quy tắc, thay vì để implementation tự đoán:

| Trường | Quy tắc hợp lệ | Mã lỗi khi không hợp lệ |
| --- | --- | --- |
| `name` | Không null/blank, sau `strip` dài 2–60 đơn vị `char` Java | `required`, `too_short`, `too_long` |
| `email` | Không blank, dài tối đa 254, khớp mẫu email minh họa | `required`, `invalid_format` |
| `age` | Chuỗi chữ số ASCII tạo số nguyên từ 18 đến 120 | `required`, `invalid_format`, `out_of_range`, `too_young`, `too_old` |
| `password` | Không rỗng; dài ít nhất 12 `char`, có chữ hoa và có chữ số | `required`, `too_short`, `missing_uppercase`, `missing_digit` |
| `confirmation` | Không null và không rỗng | `required` |
| `acceptedTerms` | Phải là `true` | `must_accept` |
| Quan hệ mật khẩu | `confirmation` bằng `password` | `does_not_match` |

**Lưu ý:** Đây là chính sách giáo dục, không phải bộ kiểm tra email toàn diện theo mọi RFC, và không phải khuyến nghị tự xây hệ thống bảo mật mật khẩu production. Ứng dụng thật phải có quy tắc password security riêng, cơ chế hash phù hợp và không log/lưu mật khẩu nguyên văn.

### 3.1. Các loại kiểm tra khác nhau

Nhóm **độc lập**:

```text
validateName(raw.name)
validateEmail(raw.email)
validateAge(raw.age)
validatePassword(raw.password)
validateConfirmation(raw.confirmation)
validateTerms(raw.acceptedTerms)
```

Nhóm **phụ thuộc**:

```text
Nếu password và confirmation đã qua validation:
    password == confirmation ?
```

Không thể kiểm tra một cách có nghĩa rằng hai giá trị đã chuẩn hóa trùng nhau nếu một bước cần thiết trước đó chưa thành công. Vì thế, ta xây **hai giai đoạn** thay vì ép tất cả vào một chuỗi fail-fast.

## 4. Tại sao `flatMap` đơn thuần dễ mất các lỗi độc lập?

Giả sử ta có các hàm:

```java
Validation<String> name = checkName(raw.name());
Validation<String> email = checkEmail(raw.email());
Validation<Integer> age = checkAge(raw.ageText());
```

Một chuỗi phụ thuộc kiểu Monad thường có dạng:

```java
checkName(raw.name()).andThen(name ->
    checkEmail(raw.email()).andThen(email ->
        checkAge(raw.ageText()).map(age ->
            new Personal(name, email, age)
        )
    )
);
```

Khi `checkName` trả Failure, lambda bên trong `andThen` **không chạy**, nên `checkEmail` và `checkAge` không được gọi. Đây là hành vi **đúng** cho một phép nối phụ thuộc: nếu chưa có `CustomerId`, ta không thể truy vấn đơn hàng của khách đó.

Nhưng với các trường form độc lập, nó làm người dùng phải sửa lỗi theo từng lượt. Ta cần một phép kết hợp có thể gom lỗi từ **cả hai vế**, dù một vế thất bại.

### 4.1. Cần gì ngoài `flatMap`?

Một toán tử:

```text
map2:
    Validation<A> × Validation<B> × (A × B → C)
           → Validation<C>
```

Quy tắc:

- Hai vế thành công → tính `combine(a,b)` rồi trả Success.
- Vế trái lỗi → giữ lỗi trái.
- Vế phải lỗi → giữ lỗi phải.
- Cả hai lỗi → **nối hai danh sách lỗi**.

Đó là cách kết hợp theo phong cách **Applicative validation**.

## 5. Applicative nhìn dưới dạng bảng quyết định

Giả sử `first : Validation<A>` và `second : Validation<B>`. Kết quả `map2(first, second, combine)`:

| `first` | `second` | Kết quả |
| --- | --- | --- |
| `Success(a)` | `Success(b)` | `Success(combine(a,b))` |
| `Failure([e1])` | `Success(b)` | `Failure([e1])` |
| `Success(a)` | `Failure([e2])` | `Failure([e2])` |
| `Failure([e1])` | `Failure([e2])` | `Failure([e1,e2])` |

Thử thêm hai lỗi bên trái và ba lỗi bên phải:

```text
Failure([name.required, name.too_short])
    ⊗
Failure([email.invalid, age.too_young, terms.must_accept])
    =
Failure([
  name.required,
  name.too_short,
  email.invalid,
  age.too_young,
  terms.must_accept
])
```

Ký hiệu `⊗` ở đây minh họa **gộp lỗi theo thứ tự trái–phải**, không phải cú pháp Java.

### 5.1. Vì sao không thể chỉ dùng `Optional`?

`Optional.empty()` biểu diễn **thiếu kết quả**, nhưng không chứa *field*, *mã lỗi* hoặc **nhiều nguyên nhân**. Một nhóm lỗi nên là dữ liệu có cấu trúc, như `List<FormError>` trong Failure.

### 5.2. Vì sao không gom mọi exception?

Exception có thể chỉ ra lỗi lập trình, lỗi cơ sở dữ liệu, lỗi timeout hoặc dữ liệu sai. **Chỉ lỗi xác thực dự kiến** nên được biến thành FormError theo contract. Không bắt `Exception` tổng quát để “thu thập thêm lỗi” rồi vô tình che sự cố hệ thống.

## 6. Phép nối lỗi là nền tảng đại số của Applicative

Một danh sách lỗi có phép nối:

```text
combineErrors(xs, ys) = xs ++ ys
```

Phép nối danh sách là **kết hợp** (*associative*):

```text
(xs ++ ys) ++ zs = xs ++ (ys ++ zs)
```

Và có **phần tử đơn vị** là danh sách rỗng:

```text
[] ++ xs = xs
xs ++ [] = xs
```

Như vậy, List với phép nối là một **Monoid**. Ở góc nhìn cơ chế gộp hai kết quả thất bại, chỉ cần phép toán ghép có tính kết hợp (cấu trúc Semigroup) đã rất hữu ích.

**Tại sao `Failure` vẫn cấm danh sách lỗi rỗng?** Vì trạng thái “thất bại nhưng không có lý do” khó xử lý ở UI. Phần tử đơn vị danh sách rỗng được dùng **bên trong phép tích lũy**, không có nghĩa phải tạo `Failure([])` như một giá trị hợp lệ công khai.

### 6.1. Nối lỗi có thứ tự không giao hoán

```text
[A] ++ [B] = [A, B]
[B] ++ [A] = [B, A]
```

Hai danh sách có cùng tập lỗi nhưng **khác thứ tự**. Bài này chọn thứ tự theo **thứ tự trường hiển thị trên form**, sau đó theo thứ tự quy tắc trong từng trường. Điều đó giúp UI và test có kết quả ổn định.

Nếu nghiệp vụ xem lỗi như tập hợp không thứ tự, có thể so theo multiset/set với quy tắc loại trùng rõ; đừng âm thầm sắp xếp theo HashMap hoặc parallel Stream rồi vô tình làm thứ tự không ổn định.

## 7. Bước 1: mô hình `Success` và `Failure` là hai nhánh có kiểu

Java 17 hỗ trợ `sealed interface` và `record`, thuận tiện cho mô hình tổng hợp:

```java
public sealed interface Validation<T>
    permits Success, Failure {

    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    );
}
```

Hai record:

```java
public record Success<T>(T value)
    implements Validation<T> {

    public Success {
        Objects.requireNonNull(value, "value");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    ) {
        return onSuccess.apply(value);
    }
}

public record Failure<T>(List<FormError> errors)
    implements Validation<T> {

    public Failure {
        errors = List.copyOf(
            Objects.requireNonNull(errors, "errors")
        );

        if (errors.isEmpty()) {
            throw new IllegalArgumentException(
                "failure must have at least one error"
            );
        }
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super List<FormError>, ? extends R> onFailure
    ) {
        return onFailure.apply(errors);
    }
}
```

Đây là các **mảnh trích** từ lớp hoàn chỉnh ở mục 13. Trong bài thực hành, các record trên được đặt **lồng trong `FormValidationDemo`** để chạy từ một file Java.

### 7.1. Tại sao dùng `fold`?

`fold` yêu cầu cung cấp **hai cách xử lý**:

```text
fold(onSuccess, onFailure)
```

Vì đó là method ở chính hai record, ta không phải viết pattern matching `instanceof Success<T>` với type parameter có thể vướng type erasure của Java 17. `fold` cũng giúp viết `map`, `andThen` và `map2` một cách tường minh, có kiểu.

### 7.2. Bất biến của dữ liệu lỗi

`Failure` dùng `List.copyOf`: khi caller đưa một ArrayList mutable, Failure sao chép cấu trúc danh sách và không cho caller thêm/xóa lỗi sau đó. Các phần tử `FormError` là record chứa String, phù hợp với mục đích snapshot của bài.

## 8. Bước 2: `map` biến đổi thành công và giữ lỗi

Đối với `Validation<T>`, `map` nhận `T → U`:

```java
default <U> Validation<U> map(
    Function<? super T, ? extends U> mapper
) {
    Objects.requireNonNull(mapper, "mapper");

    return this.<Validation<U>>fold(
        value -> new Success<U>(mapper.apply(value)),
        errors -> new Failure<U>(errors)
    );
}
```

Ý nghĩa:

```text
Success(5).map(x -> x + 1) → Success(6)
Failure([e]).map(f)      → Failure([e])
```

Nếu mapper là **hàm thuần, tổng** trong miền hợp lệ, nó không thêm lỗi. `map` chỉ là biến đổi **giá trị đã qua validation**.

### 8.1. Cẩn thận với callback null hoặc ném exception

`Success` cấm giá trị null. Vì thế mapper trả null sẽ tạo `NullPointerException` trong constructor. Ta không tự đổi lỗi lập trình đó thành FormError, bởi FormError đại diện **lỗi kiểm tra dữ liệu người dùng**, không phải mọi thất bại runtime.

## 9. Bước 3: `andThen` dành cho kiểm tra phụ thuộc

`andThen` tương tự hướng `flatMap` của Monad:

```java
default <U> Validation<U> andThen(
    Function<? super T, ? extends Validation<U>> next
) {
    Objects.requireNonNull(next, "next");

    return this.<Validation<U>>fold(
        value -> Objects.requireNonNull(
            next.apply(value),
            "next result"
        ),
        errors -> new Failure<U>(errors)
    );
}
```

Nếu bước trước là Failure, callback `next` **không được gọi**.

Ví dụ:

```java
Validation<Integer> parsedAge = checkAge("20");

Validation<String> message = parsedAge.andThen(age ->
    age >= 18
        ? ok("adult")
        : error("age", "too_young")
);
```

Nếu `parsedAge` không có số nguyên hợp lệ, ta không thể gọi phép so sánh `age >= 18` có ý nghĩa. Đây là nối phụ thuộc hợp lý.

**Nhưng** nếu kiểm tra tên và email độc lập, `andThen` không phải công cụ để thu cả hai lỗi. Ta cần `map2`.

## 10. Bước 4: viết `map2` gộp cả lỗi trái lẫn lỗi phải

Với `fold`, ta xử lý đầy đủ bốn tổ hợp:

```java
public static <A, B, R> Validation<R> map2(
    Validation<A> first,
    Validation<B> second,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    Objects.requireNonNull(combine, "combine");

    return first.<Validation<R>>fold(
        left -> second.<Validation<R>>fold(
            right -> new Success<R>(
                combine.apply(left, right)
            ),
            errorsRight -> new Failure<R>(errorsRight)
        ),
        errorsLeft -> second.<Validation<R>>fold(
            right -> new Failure<R>(errorsLeft),
            errorsRight -> new Failure<R>(
                concat(errorsLeft, errorsRight)
            )
        )
    );
}

private static List<FormError> concat(
    List<FormError> left,
    List<FormError> right
) {
    List<FormError> combined =
        new ArrayList<>(left.size() + right.size());

    combined.addAll(left);
    combined.addAll(right);

    return List.copyOf(combined);
}
```

`concat` dùng một ArrayList **mutable cục bộ** để xây kết quả, rồi trả snapshot không sửa được. Đó là kỹ thuật hoàn toàn phù hợp trong thiết kế theo tư duy hàm: bất biến ở **giao diện công khai**, mutation cục bộ không thoát ra ngoài.

### 10.1. Điều gì không xảy ra?

Khi `first` là Failure, `combine` **không chạy**. Nếu `second` cũng Failure, ta nối lỗi. Nếu `second` Success, ta giữ lỗi trái.

Vì các đối số `first`/`second` là **giá trị Validation đã được tính**, không có lời gọi nào được “quay lại” để kiểm tra dữ liệu. Applicative chỉ kết hợp kết quả của những kiểm tra độc lập đã được thực hiện.

### 10.2. Java đánh giá đối số trước khi gọi `map2`

```java
Validation<Pair<String, String>> result =
    map2(
        checkName(raw.name()),
        checkEmail(raw.email()),
        Pair::new
    );
```

Java đánh giá biểu thức đối số theo thứ tự xác định của ngôn ngữ trước khi gọi `map2`. Vì `checkName` trả `Failure` **như một giá trị** chứ không ném exception, `checkEmail` vẫn có thể được đánh giá và trả lỗi riêng.

Nếu `checkName` ném exception bất ngờ, phép gọi có thể dừng trước khi các đối số sau được đánh giá; **Applicative không tự bắt mọi exception**. Vì thế validators dự kiến phải xử lý input xấu bằng `Failure` thay vì ném cho những tình huống nằm trong hợp đồng.

## 11. Bước 5: xây `map3` từ `map2`

Các form có nhiều hơn hai trường. Ta không cần viết lại 8 tổ hợp cho ba vế:

```java
public record Pair<A, B>(A first, B second) {}

@FunctionalInterface
public interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}

public static <A, B, C, R> Validation<R> map3(
    Validation<A> first,
    Validation<B> second,
    Validation<C> third,
    TriFunction<? super A, ? super B,
                ? super C, ? extends R> combine
) {
    Objects.requireNonNull(combine, "combine");

    Validation<Pair<A, B>> firstTwo =
        map2(first, second, Pair::new);

    return map2(
        firstTwo,
        third,
        (pair, value) -> combine.apply(
            pair.first(),
            pair.second(),
            value
        )
    );
}
```

Nhờ tính kết hợp của phép nối lỗi, ba Validation thất bại có thể tạo một danh sách lỗi theo thứ tự:

```text
first errors ++ second errors ++ third errors
```

Không cần thêm trường hợp `if (firstFailure) return firstFailure` ở tầng form, vì như vậy sẽ làm **mất lỗi** từ những trường khác.

### 11.1. Khi nào cần `map4`, `map5`?

Có thể tạo bằng cách lồng `map2` và record tạm, dùng thư viện cung cấp combinator có arity lớn, hoặc tạo builder có ngữ nghĩa rõ. Bài này dùng **hai `map3` + một `map2`** cho sáu trường; cách này đủ rõ và không tạo quá nhiều overload.

## 12. Bước 6: hiểu `ap` — hình thức quen thuộc của Applicative

Một định nghĩa Applicative thường dùng phép `pure` và áp dụng một hàm nằm trong ngữ cảnh:

```text
pure(x) : Validation<A>

ap:
    Validation<Function<A, B>>
    × Validation<A>
    → Validation<B>
```

Ta đã có `map2`, nên viết `ap` rất ngắn:

```java
public static <A, B> Validation<B> ap(
    Validation<Function<A, B>> function,
    Validation<A> argument
) {
    return map2(
        function,
        argument,
        (fn, value) -> fn.apply(value)
    );
}
```

Ví dụ:

```java
Validation<Function<Integer, Integer>> plusOne =
    ok(value -> value + 1);

Validation<Integer> input = ok(5);

Validation<Integer> output = ap(plusOne, input);

// Success(6)
```

`map2` là dạng **thuận tiện cho Java** vì tránh tạo nhiều hàm curry lồng nhau. Khái niệm vẫn là “nhiều giá trị được bao trong ngữ cảnh, kết hợp bằng một hàm thuần”.

Không nên nhầm Applicative với thư viện Java `Application`; tên gọi xuất phát từ cấu trúc toán học của phép áp dụng hàm trong ngữ cảnh.

## 13. Lời giải tham khảo: một file Java 17 hoàn chỉnh

Đặt toàn bộ mã sau vào **`FormValidationDemo.java`** khi thực hành trong dự án riêng. Đây là chương trình tự chứa, dùng các lớp thư viện chuẩn Java. Bài học hiện tại chỉ hướng dẫn; không yêu cầu tạo thêm file ngoài hai tệp bài học được giao.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class FormValidationDemo {
    private FormValidationDemo() {}

    public record FormError(String field, String code) {
        public FormError {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(code, "code");

            if (field.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException(
                    "field and code must not be blank"
                );
            }
        }
    }

    // Dữ liệu thô ở ranh giới form: các String có thể null.
    public record RegistrationForm(
        String name,
        String email,
        String ageText,
        String password,
        String confirmation,
        boolean acceptedTerms
    ) {}

    // Giá trị đã qua kiểm tra. Password chỉ tồn tại
    // tạm thời trong ví dụ; không log/lưu nguyên văn.
    public record Registration(
        String name,
        String email,
        int age,
        String password
    ) {}

    public sealed interface Validation<T>
        permits Success, Failure {

        <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        );

        default <U> Validation<U> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return this.<Validation<U>>fold(
                value -> new Success<U>(
                    mapper.apply(value)
                ),
                errors -> new Failure<U>(errors)
            );
        }

        default <U> Validation<U> andThen(
            Function<? super T,
                     ? extends Validation<U>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Validation<U>>fold(
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "next result"
                ),
                errors -> new Failure<U>(errors)
            );
        }
    }

    public record Success<T>(T value)
        implements Validation<T> {

        public Success {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        ) {
            return onSuccess.apply(value);
        }
    }

    public record Failure<T>(List<FormError> errors)
        implements Validation<T> {

        public Failure {
            errors = List.copyOf(
                Objects.requireNonNull(errors, "errors")
            );

            if (errors.isEmpty()) {
                throw new IllegalArgumentException(
                    "failure requires errors"
                );
            }
        }

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<? super List<FormError>,
                     ? extends R> onFailure
        ) {
            return onFailure.apply(errors);
        }
    }

    public static <T> Validation<T> ok(T value) {
        return new Success<>(value);
    }

    public static <T> Validation<T> error(
        String field,
        String code
    ) {
        return new Failure<>(
            List.of(new FormError(field, code))
        );
    }

    private static List<FormError> concat(
        List<FormError> left,
        List<FormError> right
    ) {
        List<FormError> combined =
            new ArrayList<>(left.size() + right.size());

        combined.addAll(left);
        combined.addAll(right);

        return List.copyOf(combined);
    }

    public static <A, B, R> Validation<R> map2(
        Validation<A> first,
        Validation<B> second,
        BiFunction<? super A, ? super B,
                   ? extends R> combine
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
        Objects.requireNonNull(combine, "combine");

        return first.<Validation<R>>fold(
            left -> second.<Validation<R>>fold(
                right -> new Success<R>(
                    combine.apply(left, right)
                ),
                errorsRight ->
                    new Failure<R>(errorsRight)
            ),
            errorsLeft -> second.<Validation<R>>fold(
                right -> new Failure<R>(errorsLeft),
                errorsRight -> new Failure<R>(
                    concat(errorsLeft, errorsRight)
                )
            )
        );
    }

    public record Pair<A, B>(A first, B second) {}

    @FunctionalInterface
    public interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    public static <A, B, C, R> Validation<R> map3(
        Validation<A> first,
        Validation<B> second,
        Validation<C> third,
        TriFunction<? super A, ? super B,
                    ? super C, ? extends R> combine
    ) {
        Objects.requireNonNull(combine, "combine");

        Validation<Pair<A, B>> firstTwo =
            map2(first, second, Pair::new);

        return map2(
            firstTwo,
            third,
            (pair, last) -> combine.apply(
                pair.first(),
                pair.second(),
                last
            )
        );
    }

    public static <A, B> Validation<B> ap(
        Validation<Function<A, B>> function,
        Validation<A> argument
    ) {
        return map2(
            function,
            argument,
            (fn, value) -> fn.apply(value)
        );
    }

    public static Validation<String> checkName(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("name", "required");
        }

        String value = raw.strip();

        if (value.length() < 2) {
            return error("name", "too_short");
        }

        if (value.length() > 60) {
            return error("name", "too_long");
        }

        return ok(value);
    }

    public static Validation<String> checkEmail(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("email", "required");
        }

        String value = raw.strip();

        // Regex tối giản để dạy Validation, không đầy đủ
        // mọi trường hợp email hợp lệ theo các RFC.
        boolean formatOk = value.matches(
            "[^@\\s]+@[^@\\s]+\\.[^@\\s]+"
        );

        if (value.length() > 254 || !formatOk) {
            return error("email", "invalid_format");
        }

        return ok(value);
    }

    public static Validation<Integer> checkAge(
        String raw
    ) {
        if (raw == null || raw.isBlank()) {
            return error("age", "required");
        }

        String value = raw.strip();

        if (!value.matches("[0-9]+")) {
            return error("age", "invalid_format");
        }

        int age;

        try {
            age = Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            return error("age", "out_of_range");
        }

        if (age < 18) {
            return error("age", "too_young");
        }

        if (age > 120) {
            return error("age", "too_old");
        }

        return ok(age);
    }

    public static Validation<String> checkPassword(
        String raw
    ) {
        if (raw == null || raw.isEmpty()) {
            return error("password", "required");
        }

        List<FormError> errors = new ArrayList<>();

        if (raw.length() < 12) {
            errors.add(new FormError(
                "password",
                "too_short"
            ));
        }

        if (raw.codePoints()
            .noneMatch(Character::isUpperCase)) {
            errors.add(new FormError(
                "password",
                "missing_uppercase"
            ));
        }

        if (raw.codePoints()
            .noneMatch(Character::isDigit)) {
            errors.add(new FormError(
                "password",
                "missing_digit"
            ));
        }

        if (!errors.isEmpty()) {
            return new Failure<>(errors);
        }

        return ok(raw);
    }

    public static Validation<String> checkConfirmation(
        String raw
    ) {
        if (raw == null || raw.isEmpty()) {
            return error("confirmation", "required");
        }

        return ok(raw);
    }

    public static Validation<Boolean> checkTerms(
        boolean accepted
    ) {
        return accepted
            ? ok(true)
            : error("acceptedTerms", "must_accept");
    }

    private record Personal(
        String name,
        String email,
        int age
    ) {}

    private record Security(
        String password,
        String confirmation,
        boolean acceptedTerms
    ) {}

    private record IndependentlyChecked(
        String name,
        String email,
        int age,
        String password,
        String confirmation
    ) {}

    public static Validation<Registration> validate(
        RegistrationForm raw
    ) {
        Objects.requireNonNull(raw, "form");

        // Giai đoạn A: các trường độc lập.
        Validation<Personal> personal = map3(
            checkName(raw.name()),
            checkEmail(raw.email()),
            checkAge(raw.ageText()),
            Personal::new
        );

        Validation<Security> security = map3(
            checkPassword(raw.password()),
            checkConfirmation(raw.confirmation()),
            checkTerms(raw.acceptedTerms()),
            Security::new
        );

        Validation<IndependentlyChecked> checked = map2(
            personal,
            security,
            (p, s) -> new IndependentlyChecked(
                p.name(),
                p.email(),
                p.age(),
                s.password(),
                s.confirmation()
            )
        );

        // Giai đoạn B: điều kiện phụ thuộc.
        return checked.andThen(value -> {
            if (!value.password().equals(
                value.confirmation()
            )) {
                return error(
                    "confirmation",
                    "does_not_match"
                );
            }

            return ok(new Registration(
                value.name(),
                value.email(),
                value.age(),
                value.password()
            ));
        });
    }

    public static List<FormError> errorsOf(
        Validation<?> result
    ) {
        Objects.requireNonNull(result, "result");

        return result.<List<FormError>>fold(
            value -> List.of(),
            errors -> errors
        );
    }

    public static void main(String[] args) {
        RegistrationForm invalid =
            new RegistrationForm(
                " ",
                "not-an-email",
                "17",
                "abc",
                "",
                false
            );

        Validation<Registration> result =
            validate(invalid);

        // Không in Registration hoặc mật khẩu nguyên văn.
        for (FormError error : errorsOf(result)) {
            System.out.println(
                error.field() + ":" + error.code()
            );
        }
    }
}
```

### 13.1. Kết quả chương trình tham khảo

```text
name:required
email:invalid_format
age:too_young
password:too_short
password:missing_uppercase
password:missing_digit
confirmation:required
acceptedTerms:must_accept
```

Mỗi dòng là một **lỗi có mã**, không chứa mật khẩu hay email người dùng. Dữ liệu được gom theo thứ tự nhóm `Personal` trước `Security`, trong từng nhóm theo thứ tự truyền vào `map3`.

### 13.2. Phạm vi code

- `FormValidationDemo` chỉ dùng thư viện Java chuẩn.
- Các validator không truy cập DB/network, không đọc clock/random, không sửa dữ liệu caller.
- Danh sách lỗi trả ra là snapshot không cho sửa.
- `Registration` giữ mật khẩu tạm thời để minh họa bước tiếp theo; hệ thống production phải chuyển mật khẩu sang cơ chế xử lý an toàn ở ranh giới thích hợp.
- Mẫu email và chính sách độ dài dùng để học kỹ thuật, cần được thay bằng specification sản phẩm khi triển khai thật.
- Không dùng `parallelStream` hoặc coroutine để thực hiện các validator; sự độc lập về **dữ liệu** không đồng nghĩa phải chạy các phép kiểm tra song song.

## 14. Đọc code từ ngoài vào: vì sao mọi trường đều được kiểm tra?

Lời gọi:

```java
Validation<Personal> personal = map3(
    checkName(raw.name()),
    checkEmail(raw.email()),
    checkAge(raw.ageText()),
    Personal::new
);
```

tạo ba **kết quả kiểm tra độc lập** rồi kết hợp. Ngay cả khi `checkName` trả Failure, hai phép kiểm tra còn lại vẫn được gọi khi các biểu thức đối số được đánh giá bình thường.

Tương tự:

```java
Validation<Security> security = map3(
    checkPassword(raw.password()),
    checkConfirmation(raw.confirmation()),
    checkTerms(raw.acceptedTerms()),
    Security::new
);
```

Một Failure trong `personal` **không ngăn** code tạo `security`. `map2(personal, security, ...)` sau đó nối lỗi hai nhóm.

Chỉ khi **tất cả sáu kết quả độc lập đều Success**, `checked.andThen(...)` mới chạy bước so sánh mật khẩu. Kết quả không bị “thành công một phần” dưới dạng object `Registration` chưa hợp lệ.

### 14.1. Giải thích ba điểm dừng rõ ràng

```text
RawForm
  │
  ├─ independent personal checks ──► Validation<Personal>
  │
  ├─ independent security checks ──► Validation<Security>
  │
  └─ map2
        │
        ├── Failure: ALL collected independent errors
        │
        └── Success(IndependentlyChecked)
                    │
                    ▼
             andThen password match
                    │
                    ├── Failure(confirmation mismatch)
                    └── Success(Registration)
```

Đây là sự kết hợp chủ đích giữa **Applicative** và **nối phụ thuộc kiểu Monad**, không phải một lựa chọn loại trừ nhau.

## 15. Walkthrough lỗi đầy đủ: tại sao có tám lỗi?

Với dữ liệu đầu bài:

```text
name=" "
email="not-an-email"
age="17"
password="abc"
confirmation=""
acceptedTerms=false
```

Ta tính từng nhánh:

| Kiểm tra | Kết quả |
| --- | --- |
| `checkName(" ")` | Failure([name.required]) |
| `checkEmail("not-an-email")` | Failure([email.invalid_format]) |
| `checkAge("17")` | Failure([age.too_young]) |
| `checkPassword("abc")` | Failure([password.too_short, password.missing_uppercase, password.missing_digit]) |
| `checkConfirmation("")` | Failure([confirmation.required]) |
| `checkTerms(false)` | Failure([acceptedTerms.must_accept]) |

Nhóm Personal có **3 lỗi**. Nhóm Security có **5 lỗi**. `map2` cuối nhận hai Failure và trả **8 lỗi**.

### 15.1. Vì sao không có `confirmation.does_not_match`?

Vì confirmation rỗng, chưa có giá trị hợp lệ để đối chiếu. Nếu thêm cả lỗi `required` lẫn `does_not_match` ở đây, người dùng có thể thấy lỗi lặp nguyên nhân hoặc bị dẫn dắt sai.

Sau khi mọi trường độc lập đều hợp lệ, bước phụ thuộc mới xác định mismatch. Đó là **một lựa chọn UX/hợp đồng được nêu rõ**, không phải luật bắt buộc của tất cả các form.

## 16. Walkthrough thành công: giá trị đã chuẩn hóa

Input:

```java
var valid = new FormValidationDemo.RegistrationForm(
    "  Lan Nguyen  ",
    "lan@example.test",
    "20",
    "StrongPass2026",
    "StrongPass2026",
    true
);
```

Đầu ra:

```java
new FormValidationDemo.Success<>(
    new FormValidationDemo.Registration(
        "Lan Nguyen",
        "lan@example.test",
        20,
        "StrongPass2026"
    )
);
```

Tên được chuẩn hóa bằng `strip()`. Tuổi được chuyển thành số nguyên; password **không được strip/đổi chữ hoa, chữ thường** vì làm vậy sẽ tự sửa bí mật của người dùng. Email chỉ strip khoảng trắng ngoài; mẫu không tự lower-case toàn bộ địa chỉ do có thể thay nghĩa của local part trong một số hệ thống.

### 16.1. Chỉ Success mới chứa `Registration`

Đây là invariant quan trọng: tầng nghiệp vụ sau validation không cần tự kiểm tra lại `age >= 18` hoặc `acceptedTerms`. Nhưng đây **không phải bằng chứng** rằng mọi dữ liệu thế giới ngoài đều hợp lệ; các bất biến liên quan DB/quyền/phiên giao dịch vẫn thuộc các ranh giới khác.

## 17. Xác nhận mật khẩu: một kiểm tra phụ thuộc làm rõ giới hạn Applicative

Giả sử:

```text
password     = "StrongPass2026"
confirmation = "StrongPass2027"
```

Cả hai giá trị riêng lẻ qua kiểm tra độc lập. Sau `map2`, `andThen` thấy không khớp và trả:

```java
Failure([
    FormError("confirmation", "does_not_match")
])
```

Một câu hỏi thường gặp: **“Applicative có kiểm tra quan hệ giữa hai trường được không?”**

Có thể, nếu hai giá trị đầu vào đã có sẵn và phép kiểm tra quan hệ được mô hình hóa như một validator **độc lập với các kết quả trước đó** theo một mô hình cụ thể. Nhưng ở bài này ta muốn tránh báo lỗi mismatch khi một trong hai field chưa hợp lệ. Do đó, so sánh được đặt **sau** giai đoạn Applicative.

### 17.1. Đánh đổi của thiết kế hai giai đoạn

Nếu email sai nhưng password/confirmation đều đủ điều kiện riêng và không khớp, code tham khảo trả lỗi email và **chưa trả mismatch**. Vì bước sau chỉ chạy khi toàn bộ giai đoạn đầu thành công.

Nếu sản phẩm yêu cầu **hiện mismatch ngay cả khi email sai**, có thể:

1. Validate riêng cặp mật khẩu và confirmation, với mismatch chạy khi **cả hai thành công**.
2. Kết hợp kết quả cặp này theo Applicative với name/email/age/terms.
3. Không dùng `andThen` trên toàn bộ form cho một quan hệ chỉ phụ thuộc hai trường.

Cách này giúp thu mismatch và lỗi email cùng lúc mà vẫn tránh lỗi dây chuyền khi password trống. Đây là **thiết kế dependency graph**: chỉ những phép kiểm tra phụ thuộc trực tiếp nhau mới phải nối fail-fast.

## 18. Phân biệt Applicative, Monad và Validation lỗi tích lũy

| Cách kết hợp | Bước sau cần giá trị bước trước? | Khi bước trước lỗi | Có gom lỗi độc lập? |
| --- | --- | --- | --- |
| `map` | Có một giá trị trong ngữ cảnh | Giữ Failure | Không tự gom lỗi mới |
| `andThen`/`flatMap` | Có | Không chạy bước sau | Thường fail-fast |
| `map2`/`map3` Applicative | Không cần phụ thuộc dữ liệu giữa các validator | Vẫn xét kết quả cả hai vế | Có, theo phép nối lỗi |
| Tích lũy lỗi nhiều dòng | Các dòng kiểm tra độc lập | Không bỏ qua những dòng khác | Có |
| Kết nối DB phụ thuộc ID | Có | Không gọi DB khi không có ID | Không nên gom như lỗi field |

Một implementation `Validation` có thể cung cấp **cả hai API** `map2` và `andThen`. Tuy nhiên, không nên suy rằng `andThen` tự thừa hưởng **cùng ý nghĩa tích lũy lỗi** của `map2`. Khi continuation chỉ tồn tại nếu giá trị trước hợp lệ, không có cách tổng quát nào để tạo “tất cả lỗi của bước chưa thể thực thi”.

### 18.1. Hình dung bằng dependency graph

```text
Name ─────────┐
Email ────────┤
Age ──────────┼──── independent
Password ─────┤
Confirmation ─┤
Terms ────────┘
       │
       ▼
   Dependencies:
     Password + Confirmation → must_match
       │
       ▼
   Valid Registration
```

Cách tách này gần với tư duy **Applicative cho các nhánh tĩnh** và **Monad cho nhánh phụ thuộc giá trị**.

## 19. Vì sao lỗi có cấu trúc tốt hơn chuỗi tiếng Việt ghép tay?

Thay vì:

```java
new FormError(
    "password",
    "Mật khẩu không đủ an toàn: " + raw
);
```

dùng:

```java
new FormError(
    "password",
    "missing_digit"
);
```

Ở frontend, mã lỗi được chuyển thành thông điệp:

```text
password.missing_digit
    → "Mật khẩu cần có ít nhất một chữ số."

age.too_young
    → "Người đăng ký phải đủ 18 tuổi."

acceptedTerms.must_accept
    → "Bạn cần đồng ý điều khoản để tiếp tục."
```

Tầng form validator thuần **không cần biết ngôn ngữ giao diện**. Bài học nhấn mạnh tách dữ liệu khỏi hiệu ứng/điều phối: core trả `FormError`, UI quyết định hiển thị, service quyết định log hoặc báo cáo.

### 19.1. Tránh đưa mật khẩu vào `FormError`

Kể cả khi mã lỗi an toàn, `Registration` trong bản demo vẫn chứa password. Tránh in `result` nguyên trạng, vì record `toString()` có thể in trường password. Chỉ in `errorsOf(result)` hoặc một trạng thái đã được che dữ liệu.

## 20. Kiểm thử đầu tiên: hai kết quả thành công

Các bài test sau giả định mã `FormValidationDemo.java` ở mục 13 được đặt cùng thư mục source với file `FormValidationDemoTest.java` trong một dự án có JUnit Jupiter 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FormValidationDemoTest {
    @Test
    void map2CombinesTwoSuccesses() {
        var first = FormValidationDemo.ok(2);
        var second = FormValidationDemo.ok(3);

        var result = FormValidationDemo.map2(
            first,
            second,
            Integer::sum
        );

        assertEquals(
            new FormValidationDemo.Success<>(5),
            result
        );
    }
}
```

Test này chỉ chứng minh một trường hợp **Success + Success**. Applicative accumulation cần ít nhất ba case còn lại.

## 21. Bốn case bắt buộc của `map2`

Một bộ test ngắn có thể khóa đúng bảng quyết định:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class Map2CasesTest {
    @Test
    void successAndSuccessCombines() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.ok(2),
            FormValidationDemo.ok(3),
            Integer::sum
        );

        assertEquals(
            new FormValidationDemo.Success<>(5),
            result
        );
    }

    @Test
    void failureOnLeftIsKept() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.<Integer>error(
                "a", "missing"
            ),
            FormValidationDemo.ok(3),
            Integer::sum
        );

        assertEquals(
            List.of(new FormValidationDemo.FormError(
                "a", "missing"
            )),
            FormValidationDemo.errorsOf(result)
        );
    }

    @Test
    void failureOnRightIsKept() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.ok(2),
            FormValidationDemo.<Integer>error(
                "b", "invalid"
            ),
            Integer::sum
        );

        assertEquals(
            List.of(new FormValidationDemo.FormError(
                "b", "invalid"
            )),
            FormValidationDemo.errorsOf(result)
        );
    }

    @Test
    void bothFailuresAccumulateInOrder() {
        var result = FormValidationDemo.map2(
            FormValidationDemo.<Integer>error(
                "a", "missing"
            ),
            FormValidationDemo.<Integer>error(
                "b", "invalid"
            ),
            Integer::sum
        );

        assertEquals(
            List.of(
                new FormValidationDemo.FormError(
                    "a", "missing"
                ),
                new FormValidationDemo.FormError(
                    "b", "invalid"
                )
            ),
            FormValidationDemo.errorsOf(result)
        );
    }
}
```

Nếu case cuối chỉ trả lỗi `a`, `map2` đang hoạt động giống **fail-fast** chứ không đáp ứng mục tiêu bài.

### 21.1. Test combiner không chạy khi một vế lỗi

Một kiểm thử riêng có thể dùng counter làm observer:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

var result = FormValidationDemo.map2(
    FormValidationDemo.<Integer>error(
        "a", "missing"
    ),
    FormValidationDemo.ok(3),
    (a, b) -> {
        calls.incrementAndGet();
        return a + b;
    }
);

assertEquals(0, calls.get());
assertEquals(1, FormValidationDemo.errorsOf(result).size());
```

Counter ở đây kiểm tra một hợp đồng cụ thể: **không có cả hai giá trị hợp lệ thì không gọi hàm kết hợp**. Nó không phải lời khuyên đặt side effect trong validator production.

## 22. Kiểm thử end-to-end trường hợp biểu mẫu nhiều lỗi

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class RegistrationValidationTest {
    @Test
    void reportsAllIndependentFieldErrors() {
        var raw = new FormValidationDemo.RegistrationForm(
            " ",
            "not-an-email",
            "17",
            "abc",
            "",
            false
        );

        var result = FormValidationDemo.validate(raw);

        assertEquals(
            List.of(
                new FormValidationDemo.FormError(
                    "name", "required"
                ),
                new FormValidationDemo.FormError(
                    "email", "invalid_format"
                ),
                new FormValidationDemo.FormError(
                    "age", "too_young"
                ),
                new FormValidationDemo.FormError(
                    "password", "too_short"
                ),
                new FormValidationDemo.FormError(
                    "password", "missing_uppercase"
                ),
                new FormValidationDemo.FormError(
                    "password", "missing_digit"
                ),
                new FormValidationDemo.FormError(
                    "confirmation", "required"
                ),
                new FormValidationDemo.FormError(
                    "acceptedTerms", "must_accept"
                )
            ),
            FormValidationDemo.errorsOf(result)
        );
    }
}
```

Tại sao test cả **thứ tự**? Vì bài đã định nghĩa thứ tự trường và thứ tự quy tắc là hợp đồng phục vụ UI. Nếu dự án chọn hiển thị lỗi không thứ tự, test nên kiểm tra **các lỗi theo membership/multiset** thay vì bắt buộc sequence.

### 22.1. Phân biệt “tám lỗi” với “sáu trường lỗi”

`password` có ba lỗi. **Số lượng lỗi** không bằng **số lượng trường có lỗi**. UI có thể chọn hiển thị một lỗi đầu tiên mỗi trường, nhưng tầng validation vẫn có thể tích lũy tất cả để đưa ra thông tin phù hợp.

## 23. Kiểm thử trường hợp hợp lệ và quan hệ phụ thuộc

```java
@Test
void validFormReturnsNormalizedRegistration() {
    var raw = new FormValidationDemo.RegistrationForm(
        "  Lan Nguyen  ",
        "lan@example.test",
        "20",
        "StrongPass2026",
        "StrongPass2026",
        true
    );

    var result = FormValidationDemo.validate(raw);

    assertEquals(
        new FormValidationDemo.Success<>(
            new FormValidationDemo.Registration(
                "Lan Nguyen",
                "lan@example.test",
                20,
                "StrongPass2026"
            )
        ),
        result
    );
}

@Test
void mismatchedConfirmationIsReportedAfterBasicChecks() {
    var raw = new FormValidationDemo.RegistrationForm(
        "Lan Nguyen",
        "lan@example.test",
        "20",
        "StrongPass2026",
        "StrongPass2027",
        true
    );

    assertEquals(
        List.of(new FormValidationDemo.FormError(
            "confirmation", "does_not_match"
        )),
        FormValidationDemo.errorsOf(
            FormValidationDemo.validate(raw)
        )
    );
}
```

**Bảo mật khi thử nghiệm:** Lộ password trong fixture test công khai có thể vô hại nếu đó chỉ là dữ liệu giả, nhưng tuyệt đối không sử dụng mật khẩu thật. Khi hiển thị kết quả cho người dùng, không dùng trực tiếp `Registration.toString()`.

## 24. Kiểm thử chính sách thứ tự lỗi theo trường

Thứ tự của `map3(checkName, checkEmail, checkAge, ...)` là:

```text
name errors
  then email errors
  then age errors
```

Gộp `Personal` trước `Security` giữ thứ tự:

```text
name → email → age → password → confirmation → terms
```

Đây là một **thứ tự chuẩn** có ý nghĩa cho UI. Muốn sắp theo ưu tiên mức độ nghiêm trọng hoặc theo vị trí trên biểu mẫu thực, thay thiết kế ở một bước có chủ đích và sửa đặc tả/test đồng bộ.

### 24.1. Không vô tình làm thứ tự bất định

Nếu đổi `List<FormError>` sang `HashSet<FormError>`, ta có thể:

- Mất lỗi trùng.
- Mất thứ tự.
- Thay equality theo field/code.
- Làm test và UI khó dự đoán.

Nếu lỗi trùng thực sự cần loại bỏ, thiết kế một chính sách riêng; không coi việc đổi collection là refactor vô nghĩa.

## 25. Phân hoạch miền: rỗng, null, biên và nhập sai định dạng

Một bộ test form không chỉ có một input đúng và một input sai toàn bộ. Cần phân hoạch từng trường:

| Trường | Giá trị biên/đặc biệt | Kỳ vọng |
| --- | --- | --- |
| Tên | `null`, `""`, `" "` | `required` |
| Tên | `"A"` | `too_short` |
| Tên | `"Ab"` | Success |
| Tên | dài 60/61 `char` | Success/`too_long` |
| Email | `null`, `""` | `required` |
| Email | `"x@"`, `"x@y"` | `invalid_format` |
| Email | `"x@y.test"` | Success theo regex minh họa |
| Tuổi | `null`, `""`, `" "` | `required` |
| Tuổi | `"abc"`, `"-1"` | `invalid_format` |
| Tuổi | `"17"`, `"18"`, `"120"`, `"121"` | `too_young`, Success, Success, `too_old` |
| Tuổi | `"999999999999999"` | `out_of_range` |
| Mật khẩu | `null`, `""` | `required` |
| Mật khẩu | dài 11/12, thiếu chữ hoa, thiếu số | Các mã lỗi tương ứng |
| Xác nhận | `null`, `""` | `required` |
| Điều khoản | `false`/`true` | Failure/Success |
| Quan hệ mật khẩu | Khớp/không khớp | Success/`does_not_match` |

Chú ý: `" 18 "` được strip trước parse; `"018"` phù hợp regex chữ số và parse thành 18, nên ví dụ **chấp nhận số 0 ở đầu**. Nếu muốn cấm `"018"`, thay đặc tả/regex và test riêng.

### 25.1. Unicode và độ dài String

`String.length()` trả số đơn vị mã hóa UTF-16 `char`, không phải số grapheme người dùng cảm nhận. Tên có ký tự emoji/ghép dấu có thể cần chính sách Unicode khác trong ứng dụng thật. Bài giữ cách đo đơn giản để tập trung vào Applicative, không tự nhận là đã xác thực tên người toàn diện.

## 26. Một trường cũng có thể tích lũy nhiều lỗi

Trong `checkPassword`:

```java
List<FormError> errors = new ArrayList<>();

if (raw.length() < 12) {
    errors.add(new FormError("password", "too_short"));
}

if (raw.codePoints().noneMatch(
    Character::isUpperCase
)) {
    errors.add(new FormError(
        "password", "missing_uppercase"
    ));
}

if (raw.codePoints().noneMatch(
    Character::isDigit
)) {
    errors.add(new FormError(
        "password", "missing_digit"
    ));
}
```

Ta dùng **accumulator cục bộ** để gom lỗi trong một trường, sau đó trả Failure bất biến. Không có gì mâu thuẫn với FP ở đây: tính thuần theo nghĩa không gây hiệu ứng bên ngoài **không đồng nghĩa mọi biến nội bộ phải dùng cấu trúc dữ liệu persistent**.

### 26.1. Tại sao không trả ngay khi thấy mật khẩu ngắn?

Vì có ba điều kiện độc lập trên cùng chuỗi: độ dài, chữ hoa, chữ số. Nếu chỉ trả `too_short`, người dùng sửa độ dài xong lại bị báo thêm thiếu chữ hoa/chữ số. Tích lũy tại mức trường có cùng động lực với tích lũy ở mức biểu mẫu.

### 26.2. Tránh kiểm tra lặp gây trải nghiệm xấu

Một mật khẩu rỗng trả **`required`** chứ không trả cùng lúc `required + too_short + missing_uppercase + missing_digit`. Đây là một **quy tắc giảm lỗi dây chuyền**: nếu không có giá trị, những quy tắc chi tiết không cần chạy.

## 27. Lỗi độc lập và lỗi phụ thuộc: không nên gom bừa

Xét hai trường:

```text
country = "VN"
province = "HCM"
```

Kiểm tra country có nằm trong danh sách quốc gia cho phép hay không là một bước. Kiểm tra province **thuộc quốc gia đó** là bước phụ thuộc. Nếu country không hợp lệ, báo cả `country.invalid` và `province.not_in_country` có thể gây nhầm lẫn vì ta chưa có country hợp lệ để tra quy tắc province.

Thiết kế tốt:

```text
checkCountry → ValidCountry
checkProvinceSyntax → ValidProvince
         │
         ▼
map2 (hai kết quả cơ bản)
         │
         ▼
andThen(isProvinceOfCountry)
```

Nếu còn nhiều trường độc lập khác, nên để chúng tích lũy lỗi trong những nhánh riêng trước khi đi vào bước phụ thuộc này.

**Khả năng mô hình hóa đồ thị phụ thuộc** quan trọng hơn việc “dùng càng nhiều combinator Applicative càng tốt”.

## 28. Khi cần báo mismatch dù email đang sai

Thiết kế tham khảo mục 13 chỉ làm mismatch khi **toàn bộ form** qua validation độc lập. Đó là giải pháp đơn giản, nhưng không phải UX tối ưu cho mọi sản phẩm.

Một biến thể:

```text
name ────────────┐
email ───────────┤
age ─────────────┤
terms ───────────┤
                 │
password ────────┬──┐
confirmation ────┘  │
                    ▼
       validate matching pair
                    │
                    └──── map2 with other fields
```

Có thể tạo một hàm:

```java
static Validation<String> checkedPasswordPair(
    String password,
    String confirmation
) {
    Validation<String> checkedPassword =
        FormValidationDemo.checkPassword(password);

    Validation<String> checkedConfirmation =
        FormValidationDemo.checkConfirmation(confirmation);

    return FormValidationDemo.map2(
        checkedPassword,
        checkedConfirmation,
        (p, c) -> new FormValidationDemo.Pair<>(p, c)
    ).andThen(pair ->
        pair.first().equals(pair.second())
            ? FormValidationDemo.ok(pair.first())
            : FormValidationDemo.error(
                "confirmation",
                "does_not_match"
            )
    );
}
```

Mã này trả password đã kiểm tra khi hai giá trị khớp. Sau đó có thể kết hợp `checkedPasswordPair` theo Applicative với `checkName`/`checkEmail`/`checkAge`/`checkTerms`. Như vậy lỗi email và mismatch có thể cùng xuất hiện; còn nếu password null, mismatch **không** được tạo từ dữ liệu chưa hợp lệ.

### 28.1. Bài tập thiết kế UX

Hãy mô tả **chính sách mong muốn** trước khi viết mã:

- Khi password trống, chỉ báo required hay tất cả quy tắc?
- Khi confirmation trống, có báo mismatch nữa không?
- Khi email sai nhưng password mismatch, báo cùng lượt hay chờ?
- Khi field không tồn tại vì form phiên bản cũ, báo theo API version nào?

Applicative cho công cụ kết hợp; **nghiệp vụ quyết định thông điệp nào có ý nghĩa**.

## 29. Applicative không bắt buộc chạy song song

Độc lập ở đây nghĩa là **kết quả của phép kiểm tra email không cần giá trị thành công của phép kiểm tra name**. Nó không có nghĩa bắt buộc gọi hai validator trên hai thread.

Trong code Java:

```java
map2(
    checkName(raw.name()),
    checkEmail(raw.email()),
    Pair::new
);
```

các validator chạy theo cơ chế đánh giá biểu thức bình thường, rồi `map2` nhận kết quả. Không có CompletableFuture, executor hay Parallel Stream.

Nếu mỗi validator thuần và tính nhanh, chạy tuần tự thường dễ suy luận. Chạy song song chỉ đáng cân nhắc khi có nhu cầu hiệu năng và đã kiểm chứng policy đồng thời, thứ tự lỗi, resource và độ trễ.

### 29.1. Tính độc lập để tích lũy khác việc cho phép effect tùy ý

Nếu `checkEmail` gửi request mạng hoặc ghi database, nó không còn là phép kiểm tra thuần theo mô hình của bài. Những phép I/O có thể có timeout, retries, hạn mức và thứ tự hiệu ứng riêng, cần được điều phối ở tầng imperative shell.

## 30. Từ form thuần sang API HTTP: ranh giới trách nhiệm

Một service web có thể dùng pipeline:

```text
HTTP request
    │
    ▼
Parse JSON/transport
    │
    ▼
RegistrationForm
    │
    ▼
Functional validation core
    ├── Failure(errors) ──> HTTP response with field errors
    │
    └── Success(Registration)
              │
              ▼
      Imperative shell
      - hash password securely
      - check uniqueness against DB
      - save account in transaction
      - send confirmation event
```

**Không tự ghi vào database trong `checkName`, `checkAge` hoặc `map2`**. Lõi validation dữ liệu thuần giúp unit test nhanh, dự đoán được và dùng lại được.

### 30.1. Mã lỗi HTTP không được mặc định từ cấu trúc FP

Giao thức API có thể chọn `400 Bad Request` hoặc `422 Unprocessable Content` tùy convention, HTTP contract và yêu cầu hệ thống. Bài học không bắt buộc một mã; quan trọng là response lỗi có cấu trúc, không chứa mật khẩu, và phù hợp với API public.

Ví dụ payload ý tưởng:

```json
{
  "errors": [
    {"field": "name", "code": "required"},
    {"field": "email", "code": "invalid_format"},
    {"field": "age", "code": "too_young"}
  ]
}
```

Đây là dữ liệu minh họa do adapter HTTP tạo từ `FormError`; bản thân `Validation` không phụ thuộc framework web hay JSON serializer.

## 31. Kiểm tra trùng email là một loại điều kiện khác

`checkEmail` trong lõi thuần chỉ kiểm tra **cú pháp mẫu**. Kiểm tra “email đã có tài khoản chưa” thường phải truy cập database hoặc dịch vụ ngoài:

```text
format(email) : Validation<String>
emailExists(email) : I/O effect → Boolean/Result
```

Vì đó là I/O, không thể ngụy trang thành validation thuần chỉ vì trả Boolean.

Một cách phân tầng hợp lý:

1. Validate dữ liệu cơ bản bằng Applicative.
2. Khi có `Success(Registration)`, điều phối bước tra cứu email/username theo policy.
3. Nếu trùng, chuyển kết quả thành lỗi miền có kiểu.
4. Nếu DB timeout, giữ **lỗi hạ tầng** (không giả làm “email đã tồn tại”).
5. Khi tạo tài khoản thật, ràng buộc unique ở database vẫn cần thiết để chống race *check-then-insert*.

### 31.1. Không lấy pre-check làm bảo đảm duy nhất

Hai request đồng thời có thể đều thấy email chưa tồn tại, sau đó cùng cố tạo. Unique constraint/transaction ở DB mới bảo vệ invariant cuối cùng. Applicative form validation giải quyết **lỗi input**, không thay database constraint.

## 32. Tích lũy lỗi trên danh sách: ý tưởng `traverse`

Biểu mẫu có thể có nhiều dòng: danh sách sản phẩm, người nhận hoặc địa chỉ. Mỗi dòng cần validation riêng, và UI muốn nhận lỗi ở **mọi dòng**.

```text
List<RawLine>
    │ traverse(validateLine)
    ▼
Validation<List<ValidatedLine>>
```

Trong mô hình Applicative:

- Nếu mọi dòng thành công → Success(List các dòng hợp lệ).
- Nếu một hoặc nhiều dòng lỗi → Failure(danh sách lỗi tích lũy).
- Với danh sách đầu vào rỗng → Success(List rỗng) theo quy tắc `sequence/traverse` tổng quát.
- Nếu nghiệp vụ bắt buộc ít nhất một dòng → thêm validator “list not empty” rõ ràng.

### 32.1. Một triển khai tuần tự với accumulator cục bộ

Đặt method này trong lớp `FormValidationDemo` nếu muốn mở rộng bài lab:

```java
public static <A, B> Validation<List<B>> traverse(
    List<A> input,
    Function<? super A,
             ? extends Validation<B>> validator
) {
    Objects.requireNonNull(input, "input");
    Objects.requireNonNull(validator, "validator");

    List<B> values = new ArrayList<>();
    List<FormError> errors = new ArrayList<>();

    for (A item : input) {
        Validation<B> checked = Objects.requireNonNull(
            validator.apply(item),
            "validator result"
        );

        checked.<Void>fold(
            value -> {
                values.add(value);
                return null;
            },
            failures -> {
                errors.addAll(failures);
                return null;
            }
        );
    }

    if (!errors.isEmpty()) {
        return new Failure<>(errors);
    }

    return ok(List.copyOf(values));
}
```

Đoạn này dùng mutable accumulator **bên trong scope**, nhưng không sửa input và không trả List mutable. Tất cả các phần tử được kiểm tra trước khi kết quả cuối được tạo, nếu validators trả Failure bình thường.

### 32.2. Vì sao không gộp List bằng `map2` ở mỗi vòng?

Có thể viết:

```text
result = map2(result, check(item), append)
```

Nhưng nếu `append` luôn sao chép toàn bộ List tích lũy, một vòng lặp dài có thể tốn chi phí **bậc hai** về số phần tử được copy. Accumulator mutable cục bộ là một tối ưu hợp lý mà vẫn có giao diện thuần từ ngoài.

### 32.3. Đánh dấu lỗi theo chỉ số dòng

Thay vì chỉ `"quantity"`, dùng đường dẫn:

```java
new FormError("items[0].quantity", "must_be_positive");
new FormError("items[3].sku", "required");
```

Đường dẫn cần được tạo bằng dữ liệu vị trí **đáng tin cậy từ vòng duyệt**, không ghép trực tiếp chuỗi do người dùng kiểm soát thành path mà frontend tự thực thi. Nếu UI dùng cấu trúc nested, có thể thiết kế `FieldPath` có kiểu thay chuỗi.

## 33. Bài toán hiệu năng: gộp lỗi đừng làm mất khả năng kiểm soát

Với form nhỏ 6 trường, tạo vài record và List hầu như không phải vấn đề. Nhưng một batch 100.000 dòng có thể sinh hàng triệu lỗi. Applicative accumulation có thể tốn:

- CPU do **mọi validator độc lập** đều được chạy.
- Bộ nhớ giữ toàn bộ `FormError`.
- Chi phí nối List lặp lại.
- Chi phí serialize response lớn.
- Nguy cơ UX quá tải nếu hiển thị quá nhiều lỗi.

Một API thực tế có thể giới hạn số lỗi hiển thị, phân trang hoặc thêm tổng số lỗi, **nhưng phải định nghĩa rõ đó là chính sách**. Không âm thầm mất lỗi do stream short-circuit nếu contract hứa “thu tất cả”.

### 33.1. Giới hạn lỗi và tính thuần

Một hàm thuần vẫn có thể nhận `maxErrors` và trả kết quả xác định. Nhưng nếu giới hạn lỗi cắt sớm, nó không còn thực hiện “mọi validator” như bài này. Phải ghi rõ:

```text
AccumulateAll: kiểm tra tất cả, thu tất cả.
AccumulateUpTo(N): kiểm tra/tổng hợp theo policy giới hạn N.
FailFast: dừng ở lỗi đầu.
```

Không gọi cả ba chính sách bằng cùng một tên mơ hồ.

## 34. Kiểm thử luật `map`, `ap` và phép nối lỗi

Một số tính chất quan trọng có thể kiểm tra bằng JUnit hoặc property-based testing.

### 34.1. `map` identity

```text
v.map(identity) = v
```

Áp dụng cho cả Success và Failure:

```java
import java.util.function.Function;

var success = FormValidationDemo.ok(7);
var failure = FormValidationDemo.<Integer>error(
    "age", "required"
);

assertEquals(
    success,
    success.map(Function.identity())
);

assertEquals(
    failure,
    failure.map(Function.identity())
);
```

### 34.2. `map` composition

```text
v.map(f).map(g)
    =
v.map(x -> g(f(x)))
```

Tiền điều kiện: các hàm thuần, tổng trên miền kiểm thử, không trả null theo contract. Không suy rộng luật sang callback gửi HTTP hoặc sửa biến dùng chung rồi khẳng định mọi hiệu ứng giống nhau.

### 34.3. Applicative identity

```text
ap(ok(identity), v) = v
```

Trong Java, cần gán kiểu hàm cụ thể:

```java
Function<Integer, Integer> identity =
    Function.identity();

var result = FormValidationDemo.ap(
    FormValidationDemo.ok(identity),
    FormValidationDemo.ok(5)
);

assertEquals(
    new FormValidationDemo.Success<>(5),
    result
);
```

### 34.4. Kết hợp lỗi ba vế không đổi nội dung/thứ tự

Với lỗi `e1`, `e2`, `e3`:

```text
(e1 ++ e2) ++ e3 = e1 ++ (e2 ++ e3)
```

Đây là tính chất cốt lõi giúp `map3` xây từ `map2`. Nhưng **đổi thứ tự vế** sẽ đổi thứ tự lỗi, vì phép nối danh sách không giao hoán.

## 35. Property-based testing: sinh case để bắt lỗi tích lũy

Một bộ test thủ công bốn tổ hợp `map2` là cần thiết. Để tăng độ tin cậy, tạo nhiều input:

- Danh sách lỗi trái có 1, 2, 3 lỗi.
- Danh sách lỗi phải có 1, 2, 3 lỗi.
- Các mã lỗi trùng nhau và khác nhau.
- Hai Success với các kiểu giá trị khác nhau.
- Mapper trả record tổng hợp.
- Validator trả Failure nhưng không ném exception.
- Input biên như `null`, blank, chuỗi Unicode, số quá lớn.

### 35.1. Property về chiều dài danh sách lỗi

Với `Failure(left)` và `Failure(right)`:

```text
size(errors(map2(left,right,f)))
    = size(left) + size(right)
```

Với thứ tự cố định:

```text
errors(map2(left,right,f))
    = left ++ right
```

Đây là các oracle **độc lập với cách dùng `fold`**. Nếu implementation chỉ lấy vế trái, test có thể bắt được.

### 35.2. Shrinking

Khi một generator tìm thấy bug với 50 lỗi trên nhiều trường, framework property-based có thể cố thu nhỏ thành case đơn giản như:

```text
left  = Failure([a])
right = Failure([b])
observed = Failure([a])
expected = Failure([a,b])
```

Phản ví dụ nhỏ giúp chỉ ra đúng vấn đề: **đã biến Applicative thành fail-fast**.

## 36. Không biến validation thành một chuỗi tác dụng phụ

Một thiết kế khó kiểm thử:

```java
static void validateAndWriteErrors(
    RegistrationForm raw,
    javax.servlet.http.HttpServletResponse response
) {
    // Kiểm tra field và ghi trực tiếp vào response.
}
```

Đây là **minh họa kiểu code nên tránh**; `javax.servlet` không phải thư viện mặc định của Java 17. Khi validation viết trực tiếp HTTP response, nó bị gắn với framework và khó kiểm tra bằng input/output thuần.

Thay vào đó:

```text
validate(raw) → Validation<Registration>
       │
       ▼
HTTP adapter:
   Success → điều phối bước tiếp theo
   Failure → tạo response lỗi với List<FormError>
```

Việc giữ Validation là **giá trị** làm cùng validator dùng được ở REST API, command-line tool, batch import hoặc unit test.

## 37. Những sai lầm dễ gặp

### Sai lầm 1 — Dùng `andThen` cho mọi trường độc lập

Nó dừng ở lỗi đầu tiên nên không đáp ứng mục tiêu thu nhiều lỗi cùng lượt.

### Sai lầm 2 — Trả `Optional.empty()` cho mọi lỗi

Mất field/code và không phân biệt được nhiều lý do.

### Sai lầm 3 — Bắt mọi exception chuyển thành `FormError`

Có thể che bug lập trình và lỗi hạ tầng; chỉ nên chuyển lỗi input dự kiến.

### Sai lầm 4 — Cho `Failure([])` như một trạng thái công khai

UI có thể nhận “không thành công nhưng không có lỗi”. Cần một invariant rõ.

### Sai lầm 5 — Đổi `List` thành `Set` không cân nhắc thứ tự

Làm mất lỗi lặp hoặc thứ tự hiển thị đã định nghĩa.

### Sai lầm 6 — Kiểm tra password xác nhận trước khi cả hai có giá trị hợp lệ

Có thể báo `does_not_match` dây chuyền khi một trường chỉ đang thiếu.

### Sai lầm 7 — Không trả mismatch khi email sai mà vẫn khẳng định “mọi lỗi”

Đó là giới hạn cụ thể của mẫu hai giai đoạn toàn form. Nếu UX cần mismatch độc lập với email, tách dependency graph theo mục 28.

### Sai lầm 8 — Tính xác thực email bằng regex tối giản rồi xem như đã xác minh sở hữu email

Cú pháp hợp lệ không chứng minh email tồn tại hay người dùng sở hữu địa chỉ. Việc xác minh bằng email confirmation là bước nghiệp vụ riêng.

### Sai lầm 9 — Dùng `strip` để sửa password

Không được tự ý biến mật khẩu người dùng thành chuỗi khác. Định nghĩa policy rõ về whitespace.

### Sai lầm 10 — In `Registration` có password trong log

Record `toString()` có thể in giá trị nguyên văn. Log mã lỗi/metadata an toàn, không in bí mật.

### Sai lầm 11 — Đặt DB query trong `checkEmail`

Làm validation phụ thuộc I/O, timeout và race. Đưa uniqueness check sang shell và vẫn dùng unique constraint ở DB.

### Sai lầm 12 — Kiểm tra chỉ trường hợp hai Success

Không phát hiện bug lớn nhất của Applicative: **mất lỗi khi cả hai thất bại**.

### Sai lầm 13 — Dùng accumulator mutable chia sẻ giữa request

Có thể làm lỗi của người dùng này rò sang người khác và gây data race. Dùng List cục bộ cho mỗi lượt validation, trả snapshot immutable.

### Sai lầm 14 — Coi Applicative tự làm phép kiểm tra lazy hoặc parallel

Java đánh giá đối số theo ngữ nghĩa riêng; `map2` trong bài kết hợp những giá trị đã tính. Không có scheduling hay lazy by default.

### Sai lầm 15 — Thêm hàng trăm lỗi rồi trả response không giới hạn

Tích lũy tất cả có chi phí. Hợp đồng giới hạn lỗi cần rõ trong batch lớn.

## 38. Nhiệm vụ thực hành có hướng dẫn: tự xây từ một file rỗng

Nếu muốn làm lại bài mà không xem lời giải mục 13, hãy thực hiện theo năm chặng:

### Chặng A — Kiểu dữ liệu

Định nghĩa `FormError`, `Validation<T>`, `Success<T>` và `Failure<T>`. Kiểm tra bằng test rằng không thể tạo Failure rỗng và danh sách lỗi không thể bị sửa từ ngoài.

**Tiêu chí đạt:** Hệ thống tạo được `Success(5)` và `Failure([age.required])`; Failure có List không sửa được.

### Chặng B — Functor và Applicative

Viết `fold` và `map`, sau đó `map2`. Hoàn thành bốn test case ở mục 21.

**Tiêu chí đạt:** `map2` trả Success khi hai vế Success, và gộp đủ hai danh sách khi hai vế Failure.

### Chặng C — Form độc lập

Viết `checkName`, `checkEmail`, `checkAge`, `checkPassword`, `checkConfirmation`, `checkTerms`. Tạo `Personal`/`Security` và kết hợp bằng `map3`/`map2`.

**Tiêu chí đạt:** Form lỗi đầu bài trả đúng tám FormError, theo thứ tự.

### Chặng D — Phụ thuộc

Viết `andThen` và kiểm tra matching password. Test cả trường hợp khớp, không khớp và trường thiếu.

**Tiêu chí đạt:** Không có `Registration` nếu confirmation khác password; không thêm mismatch từ chuỗi rỗng.

### Chặng E — Tầng ứng dụng

Viết adapter giả lập:

```text
RegistrationForm → validate → Success / Failure
```

Với Success, in một thông báo thành công **không có password**. Với Failure, in field/code. Không gọi DB hay gửi email trong validators.

**Tiêu chí đạt:** Cùng hàm validation sử dụng được trong test và adapter mà không phụ thuộc framework.

## 39. Bài tập mở rộng

### Bài 1 — Thêm kiểm tra số điện thoại

Thêm field `phone` với chính sách minh họa: 10 chữ số ASCII, có thể null/blank nếu trường không bắt buộc. Chọn kiểu biểu diễn `Optional<String>` cho trường có thể thiếu, nhưng trả Failure khi có nội dung sai định dạng. Kết hợp với các field khác bằng `map2`.

### Bài 2 — Giới hạn tuổi khác nhau theo loại tài khoản

Thêm `accountType` gồm `PERSONAL` và `BUSINESS`. Nếu tuổi tối thiểu phụ thuộc accountType, thiết kế dependency graph để không báo lỗi tuổi sai khi accountType chưa hợp lệ.

### Bài 3 — Trả mismatch cùng lúc với lỗi email

Triển khai ý tưởng mục 28. Test input email sai và confirmation không khớp nhưng password hợp lệ. Yêu cầu hai lỗi cùng xuất hiện.

### Bài 4 — Nhiều lỗi từ một tên

Thiết kế `checkName` trả đồng thời `too_short` và `invalid_characters` nếu cả hai đúng. Nêu trường hợp tên rỗng nên chỉ có `required`.

### Bài 5 — `map4` hoặc `map5`

Viết combinator arity lớn từ `map2` và record tạm. Chỉ ra vì sao thứ tự lỗi vẫn ổn định.

### Bài 6 — Kiểm thử luật

Viết test `map(identity)` với Success/Failure, `map` composition, `ap` identity và tính kết hợp của phép nối lỗi. Nêu tiền điều kiện về callback thuần/non-null.

### Bài 7 — Danh sách địa chỉ giao hàng

Dùng `traverse` để kiểm tra List<RawAddress>. Nếu dòng thứ 0 thiếu thành phố và dòng thứ 3 thiếu mã bưu điện, trả `items[0].city` và `items[3].postalCode`.

### Bài 8 — Chính sách giới hạn 20 lỗi

Thiết kế `AccumulateUpTo(20)` và so sánh với `AccumulateAll`. Ghi rõ điều kiện ngừng và khi nào phải trả thêm `truncated=true` để UI không hiểu nhầm danh sách đã đủ.

### Bài 9 — Response JSON có cấu trúc

Chuyển `Failure<FormError>` thành payload gồm `errors`, `field`, `code`. Không đưa raw password vào response. Chọn status code phù hợp contract của API giả lập.

### Bài 10 — Property-based test

Sinh hai Failure chứa danh sách lỗi không rỗng tùy ý. Kiểm tra output của `map2` có số lỗi bằng tổng số lỗi hai vế và giữ nguyên thứ tự nối.

### Bài 11 — So sánh fail-fast và accumulate-all

Viết hai hàm validate cùng form: một dùng `andThen` lồng nhau, một dùng `map2`. Đưa input có nhiều lỗi. So khác biệt UI và chi phí CPU.

### Bài 12 — Đọc từ CSV

Mỗi dòng CSV là một RegistrationForm. Dùng `traverse` thu lỗi theo số dòng. Phân biệt lỗi parse CSV ở lớp transport và lỗi business validation ở lớp domain.

### Bài 13 — Không sửa dữ liệu đầu vào

Dùng một đối tượng input chứa chuỗi và một List mutable; snapshot trước khi validate. Xác nhận validator không thay input hay List. Giải thích shallow/deep copying.

### Bài 14 — Email uniqueness

Thiết kế service điều phối `validate` thuần và truy vấn DB uniqueness sau đó. Test DB timeout không bị chuyển thành `email.invalid_format` hay “email đã tồn tại”.

### Bài 15 — Kiểm tra bảo mật

Đánh giá những chỗ password có thể lộ qua `toString`, log, exception, debug và response. Đề xuất cách tránh đưa mật khẩu nguyên văn vào các kênh không cần thiết.

### Bài 16 — Refactor an toàn

Thay `checkPassword` từ vòng lặp/các điều kiện bằng một combinator nội bộ khác mà giữ đúng lỗi và thứ tự. Dùng test có input ngắn, thiếu uppercase/digit để chứng minh behavior.

## 40. Câu hỏi tự đánh giá

1. Vì sao một form có sáu trường có thể tạo tám lỗi?
2. `Optional.empty()` thiếu những thông tin gì so với `Failure(List<FormError>)`?
3. Trong bài, Success chứa giá trị gì và Failure chứa giá trị gì?
4. Tại sao Failure không được chứa danh sách lỗi rỗng?
5. `List.copyOf` bảo vệ cấu trúc danh sách theo cách nào?
6. Vì sao record FormError có thể so bằng `equals` trong test?
7. `map` biến đổi nhánh nào của Validation?
8. `map` trên Failure có chạy callback không?
9. `andThen` khác `map2` ở đâu?
10. Tại sao chuỗi `andThen` thường fail-fast?
11. Bốn tổ hợp đầu vào của `map2` là gì?
12. Khi cả hai vế Failure, `map2` phải trả gì?
13. Vì sao phép nối lỗi cần có tính kết hợp?
14. Phép nối List lỗi có giao hoán không?
15. Thứ tự lỗi trong `map3` đến từ đâu?
16. `ap` nhận loại dữ liệu nào ở vế chứa hàm?
17. `map2` có tự chạy hai validator song song không?
18. Java đánh giá biểu thức đối số thế nào trước lời gọi `map2`?
19. Tại sao validator dự kiến không nên ném exception cho input sai?
20. Khi nào một exception không nên trở thành FormError?
21. Vì sao mật khẩu rỗng chỉ nên báo `required` theo chính sách bài?
22. Vì sao mật khẩu `abc` có thể có ba lỗi?
23. Tại sao không `strip` password?
24. `checkAge("17")` cho mã lỗi gì?
25. `checkAge("999999999999999")` cho mã lỗi gì?
26. Vì sao regex email trong ví dụ không phải kiểm tra email production đầy đủ?
27. Khi nào mới nên chạy bước confirmation mismatch trong lời giải tham khảo?
28. Vì sao form có email sai có thể chưa báo mismatch dù hai mật khẩu không khớp?
29. Thiết kế dependency graph khác giúp báo mismatch cùng lỗi email thế nào?
30. Tại sao không nên trộn uniqueness DB vào validator thuần?
31. Unique constraint DB bảo vệ điều gì mà pre-check không bảo đảm?
32. `traverse(List.of())` theo luật tổng quát nên trả gì?
33. Đường dẫn `items[3].quantity` mang thông tin gì cho UI?
34. Vì sao ghép List bằng cách copy từng bước có thể có chi phí bậc hai?
35. Accumulate-all có thể gây chi phí tài nguyên gì trên batch rất lớn?
36. Tại sao code demo không được log `Registration.toString()`?
37. Một property test quan trọng về số lượng lỗi khi gộp hai Failure là gì?
38. Vì sao không nên so thứ tự lỗi theo `HashSet` nếu UI cần thứ tự?
39. Khi nào một lỗi phụ thuộc nên dừng chứ không thêm mã lỗi dây chuyền?
40. Applicative và Monad có thể bổ trợ nhau trong cùng một chương trình ra sao?

## 41. Checklist review trước khi xem một form validator là hoàn chỉnh

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã có contract rõ? | Quy tắc, mã lỗi, null/blank, biên |
| Có phân biệt lỗi độc lập và phụ thuộc? | Dependency graph có chủ đích |
| Có tích lũy lỗi từ nhiều trường? | `map2`/`map3` trả đủ lỗi |
| Có tích lũy lỗi trong một trường khi phù hợp? | Password có nhiều mã lỗi |
| Có chặn lỗi dây chuyền? | Không mismatch khi confirmation thiếu |
| Lỗi có cấu trúc? | Field + code, không echo bí mật |
| Có bất biến công khai? | Failure không rỗng, List copy |
| Có test bốn nhánh `map2`? | Success/Failure × Success/Failure |
| Có test form nhiều lỗi? | Tám lỗi đúng thứ tự |
| Có test form thành công? | Registration đúng dữ liệu chuẩn hóa |
| Có test biên? | 17/18/120/121, null, empty |
| Có giữ chức năng thuần? | Validator không I/O, không sửa input |
| Có phân biệt DB/error hạ tầng? | Không giấu thành lỗi input |
| Có rủi ro performance? | Batch lớn có chính sách số lỗi rõ |
| Có bảo vệ password? | Không log/serialize nguyên văn ngoài ranh giới cần |

## 42. Tổng kết: dùng Applicative để thu nhiều thông tin nhất có ý nghĩa

Một biểu mẫu không cần bắt người dùng sửa từng lỗi một nếu **nhiều điều kiện độc lập đã có đủ dữ liệu để kiểm tra**. Với `Validation<T>`, các kết quả kiểm tra trở thành giá trị `Success` hoặc `Failure(List<FormError>)`; `map2`/`map3` kết hợp giá trị thành công và **tích lũy lỗi của cả hai phía**.

Một mô hình ngắn để ghi nhớ:

```text
Các field độc lập
       │
       ▼
Applicative map2 / map3
       │
       ├── Failure(errors từ mọi nhánh)
       │
       └── Success(values)
                  │
                  ▼
          Dependent andThen
                  │
                  ├── Failure(relation error)
                  └── Success(valid model)
```

Trong tư duy Functional Programming, ưu điểm không chỉ là code gọn hơn. Việc **đưa lỗi thành dữ liệu**, **tách kiểm tra thuần khỏi I/O**, **dùng hợp thành theo quan hệ phụ thuộc** và **giữ kết quả bất biến** giúp chương trình dễ kiểm thử, dễ mở rộng và ít che giấu lỗi.

**Điểm quan trọng nhất:** Hãy chọn `map2`/Applicative khi các kết quả kiểm tra **có thể được xác định độc lập** và cần thu thập nhiều lỗi; chọn `andThen`/Monad khi bước tiếp theo **chỉ có ý nghĩa khi đã có giá trị hợp lệ trước đó**. Không đặt mục tiêu dùng nhiều combinator nhất, mà đặt mục tiêu **trả đúng các lỗi hữu ích cho người dùng trong một lượt kiểm tra**.
