# Hàm bậc cao (higher-order function) nhận hoặc trả về hàm

Trong lập trình hàm, **hàm là một giá trị có thể được truyền đi**: một lời gọi có thể nhận hàm khác để quyết định cách xử lý dữ liệu, hoặc tạo ra một hàm mới để sử dụng về sau. Một hàm có **ít nhất một tham số là hàm** hoặc **trả về một hàm** được gọi là **hàm bậc cao** (*higher-order function*, viết tắt **HOF**).

Ý tưởng này xuất hiện thường xuyên trong Java qua `Function`, `Predicate`, `Consumer`, `Supplier`, `Comparator`, `Stream.map`, `Stream.filter`, `Optional.map` và các API nhận callback. Không chỉ là cách viết lambda ngắn gọn, hàm bậc cao giúp chúng ta **tách thuật toán chung khỏi quy tắc cụ thể**, hợp thành những phép biến đổi nhỏ, giảm lặp mã và làm lộ rõ các ranh giới về đầu vào, đầu ra, tác dụng phụ và xử lý lỗi.

Bài nằm trong chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối tư duy pure function, dữ liệu bất biến, hàm bậc cao và hợp thành, đệ quy, lazy evaluation, cũng như khả năng suy luận về tác dụng phụ và những đánh đổi khi áp dụng phong cách hàm trong phần mềm Java thực tế.

> **Ngôn ngữ ví dụ:** Java 17 trở lên để tiện dùng `record`. Các functional interface chuẩn được giới thiệu từ Java 8. Các khối code ngắn là ví dụ **độc lập** nếu không chỉ rõ cùng một lớp; ví dụ hoàn chỉnh ở phần ứng dụng có thể được đưa vào một file Java 17. Một hàm được truyền qua object functional interface **không tự được Java kiểm tra là hàm thuần**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện chính xác một hàm bậc cao: **nhận hàm**, **trả hàm**, hoặc **cả hai**.
2. Phân biệt hàm bậc cao với hàm thông thường chỉ nhận giá trị dữ liệu.
3. Mô tả Java dùng **functional interface**, lambda và method reference để biểu diễn hành vi như một giá trị.
4. Giải thích chữ ký `Function<T,R>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>`, `BiFunction<T,U,R>` và `UnaryOperator<T>`.
5. Xây hàm tổng quát nhận callback và hàm **factory trả callback**.
6. Hiểu closure, **biến được capture**, điều kiện *final/effectively final*, thời điểm đánh giá và lifetime của dữ liệu được capture.
7. Sử dụng `Function.compose`, `Function.andThen`, partial application và currying theo đúng chiều và kiểu.
8. Thiết kế callback giữ tính thuần khi phù hợp, nhận diện mutation/alias, I/O và lỗi ẩn.
9. Phân biệt các callback chạy **ngay**, **trì hoãn** hoặc **có thể chạy nhiều lần**, đặc biệt trong Stream và concurrent API.
10. Viết kiểm thử cho HOF, function factory và các luật hợp thành; cân nhắc tính đọc được, boxing, allocation và độ phức tạp.

## 2. Hàm bậc cao là gì?

Ở mức khái niệm, một hàm thông thường có thể có kiểu:

\[
f:A\rightarrow B.
\]

Một HOF **nhận hàm** có thể mang kiểu:

\[
H:(A\rightarrow B)\rightarrow C,
\]

hoặc nhận cả dữ liệu và hàm:

\[
H:\operatorname{List}(A)\times(A\rightarrow B)
\rightarrow\operatorname{List}(B).
\]

Một HOF **trả hàm** có thể mang kiểu:

\[
K:C\rightarrow(A\rightarrow B).
\]

Ví dụ, `map` nhận một hàm `A -> B` để biến đổi mọi phần tử; hàm `multiplier(3)` trả về một hàm mới `x -> 3*x`.

~~~text
Hàm nhận hàm:
  dữ liệu A ---------+
                     |
  callback A -> B ---+---> HOF ---> kết quả B

Hàm trả hàm:
  cấu hình C ---> functionFactory ---> hàm A -> B
                                      |
                                áp dụng với A
                                      |
                                      v
                                      B
~~~

**Dấu hiệu cốt lõi:** một **hàm** là một phần của **giao diện** (tham số hoặc kết quả) của phép tính, không chỉ là lời gọi helper diễn ra bên trong implementation.

## 3. Hàm thông thường khác HOF ở điểm nào?

~~~java
static int square(int x) {
    return x * x;
}
~~~

`square` nhận một số nguyên và trả số nguyên. Nó **không phải HOF** chỉ vì bên trong có thể gọi các phương thức khác.

~~~java
import java.util.function.IntUnaryOperator;

static int applyToFour(IntUnaryOperator operation) {
    return operation.applyAsInt(4);
}

int result = applyToFour(x -> x * x); // 16
~~~

`applyToFour` **là HOF**, vì đầu vào `operation` là một hàm được biểu diễn qua `IntUnaryOperator`.

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator multiplyBy(int factor) {
    return x -> factor * x;
}

IntUnaryOperator triple = multiplyBy(3);
System.out.println(triple.applyAsInt(4)); // 12
~~~

`multiplyBy` **là HOF**, vì giá trị trả về là một hàm. Đây cũng là ví dụ **closure**: hàm được trả về ghi nhớ `factor`.

## 4. Java biểu diễn «hàm là giá trị» bằng cách nào?

Java không có kiểu cú pháp trực tiếp `int -> int` như một số ngôn ngữ hàm. Thay vào đó, Java dùng một **functional interface**: interface có đúng **một abstract method dùng cho đích lambda** (không tính một số method tương ứng với `Object`).

~~~java
@FunctionalInterface
interface IntegerRule {
    int apply(int input);
}
~~~

Giờ có thể tạo một giá trị hành vi:

~~~java
IntegerRule doubleIt = x -> x * 2;
IntegerRule increment = x -> x + 1;

System.out.println(doubleIt.apply(5)); // 10
System.out.println(increment.apply(5)); // 6
~~~

Lambda có thể gán cho một **target type** tương thích:

~~~java
java.util.function.Function<String, Integer> length =
    String::length;
~~~

`String::length` là **method reference**, tương đương về mặt hành vi với `s -> s.length()`. Java **không biến một khai báo method tùy ý thành một object hàm tự động**; lambda hoặc method reference cần ngữ cảnh đích là functional interface.

### @FunctionalInterface có tác dụng gì?

Annotation `@FunctionalInterface` yêu cầu compiler kiểm tra interface vẫn phù hợp mục đích SAM (*single abstract method*). Annotation không bắt buộc để một interface thực sự là functional interface, nhưng giúp bảo vệ hợp đồng khi bảo trì.

## 5. Những functional interface chuẩn quan trọng

| Interface | Abstract method | Ý nghĩa thường gặp |
|---|---|---|
| `Function<T,R>` | `R apply(T value)` | Biến đổi `T -> R` |
| `UnaryOperator<T>` | `T apply(T value)` | Biến đổi cùng kiểu `T -> T` |
| `Predicate<T>` | `boolean test(T value)` | Điều kiện `T -> boolean` |
| `Supplier<T>` | `T get()` | Tạo/cung cấp giá trị `() -> T` |
| `Consumer<T>` | `void accept(T value)` | Nhận giá trị, không trả giá trị |
| `BiFunction<T,U,R>` | `R apply(T a, U b)` | Phép biến đổi hai tham số |
| `BiPredicate<T,U>` | `boolean test(T a, U b)` | Điều kiện hai tham số |
| `BinaryOperator<T>` | `T apply(T a, T b)` | Gộp hai giá trị cùng kiểu |
| `Runnable` | `void run()` | Một hành động không có tham số |

Các biến thể primitive như `IntUnaryOperator`, `IntPredicate`, `ToLongFunction<T>`, `IntFunction<R>` và `LongBinaryOperator` tránh boxing không cần thiết trong nhiều phép xử lý số.

**Chọn theo ngữ nghĩa**, không chọn ngẫu nhiên. Một điều kiện nên dùng `Predicate<T>`, một phép biến đổi nên dùng `Function<T,R>`; nếu lời gọi không có kết quả và chủ yếu sinh hiệu ứng, `Consumer<T>` thể hiện rõ hợp đồng hơn `Function<T,Void>`.

## 6. HOF nhận Function: tùy biến thuật toán không lặp mã

Giả sử muốn áp dụng một phép biến đổi cho mọi chuỗi trong danh sách.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> transformAll(
    List<T> input,
    Function<? super T, ? extends R> transform
) {
    List<R> output = new ArrayList<>(input.size());
    for (T item : input) {
        output.add(transform.apply(item));
    }
    return List.copyOf(output);
}
~~~

Sử dụng cùng một HOF với hai callback:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

List<Integer> lengths =
    transformAll(names, String::length);

List<String> emphasized =
    transformAll(names, s -> s + "!");

System.out.println(lengths);    // [2, 4, 3]
System.out.println(emphasized); // [An!, Bình!, Chi!]
~~~

Phương thức `transformAll` quyết định **cách duyệt và thu thập**; callback quyết định **mỗi phần tử biến đổi ra sao**. Không cần viết một vòng lặp riêng cho độ dài chuỗi và một vòng lặp riêng cho thêm dấu chấm than.

**Giới hạn của ví dụ:** `List.copyOf` từ chối phần tử null. Hợp đồng hiện tại yêu cầu callback trả kết quả non-null; nếu null là hợp lệ, cần chọn kiểu container/chính sách khác. `List.copyOf` không deep-copy các object kết quả mutable.

## 7. Vì sao generic <T,R> quan trọng?

Với chữ ký:

~~~java
static <T, R> List<R> transformAll(
    List<T> input,
    Function<? super T, ? extends R> transform
);
~~~

ta thể hiện ba điều:

1. `T` là kiểu phần tử nguồn.
2. `R` là kiểu kết quả.
3. Phép biến đổi **được cung cấp từ bên ngoài**, không bị cài cố định trong HOF.

~~~text
List<String> + Function<String,Integer>
                  |
                  v
              List<Integer>

List<Integer> + Function<Integer,String>
                  |
                  v
              List<String>
~~~

### Ý nghĩa của ? super T và ? extends R

Đây là một ứng dụng của quy tắc biến thiên generic:

- `Function<? super T,...>` có thể **tiêu thụ** đối tượng kiểu `T` hoặc một kiểu cha.
- `Function<...,? extends R>` có thể **sản xuất** kiểu `R` hoặc kiểu con.

Ví dụ:

~~~java
import java.util.function.Function;

Function<Object, String> describe =
    obj -> "value=" + obj;

List<String> result =
    transformAll(List.of(1, 2, 3), describe);
~~~

HOF vẫn hoạt động vì `describe` nhận được mọi `Integer` thông qua kiểu `Object`. Với ứng dụng đơn giản, `Function<T,R>` cũng đủ, nhưng wildcard phù hợp giúp API tổng quát linh hoạt khi dùng lại.

