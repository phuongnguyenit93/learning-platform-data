# Function, BiFunction và biến đổi giá trị đầu vào–đầu ra

Trong Java, một hàm có thể được xem như một **giá trị**: ta lưu nó trong biến, truyền cho phương thức, trả về từ phương thức khác và kết hợp với các hàm khác. `java.util.function.Function<T, R>` và `BiFunction<T, U, R>` là hai giao diện tiêu biểu giúp diễn đạt điều đó. Chúng đặc biệt hữu ích khi một chương trình cần tách **quy tắc biến đổi dữ liệu** khỏi **cách duyệt, điều phối hoặc lấy dữ liệu**.

Ví dụ, thay vì viết vòng lặp riêng cho từng phép biến đổi chuỗi, ta truyền một `Function<String, String>` cho `Stream.map`. Khi cần phối hợp hai dữ kiện, chẳng hạn **đơn giá** và **số lượng**, ta dùng `BiFunction<Long, Integer, Long>` để nhận hai đầu vào và tạo một kết quả.

Hai giao diện này không đòi hỏi lập trình phải hoàn toàn theo phong cách hàm. Một callback vẫn có thể ghi log, sửa biến toàn cục hoặc ném ngoại lệ. Vì thế, trong module **FUNCTIONAL_PROGRAMMING**, chúng ta sẽ học cả **chữ ký kiểu**, **hợp thành**, **cách sử dụng trong thư viện Java** và **điều kiện để phép biến đổi dễ suy luận như pure function**. Bài học thuộc chương **Giao diện hàm Java**, tập trung vào `Function`, `BiFunction` và luồng **đầu vào → đầu ra**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và viết đúng các kiểu `Function<T, R>` và `BiFunction<T, U, R>`, xác định số đầu vào, thứ tự tham số và kiểu kết quả.
2. Tạo hàm bằng lambda và method reference, gọi `apply`, và truyền hàm qua tham số hoặc giá trị trả về.
3. Sử dụng chính xác `compose`, `andThen` và `Function.identity()`; hiểu sự khác nhau về **thứ tự thực hiện** và **khả năng hợp thành theo kiểu**.
4. Biết `BiFunction` có `andThen` nhưng **không có phương thức `compose` trực tiếp** trong Java standard library.
5. Áp dụng **partial application** và **currying** để chuyển phép biến đổi hai đối số thành các hàm một đối số.
6. Phân biệt `Function`/`BiFunction` với `Consumer`, `Supplier`, `Predicate`, `UnaryOperator`, `BinaryOperator` và các dạng chuyên biệt cho primitive.
7. Dùng các giao diện hàm với `Stream`, `Optional`, `Map.compute` và `CompletableFuture`, đồng thời nhận ra khi nào callback tạo tác dụng phụ hoặc cần xử lý lỗi.
8. Thiết kế và kiểm thử một pipeline biến đổi dữ liệu có ranh giới I/O rõ ràng, hiểu các đánh đổi về boxing, đối tượng mutable và khả năng đọc hiểu.

## 1. Giao diện hàm (*functional interface*) và phương thức trừu tượng duy nhất

Java lambda cần có **kiểu đích** (*target type*) là một giao diện hàm. Một functional interface có đúng **một phương thức trừu tượng có ý nghĩa** (*single abstract method*, thường gọi SAM); các phương thức `default` và `static` không làm tăng số lượng phương thức trừu tượng. Những khai báo phù hợp với phương thức public của `Object` được xử lý theo quy tắc đặc biệt và không tự phá điều kiện SAM.

```java
@FunctionalInterface
interface Transformer<A, B> {
    B transform(A value);
}

class Example {
    public static void main(String[] args) {
        Transformer<String, Integer> length = text -> text.length();
        System.out.println(length.transform("Functor")); // 7
    }
}
```

`@FunctionalInterface` là một annotation giúp trình biên dịch báo lỗi nếu giao diện không còn thỏa hợp đồng functional interface. Annotation này **không bắt buộc** để giao diện có thể làm kiểu đích của lambda; nó hữu ích như một lời cam kết thiết kế.

`java.util.function.Function` đã cung cấp sẵn ý tưởng tương tự:

```java
@FunctionalInterface
public interface Function<T, R> {
    R apply(T t);
    // Còn có compose, andThen và identity.
}
```

Đoạn trên là **sơ đồ rút gọn** để đọc API, không phải toàn bộ mã nguồn Java. Dấu ngoặc kiểu `<T, R>` chứa các **tham số kiểu generic**:

- `T` là kiểu **đầu vào**.
- `R` là kiểu **giá trị trả về** (*result*).
- Phương thức `apply(T t)` biến một `T` thành một `R`.

Với `BiFunction<T, U, R>`:

```java
@FunctionalInterface
public interface BiFunction<T, U, R> {
    R apply(T t, U u);
    // Còn có andThen.
}
```

Ở đây `T` là kiểu đầu vào thứ nhất, `U` là kiểu thứ hai và `R` là kiểu kết quả. **Thứ tự đối số có ý nghĩa**: không nên đảo chỗ hai giá trị chỉ vì hai tham số tình cờ có cùng kiểu.

> Một functional interface **mô tả hình dạng một phép gọi**, không tự cam kết rằng callback thuần khiết, không ném lỗi, chạy lười, chạy song song hay an toàn đa luồng.

## 2. `Function<T, R>`: một đầu vào, một kết quả

Mô hình kiểu:

\[
\texttt{Function<T,R>} \quad\approx\quad T \rightarrow R
\]

Ta có thể biến đổi **cùng kiểu** hoặc **khác kiểu**:

```java
import java.util.function.Function;

class OneInput {
    public static void main(String[] args) {
        Function<String, Integer> countChars = String::length;
        Function<Integer, String> toLabel = n -> "length=" + n;
        Function<String, String> trim = String::trim;

        System.out.println(countChars.apply("Lambda")); // 6
        System.out.println(toLabel.apply(6));            // length=6
        System.out.println(trim.apply("  Java  "));       // Java
    }
}
```

`countChars` có đầu vào `String` và kết quả `Integer`. Trong thân lambda, Java có thể tự suy ra kiểu của tham số từ kiểu đích:

```java
Function<String, Integer> length1 = text -> text.length();
Function<String, Integer> length2 = (String text) -> text.length();
Function<String, Integer> length3 = String::length;
```

Ba cách biểu diễn tương ứng với cùng phép biến đổi. Method reference `String::length` không phải cú pháp bắt buộc; nếu lambda có thêm kiểm tra dữ liệu hoặc nhiều bước, lambda có thể rõ hơn.

### 2.1. Dùng hàm như dữ liệu

Một phương thức có thể **nhận** `Function`:

```java
import java.util.function.Function;

class FunctionParameter {
    static <A, B> B transform(A input, Function<A, B> rule) {
        return rule.apply(input);
    }

    public static void main(String[] args) {
        int length = transform("Hello", String::length);
        String upper = transform("java", String::toUpperCase);

        System.out.println(length); // 5
        System.out.println(upper);  // JAVA
    }
}
```

Và một phương thức có thể **trả về** `Function`:

```java
import java.util.function.Function;

class FunctionFactory {
    static Function<String, String> prefixWith(String prefix) {
        return value -> prefix + value;
    }

    public static void main(String[] args) {
        Function<String, String> warn = prefixWith("WARNING: ");
        System.out.println(warn.apply("Low memory"));
        // WARNING: Low memory
    }
}
```

`prefix` là tham số phương thức được lambda nắm giữ (*capture*); nó không bị gán lại, nên là *effectively final*. Các quy tắc capture trong Java sẽ vẫn áp dụng ngay cả khi hàm được trả về và gọi sau khi `prefixWith` kết thúc.

