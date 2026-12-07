# Currying: biểu diễn hàm nhiều đầu vào bằng chuỗi hàm một đầu vào

Một hàm tính phí có thể cần hai đầu vào: **mức phí cố định** và **số tiền trước phí**. Thông thường ta gọi `calculate(fee, amount)`. Nhưng nếu một luồng xử lý chỉ nhận được một `Function<Amount,Result>`, làm thế nào biến phép tính hai đầu vào thành một hàm có thể cấu hình trước rồi truyền vào `map`? **Currying** là một câu trả lời: chuyển hàm nhiều tham số thành **chuỗi hàm, mỗi hàm nhận một tham số**.

Currying không chỉ là cú pháp đẹp. Nó giúp nhìn rõ **đầu vào nào được cung cấp trước, đầu vào nào đến sau**, từ đó tạo ra các hàm chuyên biệt có thể hợp thành. Tuy nhiên, trong ngôn ngữ thực tế như Java, các hàm có thể ném exception, tạo tác dụng phụ, capture tham chiếu mutable và cấp phát object; do đó việc chuyển dạng không tự bảo đảm tính thuần, không làm biến mất tất cả khác biệt về thời điểm thực thi.

Bài thuộc chương **Hợp thành hàm** trong module **FUNCTIONAL_PROGRAMMING**, hướng tới tư duy lập trình hàm ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, suy luận về tác dụng phụ cùng các cấu trúc Functor/Monad. Ở đây, currying được xem là một phép **biến đổi hình dạng giao diện hàm** nhằm giúp thiết kế và hợp thành; nó không phải một kiểu dữ liệu đặc biệt của Java.

**Mục tiêu học tập:** Sau bài này, bạn có thể định nghĩa và đọc kiểu curried; tự chuyển `BiFunction<A,B,R>` ↔ `Function<A,Function<B,R>>`; giải thích closure giữ đối số đã nhận; phân biệt currying với partial application và composition; viết hàm hai, ba đối số bằng Java 17; sử dụng các hàm đã bind với Stream và API callback; phân tích validation, exception, side effect, thứ tự đánh giá, aliasing và hiệu năng; kiểm tra các luật chuyển đổi và ứng dụng vào thiết kế.

> **Trọng tâm:** Với các phép tính thuần và được định nghĩa trên miền phù hợp, `f(a,b)` và `curry(f)(a)(b)` có cùng **giá trị kết quả**. Currying thay đổi **hình dạng lời gọi**, không thay bản chất nghiệp vụ của f. Khi có hiệu ứng hoặc phụ thuộc mutable, cần xem *khi nào từng giai đoạn được thực thi*.

## 1. Đọc một hàm hai đối số dưới dạng chuỗi hàm

Hàm quen thuộc:

~~~java
static int add(int a, int b) {
    return Math.addExact(a, b);
}

int result = add(3, 4); // 7
~~~

Trong mô hình curried, ta tạo một hàm nhận `a`, sau đó trả **một hàm khác** nhận `b`:

~~~java
import java.util.function.Function;

static Function<Integer, Function<Integer, Integer>>
curriedAdd() {
    return a -> b -> Math.addExact(a, b);
}
~~~

Sử dụng:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        curriedAdd();

Function<Integer, Integer> addThree = add.apply(3);

System.out.println(addThree.apply(4)); // 7
System.out.println(add.apply(10).apply(5)); // 15
~~~

Hai dấu `apply` không biểu thị “gọi hàm hai đối số”. Lời gọi thứ nhất **trả về một hàm**; lời gọi thứ hai mới tạo ra số nguyên.

~~~text
add = a -> (b -> a+b)
          |
          +-- apply(3) -> b -> 3+b
                              |
                              +-- apply(4) -> 7
~~~

Có thể coi `addThree` là một phép toán đã được cung cấp trước tham số đầu tiên. Nó không cần biết cách nhận `a` nữa, chỉ chờ `b`.

## 2. Mô hình toán học: từ tích Descartes tới hàm trả hàm

Với một hàm:

\[
f:A\times B\rightarrow C,
\]

currying tạo ra một hàm:

\[
\operatorname{curry}(f):A\rightarrow(B\rightarrow C).
\]

Định nghĩa theo giá trị:

\[
\operatorname{curry}(f)(a)(b)=f(a,b).
\]

Ngược lại, **uncurrying** chuyển hàm dạng chuỗi về hàm nhận cặp đối số:

\[
\operatorname{uncurry}(g):A\times B\rightarrow C,
\]

với:

\[
\operatorname{uncurry}(g)(a,b)=g(a)(b).
\]

Với hàm thuần toàn phần và phép so sánh **theo kết quả trên mọi đối số**, hai phép biến đổi này là nghịch đảo:

\[
\operatorname{uncurry}(\operatorname{curry}(f))=f,
\]

\[
\operatorname{curry}(\operatorname{uncurry}(g))=g.
\]

Dấu `=` ở đây chỉ **tương đương về hành vi/hàm theo giá trị** (*extensional equality*), không đòi hai đối tượng hàm trong Java phải là cùng một object hay `equals` trả `true`.

Trong Java, cặp `(A,B)` thường được biểu diễn bằng hai tham số của `BiFunction` hoặc bằng một `record Pair<A,B>`. Đừng nhầm **hàm nhận một `Pair`** với **hàm trả về hàm**: cả hai đều có thể biểu diễn thông tin hai đầu vào, nhưng giao diện gọi khác nhau.

## 3. Kiểu của kết quả trung gian

Quan sát:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        a -> b -> Math.addExact(a, b);
~~~

Các kiểu được đọc từ ngoài vào trong:

| Biểu thức | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `add` | `Function<Integer,Function<Integer,Integer>>` | Nhận a, trả hàm nhận b |
| `add.apply(3)` | `Function<Integer,Integer>` | Hàm đã cố định a=3 |
| `add.apply(3).apply(4)` | `Integer` | Kết quả sau khi nhận cả hai đầu vào |

Với `Function<A,Function<B,R>>`, chữ `Function` bên trong **không phải một chuỗi thực thi tự động**, mà là **giá trị hàm thực sự** trả từ stage đầu. Caller có thể lưu nó, hợp thành với hàm khác hoặc gọi nhiều lần.

### Vì sao hai dấu `apply` không hoán đổi được?

Với phép trừ:

~~~java
Function<Integer, Function<Integer, Integer>> minus =
        a -> b -> a - b;

System.out.println(minus.apply(10).apply(3)); // 7
System.out.println(minus.apply(3).apply(10)); // -7
~~~

Thứ tự đối số được quy định bởi **chữ ký và cách curry**, không tự trở nên giao hoán. Chỉ đổi thứ tự ở những phép toán giao hoán như cộng có thể che giấu bug.

## 4. Currying, partial application và function composition khác nhau ra sao?

Ba kỹ thuật thường được nhắc cùng nhau, nhưng không đồng nghĩa:

| Khái niệm | Hành động | Kết quả |
| --- | --- | --- |
| **Currying** | Chuyển `f(A,B)->R` thành `A->(B->R)` | Một hàm theo chuỗi một đối số |
| **Partial application** | Cố định trước một hoặc vài đối số | Một hàm cần các đối số còn lại |
| **Composition** | Kết hợp `f:A->B`, `g:B->C` | Hàm `g∘f:A->C` |
| **Closure** | Hàm cùng môi trường được nắm giữ | Một giá trị hàm có thể nhớ đầu vào đã bind |

Ví dụ trực quan:

~~~text
f(a,b) = a - b

Currying:
  curry(f) = a -> b -> a - b

Partial application:
  subtractFromTen = curry(f)(10)
                  = b -> 10 - b

Composition:
  g(x) = x*2
  h(x) = x+1
  g(h(x)) = (x+1)*2
~~~

*Currying* mô tả **hình dạng hàm**. *Partial application* mô tả **việc cấp trước đối số**. *Composition* mô tả **đưa kết quả một hàm thành đầu vào hàm kế tiếp**. Trong Java, cả ba thường được cài bằng lambda/closure, nhưng đó là sự trùng nhau về phương tiện, không phải về khái niệm.