## 8. HOF nhận Predicate: truyền chính sách lựa chọn

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> items,
    Predicate<? super T> condition
) {
    List<T> selected = new ArrayList<>();
    for (T item : items) {
        if (condition.test(item)) {
            selected.add(item);
        }
    }
    return List.copyOf(selected);
}
~~~

Sử dụng:

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> even = select(numbers, n -> n % 2 == 0);
List<Integer> large = select(numbers, n -> n > 3);

System.out.println(even);  // [2, 4, 6]
System.out.println(large); // [4, 5, 6]
~~~

`select` không cần biết «số chẵn» hay «lớn hơn 3» là gì. Nó chỉ biết **cách áp dụng điều kiện**.

**Khi nào không nên `filter` im lặng?** Nếu đây là bước import dữ liệu cần báo lỗi từng dòng, `Predicate` chỉ nói **giữ/bỏ**, không thể hiện lý do từ chối. Khi cần lỗi có nhãn, callback nên trả kiểu như `Result<T,E>` hoặc một đối tượng đánh giá chứa trạng thái và nguyên nhân.

## 9. HOF nhận BiFunction: kết hợp hai giá trị

~~~java
import java.util.function.BiFunction;

static <A, B, R> R combineValues(
    A left,
    B right,
    BiFunction<? super A, ? super B, ? extends R> combine
) {
    return combine.apply(left, right);
}
~~~

Sử dụng:

~~~java
int added = combineValues(10, 5, Integer::sum);

String label = combineValues(
    "Số lượng", 3,
    (title, count) -> title + ": " + count
);

System.out.println(added); // 15
System.out.println(label); // Số lượng: 3
~~~

Đây là HOF vì **nhận một hàm**; không phải mọi HOF đều cần một collection hoặc Stream.

## 10. Supplier và Consumer: đầu vào không có kết quả, kết quả không có đầu vào

`Supplier<T>` biểu diễn lời gọi không nhận tham số mà trả `T`:

~~~java
import java.util.function.Supplier;

static <T> T obtain(Supplier<T> supplier) {
    return supplier.get();
}

String greeting = obtain(() -> "Xin chào");
~~~

`Consumer<T>` nhận một giá trị và không trả giá trị:

~~~java
import java.util.function.Consumer;

static <T> void deliver(
    T item,
    Consumer<? super T> handler
) {
    handler.accept(item);
}

deliver("Đã lưu", System.out::println);
~~~

`obtain` và `deliver` đều là HOF. Nhưng ngữ nghĩa về tác dụng phụ **khác nhau**:

- Supplier có thể trả một hằng số thuần, hoặc đọc file/clock/RNG.
- Consumer có thể ghi log, cập nhật object, gửi HTTP request, hoặc chỉ quan sát dữ liệu.
- Kiểu Java chỉ mô tả **hình dạng lời gọi**, không xác minh purity.

Trong hệ thống thật, cần nói rõ callback được gọi **bao nhiêu lần, khi nào, ở luồng nào và lỗi truyền ra sao**.

## 11. HOF trả về hàm: function factory

Thay vì truyền quy tắc vào một thuật toán có sẵn, ta có thể **tạo ra quy tắc từ cấu hình**:

~~~java
import java.util.function.Function;

static Function<String, String> withPrefix(String prefix) {
    return value -> prefix + value;
}

Function<String, String> orderId =
    withPrefix("ORDER-");

System.out.println(orderId.apply("17")); // ORDER-17
System.out.println(orderId.apply("18")); // ORDER-18
~~~

`withPrefix` là HOF **vì trả về `Function<String,String>`**. Hàm được trả về là một **closure**, ghi nhớ giá trị `prefix` cho các lần gọi về sau.

### Hai thời điểm khác nhau

~~~text
T₁: withPrefix("ORDER-") -> tạo và trả một hàm.

T₂: orderId.apply("17") -> thực hiện hàm đã tạo.
~~~

Khi `withPrefix` kết thúc, biến tham số cục bộ `prefix` không còn scope theo cách thông thường, nhưng **giá trị đã capture** vẫn được tham chiếu bởi object hàm được trả về.

## 12. Function factory từ chính sách bất biến

~~~java
import java.util.function.LongUnaryOperator;

record DiscountPolicy(int percent) {
    DiscountPolicy {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "percent must be in [0,100]"
            );
        }
    }
}

static LongUnaryOperator discountUsing(DiscountPolicy policy) {
    return cents -> {
        if (cents < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        long reduction = Math.multiplyExact(
            cents, policy.percent()
        ) / 100;
        return Math.subtractExact(cents, reduction);
    };
}
~~~

Sử dụng:

~~~java
LongUnaryOperator tenPercent =
    discountUsing(new DiscountPolicy(10));

System.out.println(tenPercent.applyAsLong(1_000)); // 900
~~~

`DiscountPolicy` là value object bất biến chỉ chứa số nguyên; hàm được trả về dùng giá trị **đã xác định** thay vì đọc biến `globalDiscountRate` mutable.

**Ghi chú số học:** vì phép nhân `cents * percent` có thể tràn `long`, ví dụ dùng `Math.multiplyExact` để báo lỗi thay vì lặng lẽ sinh số sai. Đối với bài toán tiền tệ thực tế hoặc miền số lớn, cần quyết định làm tròn, kiểu `BigDecimal`/`BigInteger` hoặc kết quả có kiểu lỗi. Không dùng tính chất «hàm trả hàm» để bỏ qua ràng buộc số học.

## 13. Closure: một hàm ghi nhớ môi trường nào?

Trong Java:

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator addOffset(int offset) {
    return value -> value + offset;
}
~~~

`offset` là **biến cục bộ được capture**. Khi gọi:

~~~java
IntUnaryOperator plusFive = addOffset(5);
IntUnaryOperator plusNine = addOffset(9);

System.out.println(plusFive.applyAsInt(3)); // 8
System.out.println(plusNine.applyAsInt(3)); // 12
~~~

Hai closure có **cấu hình khác nhau** và được truyền/giữ lại như các giá trị hành vi độc lập.

### Final và effectively final

Một biến cục bộ được capture trong lambda phải là `final` hoặc **effectively final** (không được gán lại sau khởi tạo).

~~~java
int offset = 5;
IntUnaryOperator add = value -> value + offset;

// offset = 6; // Không biên dịch khi offset đã bị capture.
~~~

Không nhất thiết viết từ khóa `final`; điều kiện quan trọng là mã **không gán lại biến**. Đây là quy tắc của Java cho local variables, **không có nghĩa object mà reference đó trỏ tới trở nên bất biến**.

## 14. Capture tham chiếu mutable: effectively final không đủ

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> source = new ArrayList<>(List.of("A"));
Supplier<Integer> sizeLater = () -> source.size();

System.out.println(sizeLater.get()); // 1
source.add("B");
System.out.println(sizeLater.get()); // 2
~~~

Biến cục bộ `source` **không được gán lại**, vì vậy hợp lệ để capture. Nhưng đối tượng `ArrayList` được capture **vẫn mutable**. Hai lần gọi với cùng tham số rỗng cho kết quả khác nhau.

Đây là một **dependency ẩn trong closure**, tương tự đọc một biến toàn cục biến thiên. Nó cũng có thể gây race nếu nhiều luồng mutate/read list không đồng bộ.

Muốn một snapshot cố định:

~~~java
List<String> capturedSnapshot = List.copyOf(source);
Supplier<Integer> stableSize = capturedSnapshot::size;

source.add("C");
System.out.println(stableSize.get()); // Vẫn là 2.
~~~

`List.copyOf` chỉ snapshot cấu trúc; vì ví dụ dùng `String` bất biến, kết quả có ý nghĩa ổn định. Nếu phần tử mutable và callback đọc thuộc tính phần tử, cần bảo vệ **bất biến sâu**.

## 15. Closure có thể kéo dài lifetime của dữ liệu

Một function factory không cần lưu mã nguồn theo nghĩa vật lý, nhưng object callback được trả về có thể giữ **các reference tới dữ liệu đã capture**.

~~~java
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> memberOf(List<String> allowed) {
    List<String> snapshot = List.copyOf(allowed);
    return snapshot::contains;
}
~~~

`memberOf` trả một predicate ổn định khi nguồn ban đầu bị sửa sau đó. Đổi lại:

- `snapshot` còn reachable khi callback còn sống.
- Một callback được cache lâu có thể gián tiếp giữ một collection lớn.
- Mỗi lần gọi `contains` trên list có thể cần \(O(n)\) tìm kiếm tuyến tính.
- Nếu cần tra cứu nhiều, có thể capture một `Set.copyOf(allowed)` thay vì list, tùy yêu cầu về trùng lặp và equality.

**Tính bất biến không miễn phí về bộ nhớ:** phải xem callback sống bao lâu và đang giữ bao nhiêu dữ liệu.

## 16. Hợp thành hai hàm: andThen và compose

Với:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

phép hợp thành là:

\[
(g\circ f)(x)=g(f(x)).
\]

Trong Java, `Function.andThen` thực hiện hàm bên trái **trước**, rồi đến hàm được cung cấp:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper =
    value -> value.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
    trim.andThen(upper).andThen(length);

System.out.println(pipeline.apply("  xin chào  ")); // 8
~~~

`"xin chào"` có 8 `char` trong ví dụ này. `String.length()` đo số **UTF-16 code units**, không phải tổng số grapheme trong mọi ngôn ngữ; nếu cần đếm ký tự người dùng nhìn thấy, cần hợp đồng Unicode khác.

`compose` chạy **tham số hàm trước**:

~~~java
Function<String, String> sameNormalization =
    upper.compose(trim);

System.out.println(
    sameNormalization.apply("  abc  ")
); // ABC
~~~

### Nhìn rõ chiều thực thi

~~~text
trim.andThen(upper) : input -> trim -> upper
upper.compose(trim) : input -> trim -> upper
~~~

**Đừng đọc nhầm chiều:** `f.andThen(g)` và `g.compose(f)` thường diễn đạt cùng thứ tự thực thi.

## 17. Hợp thành có luật đại số

Với các hàm thuần, tổng quát và khớp kiểu:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

Đây là **luật kết hợp** của hợp thành hàm. Ví dụ:

~~~java
import java.util.function.Function;

Function<Integer, Integer> plusTwo = x -> x + 2;
Function<Integer, Integer> timesThree = x -> x * 3;
Function<Integer, String> label = x -> "value=" + x;

Function<Integer, String> leftGrouped =
    plusTwo.andThen(timesThree).andThen(label);

Function<Integer, String> rightGrouped =
    plusTwo.andThen(timesThree.andThen(label));

System.out.println(leftGrouped.apply(4));  // value=18
System.out.println(rightGrouped.apply(4)); // value=18
~~~

Lưu ý Java hỗ trợ kiểu:

~~~java
Function<Integer, Integer> identity = Function.identity();
int unchanged = identity.apply(7); // 7
~~~

Hàm đồng nhất có luật:

\[
f\circ id=f=id\circ f
\]

về **hành vi giá trị** trên miền phù hợp. Không dùng `==` giữa hai object lambda để kiểm tính đồng nhất về toán học.

### Cảnh báo khi callback có hiệu ứng

Nếu callback ghi log, mutate state hoặc đọc nguồn biến thiên, luật hợp thành phải được diễn giải theo **hành vi quan sát gồm cả hiệu ứng và exception**, không chỉ theo giá trị trả về. Việc thay đổi **thứ tự gọi hoặc số lần gọi** khi tối ưu pipeline không được phép nếu nó phá hợp đồng hiệu ứng.

## 18. Viết HOF generic để hợp thành

Chúng ta có thể tự viết một HOF nhận **hai hàm** rồi **trả một hàm**:

~~~java
import java.util.function.Function;

static <A, B, C> Function<A, C> pipe(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    return input -> second.apply(first.apply(input));
}
~~~

Sử dụng:

~~~java
Function<String, Integer> trimThenLength =
    pipe(String::trim, String::length);

System.out.println(trimThenLength.apply("  ABC  ")); // 3
~~~

`pipe` **cùng lúc**:

1. **Nhận hàm** `first` và `second`.
2. **Trả hàm** `input -> ...`.

Kiểu đầu ra `B` của `first` phải tương thích với kiểu đầu vào `B` của `second`. Compiler hỗ trợ kiểm tra luật này.

### Có nhất thiết tự tạo pipe?

Không. `Function.andThen` và `compose` đã giải quyết phần lớn trường hợp. Hãy tạo helper riêng nếu nó thật sự cải thiện API, ví dụ cần áp một convention cho toàn module hoặc đồng nhất chính sách lỗi. Một helper generic chỉ đổi tên `andThen` có thể làm code khó tìm hiểu hơn.

## 19. Partial application: cố định một số tham số

*Partial application* là chuyển một phép tính nhiều tham số thành một hàm mới mà **một phần tham số đã được ấn định**.

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
    BiFunction<? super A, ? super B, ? extends R> operation,
    A fixedA
) {
    return b -> operation.apply(fixedA, b);
}
~~~