### 2.2. `Function` không bắt buộc chỉ làm phép toán đơn giản

```java
import java.util.function.Function;

record Product(String sku, long priceCents) {}
record ProductView(String code, String priceText) {}

class ProductMapping {
    static final Function<Product, ProductView> TO_VIEW =
        product -> new ProductView(
            product.sku(),
            product.priceCents() + " cents"
        );
}
```

Ở đây `Function<Product, ProductView>` thể hiện **một phép chuyển mô hình dữ liệu**. Nếu `Product` có giá trị bất biến và callback chỉ tạo bản ghi `ProductView`, phép biến đổi dễ kiểm thử bằng đầu vào/đầu ra. Java `record` cố định liên kết các field của chính nó, nhưng nếu field trỏ tới đối tượng mutable thì không tự làm toàn bộ đồ thị đối tượng bất biến sâu.

## 3. `BiFunction<T, U, R>`: phối hợp hai đầu vào

Khi kết quả phụ thuộc **hai giá trị tường minh**, `BiFunction` có dạng:

\[
\texttt{BiFunction<T,U,R>} \quad\approx\quad (T,U)\rightarrow R
\]

```java
import java.util.function.BiFunction;

class TwoInputs {
    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> add = Integer::sum;
        BiFunction<String, String, String> fullName =
            (first, last) -> first + " " + last;

        System.out.println(add.apply(7, 8));          // 15
        System.out.println(fullName.apply("An", "Lê")); // An Lê
    }
}
```

Ví dụ kết hợp hai kiểu đầu vào khác nhau:

```java
import java.util.function.BiFunction;

record PriceLine(long unitCents, int quantity) {}

class PriceFunction {
    static final BiFunction<Long, Integer, Long> LINE_TOTAL =
        (unitCents, quantity) -> Math.multiplyExact(
            unitCents,
            (long) quantity
        );

    public static void main(String[] args) {
        long cents = LINE_TOTAL.apply(1250L, 3);
        System.out.println(cents); // 3750
    }
}
```

`Math.multiplyExact` kiểm tra tràn số trong phép nhân `long` và ném `ArithmeticException` nếu tràn. Ví dụ giả định **đơn giá và số lượng đã được xác thực là không âm**; việc xác thực đầu vào cần diễn ra ở ranh giới nghiệp vụ thích hợp.

**Lưu ý:** `BiFunction<T,U,R>` chỉ nói có hai đối số, không đảm bảo phép toán giao hoán. Ví dụ:

```java
BiFunction<Integer, Integer, Integer> subtract = (a, b) -> a - b;

System.out.println(subtract.apply(10, 3)); // 7
System.out.println(subtract.apply(3, 10)); // -7
```

Đổi chỗ đối số có thể làm đổi nghĩa; tên `first`/`second` hoặc tên domain rõ ràng giúp tránh lỗi.

## 4. `compose` và `andThen`: hợp thành các `Function`

Giả sử có hai hàm:

\[
f: A\rightarrow B,\qquad g: B\rightarrow C.
\]

Ta có thể kết hợp chúng thành `g ∘ f: A → C`, tức **chạy `f` trước rồi `g`**. Java cung cấp hai cách biểu diễn tùy hướng đọc:

```java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> leftToRight = f.andThen(g);
Function<A, C> rightToLeft = g.compose(f);
```

Đoạn trên là **sơ đồ kiểu tổng quát**, không phải một file Java độc lập: cần có kiểu `A`, `B`, `C` và các implementation cụ thể.

### 4.1. `andThen`: chạy hàm hiện tại, sau đó chạy hàm kế

```java
import java.util.function.Function;

class AndThenDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            trim.andThen(length);

        System.out.println(trimmedLength.apply("  abc  ")); // 3
    }
}
```

Đọc từ trái sang phải:

```text
"  abc  " --trim--> "abc" --length--> 3

trim.andThen(length)
```

Về mặt giá trị, `f.andThen(g)` tương đương với `x -> g.apply(f.apply(x))` khi các hàm được xác định cho những đầu vào ấy và không có hiệu ứng làm thay đổi nghĩa mong đợi.

### 4.2. `compose`: chạy hàm được truyền vào trước

```java
import java.util.function.Function;

class ComposeDemo {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;

        Function<String, Integer> trimmedLength =
            length.compose(trim);

        System.out.println(trimmedLength.apply("  abc  ")); // 3
    }
}
```

`length.compose(trim)` có nghĩa: chạy `trim` **trước**, sau đó chạy `length`.

| Biểu thức | Thứ tự gọi | Ý nghĩa |
| --- | --- | --- |
| `f.andThen(g)` | `f` → `g` | Làm bước hiện tại rồi bước sau |
| `g.compose(f)` | `f` → `g` | Làm bước đầu vào trước, sau đó hàm hiện tại |
| `f.compose(g)` | `g` → `f` | Không giống `f.andThen(g)` nói chung |

Một cách ghi nhớ: **`andThen` đọc xuôi theo luồng dữ liệu; `compose` đặt phép tiền xử lý vào trước**.

### 4.3. Hai hàm chỉ hợp thành nếu kiểu nối được

```java
import java.util.function.Function;

class TypeComposition {
    public static void main(String[] args) {
        Function<String, Integer> length = String::length;
        Function<Integer, Boolean> isLong = n -> n >= 8;

        Function<String, Boolean> longText = length.andThen(isLong);

        System.out.println(longText.apply("Functional")); // true
        System.out.println(longText.apply("FP"));         // false
    }
}
```

Ở đây đầu ra `Integer` của `length` nối với đầu vào `Integer` của `isLong`. Nếu hàm sau đòi một kiểu không tương thích và không có phép chuyển thích hợp, compiler sẽ báo lỗi. Đây là một ưu điểm của generic type: sai thứ tự hoặc sai dữ liệu đầu vào có thể được phát hiện **trước khi chạy**.

### 4.4. `Function.identity()` và luật đồng nhất

`Function.identity()` trả về một hàm đồng nhất: đầu vào nào trả lại chính đầu vào đó.

```java
import java.util.function.Function;

class IdentityDemo {
    public static void main(String[] args) {
        Function<String, String> identity = Function.identity();
        Function<String, Integer> length = String::length;

        System.out.println(identity.apply("Java")); // Java
        System.out.println(length.compose(identity).apply("Java")); // 4
        System.out.println(length.andThen(Function.identity()).apply("Java")); // 4
    }
}
```

Trong mô hình hàm thuần khiết, với `id(x) = x`:

\[
f\circ id = f,\qquad id\circ f = f.
\]

Chú ý luật nói về **kết quả/ý nghĩa**, không buộc các đối tượng `Function` có cùng tham chiếu khi so sánh bằng `==`.

## 5. `BiFunction.andThen`: biến đổi kết quả của hàm hai đối số

`BiFunction` cung cấp `andThen(Function<? super R, ? extends V> after)`. Nó áp dụng `BiFunction` trên **hai đối số trước**, rồi dùng `Function` thứ hai để chuyển **một giá trị kết quả**.

```java
import java.util.function.BiFunction;

class BiFunctionAndThen {
    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> add = Integer::sum;

        BiFunction<Integer, Integer, String> description =
            add.andThen(total -> "Tổng là " + total);

        System.out.println(description.apply(7, 8)); // Tổng là 15
    }
}
```

Sơ đồ:

```text
             x ---+
                  +--> BiFunction<T,U,R> --> R --> Function<R,V> --> V
             y ---+
```

Điểm dễ nhầm:

- `BiFunction` **không có** phương thức `compose` trực tiếp trong `java.util.function`.
- `BiFunction.andThen` chỉ chuyển **kết quả `R`**, không tự tiền xử lý riêng đầu vào `T` và `U`.
- Nếu muốn biến đổi các đầu vào **trước** khi gọi `BiFunction`, hãy viết một adapter lambda hoặc helper tường minh.

Ví dụ tiền xử lý cả hai chuỗi trước khi ghép:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class PreprocessBiFunction {
    public static void main(String[] args) {
        BiFunction<String, String, String> combine =
            (first, last) -> first + " " + last;

        Function<String, String> trim = String::trim;

        BiFunction<String, String, String> normalized =
            (first, last) -> combine.apply(
                trim.apply(first),
                trim.apply(last)
            );

        System.out.println(normalized.apply(" An ", " Bình "));
        // An Bình
    }
}
```

Hai bước `trim` trên hai đầu vào được nêu **tường minh**, không phải tác dụng mặc định của `andThen`.

## 6. Partial application: cố định một đầu vào để nhận `Function`

Một `BiFunction<T,U,R>` có thể được biến thành `Function<T,R>` bằng cách **cố định đối số thứ hai**. Đây là *partial application* — cung cấp trước một phần đối số.

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class PartialApplication {
    static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B fixedB
    ) {
        return a -> function.apply(a, fixedB);
    }

    public static void main(String[] args) {
        BiFunction<Long, Integer, Long> multiply =
            (price, quantity) -> Math.multiplyExact(price, (long) quantity);

        Function<Long, Long> costOfThree = bindSecond(multiply, 3);

        System.out.println(costOfThree.apply(1500L)); // 4500
    }
}
```

Hàm `bindSecond` giữ `fixedB` trong closure. Bên gọi chỉ cần cung cấp `A`; hàm tạo ra đã biết giá trị `B`.

Cũng có thể cố định đối số **thứ nhất**:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class BindFirstDemo {
    static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixedA
    ) {
        return b -> function.apply(fixedA, b);
    }

    public static void main(String[] args) {
        BiFunction<Integer, Integer, Integer> subtract =
            (left, right) -> left - right;

        Function<Integer, Integer> subtractFromTen =
            bindFirst(subtract, 10);

        System.out.println(subtractFromTen.apply(3)); // 7
    }
}
```

Với phép trừ, việc chọn cố định đối số nào **làm thay đổi ý nghĩa**: `10 - x` khác `x - 10`. Tên helper cần diễn đạt rõ chiều ràng buộc đối số.

**Liên hệ với capture trong Java:** `function` và `fixedA`/`fixedB` là tham số phương thức, được lambda bên trong sử dụng. Chúng không bị gán lại, nên đáp ứng điều kiện *effectively final*. Nếu giá trị cố định là tham chiếu đến đối tượng mutable, thay đổi đối tượng đó vẫn có thể ảnh hưởng kết quả của closure; partial application không tự làm dữ liệu bất biến.

## 7. Currying: đổi một hàm hai đối số thành chuỗi hàm một đối số

*Currying* biến một hàm nhận hai đối số thành **một hàm nhận đối số đầu, rồi trả về một hàm nhận đối số thứ hai**:

\[
(A,B)\to R \quad\longrightarrow\quad A\to(B\to R).
\]

Trong Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

class CurryExample {
    static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<A, B, R> f
    ) {
        return a -> b -> f.apply(a, b);
    }

    public static void main(String[] args) {
        BiFunction<String, String, String> fullName =
            (first, last) -> first + " " + last;

        Function<String, Function<String, String>> curried =
            curry(fullName);

        Function<String, String> withFirstName = curried.apply("An");

        System.out.println(withFirstName.apply("Trần")); // An Trần
        System.out.println(curried.apply("Bình").apply("Lê")); // Bình Lê
    }
}
```

### Currying và partial application khác nhau thế nào?

- **Currying** thay đổi **hình dạng hàm**: `(A,B) → R` trở thành `A → (B → R)`.
- **Partial application** sử dụng một hàm nhiều đối số, **cố định trước một vài đối số** để tạo hàm còn ít đối số hơn.
- Hai ý tưởng phối hợp rất thuận tiện: `curried.apply("An")` là một dạng partial application trên hàm đã được curry.

Không phải mọi bài toán phải curry bằng mọi giá. Với một phép kết hợp hai dữ kiện rõ ràng, `BiFunction.apply(a,b)` có thể dễ đọc hơn hai lần `apply`. Currying hữu ích nhất khi cần tái sử dụng những hàm đã **được cấu hình trước** hoặc muốn hợp thành từ các hàm một đối số.

## 8. `UnaryOperator`, `BinaryOperator` và các giao diện liên quan

`Function` và `BiFunction` cho phép **đầu vào/đầu ra khác kiểu**. Khi đầu ra cùng kiểu với đầu vào, Java cung cấp các chuyên biệt:

```java
import java.util.function.BinaryOperator;
import java.util.function.UnaryOperator;

UnaryOperator<String> normalize = String::trim;
BinaryOperator<Integer> max = Integer::max;

System.out.println(normalize.apply("  FP  ")); // FP
System.out.println(max.apply(7, 11));         // 11
```

Về mặt kiểu:

| Giao diện | Chữ ký ý tưởng | Khi dùng |
| --- | --- | --- |
| `Function<T,R>` | `T → R` | Một đầu vào, đầu ra có thể khác kiểu |
| `BiFunction<T,U,R>` | `(T,U) → R` | Hai đầu vào, đầu ra có thể khác cả hai |
| `UnaryOperator<T>` | `T → T` | Biến đổi một giá trị nhưng giữ cùng kiểu |
| `BinaryOperator<T>` | `(T,T) → T` | Kết hợp hai giá trị cùng kiểu ra cùng kiểu |
| `Predicate<T>` | `T → boolean` | Kiểm tra một điều kiện |
| `BiPredicate<T,U>` | `(T,U) → boolean` | Kiểm tra điều kiện với hai đối số |
| `Consumer<T>` | `T → void` | Chủ yếu thực hiện tác vụ trên đầu vào |
| `BiConsumer<T,U>` | `(T,U) → void` | Chủ yếu thực hiện tác vụ trên hai đầu vào |
| `Supplier<T>` | `() → T` | Cung cấp giá trị không cần tham số |

`UnaryOperator<T>` **mở rộng** `Function<T,T>`; `BinaryOperator<T>` **mở rộng** `BiFunction<T,T,T>`. Với phép cộng số nguyên, có thể chọn `BinaryOperator<Integer>` hoặc `BiFunction<Integer,Integer,Integer>`; tên chuyên biệt giúp người đọc nhận biết nhanh **cả ba kiểu đều là Integer**.

Một số khác biệt về ý định:

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> nonEmpty = text -> !text.isEmpty();
Consumer<String> print = System.out::println;
```

`Function` trả một giá trị; `Predicate` trả điều kiện logic; `Consumer` có kiểu trả `void` và thường được dùng cho hiệu ứng. Tuy nhiên kiểu không tự ngăn hiệu ứng: `Function` vẫn có thể ghi log và `Consumer` vẫn có thể được dùng chỉ để đọc dữ liệu.

### Function.identity() không phải BinaryOperator

`Function.identity()` là một phép **một đối số**, không phải phần tử đơn vị của một phép kết hợp nhị phân bất kỳ. Đừng nhầm nó với khái niệm **Monoid identity** của `BinaryOperator`. Phần tử đơn vị của phép cộng là `0`, của phép nhân là `1`, còn `Function.identity()` là hàm `x -> x`.

## 9. Primitive specializations và chi phí boxing

Các generic `Function<T,R>` và `BiFunction<T,U,R>` hoạt động với **reference types**. Khi dùng `Integer`, `Long`, `Double`, những phép chuyển **boxing/unboxing** có thể xảy ra trong pipeline tính toán:

```java
import java.util.function.Function;