## 5. Closure là cơ chế giúp giai đoạn đầu nhớ đối số

Khi gọi:

~~~java
Function<Integer, Function<Integer, Integer>> add =
        a -> b -> a + b;

Function<Integer, Integer> plusFive = add.apply(5);
~~~

Hàm `b -> a+b` chứa tên `a` không được khai báo như tham số của nó. Tên `a` được giải quyết từ **môi trường lexical** nơi hàm bên trong được tạo. `plusFive` vì thế là một closure **nắm giữ a=5**.

~~~text
Currying là phép biến đổi:
  (a,b) -> result
    thành
  a -> (b -> result)

Closure là thứ giữ a để hàm b -> result chạy về sau.
~~~

Một hàm curried có thể được tạo một lần rồi gọi stage đầu cho nhiều `a` khác nhau, mỗi lần tạo ra một hàm tiếp theo có ngữ cảnh riêng.

### Capture theo giá trị local nhưng không copy sâu object

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<List<String>, Function<String, Boolean>> contains =
        values -> target -> values.contains(target);

List<String> mutable =
        new ArrayList<>(List.of("A"));

Function<String, Boolean> predicate =
        contains.apply(mutable);

mutable.add("B");

System.out.println(predicate.apply("B")); // true
~~~

Tham số `values` là một tham chiếu tới List mutable; closure giữ tham chiếu đó, **không deep-copy collection**. Nếu mục tiêu là predicate cố định theo dữ liệu tại thời điểm cấu hình, hãy tạo snapshot:

~~~java
Function<List<String>, Function<String, Boolean>> fixedContains =
        values -> {
            List<String> snapshot = List.copyOf(values);
            return target -> snapshot.contains(target);
        };
~~~

Bản copy này tách **cấu trúc List**, không deep-copy phần tử. Với `String` bất biến thì đủ; với item mutable cần snapshot theo miền.

## 6. Hai kiểu nhận hai đầu vào trong Java

Java 17 thường dùng hai kiểu:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

// Một lời gọi nhận cả a và b:
BiFunction<Integer, Integer, Integer> direct =
        (a, b) -> a + b;

// Lời gọi thứ nhất nhận a, trả một Function nhận b:
Function<Integer, Function<Integer, Integer>> curried =
        a -> b -> a + b;
~~~

Sử dụng:

~~~java
System.out.println(direct.apply(2, 3));          // 5
System.out.println(curried.apply(2).apply(3));   // 5
~~~

`BiFunction<A,B,R>` **không** có phương thức `apply(a)` trả `Function<B,R>`. Nếu muốn cố định trước `a`, ta phải viết adapter hoặc tự định nghĩa hàm curried.

### Đừng nhầm với Function<Pair<A,B>,R>

~~~java
record Pair<A, B>(A first, B second) {}

Function<Pair<Integer, Integer>, Integer> pairAdd =
        pair -> pair.first() + pair.second();

System.out.println(
        pairAdd.apply(new Pair<>(2, 3)) // 5
);
~~~

Ở đây ta truyền **một giá trị Pair** vào **một lời gọi**. Điều này có thể hữu ích khi lưu một command object hoặc gửi data qua API, nhưng không tạo ra hàm trung gian `b -> ...` để tái sử dụng như currying.

## 7. Viết curry adapter tổng quát

Thay vì viết thủ công cho phép cộng, định nghĩa một utility:

~~~java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<A, Function<B, R>> curry(
        BiFunction<? super A, ? super B, ? extends R> f
) {
    Objects.requireNonNull(f, "f");
    return a -> b -> f.apply(a, b);
}
~~~

Giải thích tham số kiểu:

- `A`: kiểu đối số stage đầu.
- `B`: kiểu đối số stage hai.
- `R`: kiểu kết quả cuối.
- `? super A`, `? super B`: function có thể nhận kiểu cha của các input.
- `? extends R`: function có thể trả subtype của R.

Một phiên bản đơn giản hơn dùng `BiFunction<A,B,R>` nếu chưa cần wildcard:

~~~java
static <A, B, R> Function<A, Function<B, R>> simpleCurry(
        BiFunction<A, B, R> f
) {
    return a -> b -> f.apply(a, b);
}
~~~

Ví dụ với phép trừ:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
        (left, right) -> left - right;

var curriedSubtract = curry(subtract);

System.out.println(
        curriedSubtract.apply(10).apply(3)
); // 7
~~~

**Điểm đặc biệt về thời gian:** `curry(f)` chỉ tạo adapter. Khi gọi `.apply(a)`, nó trả hàm khác, còn lời gọi `f.apply(a,b)` xảy ra **khi stage hai được gọi**. Các phép validate/side effect bên trong `f` chưa chạy tại lúc chỉ cung cấp `a`. Cần chú ý khi chuyển code đang có lỗi hoặc tác dụng phụ.

## 8. Viết uncurry để quay về BiFunction

Chiều ngược lại:

~~~java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
        Function<? super A, ? extends Function<? super B, ? extends R>> f
) {
    Objects.requireNonNull(f, "f");
    return (a, b) -> f.apply(a).apply(b);
}
~~~

Ví dụ:

~~~java
Function<Integer, Function<Integer, Integer>> multiply =
        a -> b -> a * b;

BiFunction<Integer, Integer, Integer> directMultiply =
        uncurry(multiply);

System.out.println(directMultiply.apply(6, 7)); // 42
~~~

Ở `uncurry`, lời gọi `f.apply(a)` diễn ra **mỗi lần** `directMultiply.apply(a,b)` được gọi, không phải lúc tạo adapter. Nếu stage đầu tạo resource hay tăng counter, behavior có thể khác so với một inner function đã được cache thủ công.

### Kiểm tra luật theo kết quả

~~~java
BiFunction<Integer, Integer, Integer> f =
        (a, b) -> a - b;

BiFunction<Integer, Integer, Integer> roundTrip =
        uncurry(curry(f));

for (int a = -5; a <= 5; a++) {
    for (int b = -5; b <= 5; b++) {
        if (!f.apply(a, b).equals(roundTrip.apply(a, b))) {
            throw new AssertionError("Sai round-trip");
        }
    }
}
~~~

Phép kiểm tra so **giá trị**, không dùng `f == roundTrip` hoặc `f.equals(roundTrip)`. Kết quả đúng trong miền thử hữu hạn không phải chứng minh hình thức cho mọi số nguyên.

## 9. Một cách viết ứng dụng: bind đối số đầu tiên

Sau khi curry, partial application là một lời gọi `apply(a)`:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> prepend =
        (prefix, text) -> prefix + text;

Function<String, Function<String, String>> curriedPrepend =
        curry(prepend);

Function<String, String> logLabel =
        curriedPrepend.apply("[LOG] ");

System.out.println(logLabel.apply("started"));
// [LOG] started
~~~

Nếu không muốn mọi caller phải biết cấu trúc curried, cung cấp helper:

~~~java
static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> f,
        A value
) {
    return b -> f.apply(value, b);
}
~~~

Cả `bindFirst(f,a)` lẫn `curry(f).apply(a)` thường phục vụ cùng mục tiêu **tạo hàm một đối số còn lại**. Nhưng một hàm `bindFirst` không bắt buộc phải public hóa dạng curried cho toàn bộ API.

## 10. Không phải mọi phép toán đều cố định đối số thứ nhất

Với phép trừ `a-b`, ta có hai cách bind khác nhau:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> a - b;

Function<Integer, Integer> subtractFromTen =
        b -> subtract.apply(10, b);

Function<Integer, Integer> subtractTen =
        a -> subtract.apply(a, 10);

System.out.println(subtractFromTen.apply(3)); // 7
System.out.println(subtractTen.apply(3));     // -7
~~~

**Bind first** giữ `a`; **bind second** giữ `b`. Thứ tự này có ý nghĩa đặc biệt cho phép trừ, chia, format có vị trí, policy và input dữ liệu.

Utility:

~~~java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f,
        B value
) {
    return a -> f.apply(a, value);
}
~~~