Ví dụ:

~~~java
BiFunction<String, String, String> join =
    (prefix, value) -> prefix + value;

Function<String, String> withTicketPrefix =
    bindFirst(join, "TICKET-");

System.out.println(withTicketPrefix.apply("007")); // TICKET-007
~~~

`join` vẫn là phép nhận hai tham số. `bindFirst` trả một hàm một tham số, đã giữ sẵn `fixedA`.

### Liên hệ với function factory

`withPrefix(prefix)` ở phần trước chính là một dạng **partial application được viết trực tiếp**, vì hàm mới ghi nhớ tham số prefix.

**Không có nghĩa Java đã thực thi logic prefix khi tạo function:** việc nối chuỗi xảy ra khi callback `apply` được gọi.

## 20. Currying khác partial application

*Currying* là biến một hàm nhận nhiều tham số thành một **chuỗi hàm mỗi hàm nhận một tham số**.

\[
f:(A,B)\rightarrow C
\]

được chuyển thành:

\[
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> operation
) {
    return a -> b -> operation.apply(a, b);
}
~~~

Ví dụ:

~~~java
BiFunction<Integer, Integer, Integer> add =
    Integer::sum;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    curry(add);

Function<Integer, Integer> addTen = curriedAdd.apply(10);

System.out.println(addTen.apply(5));  // 15
System.out.println(curriedAdd.apply(3).apply(4)); // 7
~~~

| Khái niệm | Biến đổi | Cần chú ý |
|---|---|---|
| Currying | `(A,B)->C` thành `A->(B->C)` | Thay hình dạng kiểu hàm |
| Partial application | Cố định một hoặc vài tham số | Cho ra một hàm có ít tham số hơn |
| Closure | Hàm có thể mang theo môi trường được capture | Môi trường có thể immutable hoặc mutable |
| Composition | Nối `A->B` và `B->C` | Kết quả là `A->C` |

Currying và partial application thường đi cùng nhau: sau khi curry, gọi `curriedAdd.apply(10)` chính là **áp dụng một phần** để thu được `addTen`.

## 21. Hàm trả Predicate từ cấu hình

Một tình huống thực tế là tạo điều kiện lọc theo tham số:

~~~java
import java.util.function.Predicate;

record Employee(String name, int age, String team) {}

static Predicate<Employee> olderThan(int minimumAge) {
    return employee -> employee.age() > minimumAge;
}

static Predicate<Employee> inTeam(String team) {
    return employee -> team.equals(employee.team());
}
~~~

Sử dụng:

~~~java
List<Employee> employees = List.of(
    new Employee("An", 30, "Platform"),
    new Employee("Bình", 22, "Platform"),
    new Employee("Chi", 35, "Data")
);

Predicate<Employee> seniorPlatform =
    olderThan(25).and(inTeam("Platform"));

List<Employee> selected = employees.stream()
    .filter(seniorPlatform)
    .toList();

System.out.println(selected.size()); // 1
System.out.println(selected.get(0).name()); // An
~~~

Ở đây, `olderThan(25)` và `inTeam("Platform")` **trả về các hàm**, còn `Predicate.and` **nhận predicate khác và trả một predicate mới**. Đây là chuỗi các HOF liên kết rõ với nhau.

### Quy tắc boolean và short-circuit

`Predicate.and` và `Predicate.or` biểu diễn các phép nối điều kiện và **short-circuit** theo hợp đồng: `and` không thử predicate thứ hai nếu điều kiện đầu false; `or` không thử điều kiện thứ hai nếu điều kiện đầu true.

Với predicate thuần, điều đó là một cách diễn đạt logic tự nhiên. Với predicate chứa side effect, **số lần callback được gọi** có thể phụ thuộc kết quả của predicate đứng trước.

## 22. UnaryOperator factory: tạo biến đổi theo cấu hình

~~~java
import java.util.function.UnaryOperator;

static UnaryOperator<String> normalizedWithPrefix(
    String prefix
) {
    String safePrefix =
        java.util.Objects.requireNonNull(prefix, "prefix");

    return value ->
        safePrefix + value.trim().toUpperCase(
            java.util.Locale.ROOT
        );
}
~~~

Sử dụng:

~~~java
UnaryOperator<String> productCode =
    normalizedWithPrefix("SKU-");

System.out.println(productCode.apply(" a-12 ")); // SKU-A-12
~~~

`UnaryOperator<T>` là một chuyên biệt của `Function<T,T>`, phù hợp khi **đầu vào và đầu ra cùng kiểu**.

**Lưu ý:** `safePrefix` là một `String` bất biến được capture; nếu truyền một `StringBuilder` mutable rồi capture nó trực tiếp, kết quả có thể thay đổi theo thời gian và hợp đồng thuần sẽ yếu đi.

## 23. HOF nhận callback và trả callback: mô hình decorator

Một *decorator* nhận một hàm gốc và trả hàm mới có hành vi bổ sung:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, R> Function<A, R> requireNonNullResult(
    Function<? super A, ? extends R> original
) {
    Objects.requireNonNull(original, "original");
    return input -> Objects.requireNonNull(
        original.apply(input),
        "callback returned null"
    );
}
~~~

Sử dụng:

~~~java
Function<String, Integer> safeLength =
    requireNonNullResult(String::length);

System.out.println(safeLength.apply("abc")); // 3
~~~

Decorator có thể dùng để:

- Kiểm kết quả không null.
- Đo latency trong tầng observability.
- Đặt retry policy với điều kiện idempotency phù hợp.
- Bổ sung tracing tại biên hệ thống.
- Chuẩn hóa hợp đồng lỗi.

**Phân biệt purity:** decorator kiểm `null` không ghi trạng thái ngoài; decorator ghi log/metrics **có tác dụng phụ**. Bọc một hàm thuần trong decorator I/O không khiến toàn bộ hàm mới vẫn thuần.

## 24. Một HOF chạy callback bao nhiêu lần?

HOF phải nói rõ **lịch sử gọi callback** nếu đó là điều quan trọng.

~~~java
import java.util.function.Supplier;

static <T> T chooseOnce(
    boolean chooseFirst,
    Supplier<T> first,
    Supplier<T> second
) {
    return chooseFirst ? first.get() : second.get();
}
~~~

Với `chooseOnce`:

- Chính xác **một** supplier được gọi một lần nếu quá trình chạy bình thường.
- Supplier còn lại **không được gọi**.
- Việc tạo các lambda không có nghĩa hai giá trị bên trong đã được tính.

~~~java
String value = chooseOnce(
    true,
    () -> "primary",
    () -> {
        throw new IllegalStateException("unused");
    }
);

System.out.println(value); // primary
~~~

Nếu thay hai `Supplier<T>` bằng hai giá trị `T` được **tính trước** khi gọi method, Java sẽ đánh giá cả hai biểu thức đối số theo ngữ nghĩa eager của Java; đó là một hợp đồng khác.

### Lịch gọi phải được coi là một phần thiết kế

Với callback có I/O hoặc mutation, cần hỏi:

1. Callback được gọi 0, 1 hay nhiều lần?
2. Có được gọi lại khi retry không?
3. Có thể chạy đồng thời không?
4. Nếu ném exception, HOF có bắt, chuyển lỗi, retry hay dừng?
5. Callback có được lưu để gọi sau không?

Đừng để người sử dụng API phải đoán.

## 25. HOF và lazy evaluation

Một số HOF **gọi callback ngay**, một số **trì hoãn**:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .map(number -> number * 10);

// map tạo pipeline trung gian; chưa cần tính các kết quả.

List<Integer> result = pipeline.toList();
System.out.println(result); // [10, 20, 30]
~~~

Stream thực hiện nhiều intermediate operation theo cách **lazy**. Với terminal operation khác nhau, runtime có thể tối ưu hoặc dừng sớm:

~~~java
long count = List.of(1, 2, 3).stream()
    .map(value -> value * 10)
    .count(); // 3
~~~

`count` có thể tính kết quả từ kích thước nguồn mà **không thực hiện mapper** khi số phần tử đã biết và phép biến đổi không làm thay đổi số lượng.

**Hệ quả:** không đặt tác vụ nghiệp vụ bắt buộc như gửi email hoặc ghi audit vào `map` hoặc `peek` rồi suy rằng callback chắc chắn chạy cho mọi phần tử. Hàm chuyển đổi thuần có thể được tối ưu/không gọi mà không làm sai kết quả giá trị.

## 26. HOF nhận Producer nhưng không nên gọi Supplier hai lần

Phản mẫu:

~~~java
// Phản mẫu nếu supplier đọc thời gian, random hoặc I/O:
// static <T> T getTwiceAndChoose(Supplier<T> source) {
//     T first = source.get();
//     T second = source.get();
//     return second;
// }
~~~