Function<Integer, Integer> square = x -> x * x;

int result = square.apply(12); // Có thể cần boxing/unboxing.
```

Java cung cấp nhiều giao diện chuyên biệt cho primitive để thể hiện ý định và, trong những đường tính toán thích hợp, tránh boxing trung gian:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.IntUnaryOperator;
import java.util.function.ToIntFunction;

class PrimitiveFunctions {
    public static void main(String[] args) {
        IntUnaryOperator doubleIt = x -> x * 2;
        IntBinaryOperator add = Integer::sum;
        ToIntFunction<String> count = String::length;
        IntFunction<String> label = n -> "value=" + n;

        System.out.println(doubleIt.applyAsInt(5)); // 10
        System.out.println(add.applyAsInt(2, 3));    // 5
        System.out.println(count.applyAsInt("Java")); // 4
        System.out.println(label.apply(7));         // value=7
    }
}
```

Một vài ví dụ khác:

- `LongUnaryOperator` và `LongBinaryOperator` cho các giá trị `long`.
- `DoubleUnaryOperator` và `DoubleBinaryOperator` cho `double`.
- `IntToLongFunction` cho `int → long`.
- `ToIntBiFunction<T,U>` cho **hai đối số reference type** và kết quả `int`.

Không cần chuyển tất cả `Function<Integer,Integer>` thành `IntUnaryOperator` một cách máy móc. Với code điều phối hoặc danh sách nhỏ, sự rõ ràng và khả năng kết hợp API có thể quan trọng hơn micro-optimization. Với pipeline tính toán lớn, hãy đo chi phí boxing, phân bổ bộ nhớ và độ tương thích với `IntStream`, `LongStream`, `DoubleStream`.

## 10. Generic, suy luận kiểu và wildcard

Java generic **không biến `Function<Object,Integer>` thành `Function<String,Integer>` chỉ vì `String` là một `Object`. Generic thường **bất biến** (*invariant*). Nhưng callback nhận một kiểu rộng hơn có thể được sử dụng nơi cần xử lý kiểu hẹp hơn, vì nó vẫn chấp nhận các giá trị hẹp ấy.

Đó là lý do nhiều API dùng các tham số kiểu wildcard:

```java
import java.util.function.Function;

class WildcardExample {
    public static void main(String[] args) {
        Function<Number, Integer> toInt = Number::intValue;

        Function<? super Integer, ? extends Number> compatible = toInt;
        Number result = compatible.apply(42);

        System.out.println(result); // 42
    }
}
```

Cách đọc:

- `? super Integer`: hàm được phép nhận `Integer` vì kiểu đầu vào của nó có thể là `Integer` hoặc một kiểu rộng hơn.
- `? extends Number`: giá trị trả về thuộc `Number` hoặc kiểu con của `Number`.

Chữ ký của `Function.andThen` trong Java dùng ý tưởng tương tự:

```java
default <V> Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
```

Đây là chữ ký **minh họa một phần** của interface. `after` phải chấp nhận được kết quả kiểu `R`, và giá trị nó trả ra phải phù hợp với kiểu cuối `V`. Tính linh hoạt này hữu ích khi ghép các hàm có hệ phân cấp kế thừa.

### Khi compiler không suy ra kiểu như mong đợi

```java
import java.util.function.Function;

class InferenceExample {
    static <A, B> B run(A input, Function<A, B> function) {
        return function.apply(input);
    }

    public static void main(String[] args) {
        Integer length = run("abc", String::length);
        System.out.println(length); // 3
    }
}
```

Nếu một lambda phức tạp khiến thông báo lỗi generic khó đọc, hãy đặt tên cho biến trung gian với kiểu cụ thể:

```java
Function<String, Integer> parseLength = String::length;
Integer length = run("abc", parseLength);
```

Tên và kiểu trung gian giúp nhìn rõ chỗ nối của pipeline, thay vì ép mọi phép biến đổi thành một biểu thức dài khó gỡ lỗi.

## 11. Method reference không chỉ dành cho `Function`

Java có nhiều dạng method reference phù hợp với functional interface khi **chữ ký phương thức khớp với kiểu đích**.

| Dạng | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Phương thức static | `Integer::parseInt` | `String → int`, có thể dùng cho `Function<String,Integer>` với boxing |
| Phương thức của một đối tượng cụ thể | `prefix::concat` | Dùng đối tượng `prefix` làm receiver, nhận phần còn lại làm đối số |
| Phương thức instance chưa gắn receiver | `String::length` | `String → int`, đối số đầu là receiver |
| Constructor | `ArrayList::new` | Tạo một đối tượng theo chữ ký constructor |

Đặc biệt, method reference instance **chưa gắn receiver** có thể phù hợp với `BiFunction`:

```java
import java.util.function.BiFunction;

class UnboundMethodReference {
    public static void main(String[] args) {
        BiFunction<String, Integer, String> fromIndex =
            String::substring;

        System.out.println(fromIndex.apply("Functional", 4)); // tional
    }
}
```

`String::substring` tương ứng lời gọi `text.substring(beginIndex)`. Vì cần **receiver kiểu `String`** và **chỉ số kiểu `Integer`**, nó khớp `BiFunction<String,Integer,String>`.

Không phải method reference nào cũng ngắn hơn hoặc rõ ràng hơn lambda. Khi một lớp có nhiều overload, suy luận kiểu có thể trở nên khó đọc; lambda có đối số và chữ ký cụ thể đôi khi là lựa chọn dễ bảo trì hơn.

## 12. Dùng `Function` với Stream và Optional

### 12.1. `Stream.map` nhận một phép biến đổi

```java
import java.util.List;
import java.util.function.Function;

class StreamMapping {
    public static void main(String[] args) {
        List<String> rawNames =
            List.of("  An  ", " Bình ", " Chi");

        Function<String, String> normalize = String::trim;
        Function<String, Integer> measure = String::length;

        List<Integer> lengths = rawNames.stream()
            .map(normalize)
            .map(measure)
            .toList();

        System.out.println(lengths); // [2, 4, 3]
    }
}
```

`Stream.map` dùng `Function<? super T, ? extends R>` để **chuyển từng phần tử** từ kiểu đầu vào thành kiểu đầu ra. Khác với `Array.map` của JavaScript, `Stream.map` là một **intermediate operation**: nó thường thiết lập pipeline, và một **terminal operation** như `toList()` mới thúc đẩy đánh giá.

Một số điểm cần nhớ:

- Kết quả từ `stream().map(...).toList()` là một danh sách mới theo ngữ nghĩa kết quả của Stream. `Stream.toList()` (Java 16+) trả danh sách **không cho sửa** thông qua API danh sách ấy.
- Với nguồn có thứ tự và pipeline giữ thứ tự, `toList()` giữ thứ tự gặp các phần tử; điều này không đồng nghĩa callback bắt buộc được thực thi tuần tự nếu dùng parallel stream.
- Không nên sửa nguồn Stream hoặc trạng thái bên ngoài trong hàm ánh xạ. Các phép biến đổi thuần khiết và *stateless/non-interfering* giúp chương trình dễ suy luận hơn, đặc biệt khi tối ưu pipeline.

### 12.2. `Optional.map` và `Optional.flatMap`

`Optional<T>` diễn đạt có/không có một giá trị. `map` chỉ áp dụng hàm khi có giá trị:

```java
import java.util.Optional;

class OptionalMapping {
    public static void main(String[] args) {
        Optional<String> maybeName = Optional.of("  An ");

        Optional<Integer> length = maybeName
            .map(String::trim)
            .map(String::length);

        System.out.println(length); // Optional[2]
    }
}
```

Nếu hàm được truyền **tự trả về `Optional<U>`**, `map` sẽ không thay thế vai trò của `flatMap`:

```java
import java.util.Optional;
import java.util.function.Function;

class OptionalFlatMapping {
    static Optional<Integer> parseAge(String text) {
        if (text == null || !text.matches("\\d+")) {
            return Optional.empty();
        }
        try {
            return Optional.of(Integer.parseInt(text));
        } catch (NumberFormatException error) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        Optional<String> input = Optional.of("25");
        Function<String, Optional<Integer>> parse =
            OptionalFlatMapping::parseAge;

        Optional<Optional<Integer>> nested = input.map(parse);
        Optional<Integer> flat = input.flatMap(parse);

        System.out.println(nested); // Optional[Optional[25]]
        System.out.println(flat);   // Optional[25]
    }
}
```

**Chú ý nghiệp vụ:** `Optional.empty()` ở `parseAge` được dùng vì ví dụ định nghĩa quy tắc **“thử parse, không được thì không trả giá trị”**. Trong biểu mẫu cần giải thích lỗi định dạng hoặc số vượt phạm vi, một kiểu `Result<ParseError,Integer>` hoặc ngoại lệ được phân loại sẽ phù hợp hơn. Đừng dùng `Optional.empty()` để **nuốt mọi lỗi mạng hoặc lỗi hệ thống**.

Với `Optional.map`, nếu mapper trả `null`, Java xử lý như kết quả rỗng theo hợp đồng `Optional`; còn `Optional.flatMap` yêu cầu mapper trả về một `Optional` **không phải null**. Việc trả `null` từ callback dễ làm mất thông tin, nên ưu tiên giá trị hợp lệ hoặc lỗi có kiểu rõ ràng.

## 13. `BiFunction` trong Map và CompletableFuture

### 13.1. `Map.compute` dùng khóa và giá trị hiện tại

`Map.compute` nhận một `BiFunction` để quyết định giá trị mới dựa trên **khóa** và **giá trị đang tồn tại**:

```java
import java.util.HashMap;
import java.util.Map;

class ComputeMap {
    public static void main(String[] args) {
        Map<String, Integer> visits = new HashMap<>();

        visits.compute(
            "functional",
            (key, previous) -> previous == null ? 1 : previous + 1
        );
        visits.compute(
            "functional",
            (key, previous) -> previous == null ? 1 : previous + 1
        );

        System.out.println(visits.get("functional")); // 2
    }
}
```

Callback nhận `key` và `previous`. Khi chưa có mapping hoặc mapping tương ứng `null` (nếu loại `Map` cho phép), `previous` có thể là `null`. Nếu callback trả về `null`, `Map.compute` có thể loại bỏ mapping theo hợp đồng của nó. Vì thế, không nên dùng `previous + 1` mà thiếu điều kiện bảo vệ.

**Đây là tác vụ có hiệu ứng:** `visits.compute(...)` **thay đổi Map**. Callback có thể là phép tính thuần khiết, nhưng lời gọi `compute` thuộc lớp quản lý trạng thái. Không nên suy ra nó an toàn khi chạy đồng thời chỉ vì có `BiFunction`; các implementation `Map` có hợp đồng đồng thời khác nhau. Khi dùng `ConcurrentHashMap`, cần đọc đúng hợp đồng atomicity của từng phương thức và tránh đưa hiệu ứng bên ngoài khó lặp lại vào hàm tính toán có thể được thử lại bởi một số API cập nhật đồng thời.

### 13.2. `Map.merge` nhận **hai giá trị**, không nhận khóa

```java
import java.util.HashMap;
import java.util.Map;

class MergeMap {
    public static void main(String[] args) {
        Map<String, Integer> counts = new HashMap<>();

        counts.merge("A", 1, Integer::sum);
        counts.merge("A", 1, Integer::sum);

        System.out.println(counts.get("A")); // 2
    }
}
```

Ở `merge(key, value, remappingFunction)`, hàm remapping có dạng **`(oldValue, suppliedValue) → newValue`**, không phải `(key, oldValue)` như `compute`. Hai API đều dùng `BiFunction` nhưng **ngữ nghĩa từng tham số khác nhau**; cần đọc hợp đồng thay vì chỉ nhìn tên kiểu.

### 13.3. `CompletableFuture.thenApply` và `thenCombine`

`thenApply` nhận một `Function` để chuyển kết quả khi một stage hoàn tất:

```java
import java.util.concurrent.CompletableFuture;

class FutureApply {
    static CompletableFuture<Integer> lengthAsync(
        CompletableFuture<String> source
    ) {
        return source.thenApply(String::length);
    }
}
```

`thenCombine` phối hợp **hai stage** bằng một `BiFunction`:

```java
import java.util.concurrent.CompletableFuture;

class FutureCombine {
    static CompletableFuture<String> combine(
        CompletableFuture<String> nameFuture,
        CompletableFuture<Integer> scoreFuture
    ) {
        return nameFuture.thenCombine(
            scoreFuture,
            (name, score) -> name + ": " + score
        );
    }

    public static void main(String[] args) {
        var name = CompletableFuture.completedFuture("An");
        var score = CompletableFuture.completedFuture(95);

        System.out.println(combine(name, score).join()); // An: 95
    }
}
```

Điều `BiFunction` cung cấp là **công thức kết hợp hai giá trị đã có**, không phải một cam kết tự tạo worker threads hoặc chạy hai tác vụ CPU song song. Mức độ chồng lấp và cách lên lịch phụ thuộc vào **hai stage đã được tạo**, executor và phương thức async/non-async được lựa chọn. Các thao tác `thenApply` và `thenCombine` thông thường không tự bảo đảm callback được gọi trên một luồng riêng.

Khi callback **tự trả về một stage** bất đồng bộ, thường cần `thenCompose` thay vì `thenApply` nếu muốn tránh lớp `CompletableFuture<CompletableFuture<R>>`:

```java
import java.util.concurrent.CompletableFuture;

class FutureCompose {
    static CompletableFuture<String> lookupName(int id) {
        return CompletableFuture.completedFuture("user-" + id);
    }

    public static void main(String[] args) {
        CompletableFuture<Integer> id =
            CompletableFuture.completedFuture(42);

        CompletableFuture<String> name =
            id.thenCompose(FutureCompose::lookupName);

        System.out.println(name.join()); // user-42
    }
}
```

Điều này liên hệ với `map` và `flatMap` trong lập trình hàm: `thenApply` biến đổi một kết quả thường; `thenCompose` kết hợp một phép tính trả về ngữ cảnh bất đồng bộ. Cần xử lý riêng các trường hợp stage hoàn tất ngoại lệ, hủy tác vụ và quản lý tài nguyên.

## 14. Ví dụ thực tế: pipeline tính tiền một đơn hàng

Ta xây dựng một ví dụ **tập trung vào biến đổi đầu vào–đầu ra**. Đầu vào là danh sách các dòng hàng và phí vận chuyển đã biết. Đầu ra là tổng tiền theo đơn vị nhỏ nhất của tiền tệ, dùng `long` và các phép kiểm tra tràn.

**Điều kiện tiên quyết:** dữ liệu đầu vào đã được xác thực ở biên: `unitCents >= 0`, `quantity >= 0`, `shippingCents >= 0`, và cùng một đơn vị tiền tệ. Không trộn các đồng tiền khác nhau trong cùng phép cộng. Dùng `Math.addExact` và `Math.multiplyExact` để từ chối các phép toán vượt phạm vi `long`, nhưng không tự thay thế kiểm tra đầu vào.