Đừng viết helper tên `subtractTen` mà hành vi thực tế là `10 - x`. Một API có tên chính xác như `subtractFromTen` giảm nhầm lẫn hơn vài ký tự lambda.

## 11. Currying cho ba đầu vào

Một hàm có ba đối số có dạng:

\[
f:A\times B\times C\rightarrow R.
\]

Dạng curried:

\[
\operatorname{curry}_3(f):
A\rightarrow(B\rightarrow(C\rightarrow R)).
\]

Mỗi stage nhận một đầu vào:

~~~java
import java.util.function.Function;

Function<String, Function<String, Function<String, String>>>
joinThree =
        first -> second -> third ->
                first + "/" + second + "/" + third;

String path = joinThree.apply("users")
        .apply("42")
        .apply("profile");

System.out.println(path); // users/42/profile
~~~

Hàm trung gian có thể lưu để dùng nhiều lần:

~~~java
Function<String, Function<String, String>> underUsers =
        joinThree.apply("users");

Function<String, String> underUser42 =
        underUsers.apply("42");

System.out.println(underUser42.apply("settings"));
// users/42/settings
~~~

Các stage đã cung cấp sẽ được giữ bằng closure. Nếu các giá trị nắm giữ bất biến, cùng chuỗi đầu vào tạo cùng kết quả khi biểu thức gốc thuần.

## 12. TriFunction tự định nghĩa và adapter curry3

Java 17 có `Function` và `BiFunction`, nhưng **không cung cấp `TriFunction<A,B,C,R>` chuẩn trong `java.util.function`**. Ta tự khai báo:

~~~java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A a, B b, C c);
}
~~~

Chuyển sang dạng curried:

~~~java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C, R>
Function<A, Function<B, Function<C, R>>> curry3(
        TriFunction<A, B, C, R> f
) {
    Objects.requireNonNull(f, "f");
    return a -> b -> c -> f.apply(a, b, c);
}
~~~

~~~java
TriFunction<String, String, String, String> formatter =
        (a, b, c) -> a + " | " + b + " | " + c;

var curriedFormatter = curry3(formatter);

System.out.println(
        curriedFormatter.apply("2026")
                .apply("12")
                .apply("07")
); // 2026 | 12 | 07
~~~

Chiều ngược:

~~~java
static <A, B, C, R> TriFunction<A, B, C, R> uncurry3(
        Function<A, Function<B, Function<C, R>>> f
) {
    return (a, b, c) -> f.apply(a).apply(b).apply(c);
}
~~~

Kiểu `Function<A,Function<B,Function<C,R>>>` càng dài khi tăng số đối số. Một `record Configuration` hoặc class domain có field được đặt tên có thể dễ hiểu hơn. Currying thường hữu ích khi **cần tạo hàm chuyên biệt**, không phải vì mọi hàm ba tham số bắt buộc phải biến thành ba tầng.

## 13. Hợp thành hàm sau khi cung cấp trước tham số

Currying giúp biến một phép tính đa đối số thành **hàm một đối số**, đúng kiểu cho `Function.andThen` và `compose`:

~~~java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> add =
        a -> b -> Math.addExact(a, b);

Function<Integer, Integer> plusTwo = add.apply(2);

Function<Integer, String> display =
        plusTwo.andThen(value -> value + " units");

System.out.println(display.apply(8)); // 10 units
~~~

Ở đây có **hai thao tác**:

1. `add.apply(2)` là partial application, cố định `a=2`.
2. `plusTwo.andThen(...)` là composition, truyền **kết quả số** của hàm trước vào hàm hiển thị.

Toán học:

\[
h(b)=g(\operatorname{curry}(f)(a)(b)).
\]

**Cẩn thận:** nếu gọi `add.andThen(...)` ngay trên đối tượng `add`, hàm sau sẽ nhận **`Function<Integer,Integer>`**, tức kết quả của *stage đầu*, chứ không tự nhận kết quả cuối `Integer`. Với generic lồng nhiều tầng, cần biết đang hợp thành **stage nào**.

## 14. Sử dụng trong Stream: cấu hình trước, xử lý nhiều item

Ví dụ tính phí theo một chính sách đã chốt:

~~~java
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

record Order(String id, long amountCents) {}
record FeePolicy(long feeCents) {}

BiFunction<FeePolicy, Order, Long> total =
        (policy, order) -> Math.addExact(
                order.amountCents(),
                policy.feeCents()
        );

FeePolicy snapshot = new FeePolicy(2_000L);

Function<Order, Long> addFee =
        curry(total).apply(snapshot);

List<Long> totals = List.of(
        new Order("A", 5_000L),
        new Order("B", 8_000L)
).stream()
        .map(addFee)
        .toList();

System.out.println(totals); // [7000, 10000]
~~~

`Stream.map` nhận `Function<Order,Long>`, trong khi `total` ban đầu là `BiFunction<FeePolicy,Order,Long>`. Curry rồi cung cấp policy tạo một callback **đúng chữ ký**.

Nếu chỉ dùng một lần, lambda trực tiếp `order -> total.apply(snapshot,order)` cũng có thể rõ ràng. Currying có giá trị khi cần tái sử dụng các hàm đã cấu hình hoặc xây một pipeline nhiều lần.

## 15. Thứ tự đầu vào quyết định cách tái sử dụng

So sánh:

~~~java
BiFunction<FeePolicy, Order, Long> policyFirst =
        (policy, order) ->
                order.amountCents() + policy.feeCents();

BiFunction<Order, FeePolicy, Long> orderFirst =
        (order, policy) ->
                order.amountCents() + policy.feeCents();
~~~

Sau currying:

~~~text
curry(policyFirst)
  : FeePolicy -> (Order -> Long)

curry(orderFirst)
  : Order -> (FeePolicy -> Long)
~~~

Nếu xử lý hàng nghìn đơn theo **một policy**, đặt policy trước sẽ thuận tiện. Nếu thử nhiều policy trên **một Order**, đặt order trước có thể thuận tiện hơn.

Khi các tham số cùng kiểu, Java compiler khó giúp phát hiện đổi thứ tự:

~~~java
BiFunction<String, String, String> wrap =
        (prefix, text) -> prefix + text;

System.out.println(wrap.apply("body", "[P] "));
// body[P]  — biên dịch, nhưng có thể sai thứ tự nghiệp vụ.
~~~

Với phép toán không giao hoán như trừ, chia hoặc prefix/suffix, test phải kiểm tra **thứ tự đối số**, không chỉ kết quả với hai giá trị bằng nhau.

## 16. Partial application không tự snapshot tham chiếu mutable

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<List<String>, Function<String, Boolean>> contains =
        source -> candidate -> source.contains(candidate);

List<String> source = new ArrayList<>(List.of("A"));
Function<String, Boolean> live = contains.apply(source);

source.add("B");

System.out.println(live.apply("B")); // true
~~~

Closure giữ reference tới List mutable, **không sao chép danh sách**.

Muốn cố định cấu trúc ngay **ở stage đầu**:

~~~java
Function<List<String>, Function<String, Boolean>> fixed =
        source -> {
            List<String> snapshot = List.copyOf(source);
            return candidate -> snapshot.contains(candidate);
        };
~~~

Với `List<String>`, các item bất biến nên copy cấu trúc là đủ; với mutable item thì chưa đủ. Khi source bị sửa đồng thời đúng lúc copy, việc sao chép cũng không bảo đảm atomicity nếu thiếu giao thức đồng bộ.

## 17. Lỗi và validation có thể xuất hiện ở những stage khác nhau

Một hàm curried:

~~~java
Function<Integer, Function<Integer, Integer>> subtract =
        left -> right -> Math.subtractExact(left, right);
~~~

chỉ thực hiện phép trừ khi đã có `right`. Nhưng ta có thể kiểm tra input đầu ngay khi cấp nó:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

static Function<Integer, IntUnaryOperator>
validatedSubtract() {
    return left -> {
        if (left < 0) {
            throw new IllegalArgumentException(
                    "left phải không âm");
        }
        return right -> Math.subtractExact(left, right);
    };
}
~~~