Nếu caller hiểu `Supplier<T>` là «cung cấp một giá trị không đổi», họ có thể bất ngờ khi callback được gọi hai lần và đọc hai giá trị khác nhau.

Một HOF lấy giá trị đúng một lần:

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

static <T, R> R useOneValue(
    Supplier<? extends T> source,
    Function<? super T, ? extends R> transform
) {
    T value = source.get();
    return transform.apply(value);
}
~~~

~~~java
int length = useOneValue(
    () -> "Java",
    String::length
);
System.out.println(length); // 4
~~~

HOF nhận **hai callback khác vai trò**: một callback tạo giá trị, callback kia chuyển đổi giá trị ấy. Thiết kế này cũng làm rõ **thứ tự**: gọi supplier một lần rồi mapper một lần khi thành công.

## 27. HOF và xử lý lỗi: Function không có checked throws

`Function<T,R>.apply` không khai báo checked exception:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

// KHÔNG BIÊN DỊCH trực tiếp nếu không xử lý IOException:
// List<String> contents = paths.stream()
//     .map(Files::readString)
//     .toList();
~~~

Cách tiếp cận gồm:

- Đọc I/O ở **imperative shell**, chuyển nội dung thành các value objects cho core.
- Tạo functional interface riêng có `throws IOException` nếu contract là thao tác I/O.
- Trả kiểu chứa lỗi (`Result<T,E>`) nếu lỗi cần được biểu diễn là dữ liệu cho caller hợp thành.
- Dùng unchecked exception khi đó là hợp đồng API rõ ràng, không «nuốt» checked exception bằng `null` hoặc một giá trị mặc định mơ hồ.

Ví dụ interface riêng:

~~~java
@FunctionalInterface
interface CheckedFunction<T, R> {
    R apply(T value) throws IOException;
}

static <T, R> List<R> mapChecked(
    List<T> input,
    CheckedFunction<? super T, ? extends R> mapper
) throws IOException {
    List<R> output = new java.util.ArrayList<>();
    for (T item : input) {
        output.add(mapper.apply(item));
    }
    return List.copyOf(output);
}
~~~

Lời gọi `mapChecked(paths, Files::readString)` có thể hợp lệ khi `paths` là `List<Path>`. Nếu một lần đọc thất bại, hàm **dừng và truyền `IOException` ra ngoài**; kết quả một phần trong list cục bộ không được trả. Tuy nhiên, các hiệu ứng I/O đã xảy ra **không tự rollback**. Hàm vẫn là **HOF**, nhưng không phải pure function khi mapper có I/O.

## 28. Function<T,R> không tự xử lý Optional hoặc Result

Chữ ký:

~~~java
Function<String, Integer> parsePort =
    Integer::parseInt;
~~~

Hàm có thể ném `NumberFormatException` nếu đầu vào sai, dù kiểu `Function` chỉ nói có giá trị trả về `Integer`.

Một phép parse với việc **không có giá trị bình thường**:

~~~java
import java.util.OptionalInt;

static OptionalInt tryParsePort(String text) {
    try {
        int port = Integer.parseInt(text);
        return port >= 1 && port <= 65535
            ? OptionalInt.of(port)
            : OptionalInt.empty();
    } catch (NumberFormatException ex) {
        return OptionalInt.empty();
    }
}
~~~

Ví dụ trên chủ động coi mọi trường hợp không có cổng hợp lệ như một giá trị **vắng mặt**. Nếu caller cần biết lý do `NOT_NUMBER`, `OUT_OF_RANGE`, v.v., hãy trả một kiểu có **lỗi được gắn nhãn** như `Result<Port,PortError>`.

### HOF khác API lỗi

Một HOF có thể nhận `Function<A,Optional<B>>` hoặc `Function<A,Result<B,E>>`; phải dùng **map/flatMap đúng loại ngữ cảnh** khi hợp thành, thay vì bỏ qua lỗi bằng `Optional.empty()` hoặc ném bất kỳ exception nào.

**Hàm bậc cao** là cách **nhận/trả hàm**; **Functor/Monad** là các abstraction với luật riêng về cách ánh xạ/nối tính toán có ngữ cảnh. Hai khái niệm liên quan nhưng không đồng nghĩa.

## 29. Case study: một quy tắc giá được tạo ra từ cấu hình

Giả sử một hệ thống tính **báo giá khuyến mãi** từ danh sách đơn hàng. Ta cần:

1. Chỉ chọn những đơn đã được phê duyệt và đạt mức tối thiểu.
2. Tính mức giảm theo một chính sách phần trăm.
3. Giữ nguyên các đơn ban đầu: báo giá không được mutate đối tượng nguồn.
4. Có thể **tạo sẵn một hàm xử lý** cho chiến dịch 10% rồi áp dụng cho nhiều batch.
5. Dễ thay điều kiện lựa chọn hoặc hàm tính giảm mà không viết lại vòng lặp.

Các thành phần khái niệm:

~~~text
Promotion policy (immutable)
     |
     +----> eligibleFor(policy)
     |         -> Predicate<Order>
     |
     +----> quoteWith(policy)
               -> Function<Order,QuotedOrder>

Predicate<Order> + Function<Order,QuotedOrder>
                |
                v
       buildBatchProcessor(...)
                |
                v
    Function<List<Order>,List<QuotedOrder>>
                |
             apply(batch)
                |
                v
         List<QuotedOrder>
~~~

Đây là minh họa cả **HOF nhận hàm** lẫn **HOF trả hàm** trong cùng thiết kế.

## 30. Kiểu dữ liệu đầu vào, chính sách và kết quả

Trong ví dụ:

~~~java
record Order(String id, long subtotalCents, boolean approved) {}

record Promotion(int percent, long minimumCents) {}

record QuotedOrder(
    String id,
    long originalCents,
    long finalCents
) {}
~~~

Những record này dùng làm **value objects**, không dùng setter. Ở ví dụ đầy đủ sẽ có constructor kiểm:

- ID không null, không blank.
- `subtotalCents >= 0`.
- `0 <= percent <= 100`.
- `minimumCents >= 0`.

Kiểu `long` thể hiện **đơn vị nhỏ nhất** (cents), không dùng `double` để lưu tiền; việc làm tròn sẽ được ghi rõ.

**Mô hình hóa rõ đầu ra:** `QuotedOrder` giữ cả số tiền trước/sau giảm giá, không thay luôn field `subtotalCents` của đơn đầu vào, để không làm lẫn «số tiền gốc» với «báo giá đã tính».

## 31. Mã Java 17 hoàn chỉnh: PromotionPipelineDemo

Khối sau có thể đặt trong một file tên `PromotionPipelineDemo.java`. Nó có đầy đủ import, kiểu dữ liệu, HOF và hàm `main` để chạy độc lập.

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Predicate;

public final class PromotionPipelineDemo {
    private PromotionPipelineDemo() {}

    record Order(String id, long subtotalCents, boolean approved) {
        Order {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || subtotalCents < 0) {
                throw new IllegalArgumentException("invalid order");
            }
        }
    }

    record Promotion(int percent, long minimumCents) {
        Promotion {
            if (percent < 0 || percent > 100
                    || minimumCents < 0) {
                throw new IllegalArgumentException(
                    "invalid promotion"
                );
            }
        }
    }

    record QuotedOrder(
        String id,
        long originalCents,
        long finalCents
    ) {}

    // HOF trả một hàm điều kiện dựa trên policy được capture.
    static Predicate<Order> eligibleFor(Promotion promotion) {
        Objects.requireNonNull(promotion, "promotion");
        return order -> order.approved()
            && order.subtotalCents() >= promotion.minimumCents();
    }

    // HOF trả một hàm biến đổi kết quả, không sửa Order.
    static Function<Order, QuotedOrder> quoteWith(
        Promotion promotion
    ) {
        Objects.requireNonNull(promotion, "promotion");
        return order -> {
            BigInteger original =
                BigInteger.valueOf(order.subtotalCents());
            BigInteger reduction = original
                .multiply(BigInteger.valueOf(promotion.percent()))
                .divide(BigInteger.valueOf(100));
            BigInteger afterDiscount =
                original.subtract(reduction);

            return new QuotedOrder(
                order.id(),
                order.subtotalCents(),
                afterDiscount.longValueExact()
            );
        };
    }

    // HOF nhận Predicate và Function để xử lý một batch.
    static <A, B> List<B> transformSelected(
        List<A> items,
        Predicate<? super A> keep,
        Function<? super A, ? extends B> transform
    ) {
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(keep, "keep");
        Objects.requireNonNull(transform, "transform");

        return items.stream()
            .filter(keep)
            .map(transform)
            .toList();
    }

    // HOF vừa nhận hai hàm vừa trả hàm xử lý batch.
    static <A, B> Function<List<A>, List<B>> buildBatchProcessor(
        Predicate<? super A> keep,
        Function<? super A, ? extends B> transform
    ) {
        Objects.requireNonNull(keep, "keep");
        Objects.requireNonNull(transform, "transform");
        return items -> transformSelected(items, keep, transform);
    }

    public static void main(String[] args) {
        List<Order> batch = List.of(
            new Order("A", 1_000, true),
            new Order("B", 400, true),
            new Order("C", 500, false),
            new Order("D", 1_500, true)
        );

        Promotion tenPercent = new Promotion(10, 500);

        Function<List<Order>, List<QuotedOrder>> campaign =
            buildBatchProcessor(
                eligibleFor(tenPercent),
                quoteWith(tenPercent)
            );

        List<QuotedOrder> quotes = campaign.apply(batch);
        quotes.forEach(System.out::println);

        // Cùng function factory, dùng lại policy trên batch khác.
        List<QuotedOrder> next = campaign.apply(List.of(
            new Order("E", 2_000, true)
        ));
        System.out.println(next);
    }
}
~~~

Kết quả chính:

~~~text
QuotedOrder[id=A, originalCents=1000, finalCents=900]
QuotedOrder[id=D, originalCents=1500, finalCents=1350]
[QuotedOrder[id=E, originalCents=2000, finalCents=1800]]
~~~

Các đơn B (dưới mức tối thiểu) và C (không được duyệt) **không** xuất hiện. Thứ tự A rồi D được giữ vì nguồn là `List` có encounter order và pipeline không làm thay đổi thứ tự đó.

### Quy tắc làm tròn

Ở đây giảm giá được tính:

\[
discount=\left\lfloor\frac{originalCents\times percent}{100}\right\rfloor.
\]

`BigInteger` đảm bảo phép nhân không tràn; `divide(100)` đối với số không âm lấy phần nguyên theo chính sách bài tập; kết quả sau giảm vẫn nằm trong miền `long` nếu input đã hợp lệ và phần trăm 0–100.

**Không xem đây là quy tắc tài chính chung.** Production có thể cần chính sách làm tròn khác, thuế, đơn vị tiền, giới hạn loại giảm và nhiều quy tắc nghiệp vụ bổ sung.