### 14.1. Định nghĩa dữ liệu bất biến

```java
record OrderLine(String sku, long unitCents, int quantity) {}
record OrderTotal(long subtotalCents, long shippingCents, long totalCents) {}
```

Các `record` này giữ các thành phần primitive và `String`, dễ dùng như dữ liệu bất biến ở phạm vi ví dụ. Các lớp `record` không tự bảo đảm tất cả đối số đều hợp lệ; validation vẫn phải có trước khi tính.

### 14.2. Dùng `Function` cho từng dòng và `BiFunction` để ghép hai đại lượng

```java
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

record Line(String sku, long unitCents, int quantity) {}
record Total(long subtotalCents, long shippingCents, long totalCents) {}

class CheckoutExample {
    static final Function<Line, Long> LINE_TOTAL =
        line -> Math.multiplyExact(
            line.unitCents(),
            (long) line.quantity()
        );

    static final BiFunction<Long, Long, Long> ADD_SHIPPING =
        Math::addExact;

    static final BiFunction<Long, Long, Total> MAKE_TOTAL =
        (subtotal, shipping) -> new Total(
            subtotal,
            shipping,
            ADD_SHIPPING.apply(subtotal, shipping)
        );

    static Total quote(List<Line> lines, long shippingCents) {
        long subtotal = lines.stream()
            .map(LINE_TOTAL)
            .reduce(0L, Math::addExact);

        return MAKE_TOTAL.apply(subtotal, shippingCents);
    }

    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("BOOK-1", 1500L, 2),
            new Line("PEN-2", 250L, 3)
        );

        System.out.println(quote(lines, 500L));
        // Total[subtotalCents=3750, shippingCents=500, totalCents=4250]
    }
}
```

Luồng dữ liệu:

```text
List<Line>
    |
    v
Stream.map(LINE_TOTAL)       : Line -> Long
    |
    v
reduce(0, Math::addExact)    : Stream<Long> -> Long
    |
    | subtotal
    +---------------------+
                          |
shippingCents ------------+--> MAKE_TOTAL.apply(...) --> Total
                                 BiFunction<Long,Long,Total>
```

Từng thành phần có trách nhiệm rõ:

- `LINE_TOTAL` chuyển một `Line` thành giá trị tiền.
- `reduce` tổng hợp các dòng, với `0` là phần tử đơn vị của phép cộng số nguyên.
- `ADD_SHIPPING` nhận hai giá trị tiền và trả tổng.
- `MAKE_TOTAL` kết hợp hai dữ kiện thành kết quả dạng record.

Với đầu vào hợp lệ, đây là **phần lõi tính toán không I/O**. Nó không gọi database, HTTP hay logger. Nếu phép tính tràn `long`, `Math.*Exact` ném `ArithmeticException`; với hệ thống yêu cầu lỗi có kiểu, có thể chuyển ngoại lệ ấy thành `Result<AmountError,Total>` tại ranh giới tính toán, thay vì để handler giao diện không hiểu nguyên nhân.

### 14.3. Kiểm thử riêng từng phép biến đổi

```java
import java.util.List;

class CheckoutChecks {
    public static void main(String[] args) {
        long line = CheckoutExample.LINE_TOTAL.apply(
            new Line("X", 1200L, 3)
        );
        if (line != 3600L) {
            throw new AssertionError("Sai thành tiền");
        }

        Total emptyOrder = CheckoutExample.quote(List.of(), 500L);
        if (emptyOrder.totalCents() != 500L) {
            throw new AssertionError("Sai tổng đơn rỗng");
        }
    }
}
```

Đoạn kiểm tra giả định `Line`, `Total` và `CheckoutExample` có trong cùng package hoặc được tổ chức đúng cách. Trong dự án thật, nên dùng framework test và có thêm các tình huống `null`, đầu vào âm, tràn `long`, giảm giá, thuế và quy tắc tiền tệ theo yêu cầu nghiệp vụ.

## 15. `Function` không tự làm callback thuần khiết

Một functional interface chỉ nói **nhận gì và trả gì**. Nó không ngăn việc đọc hoặc thay đổi trạng thái bên ngoài:

```java
import java.util.function.Function;

class ImpureFunction {
    static int factor = 2;

    static final Function<Integer, Integer> SCALE =
        value -> value * factor;

    public static void main(String[] args) {
        System.out.println(SCALE.apply(3)); // 6
        factor = 5;
        System.out.println(SCALE.apply(3)); // 15
    }
}
```

`SCALE` có đầu vào `3` trong cả hai lần nhưng trả kết quả khác nhau do đọc trường mutable `factor`. Nó không thuần khiết khi chỉ xét đối số công khai của `apply`.

Một ví dụ khác: `Function` vẫn có thể ghi log khi biến đổi:

```java
import java.util.function.Function;

Function<String, String> noisyTrim = value -> {
    System.out.println("Trimming: " + value);
    return value.trim();
};
```

Lúc này, thay đổi cách hợp thành hoặc tái sắp xếp pipeline có thể đổi **thứ tự log**. Những luật toán học của hợp thành hàm được áp dụng rõ ràng nhất khi các hàm biến đổi **thuần khiết và xác định**.

### 15.1. Tách tính toán khỏi hiệu ứng

```java
import java.util.function.Function;

class PureAndShell {
    static final Function<String, String> NORMALIZE = String::trim;

    static void process(String raw) {
        String normalized = NORMALIZE.apply(raw);
        // Tác dụng phụ được thực hiện có chủ đích ở lớp ngoài:
        System.out.println(normalized);
    }
}
```

`NORMALIZE` chỉ chuyển dữ liệu; `process` điều phối I/O. Đây là một ví dụ nhỏ của tư duy **functional core / imperative shell**.

### 15.2. Final/effectively final không đồng nghĩa bất biến sâu

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class MutableCapture {
    static void example() {
        List<String> history = new ArrayList<>();

        Function<String, String> save = value -> {
            history.add(value);
            return value;
        };

        save.apply("first");
        System.out.println(history); // [first]
    }
}
```

Biến cục bộ `history` được lambda nắm giữ hợp lệ vì không gán lại chính tham chiếu ấy. Nhưng danh sách vẫn bị sửa. Một lambda được phép capture **không đồng nghĩa** callback không có tác dụng phụ hoặc an toàn khi chạy song song.

## 16. Những lỗi dễ gặp: kiểu trả về, null, ngoại lệ và thứ tự

### 16.1. Trả `void` không hợp `Function<T,R>`

```java
// Không biên dịch vì println trả void:
// Function<String, String> print = System.out::println;

// Đúng: Consumer<String>.
java.util.function.Consumer<String> print = System.out::println;
```

Nếu mục đích chỉ là thực hiện một hành động trên dữ liệu, `Consumer` diễn đạt đúng hơn một `Function` trả `null` giả.

### 16.2. Hàm trả kiểu không khớp

```java
import java.util.function.Function;

Function<String, Integer> length = String::length;

// Không biên dịch: apply trả Integer, không phải String.
// String value = length.apply("abc");