`validatedSubtract().apply(-1)` ném lỗi **ngay stage đầu**.

Nếu kiểm tra ở stage cuối:

~~~java
Function<Integer, Function<Integer, Integer>> deferred =
        left -> right -> {
            if (left < 0) {
                throw new IllegalArgumentException(
                        "left phải không âm");
            }
            return Math.subtractExact(left, right);
        };
~~~

`deferred.apply(-1)` vẫn trả một Function và chỉ ném khi `apply(right)`. Hai cách có thể cho cùng kết quả trên input hợp lệ, **nhưng khác thời điểm phát hiện lỗi**. Nên validate policy/cấu hình khi tạo callback, và validate dữ liệu item khi item đi vào callback, theo hợp đồng ứng dụng.

## 18. Currying không đồng nghĩa lazy evaluation toàn bộ đối số

Vì `curry(f)(a)` trả hàm nên **thân `f(a,b)`** chưa chạy khi chưa có `b`. Nhưng biểu thức dùng tạo `a` vẫn được Java **đánh giá trước khi gọi `apply`**:

~~~java
import java.util.function.Function;

static int expensiveInput() {
    System.out.println("Tạo a");
    return 10;
}

Function<Integer, Function<Integer, Integer>> add =
        a -> b -> a + b;

Function<Integer, Integer> plusA =
        add.apply(expensiveInput());
// In "Tạo a" ngay.

System.out.println(plusA.apply(5)); // 15
~~~

Muốn trì hoãn việc lấy a, cần biểu diễn nó như thunk/Supplier:

~~~java
import java.util.function.Supplier;

Supplier<Integer> sourceA = () -> expensiveInput();

Function<Integer, Integer> deferredA =
        b -> sourceA.get() + b;
~~~

Bây giờ `expensiveInput()` được gọi **mỗi lần** gọi inner Function, trừ khi thêm memoization. Currying và **lazy input evaluation** không phải cùng một tính chất.

## 19. Side effects vẫn tồn tại sau khi curry

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiFunction;

AtomicInteger calls = new AtomicInteger();

BiFunction<Integer, Integer, Integer> f =
        (a, b) -> {
            calls.incrementAndGet();
            return a + b;
        };

var curried = curry(f);
var plusTwo = curried.apply(2);
// calls == 0: chưa gọi f.apply.

int result = plusTwo.apply(3);
// calls == 1.
~~~

Nếu `f` ghi log, gọi database hoặc sửa state, thì `curry(f)` vẫn chứa hiệu ứng ấy **ở stage cuối**. Một closure đã cố định a có thể được gọi nhiều lần, vì vậy số lượt hiệu ứng phụ thuộc số lần gọi callback.

**Currying không biến một hàm có tác dụng phụ thành hàm thuần.** Khi cần tính thuần, tách phần quyết định dựa trên input bất biến khỏi phần I/O, hoặc mô hình hóa lỗi và hiệu ứng theo cách có hợp đồng.

## 20. Tương đương theo giá trị và những giới hạn thực tế

~~~text
(A × B -> R)    <---->    (A -> (B -> R))
     f                        curry(f)
~~~

Với các hàm toàn phần thuần, hai phía có thể so sánh **theo giá trị kết quả trên mọi đầu vào**. Nhưng Java cần thêm điều kiện:

| Thuộc tính | Hàm thuần toàn phần | Hàm Java có hiệu ứng/exception |
| --- | --- | --- |
| Kết quả khi đủ đối số | Bằng nhau theo định nghĩa curry | Cần xét input và lỗi |
| Object identity | Không thuộc luật đại số | `==`/`equals` của lambda không biểu thị cùng hàm |
| Thời điểm validation | Không có exception | Có thể xảy ra tại stage khác |
| State mutable | Không có | Capture có thể đọc state tại lúc gọi |
| Thời điểm I/O | Không có | Chỉ chạy khi stage chứa I/O được thực thi |
| Null | Được mô hình hóa trong miền | Có thể phát sinh NPE khác thời điểm |
| Resource lifetime | Không phải vấn đề của mô hình thuần | Callback có thể chạy sau khi resource đóng |

Chẳng hạn `uncurry(curry(f))` với adapter đơn giản gọi `f.apply(a,b)` đúng một lần mỗi lời gọi ngoài, nhưng một ứng dụng có thể **cache inner Function**, thêm validation tại stage đầu hoặc đọc một policy live. Không dùng luật tương đương giá trị để bỏ qua khác biệt về thời điểm, lifetime và tác dụng phụ.

## 21. Ví dụ Java 17 tự chứa: một pipeline tính phí bằng currying

Bài toán: ứng dụng nhận danh sách các đơn hàng và một chính sách phí. Chúng ta muốn:

- Giữ **lõi tính phí** là hàm thuần nhận đủ hai đối số.
- Chuyển nó thành hàm curried để **cung cấp chính sách một lần**.
- Truyền inner function `Order -> Receipt` vào `Stream.map`.
- Biểu diễn policy như một **value object bất biến**.
- Kiểm tra luật round-trip `curry/uncurry` bằng các giá trị cụ thể.
- Thể hiện rõ rằng **cùng hàm nhưng policy khác** cho kết quả khác, còn một callback đã cấu hình không tự đổi chính sách.

Lưu thành **`CurryingWorkshopDemo.java`**, tương thích Java 17:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class CurryingWorkshopDemo {
    private CurryingWorkshopDemo() {}

    public record Order(String id, long amountCents) {
        public Order {
            Objects.requireNonNull(id, "id");

            if (id.isBlank() || amountCents < 0L) {
                throw new IllegalArgumentException(
                        "Đơn hàng không hợp lệ"
                );
            }
        }
    }

    public record FeeSchedule(
            long fixedFeeCents,
            String revision
    ) {
        public FeeSchedule {
            Objects.requireNonNull(revision, "revision");

            if (fixedFeeCents < 0L || revision.isBlank()) {
                throw new IllegalArgumentException(
                        "Chính sách không hợp lệ"
                );
            }
        }
    }

    public record Receipt(
            String orderId,
            long totalCents,
            String ruleRevision
    ) {}

    // Pure core: chỉ dùng hai giá trị đầu vào đã có.
    static Receipt price(
            FeeSchedule schedule,
            Order order
    ) {
        Objects.requireNonNull(schedule, "schedule");
        Objects.requireNonNull(order, "order");

        long total = Math.addExact(
                order.amountCents(),
                schedule.fixedFeeCents()
        );

        return new Receipt(
                order.id(), total, schedule.revision()
        );
    }

    // A x B -> R  chuyển thành  A -> (B -> R).
    static <A, B, R> Function<A, Function<B, R>> curry(
            BiFunction<A, B, R> f
    ) {
        Objects.requireNonNull(f, "f");
        return a -> b -> f.apply(a, b);
    }

    // A -> (B -> R)  chuyển thành  A x B -> R.
    static <A, B, R> BiFunction<A, B, R> uncurry(
            Function<A, Function<B, R>> f
    ) {
        Objects.requireNonNull(f, "f");
        return (a, b) -> f.apply(a).apply(b);
    }

    // Partial application: cố định đối số đầu.
    static <A, B, R> Function<B, R> bindFirst(
            BiFunction<A, B, R> f,
            A a
    ) {
        Objects.requireNonNull(f, "f");
        return b -> f.apply(a, b);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        FeeSchedule v1 = new FeeSchedule(
                2_000L, "v1"
        );

        FeeSchedule v2 = new FeeSchedule(
                3_000L, "v2"
        );

        List<Order> orders = List.of(
                new Order("A", 5_000L),
                new Order("B", 8_000L)
        );

        // Chỉ định rõ type cho method reference.
        BiFunction<FeeSchedule, Order, Receipt> direct =
                CurryingWorkshopDemo::price;

        // Stage đầu nhận policy và trả callback dùng cho từng Order.
        Function<FeeSchedule, Function<Order, Receipt>> curried =
                curry(direct);

        Function<Order, Receipt> priceV1 =
                curried.apply(v1);

        Function<Order, Receipt> priceV2 =
                curried.apply(v2);

        // Dùng callback một tham số với Stream.map.
        List<Receipt> v1Receipts = orders.stream()
                .map(priceV1)
                .toList();

        check(v1Receipts.equals(List.of(
                new Receipt("A", 7_000L, "v1"),
                new Receipt("B", 10_000L, "v1")
        )), "Pipeline dùng đúng chính sách v1");

        // Hai callback riêng có policy riêng.
        Receipt firstV1 = priceV1.apply(orders.get(0));
        Receipt firstV2 = priceV2.apply(orders.get(0));

        check(firstV1.equals(
                new Receipt("A", 7_000L, "v1")
        ), "Giữ v1");

        check(firstV2.equals(
                new Receipt("A", 8_000L, "v2")
        ), "Giữ v2");

        // Round-trip trở về BiFunction.
        BiFunction<FeeSchedule, Order, Receipt> roundTrip =
                uncurry(curried);

        for (FeeSchedule fee : List.of(v1, v2)) {
            for (Order order : orders) {
                check(
                        direct.apply(fee, order).equals(
                                roundTrip.apply(fee, order)
                        ),
                        "Luật uncurry(curry(f)) theo giá trị"
                );
            }
        }

        // bindFirst có cùng ý nghĩa với curry(f).apply(a).
        Function<Order, Receipt> viaBind =
                bindFirst(direct, v1);

        check(viaBind.apply(orders.get(0)).equals(
                priceV1.apply(orders.get(0))
        ), "bindFirst tương đương trên input thử");

        System.out.println(
                "PASS: currying, uncurrying, partial application"
        );
        System.out.println(v1Receipts);
        // [Receipt[orderId=A, totalCents=7000, ruleRevision=v1],
        //  Receipt[orderId=B, totalCents=10000, ruleRevision=v1]]
    }
}
~~~