## 32. Tách hai chiều HOF trong case study

Phân loại từng hàm:

| Method | Nhận hàm? | Trả hàm? | Vai trò |
|---|---|---|---|
| `eligibleFor(Promotion)` | Không | Có (`Predicate<Order>`) | Tạo điều kiện |
| `quoteWith(Promotion)` | Không | Có (`Function<Order,QuotedOrder>`) | Tạo phép tính |
| `transformSelected(List,Predicate,Function)` | Có | Không | Duyệt, lọc và ánh xạ |
| `buildBatchProcessor(Predicate,Function)` | Có | Có | Dựng workflow tái sử dụng |
| `campaign.apply(batch)` | Không phải factory | Không | Gọi hàm đã tạo |

**Điểm quan trọng:** Một **object function** có thể được giữ trong biến và áp dụng nhiều lần. Việc **gọi `apply`** trên object ấy **không phải định nghĩa một HOF mới**. HOF là method có **function trong kiểu tham số hoặc kết quả**.

## 33. Vì sao pipeline ở ví dụ có thể suy luận như phép biến đổi thuần?

Trên **miền input hợp lệ**:

- `Promotion` là record chỉ chứa hai số nguyên và bất biến.
- `Order` chứa `String` và primitive, không có mutable child reference.
- `eligibleFor` chỉ đọc input được cung cấp.
- `quoteWith` chỉ tính với `BigInteger`, dựng `QuotedOrder` mới.
- `transformSelected` không sửa list nguồn hoặc các đơn.
- `Stream.toList()` trả list kết quả unmodifiable.

Với cùng batch ổn định và cùng promotion, kết quả có thể được so sánh **theo giá trị** qua `record.equals` và `List.equals`.

Tuy nhiên:

- Nếu callback được truyền vào `buildBatchProcessor` là lambda ghi DB hoặc đọc đồng hồ, workflow **không còn thuần**.
- `Order`/`Promotion` constructor có thể ném ngoại lệ với input không hợp lệ; cần phân biệt **giá trị trên miền hợp lệ** với cách biểu diễn lỗi nếu muốn hàm toàn phần.
- Callback có thể bị caller thay bằng một function không trả cùng giá trị qua những lần gọi.

**HOF cho phép cắm hành vi; nó không chứng minh mọi hành vi được cắm vào đều an toàn.**

## 34. Kiểm thử cả hàm nhận lẫn hàm trả hàm

Đặt các phép kiểm sau trong `PromotionPipelineDemo`:

~~~java
static void verifyFactories() {
    Promotion policy = new Promotion(10, 500);
    Order approved = new Order("A", 1_000, true);

    Predicate<Order> eligibility = eligibleFor(policy);
    Function<Order, QuotedOrder> quote = quoteWith(policy);

    if (!eligibility.test(approved)) {
        throw new AssertionError("eligibility error");
    }

    QuotedOrder result = quote.apply(approved);
    QuotedOrder expected = new QuotedOrder("A", 1_000, 900);
    if (!expected.equals(result)) {
        throw new AssertionError("factory result error");
    }
}

static void verifyBatchProcessor() {
    Promotion policy = new Promotion(10, 500);
    List<Order> orders = List.of(
        new Order("A", 1_000, true),
        new Order("B", 400, true),
        new Order("C", 700, false)
    );

    Function<List<Order>, List<QuotedOrder>> operation =
        buildBatchProcessor(
            eligibleFor(policy),
            quoteWith(policy)
        );

    List<QuotedOrder> first = operation.apply(orders);
    List<QuotedOrder> second = operation.apply(orders);

    if (!first.equals(second)) {
        throw new AssertionError("non-deterministic result");
    }
    if (!first.equals(List.of(
            new QuotedOrder("A", 1_000, 900)
        ))) {
        throw new AssertionError("unexpected batch output");
    }
    if (orders.size() != 3
            || orders.get(0).subtotalCents() != 1_000) {
        throw new AssertionError("source modified");
    }
}
~~~

Trong dự án thật, dùng JUnit và kiểm thêm **các ngưỡng**:

- `subtotalCents == minimumCents`.
- `percent == 0` và `percent == 100`.
- `subtotalCents == 0` khi minimum bằng 0.
- `subtotalCents == Long.MAX_VALUE` để tránh lỗi overflow.
- Input rỗng.
- Callback không thuần để khẳng định contract có/không cho phép side effect.

## 35. Kiểm luật hợp thành trên input thực

Với ba hàm thuần:

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;
Function<Integer, String> h = x -> "v=" + x;
~~~

Ta kiểm:

~~~java
Function<Integer, String> left =
    f.andThen(g).andThen(h);
Function<Integer, String> right =
    f.andThen(g.andThen(h));

for (int x = -100; x <= 100; x++) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("composition associativity");
    }
}
~~~

Kiểm tương đương trên 201 giá trị không phải **chứng minh toán học tổng quát**. Nhưng nó là một regression test hữu ích; thêm property-based testing để sinh nhiều input đúng miền, giới hạn overflow/exception và nhánh lỗi nếu có.

### Không kiểm bằng reference identity

~~~java
Function<Integer, Integer> a = x -> x + 1;
Function<Integer, Integer> b = x -> x + 1;

// a == b không phải kiểm tra hai hàm có cùng ngữ nghĩa!
~~~

`Function.equals` cũng **không** có hợp đồng kiểm hai hàm cho cùng output trên mọi input. Với các lambda như trên, hãy so **hành vi trên tập dữ liệu kiểm** hoặc chứng minh luật theo định nghĩa.

## 36. HOF trong Stream, Optional và Comparator

Các API quen thuộc thể hiện HOF qua chữ ký:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

List<String> codes = List.of("BBB", "A", "CC");

List<Integer> lengths = codes.stream()
    .map(String::length)                  // Nhận Function.
    .toList();                            // [3, 1, 2]

Optional<String> firstLong = codes.stream()
    .filter(code -> code.length() > 2)    // Nhận Predicate.
    .findFirst();                         // Optional[BBB]

Comparator<String> byLength =
    Comparator.comparingInt(String::length);
    // Factory nhận ToIntFunction và trả Comparator.

List<String> ordered = codes.stream()
    .sorted(byLength)
    .toList();                            // [A, CC, BBB]
~~~

`Comparator.comparingInt` cũng là **HOF trả một đối tượng hành vi**. Comparator sau đó có thể truyền vào `sorted` hoặc `List.sort`.

### Comparator có thể được hợp thành

~~~java
Comparator<String> byLengthThenLexicographic =
    Comparator.comparingInt(String::length)
        .thenComparing(Comparator.naturalOrder());
~~~

`thenComparing` nhận một comparator khác và trả comparator mới, nhưng việc sắp xếp một list mutable bằng `List.sort` vẫn có thể tạo side effect ở list đó. **Dùng HOF không đồng nghĩa mutation tự biến mất**.

## 37. HOF với reduce và tính kết hợp

`Stream.reduce` là HOF vì nhận phép gộp:

~~~java
int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Đối với phép gộp có thể được chia/gộp song song, toán tử cần đáp ứng **identity** và **associativity** thích hợp.

~~~java
int difference = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Phép trừ **không** là một phép reduction có phần tử đơn vị/tính kết hợp phù hợp:

\[
(10-3)-2=5\ne10-(3-2)=9.
\]

Tùy cách chia và gộp, kết quả reduction có thể khác. HOF cho phép truyền hàm gộp, nhưng **caller có trách nhiệm bảo đảm luật** mà API yêu cầu.

### Mutable reduction

Không đưa cùng một `ArrayList` mutable làm identity của `reduce` rồi sửa nó trong accumulator; với việc dựng container mutable, dùng `collect` với supplier tạo state riêng, accumulator và combiner đúng hợp đồng.

## 38. HOF với Comparator: hợp đồng hơn cả cú pháp

Một comparator phải đáp ứng các yêu cầu như phản đối xứng về dấu, bắc cầu và phù hợp với cách sắp xếp dự kiến.

Phản mẫu:

~~~java
Comparator<Integer> bad = (a, b) -> a - b;
~~~

`a - b` có thể overflow `int`, khiến thứ tự so sánh sai.

Đúng hơn:

~~~java
Comparator<Integer> good = Integer::compare;
~~~

HOF `Comparator.comparing`, `thenComparing` và `sorted` có thể cho ra code rất rõ, **nhưng không thể bù lỗi toán học trong callback**.

### HOF và tính đúng của miền

Một function được truyền vào một API không chỉ cần **đúng kiểu Java**. Nó có thể cần hợp đồng **không tác dụng phụ**, **kết hợp**, **thứ tự**, **deterministic**, **thread-safe** hoặc **idempotent** tùy bối cảnh. Hãy đọc **semantics của API nhận callback**, không chỉ chữ ký.

## 39. HOF và cấu trúc đệ quy

Một hàm đệ quy thông thường:

~~~java
static int sum(int[] values, int index) {
    return index >= values.length
        ? 0
        : values[index] + sum(values, index + 1);
}
~~~

Ta có thể tách phép kết hợp thành **tham số hàm**:

~~~java
import java.util.function.IntBinaryOperator;

static int foldFrom(
    int[] values,
    int index,
    int initial,
    IntBinaryOperator combine
) {
    if (index >= values.length) {
        return initial;
    }
    return combine.applyAsInt(
        values[index],
        foldFrom(values, index + 1, initial, combine)
    );
}
~~~

~~~java
int total = foldFrom(
    new int[] {1, 2, 3},
    0,
    0,
    Integer::sum
); // 6
~~~

**Lưu ý quan trọng:** đây là ví dụ **right fold** (phối hợp phần tử với kết quả đệ quy phía sau), không phải một `left fold` chung cho mọi toán tử. Java không có bảo đảm tối ưu hóa đệ quy đuôi; input rất lớn có thể gây `StackOverflowError`. Trong production, vòng lặp hoặc Stream reduce phù hợp hơn khi cần giới hạn stack.

HOF giúp tách phép kết hợp khỏi cách duyệt, nhưng **không tự giải quyết vấn đề bộ nhớ/độ sâu đệ quy**.

## 40. HOF trong thiết kế interface và dependency injection

Thay vì một service phụ thuộc vào implementation cụ thể:

~~~java
// Không cần phụ thuộc trực tiếp một cổng thanh toán
// chỉ để kiểm điều kiện tính toán.
~~~

Ta có thể nhận một chiến lược tính toán:

~~~java
import java.util.function.Function;

record Invoice(long cents) {}

static long calculateTotal(
    Invoice invoice,
    Function<Invoice, Long> rule
) {
    return rule.apply(invoice);
}
~~~

~~~java
long total = calculateTotal(
    new Invoice(1_000),
    invoice -> invoice.cents() + 100
);
~~~