Integer value = length.apply("abc"); // 3
```

Đầu ra của phép trước phải phù hợp đầu vào của phép sau. Cố ép kiểu `(String) (Object) length.apply("abc")` không biến Integer thành String và có thể gây `ClassCastException` lúc chạy.

### 16.3. Null không tự được xử lý bởi `Function`

```java
Function<String, Integer> length = String::length;
// length.apply(null) -> NullPointerException.
```

Nếu dữ liệu có thể thiếu, nên quy định rõ: từ chối `null` tại ranh giới, dùng `Optional` đúng hợp đồng, hoặc mô hình hóa lỗi. Đừng giả định `Function` tự chuyển `null` thành một giá trị mặc định.

### 16.4. `Function.apply` không khai báo checked exception

Ví dụ một phương thức đọc file có thể ném `IOException`. Không thể truyền nguyên một lambda gọi phương thức đó vào `Function<Path,String>` mà không xử lý ngoại lệ đã được kiểm tra:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class CheckedExceptionExample {
    static Function<Path, String> reader() {
        return path -> {
            try {
                return Files.readString(path);
            } catch (IOException error) {
                throw new java.io.UncheckedIOException(error);
            }
        };
    }
}
```

Ví dụ chuyển checked `IOException` sang unchecked `UncheckedIOException`, nhưng **không phải** giải pháp duy nhất. Nếu lỗi đọc là một nhánh nghiệp vụ dự kiến, có thể chọn kiểu trả về `Result<ReadError,String>`. Nếu chuyển thành unchecked, lớp gọi vẫn phải có hợp đồng xử lý lỗi; đừng dùng `catch` rồi trả chuỗi rỗng cho mọi lỗi đọc.

### 16.5. Hợp nhất callback có tác dụng phụ có thể đổi thứ tự hiệu ứng

```java
import java.util.List;
import java.util.ArrayList;
import java.util.function.Function;

class EffectOrder {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        Function<Integer, Integer> f = x -> {
            events.add("f" + x);
            return x + 1;
        };
        Function<Integer, Integer> g = x -> {
            events.add("g" + x);
            return x * 2;
        };

        List<Integer> values = List.of(1, 2);
        values.stream().map(f).map(g).toList();
        System.out.println(events);
        // Ví dụ một pipeline tuần tự: [f1, g2, f2, g3].
    }
}
```

Stream có quyền tối ưu hóa việc duyệt theo hợp đồng; đặc biệt khi dùng parallel stream hoặc các thao tác chỉ quan tâm kết quả, không nên dựa vào tác dụng phụ của callback để chứng minh thứ tự. Với `Stream.toList()` và nguồn có thứ tự như trên, ví dụ tuần tự minh họa sự xen kẽ theo phần tử, chứ không phải một quy tắc an toàn để ghi log nghiệp vụ. Nếu cần thực hiện hiệu ứng theo thứ tự, hãy dùng cơ chế có hợp đồng rõ ràng như vòng lặp hoặc điều phối tuần tự.

## 17. Quy luật hợp thành và giới hạn của nó

Với các hàm **thuần khiết** có kiểu tương thích:

\[
(h\circ g)\circ f = h\circ(g\circ f).
\]

Điều này cho phép tổ chức một pipeline dài thành các hàm con. Ví dụ:

```java
import java.util.function.Function;

class CompositionLaws {
    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, Integer> length = String::length;
        Function<Integer, Boolean> longEnough = x -> x >= 3;

        Function<String, Boolean> first =
            trim.andThen(length).andThen(longEnough);

        Function<String, Boolean> second =
            longEnough.compose(length.compose(trim));

        System.out.println(first.apply("  ABC  "));  // true
        System.out.println(second.apply("  ABC  ")); // true
    }
}
```

Các câu hỏi nên kiểm tra khi tái cấu trúc:

1. **Đầu vào và đầu ra có cùng ý nghĩa không?** Hai pipeline phải chấp nhận cùng miền và trả kết quả tương đương.
2. **Thứ tự gọi có được bảo toàn không?** `compose` và `andThen` đặt hàm trước/sau khác nhau nếu dùng nhầm.
3. **Có hiệu ứng bên ngoài không?** Log, cập nhật trạng thái và I/O có thể khiến “cùng giá trị cuối” không đồng nghĩa hành vi hoàn toàn giống nhau.
4. **Có ngoại lệ, null hoặc phần tử dữ liệu không hợp lệ không?** Luật tương đương chỉ áp dụng trong ngữ nghĩa đã xác định cho những đường thực thi liên quan.

### Đừng nhầm hợp thành Function với Monad

`Function` là biểu diễn một ánh xạ `A → B`. `map`/Functor cho phép ánh xạ hàm vào giá trị có ngữ cảnh; `flatMap`/Monad giúp nối những phép tính trả về **ngữ cảnh**; `BiFunction` và `liftA2` có thể dùng để diễn đạt kết hợp nhiều dữ liệu. Nhưng **chỉ khai báo `Function` hoặc `BiFunction` chưa biến toàn bộ ứng dụng thành một Functor/Applicative/Monad**. Những khái niệm đại số ấy còn đòi hỏi cấu trúc và luật cụ thể.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`Function` luôn là hàm thuần khiết.” | Nó chỉ quy định chữ ký `apply`; callback vẫn có thể có tác dụng phụ. |
| “`BiFunction` nhận hai giá trị cùng kiểu.” | Hai kiểu đầu vào `T` và `U` có thể khác nhau. `BinaryOperator<T>` mới là dạng đặc biệt cùng kiểu. |
| “`compose` và `andThen` luôn viết cùng thứ tự hàm.” | `f.andThen(g)` tương đương `g.compose(f)`, không phải `f.compose(g)`. |
| “`BiFunction` cũng có `compose` mặc định.” | Java standard `BiFunction` chỉ cung cấp `andThen`; tiền xử lý đầu vào cần helper hoặc lambda. |
| “`Function.identity()` là số `0` của phép cộng.” | Nó là **hàm đồng nhất**, không phải đơn vị của một phép toán nhị phân tùy ý. |
| “Method reference làm hàm nhanh hơn lambda.” | Không có cam kết hiệu năng như vậy; chọn theo độ rõ ràng và đo khi cần. |
| “Dùng generic với `Integer` không tốn boxing.” | Generic dùng reference type; primitive specialization có thể giảm boxing trong một số pipeline. |
| “`Stream.map` thực thi ngay khi được gọi.” | Đây là intermediate operation của Stream, thường được đánh giá khi có terminal operation. |
| “`Optional.map` tự xử lý mọi lỗi.” | Nó chỉ xử lý sự vắng mặt; callback vẫn có thể ném ngoại lệ. |
| “`BiFunction` trong `Map.compute` là pure và không sửa Map.” | Callback có thể pure, nhưng phương thức `compute` bản thân cập nhật Map. |
| “`CompletableFuture.thenCombine` tự bảo đảm chạy song song CPU.” | Nó kết hợp kết quả stage; lịch chạy do stage, executor và runtime quyết định. |
| “`final` của tham chiếu làm đối tượng immutable.” | `final`/effectively final không ngăn sửa object được tham chiếu. |
| “Currying và partial application là cùng một thao tác.” | Currying thay đổi hình dạng hàm; partial application cố định một số đối số. |

## 19. Bài tập thực hành

### Bài 1 — đọc chữ ký

Cho:

```java
Function<String, Integer> f = String::length;
BiFunction<String, Integer, String> g =
    (text, count) -> text.repeat(count);
```

Hãy xác định kiểu đầu vào, kiểu đầu ra và kết quả:

```java
f.apply("Java");
g.apply("FP", 3);
```

**Đáp án:** `f` có kiểu `String → Integer`, trả `4`. `g` nhận `String` và `Integer`, trả `String` là `"FPFPFP"`. Cần bảo đảm `count` không âm và số lượng lặp phù hợp tài nguyên nếu dùng trong ứng dụng thực.

### Bài 2 — chọn đúng thứ tự `compose`