### Vì sao ví dụ này có ý nghĩa?

| Thành phần | Trách nhiệm | Thuộc tính quan trọng |
| --- | --- | --- |
| `FeeSchedule` | Chứa chính sách phí + revision | Value object bất biến sau validation |
| `Order` | Dữ liệu hóa đơn | Value object bất biến |
| `price(schedule,order)` | Quy tắc tính tiền | Thuần trên miền không tràn |
| `curry(direct)` | Đổi hình dạng giao diện | Không sửa quy tắc tính tiền |
| `curried.apply(v1)` | Tạo hàm chuyên biệt | Closure giữ v1 |
| `orders.stream().map(priceV1)` | Áp cùng quy tắc trên các đơn | Hợp thành với API một tham số |
| `uncurry(curried)` | Trả giao diện hai tham số | So kết quả chứ không so object identity |

`price` dùng `Math.addExact`: nếu tổng vượt miền `long` thì ném `ArithmeticException`. Đây là một tiền điều kiện/cách xử lý lỗi của nghiệp vụ cần được xác định, **không phải sai sót do currying**. Trong ứng dụng thanh toán thật có thể cần giá trị tiền tệ có kiểu, currency, phép làm tròn và chính sách số học thích hợp hơn.

### Tại sao không lưu global policy trong hàm price?

Nếu `price` tự đọc `Config.currentSchedule()`, cùng Order có thể cho kết quả khác theo thời gian. Khi nhận `FeeSchedule` tường minh, ta có thể tạo `priceV1` và `priceV2` để kiểm tra đúng phiên bản. Currying giúp **đóng gói một giá trị đầu vào** mà không biến nó thành biến toàn cục.

## 22. Test các luật curry/uncurry theo giá trị

Có hai luật chính:

\[
\operatorname{uncurry}(\operatorname{curry}(f))(a,b)
=f(a,b).
\]

Và với `g:A -> (B -> R)`:

\[
\operatorname{curry}(\operatorname{uncurry}(g))(a)(b)
=g(a)(b).
\]

Bởi vì Java lambda không có equality theo toán học, test phải **gọi cả hai phía trên dữ liệu kiểm thử**:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
        (a, b) -> Math.subtractExact(a, b);

Function<Integer, Function<Integer, Integer>> curried =
        a -> b -> Math.subtractExact(a, b);

for (int a = -20; a <= 20; a++) {
    for (int b = -20; b <= 20; b++) {
        int direct = subtract.apply(a, b);

        int roundTrip1 =
                CurryingWorkshopDemo
                        .uncurry(CurryingWorkshopDemo
                                .curry(subtract))
                        .apply(a, b);

        int roundTrip2 =
                CurryingWorkshopDemo
                        .curry(CurryingWorkshopDemo
                                .uncurry(curried))
                        .apply(a)
                        .apply(b);

        if (direct != roundTrip1 || direct != roundTrip2) {
            throw new AssertionError(
                    "Sai round-trip với a=" + a
                            + ", b=" + b
            );
        }
    }
}
~~~

Trong đoạn trên, `subtract` và `curried` có **cùng công thức** đã chọn; vì vậy có thể so trực tiếp cả ba giá trị. Nếu `g` là hàm khác, vế `curry(uncurry(g))` phải được so **với `g(a)(b)`**, không nhất thiết so với `subtract`.

Chạy nhiều mẫu hữu hạn giúp phát hiện bug, nhưng **không chứng minh mọi đầu vào**. Ở bài thực hành của module, có thể dùng jqwik để sinh `a`/`b` có miền ràng buộc, hoặc thiết kế generator cho các value object như `Order` và `FeeSchedule`.

## 23. Kiểm thử thứ tự bằng phép toán không giao hoán

Nếu chỉ kiểm tra phép cộng, việc đảo thứ tự a và b vẫn cho cùng kết quả. Cần test ít nhất một phép toán **không giao hoán**:

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> subtract =
        (left, right) -> left - right;

var curried = CurryingWorkshopDemo.curry(subtract);

int actual = curried.apply(10).apply(3);

if (actual != 7) {
    throw new AssertionError(
            "Thứ tự đối số của curry bị đảo"
    );
}
~~~

Tương tự, một phép ghép chuỗi `prefix+content` hoặc dựng path `host+"/"+resource` giúp phát hiện đảo đối số. Nên đặt tên stage rõ trong code review khi các tham số cùng kiểu.

## 24. Kiểm thử thời điểm thực thi và validation

Một test có thể kiểm tra rằng `BiFunction` gốc **chưa được gọi khi mới truyền tham số đầu**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiFunction;

AtomicInteger invoked = new AtomicInteger();

BiFunction<Integer, Integer, Integer> operation =
        (a, b) -> {
            invoked.incrementAndGet();
            return a + b;
        };

var curried = CurryingWorkshopDemo.curry(operation);

var waitingForB = curried.apply(10);

if (invoked.get() != 0) {
    throw new AssertionError(
            "Operation chạy trước khi nhận b");
}

int result = waitingForB.apply(5);

if (result != 15 || invoked.get() != 1) {
    throw new AssertionError(
            "Operation phải chạy đúng một lần");
}
~~~

**Đây là test về cách adapter sử dụng callback**, cố ý dùng `AtomicInteger` làm fixture quan sát. Nó không phải test tính thuần của hàm nghiệp vụ.

Nếu bản thân `curry` đã được thiết kế như một utility không có hiệu ứng, callback có side effect trong test giúp kiểm tra **thời điểm gọi**, chứ không biến side effect thành hợp đồng mặc định của mọi hàm curried.

## 25. Typed errors và Result: currying không tự xử lý thất bại

Một phép tính có thể nhận input không hợp lệ và trả một **lỗi như giá trị**:

~~~java
sealed interface Result<T>
        permits Ok, Err {}

record Ok<T>(T value)
        implements Result<T> {}

record Err<T>(String message)
        implements Result<T> {}
~~~

Ví dụ phép chia nguyên có kiểm tra zero:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Result<Integer>> divide =
        (numerator, denominator) -> {
            if (denominator == 0) {
                return new Err<>("Không chia cho 0");
            }
            return new Ok<>(numerator / denominator);
        };

Function<Integer, Function<Integer, Result<Integer>>> curried =
        CurryingWorkshopDemo.curry(divide);

var divideTen = curried.apply(10);