Đây là **dependency injection bằng hàm**, phù hợp khi dependency là **một hành vi nhỏ và rõ**. Không phải mọi dependency lớn đều nên ép vào `Function<Object,Object>`. Nếu có nhiều nghiệp vụ, vòng đời tài nguyên, retry, transaction hay nhiều method liên quan, một **interface chuyên biệt** có thể có nghĩa hơn.

### Có thể truyền object, hàm hay môi trường chỉ đọc

Ba cách đều hợp lý:

- Tham số dữ liệu đã tính sẵn: đơn giản nhất cho **functional core**.
- Functional interface: thích hợp **một quy tắc biến đổi** hoặc lựa chọn chiến lược.
- Một object môi trường chỉ đọc: thích hợp nhiều dependency cùng thuộc một ngữ cảnh, nhưng phải xét tính mutable của object con.

Chọn cách giúp **hợp đồng dễ đọc nhất**, không chọn hình thức lambda bằng mọi giá.

## 41. HOF và memoization: ghi nhớ kết quả của một hàm

*Memoization* là một ví dụ nổi bật về HOF **nhận một hàm rồi trả một hàm**. Khi một phép tính thuần có chi phí lớn và được gọi lặp lại cùng input, hàm trả về có thể dùng cache để tránh tính lại:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

static <A, B> Function<A, B> memoize(
    Function<? super A, ? extends B> original
) {
    Objects.requireNonNull(original, "original");
    Map<A, B> cache = new ConcurrentHashMap<>();
    return input -> cache.computeIfAbsent(
        Objects.requireNonNull(input, "input"),
        key -> Objects.requireNonNull(
            original.apply(key), "result"
        )
    );
}
~~~

Ví dụ:

~~~java
Function<Integer, Integer> expensive = n -> n * n;
Function<Integer, Integer> cached = memoize(expensive);

System.out.println(cached.apply(12)); // 144
System.out.println(cached.apply(12)); // 144
~~~

**Điều kiện để cache an toàn về mặt ngữ nghĩa:**

- Đầu vào có `equals`/`hashCode` ổn định trong thời gian tồn tại ở cache.
- Hàm gốc cho **cùng kết quả quan sát được** với cùng input.
- Đầu ra không bị mutate ngoài ý muốn hoặc không cần copy theo hợp đồng.
- Việc giữ cache không vượt ngân sách bộ nhớ, hoặc có cơ chế eviction phù hợp.
- `null` và exception có chính sách rõ. Ví dụ trên **từ chối null**, không cache lỗi hoặc null.

### Tính thuần theo giá trị và state triển khai

Callback `cached` có **mutable cache nội bộ**, nên không nên tuyên bố nó «không có state» ở mức implementation. Nhưng nếu cache hoàn toàn được bao kín, key/value ổn định và người gọi chỉ quan sát đầu ra, ta có thể giữ **ngữ nghĩa giá trị tương đương** với hàm gốc.

`ConcurrentHashMap.computeIfAbsent` có hợp đồng riêng về concurrency, mapping function và reentrancy; không đặt một lời gọi I/O không idempotent vào callback chỉ vì cache dùng map thread-safe. Một cache không giới hạn như ví dụ còn có thể giữ nhiều key/value trong heap lâu hơn dự kiến.

## 42. Callback có thể bị gọi lại khi cạnh tranh hoặc retry

`AtomicReference.updateAndGet` nhận `UnaryOperator<T>`, tức là một HOF:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> balance =
    new AtomicReference<>(100);

balance.updateAndGet(current -> current + 10);
System.out.println(balance.get()); // 110, nếu không có writer khác.
~~~

Trong tình huống nhiều thread cạnh tranh, callback cập nhật của `updateAndGet` **có thể được gọi lại** khi phép compare-and-set thử lần trước không thành công. Vì vậy:

~~~java
// PHẢN MẪU:
// balance.updateAndGet(current -> {
//     paymentGateway.charge(10); // Có thể bị gọi nhiều lần!
//     return current + 10;
// });
~~~

Hàm biến đổi được truyền vào nên **không có side effect nghiệp vụ** và có thể tính lại an toàn.

Với HTTP retry, transaction, job scheduling hoặc event handling, HOF cũng có thể gọi callback **nhiều lần** theo giao thức riêng. Nhưng không được áp dụng một kết luận chung cho mọi API: ví dụ `chooseOnce` ở trên chỉ gọi một nhánh; `Stream.map` có tính lazy; `AtomicReference.updateAndGet` có retry theo CAS.

**Đọc hợp đồng callback** là phần thiết yếu của thiết kế HOF.

## 43. Function không tự động thread-safe

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger();
Function<Integer, Integer> countingSquare = value -> {
    counter.incrementAndGet();
    return value * value;
};
~~~

Đây là một callback có side effect, mặc dù phép tăng `AtomicInteger` là thao tác an toàn đồng thời. Kết quả giá trị của callback vẫn là bình phương, nhưng **số lượt tăng counter phụ thuộc số lần thực thi callback**; logic quan sát toàn bộ không còn thuần.

Nguy hiểm hơn:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * n)
    .forEach(output::add); // PHẢN MẪU: ArrayList chia sẻ.
~~~

Chạy song song có thể gây race, mất dữ liệu hoặc thứ tự không như mong đợi. Hãy dùng:

~~~java
List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * n)
    .toList();
~~~

Với nguồn `List` có encounter order, `toList` giữ thứ tự kết quả, **không** bảo đảm thứ tự thực thi callback từng phần tử.

**Kết luận:** một HOF nhận callback chỉ an toàn song song khi các điều kiện về **nguồn, callback, accumulator, side effect và API** đều phù hợp. Có hàm bậc cao không tự động cho phép chạy đa luồng an toàn.

## 44. HOF trong sự kiện và lập lịch: callback có thể sống rất lâu

Một event handler được đăng ký hôm nay có thể chạy ở thời điểm khác:

~~~java
import java.util.function.Consumer;

static Consumer<String> labeledHandler(String label) {
    return value -> System.out.println(label + ": " + value);
}

Consumer<String> auditHandler =
    labeledHandler("AUDIT");

// Một EventBus giả định có thể lưu auditHandler để gọi sau.
~~~

`labeledHandler` trả một callback ghi console, vì vậy **function factory** có thể tính toán thuần khi tạo callback, nhưng **callback được trả về** có tác dụng phụ khi chạy. Đừng nhầm:

- **Tạo một hàm**.
- **Chạy hàm ấy**.
- **Lưu hàm để gọi sau**.
- **Hủy đăng ký hàm** để giải phóng references.

### Rò rỉ bộ nhớ qua callback được giữ

Nếu event bus giữ một listener vô hạn, listener có thể giữ cả object graph được capture: service, cache, danh sách hoặc UI component. Chọn lifecycle rõ: đăng ký, sử dụng, hủy đăng ký và cleanup thích hợp.

**Đánh đổi closure:** callback có tên ngắn nhưng có thể mang theo một **môi trường lớn không thấy ở chữ ký**.

## 45. Function trả Function và thiết kế API dễ đọc

Một API curried như:

~~~java
Function<Integer, Function<Integer, Integer>> add =
    a -> b -> a + b;
~~~

rất hữu ích khi thường xuyên cố định tham số đầu tiên:

~~~java
Function<Integer, Integer> addFive = add.apply(5);
~~~

Nhưng nếu code luôn sử dụng đủ hai tham số một lần:

~~~java
int result = add.apply(5).apply(7);
~~~

thì một `IntBinaryOperator` hoặc method `add(int a,int b)` có thể **dễ đọc hơn**. Currying không phải mục tiêu tự thân.

### Tên hàm có nghĩa miền

So:

~~~java
Function<String, String> f = withPrefix("INV-");
~~~

và:

~~~java
Function<String, String> invoiceIdFormatter =
    withPrefix("INV-");
~~~

Trong code production, tên theo **ngữ nghĩa nghiệp vụ** giúp hiểu callback thực hiện gì, nhất là khi nó được truyền qua nhiều lớp. HOF giảm lặp mã khi dùng đúng chỗ; một chuỗi lambda có generic lồng nhau quá sâu có thể ngược lại làm khó bảo trì.

## 46. Khi nào nên dùng HOF, khi nào dùng vòng lặp hoặc interface?

| Tình huống | Hình thức thường phù hợp | Lý do |
|---|---|---|
| Ánh xạ đơn giản | `stream().map(f)` hoặc `transformAll` | Tách cơ chế duyệt khỏi phép biến đổi |
| Lọc theo cấu hình | Factory `Predicate<T>` | Tạo và tái sử dụng policy có tên |
| Một phép toán nhỏ có thể thay đổi | `Function<T,R>`, `UnaryOperator<T>` | Ít boilerplate |
| Quy trình đa bước có lỗi/I/O | Interface miền hoặc functional core + shell | Ranh giới hiệu ứng và lỗi rõ |
| Thuật toán trạng thái phức tạp nhiều nhánh | Vòng lặp, state machine rõ | Dễ debug break/continue và resource |
| Nhiều method cùng một protocol | Interface chuyên biệt | Hợp đồng có nghĩa hơn một lambda |
| Một policy phải tái dùng lâu dài | Function factory capture value bất biến | Không cần đọc biến toàn cục mutable |
| Phân phối tác vụ song song | HOF + callback thuần/đúng contract | Tránh shared mutation |
| Phải phản hồi nhiều lỗi validation | Kiểu Result/Validation thay vì Predicate đơn | Không làm mất thông tin |

### Đừng biến mọi dòng thành HOF

~~~java
int amount = 5 * 10;
~~~

Không cần:

~~~java
int amount = applyOnce(5, n -> n * 10);
~~~

nếu abstraction không giúp gì cho hợp đồng hoặc khả năng dùng lại. Mục tiêu không phải viết nhiều lambda nhất, mà là **biểu diễn đúng điểm biến thiên trong thiết kế**.

## 47. Đọc một API HOF: năm câu hỏi

Khi gặp chữ ký:

~~~java
static <A, R> R execute(
    A input,
    Function<? super A, ? extends R> callback
);
~~~

đừng chỉ nhìn kiểu. Hãy hỏi:

1. **Tần suất:** callback gọi một lần, nhiều lần hay có thể không gọi?
2. **Thời điểm:** gọi ngay hay lưu để chạy sau?
3. **Thứ tự:** nếu có nhiều callback hoặc nhiều phần tử, thứ tự có được bảo đảm?
4. **Ngữ cảnh:** được gọi từ thread nào, có thể chạy đồng thời hay retry?
5. **Lỗi và tài nguyên:** ngoại lệ được chuyển ra đâu, có quản lý close/rollback/idempotency không?

Nếu API là do bạn thiết kế, hãy **ghi rõ hợp đồng** này trong JavaDoc/test, nhất là khi callback có tác dụng phụ hoặc thực hiện I/O.

## 48. Kiểm thử số lần gọi callback

Trong test, mutable counter có thể được dùng **có chủ đích** để xác nhận HOF đã hứa gọi callback bao nhiêu lần:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