Cho:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;
```

Hãy viết hai cách tạo hàm tính độ dài sau khi trim.

**Đáp án:**

```java
Function<String, Integer> a = trim.andThen(length);
Function<String, Integer> b = length.compose(trim);
```

Hai cách đều thực hiện `trim` trước, `length` sau.

### Bài 3 — tìm lỗi kiểu

Đoạn nào không biên dịch?

```java
Function<String, Integer> parse = Integer::parseInt;
Function<String, String> trim = String::trim;

// A:
Function<String, Integer> valid = trim.andThen(parse);

// B:
// Function<String, Integer> wrong = parse.andThen(trim);
```

**Đáp án:** B không biên dịch: `parse` trả `Integer` nhưng `trim` nhận `String`. Phải đổi thứ tự như A hoặc định nghĩa phép chuyển `Integer → String` phù hợp.

### Bài 4 — `BiFunction.andThen`

Cho `BiFunction<Integer,Integer,Integer> multiply = (a,b) -> a*b;`, hãy tạo `BiFunction<Integer,Integer,String>` trả chuỗi `"Result: 12"` với đầu vào `3` và `4`.

**Đáp án:**

```java
BiFunction<Integer, Integer, Integer> multiply = (a, b) -> a * b;
BiFunction<Integer, Integer, String> labelled =
    multiply.andThen(value -> "Result: " + value);

System.out.println(labelled.apply(3, 4)); // Result: 12
```

### Bài 5 — partial application

Viết `Function<Integer,Integer>` tính `price * 3` từ một `BiFunction<Integer,Integer,Integer> multiply` bằng cách cố định đối số thứ hai.

**Gợi ý đáp án:** dùng `bindSecond(multiply, 3)` như mục 6, hoặc viết trực tiếp `price -> multiply.apply(price, 3)`. Cách trực tiếp ngắn hơn nếu chỉ dùng một lần; helper hữu ích khi lặp lại mẫu tạo hàm.

### Bài 6 — phát hiện tác dụng phụ

```java
List<String> log = new ArrayList<>();
Function<String, String> normalize = text -> {
    log.add(text);
    return text.trim();
};
```

Đây có phải pure function không? Làm thế nào tách phần xử lý?

**Đáp án:** không, vì `log.add` sửa danh sách được chia sẻ qua closure. Có thể định nghĩa `Function<String,String> normalize = String::trim;` và ghi log trong lớp điều phối khi thật sự cần I/O.

### Bài 7 — chọn giao diện

Chọn functional interface phù hợp:

1. Tạo một giá trị `User` không cần đối số.
2. Kiểm tra `isActive(user)` trả boolean.
3. In `user` ra log.
4. Kết hợp hai số nguyên thành số nguyên.
5. Chuyển `Order` thành `OrderView`.
6. So sánh `(user, permission)` trả boolean.

**Đáp án:** (1) `Supplier<User>`; (2) `Predicate<User>`; (3) `Consumer<User>`; (4) `BinaryOperator<Integer>` hoặc `IntBinaryOperator`; (5) `Function<Order,OrderView>`; (6) `BiPredicate<User,Permission>`.

### Bài 8 — `Map.compute` khác `merge`

Tại sao `visits.compute("A", (key, old) -> ...)` và `visits.merge("A", 1, (old, next) -> ...)` không dùng cùng cách hiểu cho hai đối số callback?

**Đáp án:** `compute` truyền **khóa và giá trị hiện tại**; `merge` truyền **giá trị cũ và giá trị mới đã cung cấp**. Cả hai dùng `BiFunction` nhưng hợp đồng tham số khác nhau. Phải đọc chữ ký API, không suy chỉ từ hình dạng kiểu.

### Bài 9 — `Optional.map` và `flatMap`

Cho `Function<String,Optional<Integer>> parse` và `Optional<String> input`. So sánh kiểu của `input.map(parse)` và `input.flatMap(parse)`.

**Đáp án:** `map` cho `Optional<Optional<Integer>>`; `flatMap` cho `Optional<Integer>`. Bước sau đã trả một Optional, nên dùng `flatMap` nếu muốn kết quả chỉ giữ một lớp.

### Bài 10 — nhận xét về hiệu năng và độ đúng

Một hàm tính giá dùng `Function<Integer,Integer>` với phép nhân. Có nên đổi thành `IntUnaryOperator`?

**Gợi ý đáp án:** có thể cân nhắc nếu pipeline xử lý nhiều số nguyên và boxing là chi phí đáng kể; cần đo trong workload thực. Nhưng quan trọng hơn là kiểm tra **tràn số**, hợp đồng giá tiền và khả năng dùng số nguyên `long`/`BigDecimal` nếu cần. Đổi functional interface không tự sửa những lỗi nghiệp vụ hoặc số học.

## 20. Checklist khi thiết kế phép biến đổi đầu vào–đầu ra

1. **Đếm số đầu vào và xác định kiểu kết quả.** Một đầu vào → `Function`; hai đầu vào → `BiFunction`; cùng kiểu có thể dùng `UnaryOperator`/`BinaryOperator`.
2. **Phân biệt biến đổi với tác vụ gây hiệu ứng.** Nếu chỉ in log hoặc lưu dữ liệu, `Consumer` hoặc một cổng I/O tường minh có thể phù hợp hơn.
3. **Đặt tên theo nghiệp vụ.** `normalizeName` hay `calculateLineTotal` dễ hiểu hơn `f` khi pipeline phức tạp.
4. **Ghi rõ chiều hợp thành.** `f.andThen(g)` chạy `f` rồi `g`; `g.compose(f)` cũng vậy. Đừng đổi nhầm thứ tự.
5. **Kiểm tra kiểu nối giữa các bước.** Đầu ra của phép trước phải phù hợp đầu vào của phép sau; tách biến trung gian nếu generic quá khó đọc.
6. **Chọn method reference khi giúp rõ ý định.** Với logic nhiều bước, lambda tường minh thường dễ kiểm tra hơn.
7. **Cần cố định trước một đối số không?** Dùng partial application hoặc currying nếu thực sự giúp tái sử dụng; không bắt buộc mọi `BiFunction` phải curry.
8. **Đầu vào có thể null/không hợp lệ không?** `Function` không tự bảo vệ khỏi `NullPointerException` hoặc checked/unchecked exceptions; kiểm tra tại ranh giới phù hợp.
9. **Callback có thuần khiết không?** Đọc biến mutable, sửa danh sách, ghi log hay gọi I/O đều ảnh hưởng khả năng tái cấu trúc theo luật hợp thành.
10. **Có primitive boxing hoặc tràn số không?** Dùng specialization khi có lý do đo được; dùng phép số học đúng miền giá trị.
11. **Giao diện thư viện có hợp đồng riêng không?** `Stream.map`, `Optional.map`, `Map.compute` và `CompletableFuture.thenCombine` cùng dùng functional interface nhưng có ngữ nghĩa hiệu ứng và thời gian thực thi khác nhau.
12. **Có kiểm thử cho các nhánh quan trọng không?** Thành công, dữ liệu rỗng, không hợp lệ, overflow, lỗi hạ tầng và các tình huống không thể hợp thành theo kiểu.

**Kết luận:** `Function<T,R>` và `BiFunction<T,U,R>` biến những quy tắc **đầu vào → đầu ra** thành giá trị có thể truyền và hợp thành. `compose`, `andThen`, `identity`, currying và partial application giúp tổ chức các phép biến đổi thành chương trình dễ đọc và tái sử dụng. Nhưng **kiểu functional interface không tự bảo đảm tính thuần khiết, bất biến, an toàn đồng thời hoặc xử lý lỗi**. Để áp dụng phong cách hàm hiệu quả trong Java, hãy dùng các kiểu này để làm rõ dữ liệu và thứ tự biến đổi, đồng thời giữ các tác dụng phụ ở ranh giới được kiểm soát và kiểm thử.