System.out.println(divideTen.apply(2)); // Ok[value=5]
System.out.println(divideTen.apply(0)); // Err[message=...]
~~~

Currying chỉ đổi kiểu từ `(A,B)->Result<R>` thành `A->(B->Result<R>)`. Nó **không biến Result thành một phép tính khác**, không tự tích lũy lỗi và không thay thế `flatMap` khi cần ghép các bước có thể thất bại.

Với nghiệp vụ thực tế, nên dùng error code/field/source có kiểu thay cho message chung nếu người dùng hoặc vận hành cần xác định nguyên nhân. Khi phép tính gồm nhiều bước phụ thuộc, hãy xử lý `Result` bằng logic thích hợp; đừng `get` nhánh thành công một cách mù quáng.

## 26. Null, generic và exception cần hợp đồng riêng

`Function<A,B>` và `BiFunction<A,B,R>` **không tự bảo đảm các tham số khác null**. Với:

~~~java
Function<String, Function<String, String>> combine =
        prefix -> content -> prefix + content;
~~~

Java string concatenation có thể biến `null` thành chuỗi `"null"`, điều này thường không phải hợp đồng mong muốn. Tốt hơn là **validate tại ranh giới phù hợp**:

~~~java
import java.util.Objects;
import java.util.function.Function;

Function<String, Function<String, String>> safePrefix =
        prefix -> {
            Objects.requireNonNull(prefix, "prefix");

            return content -> {
                Objects.requireNonNull(content, "content");
                return prefix + content;
            };
        };
~~~

`safePrefix.apply(null)` thất bại ngay khi cấu hình; `safePrefix.apply("A").apply(null)` thất bại khi xử lý content.

### Checked exceptions

`Function.apply` và `BiFunction.apply` không khai báo checked exceptions, vì vậy lambda được dùng trực tiếp phải xử lý checked exception theo giao diện hoặc chuyển thành Result/exception phù hợp:

~~~java
// Không hợp lệ nếu readFile throws IOException mà không bắt:
// Function<Path, String> read = Files::readString;
~~~

Không nên mặc định `curry` giải quyết hạn chế chữ ký SAM. Nếu cần hợp thành phép đọc file, hãy dùng adapter `ThrowingFunction`/`Result` với hợp đồng rõ hoặc giữ I/O ở outer shell.

### Type inference và primitive

Với method reference có generic phức tạp, compiler có thể cần **target type**:

~~~java
BiFunction<Integer, Integer, Integer> add =
        Math::addExact;

Function<Integer, Function<Integer, Integer>> curried =
        CurryingWorkshopDemo.curry(add);
~~~

`Function<Integer,...>` dùng boxed `Integer`, có thể phát sinh boxing/unboxing. Khi throughput rất cao và số nguyên primitive là dữ liệu chính, các interface chuyên biệt như `IntBinaryOperator` và `IntUnaryOperator` có thể phù hợp hơn, dù Java không có sẵn currying primitive tích hợp.

## 27. Currying cho BiPredicate: cấu hình bộ lọc

Không phải mọi hàm nhiều đầu vào đều trả một object tính toán. `BiPredicate<A,B>` là một hàm hai tham số trả `boolean`, phù hợp với một quy tắc được tham số hóa:

~~~java
import java.util.Objects;
import java.util.function.BiPredicate;
import java.util.function.Function;
import java.util.function.Predicate;

static <A, B> Function<A, Predicate<B>> curryPredicate(
        BiPredicate<? super A, ? super B> rule
) {
    Objects.requireNonNull(rule, "rule");
    return a -> b -> rule.test(a, b);
}
~~~

Ứng dụng:

~~~java
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Predicate;

record Limit(long minimumCents) {}
record Invoice(String id, long totalCents) {}

BiPredicate<Limit, Invoice> eligible =
        (limit, invoice) ->
                invoice.totalCents() >= limit.minimumCents();

Predicate<Invoice> selected =
        curryPredicate(eligible)
                .apply(new Limit(10_000L));

List<Invoice> result = List.of(
        new Invoice("A", 5_000L),
        new Invoice("B", 12_000L),
        new Invoice("C", 20_000L)
).stream()
        .filter(selected)
        .toList();

System.out.println(result);
// [Invoice[id=B, totalCents=12000],
//  Invoice[id=C, totalCents=20000]]
~~~

Ở đây `BiPredicate<Limit,Invoice>` biểu diễn **quy tắc tổng quát**, trong khi `Predicate<Invoice>` là **quy tắc đã cấu hình**. Nếu limit là một record bất biến, callback có thể giữ nó an toàn theo giá trị.

### Không cần curry mọi BiPredicate trong hệ thống

Nếu một rule chỉ được gọi một lần, `invoice -> eligible.test(limit,invoice)` có thể dễ hiểu hơn. Currying đặc biệt có ích khi các bộ lọc được **cấu hình lặp lại, hợp thành hoặc truyền qua nhiều tầng API**.

## 28. Primitive specialization để giảm boxing

`Function<Integer,Function<Integer,Integer>>` đại diện `int` bằng `Integer`. Trong đường nóng xử lý rất nhiều phép tính, boxing/unboxing có thể tạo overhead. Java cung cấp các functional interface cho primitive:

~~~java
import java.util.Objects;
import java.util.function.IntBinaryOperator;
import java.util.function.IntFunction;
import java.util.function.IntUnaryOperator;

static IntFunction<IntUnaryOperator> curryInt(
        IntBinaryOperator operation
) {
    Objects.requireNonNull(operation, "operation");

    return a -> b -> operation.applyAsInt(a, b);
}
~~~

~~~java
IntBinaryOperator subtract =
        Math::subtractExact;

IntFunction<IntUnaryOperator> curried =
        curryInt(subtract);

IntUnaryOperator subtractFromTen =
        curried.apply(10);

System.out.println(
        subtractFromTen.applyAsInt(3)
); // 7
~~~

Đây vẫn là currying theo cùng ý nghĩa:

~~~text
(int, int) -> int
     |
     v
int -> (int -> int)
~~~

**Không kết luận primitive specialization luôn nhanh hơn** trong mọi workload. JIT có thể inline hoặc loại bỏ allocation của một số lambda, còn bottleneck thực tế có thể nằm ở I/O, parsing, GC hoặc cấu trúc dữ liệu. Khi hiệu năng là yêu cầu, đo bằng công cụ benchmark phù hợp (chẳng hạn JMH) và dữ liệu đại diện, sau khi đã xác nhận logic đúng.

## 29. Currying với Option/Result và hợp thành có ngữ cảnh

Một hàm trả `Optional<R>` vẫn có thể được curry:

~~~java
import java.util.Optional;
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, Optional<String>> lookup =
        (namespace, key) -> {
            if (namespace.isBlank() || key.isBlank()) {
                return Optional.empty();
            }
            return Optional.of(namespace + ":" + key);
        };

Function<String, Function<String, Optional<String>>> curried =
        curry(lookup);

Function<String, Optional<String>> withinOrders =
        curried.apply("orders");

System.out.println(withinOrders.apply("A-12"));
// Optional[orders:A-12]
~~~

Ở đây `Optional` mô tả **kết quả có thể vắng mặt**, còn currying mô tả **cách cấp đầu vào theo stage**. Hai đặc tính độc lập.

Nếu kết quả còn có thể bị lỗi cần nêu nguyên nhân, `Result<T,E>` phù hợp hơn `Optional.empty()`. Tương tự, với `CompletableFuture<R>`, một hàm curried có thể trả Future ở stage cuối; nó **không tự thay thế `thenCompose` hoặc quy tắc xử lý completion**.

Trong các phép hợp thành có ngữ cảnh (Functor, Applicative, Monad), điều đáng chú ý là một **hàm đã curry** có thể được dùng như **giá trị Function bên trong một ngữ cảnh**. Nhưng để kết hợp các đối số cũng được bọc trong ngữ cảnh, vẫn cần những toán tử của chính ngữ cảnh, không chỉ gọi `apply` bằng tay.

## 30. Memoization ở stage đầu: lợi ích và rủi ro