static void verifyChooseOnce() {
    AtomicInteger firstCalls = new AtomicInteger();
    AtomicInteger secondCalls = new AtomicInteger();

    Supplier<String> first = () -> {
        firstCalls.incrementAndGet();
        return "primary";
    };
    Supplier<String> second = () -> {
        secondCalls.incrementAndGet();
        return "backup";
    };

    String value = chooseOnce(true, first, second);

    if (!value.equals("primary")
            || firstCalls.get() != 1
            || secondCalls.get() != 0) {
        throw new AssertionError("callback contract violated");
    }
}
~~~

Ở đây **test có side effect** nhằm **quan sát cơ chế gọi** của HOF. Điều đó không đồng nghĩa callback nghiệp vụ nên lạm dụng mutable state.

Một nhóm test hữu ích khác kiểm:

- HOF không gọi mapper trên danh sách rỗng.
- Nếu mapper ném exception, HOF có truyền lỗi ra không?
- Hàm được factory trả về giữ đúng cấu hình cũ sau khi nguồn mutable thay đổi?
- Callback không bị gọi nhiều lần bất ngờ khi dùng retry hoặc CAS?
- Kết quả của callback thuần không phụ thuộc thứ tự đánh giá cho những phép toán đáp ứng luật?

## 49. Property-based testing cho function factory

Với `withPrefix`:

~~~java
import java.util.function.Function;

static void verifyPrefixLaw(String prefix, String value) {
    Function<String, String> formatter = withPrefix(prefix);
    String actual = formatter.apply(value);
    String expected = prefix + value;

    if (!expected.equals(actual)) {
        throw new AssertionError("prefix law failed");
    }
}
~~~

Sinh nhiều cặp `prefix`/`value` (không null theo hợp đồng đang chọn), gồm chuỗi rỗng, ký tự Unicode, dấu cách, chuỗi dài và dấu phân cách.

Các thuộc tính khác:

~~~text
pipe(identity, f)(x) == f(x)
pipe(f, identity)(x) == f(x)

compose(f, g)(x) == g(f(x))

curry(add).apply(a).apply(b) == add.apply(a,b)
~~~

**Đừng so bằng identity của function object.** Hãy so kết quả và hành vi theo hợp đồng; nếu callback có side effect, property phải xét cả hiệu ứng chứ không chỉ giá trị.

## 50. Hiệu năng: abstraction không bảo đảm «miễn phí»

Ưu điểm của HOF là khả năng mô đun hóa và hợp thành; hiệu năng thực tế phụ thuộc Java/JIT, kích thước dữ liệu, boxing, cấp phát và việc callback có thể inline hay không.

Những điểm cần xem:

- **Boxing/unboxing:** `Function<Integer,Integer>` có thể thêm chi phí so với `IntUnaryOperator` trong vòng lặp số lớn.
- **Lambda capture:** callback ghi nhớ state có thể mang reference và lifetime dài.
- **Object allocation:** tạo callback trong vòng lặp có thể tăng allocation; JIT có thể tối ưu một số trường hợp nhưng không có bảo đảm phổ quát.
- **Function chain:** nhiều lớp `andThen`/`compose` có thể tăng độ sâu gọi, dù JVM có thể tối ưu.
- **Stream vs loop:** Stream cho DSL xử lý dữ liệu tốt; loop có thể thắng trên đường nóng hoặc tác vụ stateful khó biểu diễn.
- **Parallel:** callback thuần mở cơ hội song song an toàn hơn, nhưng chia/gộp và scheduling có overhead.
- **Error modeling:** tạo nhiều object `Result`/`Optional` có chi phí, cần đánh giá sau khi giữ đúng hợp đồng lỗi.

### Đo như thế nào?

Dùng JMH cho microbenchmark có warm-up thích hợp, đo throughput và allocation rate, kiểm correctness của cùng workload, không kết luận từ một phép `System.nanoTime()` đơn lẻ.

**Đừng đổi một API rõ nghĩa thành code khó bảo trì chỉ vì dự đoán HOF chậm hơn.** Chỉ tối ưu khi profiling chỉ ra bottleneck và đã giữ được ngữ nghĩa.

## 51. Những phản mẫu phổ biến

| Phản mẫu | Vấn đề | Cách khắc phục |
|---|---|---|
| Coi mọi method gọi helper là HOF | Nhầm định nghĩa | Xem kiểu tham số và kiểu trả về |
| Viết callback nhận `Object` và cast nhiều tầng | Mất type safety | `Function<T,R>` và generic rõ |
| Dùng `Function<T,Void>` cho action | Hợp đồng mơ hồ | `Consumer<T>` khi không trả kết quả |
| Giả định lambda luôn thuần | Có thể mutate/I/O | Kiểm closure và tác dụng phụ |
| Capture mutable `List` rồi gọi nhiều lần | Kết quả đổi theo alias | Snapshot/ownership rõ |
| Coi effectively final là immutable object | Chỉ cấm gán lại biến | Bảo vệ payload mutable |
| So `a == b` để biết hai lambda tương đương | Identity khác ngữ nghĩa | Test theo hành vi |
| Dùng `map` để gửi email bắt buộc | Callback có thể lazy/bị tối ưu | Tách shell xử lý hiệu ứng |
| Đặt I/O vào callback CAS | CAS có thể retry | Callback tính toán thuần |
| `parallelStream().forEach(list::add)` | Shared mutable state/race | Collect hoặc xử lý đồng bộ đúng |
| Giả định `Function.apply` hỗ trợ checked `IOException` | API không khai báo `throws` | Adapter hoặc typed error |
| Giấu mọi lỗi bằng `Optional.empty()` | Mất nguyên nhân | Result/Either cho lỗi cần biết |
| Currying mọi method hai tham số | Đọc code khó hơn | Dùng khi có partial application |
| Cache function phụ thuộc giờ/config mutable | Kết quả stale | Chỉ memoize đúng miền, kiểm invalidation |
| Giữ listener vô hạn và capture graph lớn | Retained memory tăng | Lifecycle/unregister |
| Truyền phép trừ vào parallel reduce | Không associative | Chọn phép gộp đúng luật |
| Thêm HOF cho phép nhân hiển nhiên | Boilerplate không tạo giá trị | Viết phép tính trực tiếp |

## 52. Bài tập vận dụng

**Bài 1 — Định nghĩa.** Khi nào một hàm được gọi là *higher-order function*? Tính chất nào trong kiểu của tham số/kết quả giúp xác định?

**Bài 2 — Phân loại.** Trong ba method `square(int)`, `applyToFour(IntUnaryOperator)` và `multiplyBy(int): IntUnaryOperator`, method nào là HOF? Nêu lý do riêng cho từng method.

**Bài 3 — Lambda và method reference.** Viết hai dạng tương đương để biểu diễn một `Function<String,Integer>` tính `String.length()`.

**Bài 4 — Target type.** Vì sao Java cần ngữ cảnh functional interface để diễn giải lambda `s -> s.length()`? `@FunctionalInterface` bảo vệ điều gì?

**Bài 5 — HOF nhận Function.** Viết `mapList(List<T>, Function<? super T,? extends R>)` trả list kết quả. Kiểm với input `["A","BB","CCC"]` và callback `String::length`.

**Bài 6 — HOF nhận Predicate.** Viết `select` trả những số dương chẵn từ `[-2,-1,0,1,2,3,4]`.

**Bài 7 — Supplier.** Cho `chooseOnce(true, first, second)`. Nếu `first.get()` thành công, có cần gọi `second.get()` không? Vì sao việc truyền `Supplier` khác việc truyền sẵn hai giá trị đã tính?

**Bài 8 — Consumer.** Viết HOF `deliver(T, Consumer<T>)`. Vì sao `Consumer` phù hợp hơn `Function<T,Void>` nếu chỉ muốn ghi thông báo?

**Bài 9 — Hàm trả hàm.** Viết `withSuffix(String suffix): Function<String,String>`, sau đó tạo `withDot = withSuffix(".")` và áp dụng cho `"A"`.

**Bài 10 — Closure.** Với `offset=5` và lambda `x -> x+offset`, biến nào được capture? Nếu sau khi tạo lambda gán `offset=6` thì điều gì xảy ra ở Java?

**Bài 11 — Capture mutable alias.** Một `Supplier<Integer>` trả `items.size()` và capture một `ArrayList`. Vì sao hai lời gọi với cùng tham số rỗng có thể cho hai kết quả khác nhau?

**Bài 12 — Snapshot trong closure.** Đổi factory ở Bài 11 để dùng snapshot `List.copyOf(items)` khi phần tử là `String` bất biến. Đầu ra sau khi nguồn bị thêm phần tử ra sao?

**Bài 13 — compose và andThen.** Với `f(x)=x+2`, `g(x)=3x`, tính `f.andThen(g).apply(4)` và `f.compose(g).apply(4)`. Chúng có bằng nhau không?

**Bài 14 — Generic composition.** Viết chữ ký một HOF nhận `Function<A,B>` và `Function<B,C>` rồi trả `Function<A,C>`.

**Bài 15 — Partial application.** Một `BiFunction<String,String,String>` nối hai chuỗi. Cố định tiền tố `"INV-"` và tạo `Function<String,String>`.

**Bài 16 — Currying.** Chuyển `BiFunction<Integer,Integer,Integer>` cộng hai số thành `Function<Integer,Function<Integer,Integer>>`, sau đó tạo hàm `addTen`.

**Bài 17 — Predicate factory.** Viết factory trả `Predicate<Employee>` với ngưỡng tuổi cố định; kết hợp nó với điều kiện phòng ban qua `and`.

**Bài 18 — Decorator.** Viết một HOF nhận `Function<A,R>` và trả function mới kiểm kết quả khác null. Nó có cần gọi hàm gốc ngay lúc tạo không?

**Bài 19 — Result/Optional.** Với callback `String -> Optional<Integer>`, vì sao một pipeline dùng `Optional.map` có thể tạo `Optional<Optional<Integer>>`? API nào làm phẳng tầng Optional?

**Bài 20 — Lỗi checked.** Vì sao `paths.stream().map(Files::readString)` không phù hợp trực tiếp với `Function<Path,String>`? Nêu hai cách thiết kế thay thế.

**Bài 21 — Callback và lazy evaluation.** Vì sao không nên dùng `Stream.map(emailGateway::send)` như cơ chế bảo đảm gửi email cho mọi phần tử, đặc biệt khi terminal là `count()`?

**Bài 22 — Retry và concurrency.** Tại sao callback của `AtomicReference.updateAndGet` nên thuần hoặc ít nhất an toàn khi tính lại? Nêu một phản ví dụ với hiệu ứng ngoài hệ thống.

**Bài 23 — Reduce.** Vì sao phép trừ không phù hợp với yêu cầu kết hợp của một parallel reduction? Cho một phản ví dụ ba số.