Một mong muốn tự nhiên là cache inner function để khỏi phải tạo lại:

~~~text
curry(f)(policy1) -> Function<Order,Receipt>
curry(f)(policy1) -> reuse old Function<Order,Receipt> ?
~~~

Nếu `policy1` là value object bất biến và `f` thuần, việc cache một hàm chuyên biệt theo policy có thể hợp lý. Nhưng cần phân biệt:

1. **Cache closure**: lưu đối tượng `Order -> Receipt` đã bind policy.
2. **Cache kết quả**: lưu `Receipt` theo cả policy và Order.

Hai loại cache có **khóa và semantics khác nhau**.

Ví dụ nếu cache kết quả chỉ theo `orderId` mà bỏ `policyRevision` hoặc các thuộc tính có ảnh hưởng, một chính sách mới có thể dùng nhầm kết quả cũ. Nếu cache callback theo một **mutable policy object**, callback có thể quan sát state thay đổi, khiến cache không phản ánh đúng tên “fixed policy”.

### Không vô tình giữ object lớn sống mãi

Một closure giữ policy object, và policy có thể tham chiếu tới một dữ liệu lớn hơn cần thiết. Khi đưa closure vào global cache, đường tham chiếu này có thể kéo dài lifetime. Có thể:

- Dùng `FeeSchedule` snapshot nhỏ thay vì cả repository/service.
- Giới hạn kích thước, thời gian sống và chính sách eviction của cache.
- Không capture request có token hoặc thông tin nhạy cảm nếu chỉ cần một mã version.
- Không giả định “callback không được gọi” đồng nghĩa object capture được GC.

**Currying tạo khả năng giữ inner function**, không tự thực hiện memoization, không tự quản lý memory hay tự tạo cache hợp lệ.

## 31. Đánh đổi thiết kế: khi nào currying giúp mã dễ đọc?

| Tình huống | Currying thường hữu ích | Khi nên cân nhắc cách khác |
| --- | --- | --- |
| Xử lý nhiều bản ghi theo cùng config | Bind config rồi truyền `Function<Item,R>` | Chỉ một lời gọi, lambda trực tiếp rõ hơn |
| Tạo bộ lọc từ policy | `Policy -> Predicate<Item>` | Policy nhiều biến thể nên thành class |
| Tạo formatter | Bind locale/template rồi map dữ liệu | Formatting có I/O/state ẩn cần tách |
| Hàm 2–3 tham số | Type signature còn đọc được | Generic lồng 5–7 tầng khó theo dõi |
| Cần reuse callback | Lưu hàm đã bind | Callback capture tài nguyên sống/lớn |
| Viết API thư viện hàm | Cho phép gọi từng stage | API public OOP có caller quen `BiFunction` |
| Cấu hình cần validate sớm | Validate stage đầu | Không rõ thời điểm báo lỗi giữa các stage |
| Tối ưu hot path | Có thể chọn primitive interface | Không benchmark, boxing/closure khó đoán |

Một lựa chọn khác: dùng một record cấu hình và một method rõ tên:

~~~java
record FormatOptions(
        String prefix,
        String suffix
) {}

static String format(
        FormatOptions options,
        String value
) {
    return options.prefix() + value + options.suffix();
}
~~~

Sau đó nếu cần callback:

~~~java
FormatOptions options =
        new FormatOptions("[", "]");

Function<String, String> bracketed =
        value -> format(options, value);
~~~

**Giá trị của currying nằm ở cách hợp thành và truyền hành vi**, không phải bắt mọi phương thức biến thành chuỗi `apply` dài.

## 32. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Currying là hợp thành f và g.” | Currying đổi hình dạng hàm; composition nối đầu ra và đầu vào. |
| “Curry tức là đã cung cấp trước một đối số.” | Curry tạo hàm theo stage; partial application mới thực sự cố định đối số. |
| “`Function<Pair<A,B>,R>` giống hệt dạng curried.” | Cùng mang thông tin đầu vào nhưng khác kiểu và cách gọi. |
| “Hàm curried chỉ có một đầu vào cho toàn bộ phép tính.” | Mỗi stage nhận một, nhưng toàn bộ chuỗi vẫn cần đủ đầu vào. |
| “`BiFunction.apply(a)` trả Function.” | `BiFunction.apply` yêu cầu cả a và b. |
| “Curry đổi thứ tự đối số tùy ý.” | Adapter chuẩn giữ thứ tự a rồi b; đổi thứ tự là phép khác. |
| “Curry làm f thuần.” | Side effects, state, I/O của f vẫn tồn tại khi f được gọi. |
| “Curry tự làm Java lazy.” | Java vẫn đánh giá biểu thức đối số trước lời gọi apply. |
| “Stage đầu luôn thực hiện validation của f.” | Utility curry đơn giản chỉ bọc f; validation của f chạy ở stage cuối. |
| “Capture object nghĩa copy sâu.” | Closure có thể giữ cùng reference mutable. |
| “Hai lambda bằng nhau nếu trả kết quả giống trong một test.” | Không có general value equality cho function object Java. |
| “`uncurry(curry(f)) == f` phải đúng bằng `==`.” | Luật là tương đương theo kết quả, không theo identity. |
| “Curry giúp tự xử lý checked exceptions.” | Chữ ký `Function`/`BiFunction` vẫn không khai checked exception. |
| “Currying là memoization.” | Không; việc giữ callback không tự cache kết quả. |
| “Biểu thức `andThen` trên outer Function cho kết quả cuối.” | Outer Function trả một Function; `andThen` hoạt động trên stage đó. |
| “Curry mọi hàm sẽ làm code FP hơn.” | Có thể làm API khó đọc nếu thiếu mục tiêu hợp thành cụ thể. |
| “Primitive Function boxing không bao giờ đáng kể.” | Cần đo theo workload, có thể chọn interface primitive. |
| “Partial application với policy mutable luôn cố định policy.” | Nó cố định reference; dữ liệu mutable vẫn có thể đổi. |
| “Test cộng đúng là đủ cho thứ tự.” | Dùng phép không giao hoán để bắt lỗi đảo a/b. |
| “Curry là điểm kết thúc xử lý lỗi/async.” | Result, Optional và Future còn có hợp đồng riêng. |

## 33. Checklist khi thiết kế API có currying

1. **Hàm gốc nhận những đầu vào nào?** Thứ tự và ý nghĩa của mỗi tham số có rõ không?
2. **Có mục tiêu tạo callback một tham số không?** Nếu không, curry có thể không cần.
3. **Đối số nào ổn định để bind trước?** Policy, locale, đơn vị hoặc config?
4. **Đối số nào đến sau trong một pipeline?** Order, item, event hay request?
5. **Các stage có kiểu dễ đọc không?** Dùng alias/record/interface khi generic quá sâu.
6. **Có cần uncurry ở ranh giới cũ không?** Adapter nên giữ nguyên thứ tự đối số.
7. **Tính thuần của hàm gốc ra sao?** Gọi I/O, clock, random, mutate state?
8. **Closure giữ object mutable hay `this` lớn không?** Có cần snapshot?
9. **Validation nên xảy ra khi nào?** Cấu hình ở stage đầu, dữ liệu ở stage sau?
10. **Có checked exception và Result không?** Currying không tự giải quyết lỗi.
11. **Có lazy/async không?** Callback có thể được gọi rất lâu sau khi tạo.
12. **Có cần đồng bộ/transaction không?** Policy live và state thay đổi giữa stage?
13. **Có cần kiểm thử luật round-trip không?** So kết quả trên miền đại diện.
14. **Có test thứ tự với phép không giao hoán không?** Tránh chỉ cộng hai số.
15. **Hiệu năng có vấn đề thực không?** Benchmark trước khi tối ưu allocation/boxing.
16. **Có cần cache callback không?** Xác định key, vòng đời và memory retention.
17. **Người dùng API có hiểu stage nào được trả về không?** Ví dụ và tên method cần rõ.
18. **Một giải pháp đơn giản hơn có sẵn không?** Lambda trực tiếp hoặc record config đôi khi tốt hơn.

## 34. Bài tập vận dụng