**Bài 24 — Case study.** Với `Promotion(10,500)`, đơn A có 1000 cents approved, B có 400 approved, C có 500 chưa approved, D có 1500 approved. HOF `buildBatchProcessor` nên trả những báo giá nào?

**Bài 25 — Thuần hay không?** `Function<Order,QuotedOrder>` được tạo từ một `Promotion` bất biến, trong khi một callback khác đọc `LocalDate.now()`. Khi nào lời gọi có tính xác định theo input? Điều gì cần thay đổi với callback đọc đồng hồ?

**Bài 26 — Memoization.** Nêu ba điều kiện phải kiểm trước khi memoize một hàm, và hai nguy cơ tài nguyên/ngữ nghĩa của cache không giới hạn.

**Bài 27 — Comparator.** Vì sao `(a,b)->a-b` có thể sai khi dùng làm `Comparator<Integer>`? Sửa bằng API nào?

**Bài 28 — Hiệu năng.** Với 10 triệu phép biến đổi số nguyên, tại sao có thể chọn `IntUnaryOperator` thay vì `Function<Integer,Integer>`? Cần đo gì trước khi quyết định?

**Bài 29 — API design.** Một hàm `execute(input,callback)` có thể chạy callback trên worker thread sau một giờ. Hãy liệt kê những điều cần ghi trong hợp đồng.

**Bài 30 — Tự thiết kế.** Thiết kế `Predicate<String>` factory `hasLengthAtLeast(int n)` và HOF nhận `List<String>` cùng predicate đó. Viết test cho list rỗng, ngưỡng bằng 0 và chuỗi Unicode.

### Gợi ý đáp án

1. Hàm nhận **ít nhất một hàm** làm tham số hoặc **trả một hàm** là HOF; biểu diễn qua functional interface ở vị trí tham số/kết quả trong Java.
2. `square` không phải HOF, vì chỉ nhận/trả số. `applyToFour` nhận `IntUnaryOperator` nên là HOF. `multiplyBy` trả `IntUnaryOperator` nên là HOF.
3. `Function<String,Integer> f = s -> s.length();` và `Function<String,Integer> f = String::length;` (ở hai đoạn/biến riêng).
4. Lambda cần target type để suy kiểu tham số/kết quả và abstract method tương thích. `@FunctionalInterface` giúp compiler báo nếu interface không còn SAM hợp lệ.
5. Chữ ký gần với `transformAll` ở mục 6; kết quả `[1,2,3]`.
6. `select(numbers, n -> n > 0 && n % 2 == 0)` cho `[2,4]`.
7. Không. `chooseOnce` chỉ gọi nhánh được chọn. Supplier trì hoãn việc tạo giá trị; các biểu thức đối số giá trị được Java đánh giá trước lời gọi method.
8. `static <T> void deliver(T x, Consumer<? super T> c) { c.accept(x); }`; `Consumer` có method `void accept(T)` đúng hợp đồng không tạo output.
9. `static Function<String,String> withSuffix(String s) { return x -> x+s; }`. `withDot.apply("A")` cho `"A."`.
10. Capture `offset`. Nếu gán lại local sau khi nó bị capture, compiler Java từ chối vì biến không còn effectively final.
11. Callback giữ tham chiếu tới list mutable; khi list thêm/xóa phần tử qua một alias, `size()` đổi giữa các lời gọi.
12. Factory chụp `List<String> snapshot = List.copyOf(items)` rồi trả `snapshot::size`; thay đổi list nguồn sau đó không làm đổi size snapshot.
13. `f.andThen(g)` cho \(3(4+2)=18\); `f.compose(g)` cho \(3\cdot4+2=14\). Chúng không bằng nhau.
14. `static <A,B,C> Function<A,C> pipe(Function<? super A,? extends B> f, Function<? super B,? extends C> g)`, trả `x -> g.apply(f.apply(x))`.
15. Dùng `bindFirst(join,"INV-")` hoặc `value -> join.apply("INV-", value)`.
16. `a -> b -> add.apply(a,b)`; `addTen = curried.apply(10)`; `addTen.apply(5)` cho 15.
17. `employee -> employee.age() > threshold`; dùng `olderThan(25).and(inTeam("Platform"))`.
18. Tương tự `requireNonNullResult`; khi tạo function chỉ capture `original`, gọi `original.apply` lúc áp dụng kết quả (theo decorator minh họa).
19. `map` bọc kết quả của mapper thành một tầng Optional mới; dùng `Optional.flatMap` khi mapper vốn trả `Optional`.
20. `Function.apply` không khai báo checked `IOException`. Xử lý I/O trong shell, hoặc định nghĩa `CheckedFunction<T,R>` có `throws` / callback trả kiểu lỗi có nhãn.
21. Stream lazy có thể bỏ qua hoặc chưa gọi mapper; terminal `count` đôi khi tính từ size nguồn. Hiệu ứng bắt buộc cần cơ chế xử lý riêng với hợp đồng số lượt gửi và lỗi.
22. CAS có thể thất bại và chạy lại callback. `paymentGateway.charge()` trong callback có thể thu tiền nhiều lần dù chỉ một update thành công.
23. Ví dụ `(10-3)-2=5` khác `10-(3-2)=9`; phép trừ không kết hợp.
24. Chỉ A và D được chọn; A cho `900` cents, D cho `1350` cents; B dưới ngưỡng và C chưa duyệt bị loại.
25. Khi policy/input bất biến và callback chỉ tính trên chúng, kết quả xác định trong miền hợp lệ. Nếu cần thời gian, đọc clock một lần ở shell rồi truyền `LocalDate` giá trị vào callback.
26. Input key ổn định, function tất định, output không bị mutate/alias sai. Cache không giới hạn tăng retained heap; phụ thuộc ẩn có thể cho kết quả stale, hoặc callback mapping có side effect gây lỗi concurrency.
27. `a-b` có thể tràn int, làm comparator sai hợp đồng. Dùng `Integer.compare(a,b)` hoặc `Integer::compare`.
28. Biến thể primitive tránh boxing/unboxing trong nhiều trường hợp. Đo throughput, allocation rate, độ trễ, JIT/warm-up và correctness với JMH hoặc công cụ phù hợp.
29. Ghi rõ callback có được giữ reference, thời điểm/luồng thực thi, số lần gọi/retry, thứ tự, cách hủy, exception và vòng đời dữ liệu/tài nguyên đã capture.
30. `static Predicate<String> hasLengthAtLeast(int n) { if (n < 0) throw new IllegalArgumentException(); return s -> s.length() >= n; }`; dùng `select(strings, hasLengthAtLeast(n))`. Kiểm list rỗng, `n=0` giữ mọi chuỗi, và chú thích `String.length()` đếm UTF-16 code units chứ không phải grapheme.

## 53. Checklist thiết kế và sử dụng hàm bậc cao

1. **Định nghĩa:** Method thực sự nhận/trả **hàm**, hay chỉ gọi một helper bình thường?
2. **Target type:** Lambda/method reference có functional interface phù hợp?
3. **Chữ ký:** Input/output và generic `<T,R>` có diễn đạt đúng phép biến đổi?
4. **Đúng vai trò:** Dùng `Predicate`, `Function`, `Supplier`, `Consumer` hoặc primitive specialization phù hợp?
5. **Type safety:** Có đang dùng `Object`/unchecked cast trong khi có thể dùng generic?
6. **Factory:** Hàm trả về có giữ đúng tham số cấu hình mà caller mong muốn?
7. **Closure:** Callback capture immutable value hay mutable alias?
8. **Effectively final:** Có nhầm quy tắc không gán lại biến với tính bất biến của đối tượng?
9. **Ownership:** Những object được capture có bị người khác sửa hoặc giữ quá lâu không?
10. **Purity:** Callback có đọc clock, global state, RNG, I/O hay mutate input không?
11. **Composition:** `andThen`/`compose` được sử dụng đúng chiều thực thi?
12. **map/flatMap:** Mapper trả giá trị thường hay trả một ngữ cảnh `Optional/Result/Stream`?
13. **Currying:** Có mục đích tái sử dụng một tham số được bind, hay chỉ làm khó đọc?
14. **Lịch gọi:** Callback chạy lúc nào, mấy lần, trên luồng nào?
15. **Lazy:** Có giả định `Stream.map` sẽ luôn gọi callback không?
16. **Exceptions:** Checked/unchecked exception có được mô hình hóa đúng hợp đồng?
17. **Retry:** Callback chạy lại có gây gửi email/thanh toán/trạng thái lặp không?
18. **Concurrency:** Có shared mutable state, data race, mất thứ tự hoặc lifetime issue không?
19. **Resource:** Callback có giữ file/socket/connection và cơ chế close/unregister không?
20. **Laws:** Với reduce/comparator/collector, callback có thỏa các luật API yêu cầu?
21. **Testing:** Có kiểm đầu ra, ngoại lệ, số lượt gọi và tính tái lập?
22. **Memoization:** Key/output có ổn định, cache có eviction/retention policy?
23. **Performance:** Có cần primitive function, một loop hay benchmark trước khi tối ưu?
24. **Readability:** HOF có giảm trùng lặp và biểu đạt điểm biến thiên rõ hơn không?

## 54. Tổng kết

**Hàm bậc cao** là hàm **nhận một hàm làm đầu vào hoặc trả một hàm làm kết quả**. Trong Java, functional interface cho phép truyền lambda/method reference như những giá trị hành vi: `Function` biểu diễn phép biến đổi, `Predicate` biểu diễn điều kiện, `Supplier` tạo giá trị, `Consumer` xử lý tác vụ không trả kết quả. Các API như `Stream.map`, `filter`, `Comparator.comparing`, `Function.andThen` và `reduce` đều vận dụng tư duy nhận/trả hàm.

**HOF nhận hàm** giúp tách thuật toán khỏi quy tắc cụ thể; **HOF trả hàm** giúp tạo ra những phép xử lý đã mang cấu hình qua closure. Hợp thành `andThen`/`compose` nối các kiểu `A -> B -> C`; currying đổi hàm nhiều tham số thành chuỗi hàm một tham số; partial application cố định một vài tham số để tạo function tái sử dụng. Case study khuyến mãi đã kết hợp cả hai chiều bằng cách tạo `Predicate<Order>` và `Function<Order,QuotedOrder>` từ policy, rồi truyền chúng vào HOF trả lại một hàm xử lý batch.

Tuy nhiên, **lambda không đồng nghĩa hàm thuần**. Closure có thể giữ mutable alias; callback có thể chạy lười, song song, bị bỏ qua hoặc thực thi lại; HOF không tự bảo đảm tính kết hợp của phép reduce, tính đúng của comparator hoặc an toàn tài nguyên. Thiết kế tốt là **ghi rõ kiểu, hợp đồng gọi và tác dụng phụ**, ưu tiên dữ liệu bất biến ở functional core, đặt I/O tại biên, kiểm thử các luật có liên quan và dùng HOF ở nơi nó **làm ý định rõ hơn** — không phải ở mọi dòng code.