**Bài 1 — đọc kiểu.** Giải thích bằng lời kiểu `Function<String,Function<Integer,Boolean>>`. Sau lần `apply("A")`, kết quả có kiểu gì?

**Bài 2 — viết curry.** Chuyển `BiFunction<Integer,Integer,Integer>` của phép cộng thành dạng curried bằng lambda và bằng utility `curry`.

**Bài 3 — áp dụng từng phần.** Từ hàm `add(a,b)`, tạo `addSeven` chỉ nhận b. Phân biệt thao tác curry và partial application.

**Bài 4 — thứ tự.** Curry `subtract(a,b)=a-b` rồi tính `subtract(10)(3)` và `subtract(3)(10)`. Vì sao phép cộng không đủ kiểm tra thứ tự?

**Bài 5 — uncurry.** Viết hàm chuyển `Function<A,Function<B,R>>` về `BiFunction<A,B,R>`; giải thích lời gọi xảy ra tại đâu.

**Bài 6 — luật round-trip.** Với `f(a,b)=a*10+b`, kiểm tra `uncurry(curry(f))(a,b)==f(a,b)` trên các cặp số đại diện.

**Bài 7 — curried round-trip.** Cho `g(a)(b)=a-b`, kiểm tra `curry(uncurry(g))(a)(b)==g(a)(b)`.

**Bài 8 — ba đầu vào.** Viết `TriFunction<String,String,String,String>` dựng đường dẫn và curry thành ba `Function` lồng nhau.

**Bài 9 — chức năng bindSecond.** Tạo `subtractTen(a)=a-10` bằng cách cố định đối số thứ hai. Vì sao nó khác `subtractFromTen(b)=10-b`?

**Bài 10 — hợp thành.** Từ hàm curried cộng phí, lấy callback `amount -> amount+fee` rồi `andThen` với hàm định dạng chuỗi.

**Bài 11 — Stream.** Tính số tiền sau phí cho danh sách Order bằng `Stream.map`. Dùng một `FeeSchedule` bất biến cho cả danh sách.

**Bài 12 — Predicate.** Chuyển `BiPredicate<Limit,Invoice>` thành `Limit -> Predicate<Invoice>` và dùng để lọc danh sách.

**Bài 13 — closure mutable.** Curry một hàm `List<String>,String -> boolean`, sau đó thêm phần tử vào List nguồn. Giải thích hành vi và cách chụp snapshot.

**Bài 14 — eager vs deferred.** Tạo `add.apply(expensiveInput())`. Hàm `expensiveInput()` được gọi trước hay sau `apply(b)`? Sửa thành dùng Supplier nếu muốn trì hoãn.

**Bài 15 — validation.** Viết `divideBy(numerator)` sao cho có thể kiểm tra numerator không âm ở stage đầu, denominator khác 0 ở stage cuối.

**Bài 16 — side effect.** `BiFunction` tăng một `AtomicInteger` khi gọi. Sau `var stage = curry(f).apply(a)`, counter đã tăng chưa? Sau `stage.apply(b)` thì sao?

**Bài 17 — Result.** Curry `divide(numerator,denominator) -> Result<Integer>`, với lỗi chia cho 0. Vì sao curry không tự loại nhánh lỗi?

**Bài 18 — checked exception.** Vì sao không thể gán trực tiếp `Files::readString` cho `Function<Path,String>` nếu chưa xử lý checked IOException? Currying có thay chữ ký SAM không?

**Bài 19 — performance.** So sánh `Function<Integer,Function<Integer,Integer>>` với `IntFunction<IntUnaryOperator>`. Khi nào nên cân nhắc primitive specialization?

**Bài 20 — thiết kế API.** Một hệ thống có `PricePolicy` gồm 8 trường và xử lý rất nhiều Order. Chọn giữa chuỗi tám `apply`, record policy + `BiFunction` được curry một lần, hoặc method thường. Nêu đánh đổi.

**Bài 21 — callback chạy muộn.** Một policy mutable được đọc ở stage cuối sau khi scheduler trì hoãn 1 giờ. Vì sao kết quả có thể khác ý định “chính sách lúc tạo job”? Đề xuất snapshot/version.

**Bài 22 — regression.** Viết kiểm thử phân biệt `curry(subtract)(10)(3)=7` và một adapter sai hoán đổi thứ tự thành -7; kiểm tra cả `curry/uncurry` theo giá trị.

### Gợi ý đối chiếu

1. Nhận String, trả một Function nhận Integer và trả Boolean.
2. `a -> b -> a+b` hoặc `curry((a,b)->a+b)` với target type rõ.
3. `Function<Integer,Integer> addSeven = curry(add).apply(7)`; bước curry tạo dạng chuỗi, bước apply cố định a.
4. 7 và -7; cộng có tính giao hoán nên dễ che lỗi.
5. `(a,b)->g.apply(a).apply(b)`; g stage đầu chạy trong mỗi lời gọi BiFunction.
6. So kết quả trên mọi cặp đã chọn, không so identity của lambda.
7. So `g.apply(a).apply(b)` với adapter hai chiều trên các mẫu.
8. `a -> b -> c -> a+"/"+b+"/"+c`, mỗi stage giữ giá trị trước.
9. `a -> subtract.apply(a,10)` khác `b -> subtract.apply(10,b)`.
10. Sau khi bind fee, `.andThen(value -> value+" cents")`.
11. `Function<Order,Long> fn=curry(total).apply(schedule)` rồi `orders.stream().map(fn)`.
12. `a -> b -> rule.test(a,b)`, cấp Limit một lần rồi `filter`.
13. Capture tham chiếu List, không snapshot; `List.copyOf` tại stage đầu để giữ cấu trúc.
14. `expensiveInput()` chạy trước `apply(a)`; Supplier trì hoãn đến lúc `get()`.
15. Check numerator ở stage đầu, denominator ở stage cuối, trả Result/error có kiểu hoặc ném theo hợp đồng.
16. Counter chưa tăng sau stage đầu của adapter chuẩn, tăng khi gọi stage cuối.
17. Kết quả cuối vẫn có cả Ok/Err; xử lý Result riêng.
18. `Function.apply` không khai checked IOException; cần adapter/error model.
19. Primitive tránh một số boxing, nhưng cần benchmark thay vì đoán.
20. Record policy giúp giữ invariant/đặt tên; curry hai tham số để map khi hữu ích, không cần tám tầng.
21. Snapshot bất biến + revision và xác định retry/commit semantics.
22. Dùng phép không giao hoán, so các giá trị tương ứng và giữ regression cố định.

## 35. Tổng kết: Currying thay hình dạng hàm để dễ hợp thành

~~~text
Hàm gốc hai đầu vào:
      f : (A, B) -> R
             |
             | curry
             v
      A -> (B -> R)
          |
  cung cấp a / bind
          |
          v
        B -> R
          |
  composition / map / filter...
          |
          v
        R (khi có b)
~~~

Currying chuyển một hàm nhiều đầu vào thành **chuỗi hàm một đầu vào**, từ đó có thể **cung cấp cấu hình trước** và mang hàm còn lại tới nơi chỉ nhận callback một tham số. Phép ngược `uncurry` giúp nối với API quen dùng `BiFunction`. Trong mô hình hàm thuần toàn phần, hai dạng tương đương theo **hành vi**, không nhất thiết có cùng identity object trong Java.

**Ghi nhớ:** Currying **khác partial application** (cố định đối số) và **khác composition** (ghép kết quả hàm này vào hàm khác), dù cả ba phối hợp rất tự nhiên. Closure giữ các đối số đã nhận, nhưng không tự copy sâu mutable object. Java vẫn đánh giá biểu thức đối số trước lời gọi, exception/side effect có thể xuất hiện ở những stage khác nhau và việc biến đổi kiểu hàm không tự làm phép tính thuần. Hãy chọn thứ tự tham số dựa vào **cái gì ổn định và cái gì đến sau**, kiểm thử các luật bằng **giá trị kết quả**, và tránh làm mã khó đọc chỉ để biến mọi lời gọi thành chuỗi `apply`.







