# Áp dụng một phần (partial application) và khác biệt với currying

Giả sử ứng dụng cần đánh giá kết quả bài làm với ba thông tin: **chính sách của một lớp học**, **điểm cộng** và **bài làm cụ thể**. Nếu mọi bài làm trong cùng một đợt sử dụng chung chính sách và điểm cộng, việc truyền lại hai tham số đó cho từng lời gọi sẽ lặp lại nhiều lần. Ta có thể **cố định trước một số tham số**, tạo ra một hàm chỉ còn cần nhận bài làm:

```java
import java.util.function.IntUnaryOperator;

static int addExact(int value, int bonus) {
    return Math.addExact(value, bonus);
}

// Áp dụng một phần: cố định bonus = 5.
static IntUnaryOperator addFive() {
    return value -> addExact(value, 5);
}

IntUnaryOperator configured = addFive();
System.out.println(configured.applyAsInt(70)); // 75
System.out.println(configured.applyAsInt(90)); // 95
```

Đây là **partial application** (*áp dụng một phần*): ta cung cấp trước một hay nhiều đối số của phép tính, rồi thu được hành vi còn chờ những đối số chưa được cung cấp.

Một khái niệm liên quan nhưng **không đồng nghĩa** là **currying** (*curry hóa*): chuyển một hàm nhiều tham số thành **chuỗi các hàm mỗi hàm nhận một tham số**. Ví dụ:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    bonus -> value -> Math.addExact(value, bonus);

int total = curriedAdd.apply(5).apply(70);
System.out.println(total); // 75
```

Cả hai ví dụ đều có thể tạo hàm cộng 5, nhưng tư duy và chữ ký kiểu khác nhau. **Partial application là thao tác cố định đối số; currying là phép chuyển đổi hình dạng của một hàm.** Người học cần nắm thật rõ sự khác nhau này để áp dụng hợp thành hàm một cách đúng đắn, thay vì gọi mọi lambda trả lambda là currying hoặc nhầm mọi function factory với partial application.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Chúng ta sử dụng Java 17+ làm ngôn ngữ minh họa, từ định nghĩa mô hình, closure và thứ tự gọi cho đến bài lab, kiểm thử, ranh giới tác dụng phụ và đánh đổi kiến trúc. Các ý tưởng cũng áp dụng cho JavaScript, Python, Haskell, Scala hoặc những ngôn ngữ có hàm như giá trị, dù API và cách biểu diễn kiểu khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt rõ **hàm nhiều tham số**, **hàm bậc cao**, **closure**, **partial application** và **currying**.
2. Diễn tả sự khác nhau bằng kiểu hàm: `(A,B) → C` so với `A → (B → C)`.
3. Cố định trước **tham số thứ nhất, thứ hai hoặc nhiều tham số** mà không nhất thiết curry hóa toàn bộ hàm.
4. Curry và uncurry `BiFunction<A,B,R>` bằng các hàm generic trong Java.
5. Tạo phiên bản curry ba tham số mà không nhầm với một hàm trả value thông thường.
6. Phân biệt **lúc tạo hàm** với **lúc áp dụng các đối số còn lại**.
7. Giải thích tại sao Java đánh giá đối số method **trước khi gọi method**, kể cả khi kết quả cuối là một lambda.
8. Nhận diện giá trị được capture trong closure và phân biệt **effectively final binding** với **bất biến sâu**.
9. Dùng `Function`, `BiFunction`, `IntUnaryOperator`, `Predicate` và `Comparator` để ghép các quy tắc đã cấu hình.
10. Kiểm tra thứ tự `compose`/`andThen` và điều kiện hợp thành ở từng tầng của hàm curried.
11. Phát hiện side effect/exception khi tạo cấu hình, khi nhận đối số tiếp theo hoặc khi tính toán cuối.
12. Nắm các giới hạn khi dùng partial application/currying với null, overload, generic inference và primitive boxing.
13. Viết chương trình Java 17 hoàn chỉnh cho nhiều lớp học, có kết quả tương đương qua ba hình thức gọi.
14. Xây JUnit 5 test cho hành vi theo giá trị, các luật curry/uncurry và việc giữ nguyên đối tượng đầu vào.
15. Đánh giá readability, allocation, lifecycle, thread safety và lựa chọn giữa lambda, class chiến lược hay method trực tiếp.

## 2. Phân biệt ba khái niệm trong một ví dụ

Xét phép cộng hai số nguyên:

```java
static int add(int a, int b) {
    return Math.addExact(a, b);
}
```

Ta có ba cách sử dụng:

| Cách | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Gọi trực tiếp** | Cung cấp đủ tham số và nhận kết quả | `add(2, 3)` → `5` |
| **Partial application** | Cố định `a=2`, còn chờ `b` | `addTwo(3)` → `5` |
| **Currying** | Chuyển cách biểu diễn thành hàm nhận `a` rồi trả hàm nhận `b` | `curriedAdd(2)(3)` → `5` |

Trong Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

BiFunction<Integer, Integer, Integer> direct =
    Math::addExact;

// Partial application: cố định tham số thứ nhất.
IntUnaryOperator addTwo =
    b -> Math.addExact(2, b);

// Currying: tạo toàn bộ biểu diễn hai tầng.
Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.addExact(a, b);

System.out.println(direct.apply(2, 3));   // 5
System.out.println(addTwo.applyAsInt(3));  // 5
System.out.println(curried.apply(2).apply(3)); // 5
```

**Nhận xét:** kết quả cuối giống nhau **không có nghĩa cấu trúc hàm hoặc API là như nhau**.

## 3. Định nghĩa toán học của partial application

Cho:

\[
f : A\times B\rightarrow C.
\]

Khi cố định giá trị \(a_0\in A\), ta có hàm mới:

\[
g : B\rightarrow C,\qquad g(b)=f(a_0,b).
\]

`g` là kết quả của **áp dụng một phần** với đối số `a_0`.

Với ba đối số:

\[
f:A\times B\times C\rightarrow D,
\]

ta có thể cố định bất kỳ tập đối số được phép nào. Chẳng hạn:

\[
g(b,c)=f(a_0,b,c)
\]

hoặc:

\[
h(a,c)=f(a,b_0,c).
\]

Số tham số chưa được cố định có thể là một, hai hoặc nhiều hơn. Nếu cố định hết, ta thu được giá trị kết quả hoặc một hàm không đối số, tùy thiết kế API; thông thường khái niệm partial application được dùng cho trường hợp vẫn còn đối số cần cung cấp.

### Điều quan trọng

Partial application là **hành động gắn giá trị vào vị trí tham số** để nhận phép tính mới. Nó **không yêu cầu** ban đầu hàm đã có hình dạng curried, và **không buộc** cố định tham số từ trái sang phải.

## 4. Định nghĩa toán học của currying

Với một hàm hai đối số:

\[
f:A\times B\rightarrow C,
\]

phép **curry hóa** xây dựng hàm:

\[
curry(f):A\rightarrow(B\rightarrow C).
\]

Đầu tiên truyền `a`, ta nhận một hàm `B → C`; sau đó truyền `b`, nhận kết quả cuối:

\[
curry(f)(a)(b)=f(a,b).
\]

Với ba đối số:

\[
f:A\times B\times C\rightarrow D
\]

được biểu diễn thành:

\[
curry_3(f):A\rightarrow(B\rightarrow(C\rightarrow D)).
\]

Đây là sự **chuyển đổi cấu trúc kiểu hàm** từ nhiều đối số thành chuỗi unary function.

### Không cần áp dụng ngay đối số nào

Ta có thể định nghĩa `curried` và truyền chính nó cho một thành phần khác mà **chưa cố định bất kỳ giá trị** nào:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.multiplyExact(a, b);

// Vẫn có thể giữ nguyên curried và truyền nó như dữ liệu hành vi.
var multiplyByFour = curried.apply(4);
```

Bước `curried.apply(4)` là **áp dụng một đối số vào hàm đã curry hóa**. Việc tạo giá trị `curried` trước đó chính là **biểu diễn currying**.

## 5. Điểm khác biệt cốt lõi

| Câu hỏi | Partial application | Currying |
| --- | --- | --- |
| Tác động chính là gì? | **Cố định giá trị** của một số đối số | **Đổi hình dạng** hàm nhiều đối số |
| Đầu vào của thao tác | Hàm ban đầu + giá trị được cố định | Hàm ban đầu |
| Kết quả | Hàm nhận những đối số còn thiếu | Chuỗi hàm nhận một đối số tại mỗi tầng |
| Bắt buộc cố định giá trị khi tạo? | Có, ít nhất một đối số theo mục đích sử dụng | Không |
| Có thể cố định tham số giữa/cuối? | Có | Thường ứng dụng trực tiếp theo thứ tự các tầng |
| Có bắt buộc tạo đầy đủ chuỗi unary? | Không | Có, đó là ý nghĩa phép chuyển đổi |
| Có dùng closure? | Thường có | Thường có trong biểu diễn Java |
| Có tự bảo đảm thuần? | Không | Không |
| Có thể kết hợp cả hai? | Có | Có |

**Một câu dễ nhớ:** *Currying đổi chữ ký; partial application điền một phần đối số.* Hai kỹ thuật thường đi cùng nhau, nhưng không thay thế định nghĩa của nhau.

## 6. Vẽ mối quan hệ giữa hai kỹ thuật

```mermaid
flowchart TD
  A["f: (A, B) → C"] -->|Curry hóa| B["A → (B → C)"]
  A -->|Cố định A = a0| D["B → C"]
  B -->|Áp dụng một phần với a0| D
  B -->|Áp dụng tiếp b0| E["C"]
  D -->|Truyền b0| E
```

Có **hai đường** tới hàm `B → C`:

1. Trực tiếp bind tham số `A` của một hàm hai tham số.
2. Curry hàm thành `A → (B → C)` rồi gọi tầng đầu với `a0`.

Trong các điều kiện thích hợp (đầu vào hợp lệ, callback thuần và xử lý lỗi tương đương), hai hàm kết quả **tương đương theo giá trị** cho mọi `b`. Java không cam kết chúng là cùng object hay có cùng tên kiểu runtime.

## 7. Áp dụng một phần tham số đầu tiên với `BiFunction`

Một helper generic làm rõ vị trí đối số bị cố định:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A first) {
    Objects.requireNonNull(function, "function");
    return second -> function.apply(first, second);
}
```

Sử dụng:

```java
BiFunction<String, String, String> decorate =
    (prefix, message) -> prefix + message;

Function<String, String> warn =
    bindFirst(decorate, "[WARN] ");

System.out.println(warn.apply("Disk nearly full"));
// [WARN] Disk nearly full
```

**Điểm đáng nhớ:**

- `decorate` nhận **hai** đối số khi gọi `apply`.
- `bindFirst` nhận **hàm** và **giá trị cố định** rồi trả một hàm mới.
- `warn` chỉ còn yêu cầu `message`.
- `bindFirst` không thay đổi định nghĩa hay kiểu của `decorate`; nó **tạo một phiên bản hành vi mới**.

### Thời điểm thực thi

`bindFirst` trả lambda. Phần `prefix + message` trong thân `decorate` chỉ được thực thi khi gọi `warn.apply("...")`, trừ khi factory được triển khai theo cách đánh giá trước — vì vậy cần đọc implementation, không chỉ đọc tên helper.

## 8. Áp dụng một phần tham số thứ hai

Không phải lúc nào ta cũng muốn cố định tham số đầu tiên. Với phép trừ:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> subtract =
    Math::subtractExact;
```

Có hai hành vi hoàn toàn khác:

- Cố định số **bị trừ** thành 10: `10 - x`.
- Cố định số **trừ** thành 10: `x - 10`.

Helper:

```java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B second) {
    java.util.Objects.requireNonNull(function, "function");
    return first -> function.apply(first, second);
}
```

Dùng:

```java
Function<Integer, Integer> tenMinus =
    bindFirst(subtract, 10);

Function<Integer, Integer> minusTen =
    bindSecond(subtract, 10);

System.out.println(tenMinus.apply(3)); // 7
System.out.println(minusTen.apply(3)); // -7
```

**Không nhầm tham số thứ nhất với tham số thứ hai.** Với phép toán không giao hoán như trừ, chia, nối chuỗi, xây truy vấn hoặc kiểm tra ngưỡng, cố định sai vị trí sẽ thay đổi ý nghĩa nghiệp vụ.

## 9. Currying `BiFunction` bằng một helper tổng quát

Một phép chuyển đổi tổng quát:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R>
        Function<A, Function<B, R>> curry(
                BiFunction<A, B, R> function) {
    Objects.requireNonNull(function, "function");
    return first -> second ->
        function.apply(first, second);
}
```

Sử dụng:

```java
BiFunction<Integer, Integer, Integer> multiply =
    Math::multiplyExact;

Function<Integer, Function<Integer, Integer>>
    curriedMultiply = curry(multiply);

int result = curriedMultiply.apply(4).apply(5);

System.out.println(result); // 20
```

`curry(multiply)` **chưa cố định số 4 hoặc 5**. Nó tạo ra một phép tính có cấu trúc hai tầng. Khi gọi `apply(4)`, tầng đầu tạo ra hàm nhân 4; khi gọi `apply(5)`, tầng tiếp theo tính kết quả cuối.

### Chữ ký nói lên điều gì?

```java
Function<Integer, Function<Integer, Integer>>
```

đọc từ trái sang phải:

> Nhận Integer, trả một Function nhận Integer, trả Integer.

Đây là biểu diễn gần với ký pháp \(Integer \rightarrow (Integer \rightarrow Integer)\), không phải “Function nhận cùng lúc hai Integer”.

## 10. Uncurrying: chuyển lại về hàm nhiều đối số

Có thể chuyển hàm đã curry hóa về `BiFunction`:

```java
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> BiFunction<A, B, R> uncurry(
        Function<A, Function<B, R>> curried) {
    Objects.requireNonNull(curried, "curried");
    return (first, second) ->
        curried.apply(first).apply(second);
}
```

Ví dụ:

```java
Function<Integer, Function<Integer, Integer>> add =
    a -> b -> Math.addExact(a, b);

BiFunction<Integer, Integer, Integer> binary =
    uncurry(add);

System.out.println(binary.apply(10, 20)); // 30
```

### Luật tương đương theo giá trị

Với mọi `a,b` hợp lệ và hàm thuần `f`:

\[
uncurry(curry(f))(a,b)=f(a,b).
\]

Với một hàm curried thuần `g`:

\[
curry(uncurry(g))(a)(b)=g(a)(b).
\]

Các đẳng thức này nói về **kết quả/hành vi quan sát được trong miền đã nêu**, không phải `==` giữa lambda objects.

### Vì sao nhấn mạnh “hàm thuần”?

Nếu một hàm curried có hiệu ứng ngay ở tầng `apply(a)`, uncurrying có thể chuyển **thời điểm thực hiện hiệu ứng** đối với API gọi. Mô hình giá trị vẫn hữu ích, nhưng không được tuyên bố mọi lịch thực thi tương đương khi callback có I/O hoặc mutable state.

## 11. Partial application không cần currying

Một cách phổ biến tạo hàm từ method có nhiều đối số là dùng một factory có tên:

```java
import java.util.function.Predicate;

static boolean meetsScore(
        int actualScore,
        int minimumScore) {
    return actualScore >= minimumScore;
}

// Cố định tham số thứ hai, không tạo Function lồng nhau.
static Predicate<Integer> atLeast(int minimumScore) {
    return actual -> meetsScore(actual, minimumScore);
}
```

Sử dụng:

```java
Predicate<Integer> pass = atLeast(70);

System.out.println(pass.test(75)); // true
System.out.println(pass.test(60)); // false
```

Đây là partial application của tham số `minimumScore` nhưng **không có bước cần khai báo** `Function<Integer,Function<Integer,Boolean>>`.

### Vì sao phân biệt quan trọng trong thiết kế?

Nếu nhu cầu thực tế chỉ là **tạo predicate theo một ngưỡng**, interface `Predicate<Integer>` dễ đọc hơn một cấu trúc curry generic dài. Currying là công cụ khi cần **thay đổi hình dạng hàm và hợp thành từng tầng**, không phải một nghi thức bắt buộc trước mọi partial application.

## 12. Currying không nhất thiết nhằm tạo factory cuối cùng

Xét:

```java
import java.util.function.Function;

Function<String, Function<String, String>> join =
    prefix -> value -> prefix + value;
```

Bạn có thể:

1. Truyền nguyên `join` cho một hàm bậc cao khác.
2. Dùng `join.apply("[INFO] ")` để tạo formatter đã cấu hình.
3. Dùng `join.apply("[ERR] ").apply("Timeout")` để lấy kết quả.
4. Uncurry thành `BiFunction<String,String,String>` khi API đích cần nhận hai đối số cùng lúc.

Currying hữu ích như một **biểu diễn** của hàm; không bắt buộc mục đích cuối cùng phải là giữ closure cấu hình lâu dài.

## 13. Cố định nhiều tham số từ một hàm ba tham số

Giả sử:

\[
evaluate(policy, bonus, submission)
\]

nhận ba tham số và trả một quyết định đánh giá.

Ta có thể cố định:

- Chỉ `policy`: còn chờ `bonus,submission`.
- Chỉ `bonus`: còn chờ `policy,submission`.
- `policy` và `bonus`: chỉ còn chờ `submission`.

Java SE không có `TriFunction` chuẩn. Ta có thể định nghĩa:

```java
@FunctionalInterface
interface TriFunction<A, B, C, R> {
    R apply(A first, B second, C third);
}
```

Factory cố định tham số đầu:

```java
import java.util.function.BiFunction;

static <A, B, C, R> BiFunction<B, C, R> bindFirst3(
        TriFunction<A, B, C, R> function,
        A fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (second, third) ->
        function.apply(fixed, second, third);
}
```

Cố định tham số thứ hai:

```java
static <A, B, C, R> BiFunction<A, C, R> bindMiddle3(
        TriFunction<A, B, C, R> function,
        B fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (first, third) ->
        function.apply(first, fixed, third);
}
```

Cố định tham số cuối:

```java
static <A, B, C, R> BiFunction<A, B, R> bindLast3(
        TriFunction<A, B, C, R> function,
        C fixed) {
    java.util.Objects.requireNonNull(function, "function");
    return (first, second) ->
        function.apply(first, second, fixed);
}
```

Những helper cho thấy partial application có thể **chọn vị trí cố định** mà không yêu cầu tổ chức lại hàm thành chuỗi unary.

## 14. Curry hàm ba tham số

Vẫn dùng `TriFunction`, ta có thể chuyển thành:

```java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C, R>
        Function<A, Function<B, Function<C, R>>>
        curry3(TriFunction<A, B, C, R> function) {
    Objects.requireNonNull(function, "function");

    return first -> second -> third ->
        function.apply(first, second, third);
}
```

Kiểu đầu ra là:

\[
A\rightarrow (B\rightarrow (C\rightarrow R)).
\]

Ví dụ đơn giản:

```java
TriFunction<String, String, String, String> format =
    (prefix, text, suffix) ->
        prefix + text + suffix;

var curried = curry3(format);

String value = curried.apply("[")
    .apply("Java")
    .apply("]");

System.out.println(value); // [Java]
```

### Có thể kết hợp curry với partial application

```java
Function<String, Function<String, String>> withPrefix =
    curried.apply("[");
```

Đến đây mới cố định tham số đầu. Sau đó:

```java
Function<String, String> withPrefixAndText =
    withPrefix.apply("Java");

System.out.println(withPrefixAndText.apply("]"));
// [Java]
```

Nếu ứng dụng chỉ thường xuyên cố định prefix **và** suffix nhưng để text thay đổi, một factory bind trực tiếp hai vị trí thường rõ hơn:

```java
static Function<String, String> surround(
        String prefix, String suffix) {
    return text -> prefix + text + suffix;
}
```

Currying theo thứ tự trái → phải **không trực tiếp tiện cho việc cố định tham số đầu và cuối nhưng để tham số giữa mở**.

## 15. Thứ tự tham số là quyết định thiết kế

Khi chọn chữ ký:

```java
evaluate(policy, bonus, submission)
```

ta đang đặt hai tham số cấu hình trước input biến đổi. Cách này thuận tiện cho partial application và curry theo prefix.

Ngược lại:

```java
evaluate(submission, policy, bonus)
```

có thể thuận tiện cho lời gọi trực tiếp trong một số API, nhưng nếu curry theo thứ tự đó, caller phải truyền submission trước rồi mới có thể nhận hàm chờ policy/bonus.

### Heuristic có ích

Đối với các hàm thường được curry hóa:

- Đặt **ngữ cảnh/cấu hình ổn định** ở những tham số được cung cấp sớm.
- Đặt **dữ liệu thay đổi nhiều lần** ở tham số cuối.
- Không hy sinh ngữ nghĩa miền chỉ để đạt thứ tự thuận tiện; helper bind vị trí có thể xử lý trường hợp khác.
- Với các tham số cùng kiểu như `String,String,String`, đặt tên cụ thể và test thứ tự.

**Currying không quyết định thứ tự tham số tốt nhất cho nghiệp vụ.** Thiết kế API vẫn phải dựa trên cách sử dụng thực tế.

## 16. Closure: cơ chế thường dùng để ghi nhớ đối số

Cả partial application và currying bằng lambda trong Java thường dựa vào **closure**.

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator increaseBy(int amount) {
    return n -> Math.addExact(n, amount);
}
```

Lambda giữ `amount` từ môi trường từ vựng. Trong Java, biến local được capture phải là **final hoặc effectively final**.

### Capture primitive/value immutable

```java
IntUnaryOperator add3 = increaseBy(3);
IntUnaryOperator add7 = increaseBy(7);
```

Hai hành vi dùng giá trị cấu hình riêng, không cần biến global `currentAmount`.

### Capture một object mutable

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> permittedBy(List<String> input) {
    return input::contains;
}
```

Nếu caller thay nội dung `input`, predicate có thể trả kết quả khác cho cùng String. Dù biến `input` không bị gán lại, **nội dung List không được bảo vệ**.

Sửa theo ý nghĩa snapshot:

```java
static Predicate<String> permittedBy(List<String> input) {
    List<String> stable = List.copyOf(input);
    return stable::contains;
}
```

Ví dụ này phù hợp với phần tử `String` immutable. Nếu List chứa JavaBean mutable, `List.copyOf` chỉ copy cấu trúc; cần thêm chính sách snapshot giá trị phần tử và nhất quán khi đọc.

## 17. “Curry hóa” không làm một hàm có hiệu ứng trở thành thuần

Xét:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, String, String> auditedJoin =
    (a, b) -> {
        System.out.println("Joining");
        return a + b;
    };

Function<String, Function<String, String>> curriedAudited =
    curry(auditedJoin);
```

Currying thay đổi hình thức gọi:

```java
String result = curriedAudited.apply("A").apply("B");
```

nhưng vẫn in dòng `Joining` khi callback gốc được thực thi. **Không có quy tắc toán học nào khiến I/O biến mất khi đưa qua lambda.**

Tương tự, partial application có thể cố định một `Repository` hoặc `Clock` rồi trả hàm gọi I/O. Việc “dependency được tiêm qua đối số” làm dependency **tường minh hơn**, nhưng không tự biến nó thành giá trị thuần.

## 18. Hàm thuần và luật tương đương quan sát được

Trong mô hình toán học không có side effect:

\[
curry(f)(a)(b)=f(a,b).
\]

Khi kiểm thử code Java, ta còn phải cân nhắc:

- Cùng kết quả **theo `equals` hay theo số học**, không nhất thiết cùng object identity.
- Cùng lỗi hoặc miền đầu vào nếu có validation.
- Cùng thứ tự và số lần gọi khi có tác dụng phụ hay không.
- Những bước nào là lazy và những bước nào đánh giá ngay.
- Biến mutable đã bị capture có thay đổi trong quá trình không.

### Hai hàm có cùng kết quả nhưng khác thời điểm hiệu ứng

```java
import java.util.function.Function;

static Function<Integer, Integer> eagerConfigured(int amount) {
    System.out.println("Configured now");
    return n -> Math.addExact(n, amount);
}

static Function<Integer, Integer> lazyConfigured(int amount) {
    return n -> {
        System.out.println("Called later");
        return Math.addExact(n, amount);
    };
}
```

Với giá trị số nguyên, cả hai có thể trả cùng output cho cùng input, nhưng hành vi quan sát được khác:

- `eagerConfigured(5)` in ngay lúc gọi factory.
- `lazyConfigured(5)` in khi gọi `apply`.

Do đó **phép curry/partial application theo ngữ nghĩa giá trị** không phải bằng chứng hai triển khai effectful có mọi quan sát giống nhau.

## 19. Thời điểm đánh giá đối số trong Java

Java sử dụng **đánh giá đối số theo giá trị**, từ trái sang phải trong lời gọi method. Khi viết:

```java
static int expensive() {
    System.out.println("compute argument");
    return 5;
}

static java.util.function.IntUnaryOperator addBy(int amount) {
    return n -> Math.addExact(n, amount);
}

var rule = addBy(expensive());
```

`expensive()` chạy **trước** khi `addBy` nhận giá trị 5, ngay cả khi `rule` chỉ được gọi về sau.

### Phân biệt lazy closure với lazy input

```java
var rule = addBy(5); // Chỉ cố định tham số số nguyên.
int result = rule.applyAsInt(10); // Thực hiện phép cộng.
```

Factory có thể trì hoãn phần **tính toán chính** đến khi gọi function, nhưng không trì hoãn những biểu thức đã được dùng để tính **giá trị đối số truyền vào factory**.

Nếu muốn trì hoãn một phép tính tốn kém, một API có thể nhận `Supplier<T>`, nhưng đó là **hợp đồng mới**: khi nào supplier được gọi, gọi bao nhiêu lần, có cache không, và có side effect không đều phải được làm rõ.

## 20. Hiệu ứng có thể xuất hiện ở từng tầng của hàm curried

Một hàm curried có thể thực thi hành động ở **tầng thứ nhất**, **tầng thứ hai** hoặc **tầng cuối**, tùy nơi đặt câu lệnh:

```java
import java.util.function.Function;

Function<String, Function<Integer, Integer>> example =
    prefix -> {
        System.out.println("Stage 1: " + prefix);

        return number -> {
            System.out.println("Stage 2: " + number);
            return prefix.length() + number;
        };
    };

Function<Integer, Integer> configured =
    example.apply("Hi");       // In "Stage 1: Hi"

int value = configured.apply(5);
// In "Stage 2: 5"; value = 7.
```

Về kiểu, đây đúng là một hàm `String → (Integer → Integer)`. Nhưng tầng đầu **có logging**, nên không thể khẳng định việc sắp xếp lại thời điểm áp dụng đối số vô hại.

### Ví dụ hai lần áp dụng trên cùng closure

```java
Function<Integer, Integer> fixed = example.apply("X");
int first = fixed.apply(10);
int second = fixed.apply(20);
```

Tầng đầu chỉ chạy **một lần cho lời gọi tạo `fixed`**, còn tầng hai chạy khi mỗi `apply` được gọi. Nếu thay đổi kiến trúc để gọi `example.apply("X")` lại mỗi lần, số lần log ở tầng đầu thay đổi.

**Quy tắc đánh giá:** phải biết chính xác code nào thực thi khi **curry/factory được gọi**, khi **bind từng tham số** và khi **hàm cuối được gọi**. Không suy diễn từ ký hiệu \(A\rightarrow(B\rightarrow C)\) rằng mọi phần tính toán được trì hoãn giống nhau.

## 21. `compose` và `andThen` áp dụng cho tầng nào?

Trong Java:

```java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> combined = f.andThen(g);
```

là mẫu kiểu minh họa, với `A`, `B` và `C` đại diện các kiểu cụ thể.

`f.andThen(g)` có nghĩa chạy `f` rồi áp dụng `g` cho kết quả. Với một hàm curried:

```java
import java.util.function.Function;

Function<Integer, Function<Integer, Integer>> curried =
    a -> b -> Math.addExact(a, b);
```

Khi gọi `andThen` trên **hàm ngoài**:

```java
Function<Integer, Boolean> hasInnerFunction =
    curried.andThen(inner -> inner != null);
```

Ta đang biến đổi **kết quả của tầng ngoài**, vốn là một `Function`, không phải biến đổi kết quả số nguyên cuối cùng.

### Muốn biến đổi kết quả cuối: ghép sau khi đã bind

```java
Function<Integer, Integer> addFive = curried.apply(5);

Function<Integer, String> display =
    addFive.andThen(value -> "Result: " + value);

System.out.println(display.apply(10)); // Result: 15
```

Hoặc bọc tầng cuối:

```java
Function<Integer, Function<Integer, String>> displayCurried =
    a -> curried.apply(a)
        .andThen(value -> "Result: " + value);
```

Giữ rõ kiểu trung gian sẽ giúp tránh lỗi “tưởng ghép vào giá trị cuối nhưng thực ra ghép vào function object”.

## 22. Generic helpers không thay thế mô hình kiểu đúng

Một helper generic như:

```java
static <A, B, R> java.util.function.Function<B, R>
        bindFirst(
            java.util.function.BiFunction<A, B, R> f,
            A fixed) {
    return second -> f.apply(fixed, second);
}
```

rất tiện khi có nhiều hàm với kiểu khác nhau. Nhưng generic làm chữ ký dài, và ở một vài call site Java cần **target type** để suy ra kiểu.

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<String, Integer, String> format =
    (message, count) -> message.repeat(count);

Function<Integer, String> repeatHello =
    bindFirst(format, "Hi");

System.out.println(repeatHello.apply(3)); // HiHiHi
```

### `var` không giúp suy kiểu cho lambda trần

```java
// Không biên dịch vì lambda cần target functional interface:
// var add = (int a, int b) -> a + b;
```

Cần một kiểu đích:

```java
BiFunction<Integer, Integer, Integer> add =
    Math::addExact;
```

Với hàm curried nhiều cấp, có thể khai báo một type alias qua interface có tên hoặc tách biến trung gian để làm code dễ đọc. Java không có type alias khai báo ngắn như một số ngôn ngữ chức năng, nhưng có thể định nghĩa functional interface chuyên biệt khi cần làm rõ domain.

### Tránh ép generic thành `Object`

```java
// Rất dễ mất an toàn kiểu nếu dùng Object ở mọi vị trí:
// Function<Object, Object> step = ...;
```

Hãy ưu tiên `Function<Submission,Decision>` hoặc một kiểu nghiệp vụ có tên. Partial application có giá trị vì nó **giữ lại thông tin kiểu của các đối số chưa được cung cấp**.

## 23. Primitive specialization và boxing

`BiFunction<Integer,Integer,Integer>` sử dụng wrapper `Integer`. Với xử lý số nguyên nhiều lần, Java cung cấp các functional interface chuyên biệt:

```java
import java.util.function.IntBinaryOperator;
import java.util.function.IntUnaryOperator;

IntBinaryOperator add =
    Math::addExact;

IntUnaryOperator plusSeven =
    right -> add.applyAsInt(7, right);
```

Hành vi `plusSeven` là partial application của phép cộng, nhưng không tạo một cấu trúc `Function<Integer,Function<Integer,Integer>>` có thể dẫn đến boxing ở các tầng.

### Sự đánh đổi

- `Function<A,B>` và `BiFunction<A,B,R>` tổng quát, linh hoạt.
- `IntUnaryOperator`, `IntBinaryOperator`, `LongUnaryOperator`... giúp giảm chi phí boxing trong nhiều tình huống.
- Currying theo kiểu generic Java có thể dài và tạo thêm object callable.
- JIT có thể tối ưu nhiều lambda/allocation, nhưng **không có cam kết mọi JVM và workload giống nhau**.

Đừng chọn primitive specialization chỉ vì luôn nghĩ boxing quá đắt. Hãy đo khi hiệu năng là yêu cầu đáng kể, đồng thời bảo toàn sự rõ ràng của code.

## 24. Cố định một cấu hình có cấu trúc thay vì nhiều tham số rời

Khi có nhiều giá trị liên quan, không nhất thiết bind từng primitive bằng một chuỗi hàm dài:

```java
record EmailPolicy(
        String sender,
        String subjectPrefix,
        boolean uppercaseSubject) {}
```

Một hàm:

```java
static java.util.function.Function<String, String>
        subjectFor(EmailPolicy policy) {
    java.util.Objects.requireNonNull(policy, "policy");
    String prefix = java.util.Objects.requireNonNull(
        policy.subjectPrefix(), "subjectPrefix"
    );

    return title -> prefix + (
        policy.uppercaseSubject()
            ? title.toUpperCase(java.util.Locale.ROOT)
            : title
    );
}
```

Ở đây factory nhận một `EmailPolicy` record, trả về một `Function<String,String>`. Đây là **hàm tạo hàm**, có thể xem là cố định policy cho phép xử lý đã biết, nhưng không nhất thiết tương ứng với một hàm nhiều đối số gốc đã được định nghĩa.

### Khi nào nên gọi là partial application?

Nếu có một hàm gốc:

```java
static String formatSubject(
        EmailPolicy policy,
        String title) {
    return policy.subjectPrefix() + (
        policy.uppercaseSubject()
            ? title.toUpperCase(java.util.Locale.ROOT)
            : title
    );
}
```

thì:

```java
static java.util.function.Function<String, String>
        subjectFor(EmailPolicy policy) {
    return title -> formatSubject(policy, title);
}
```

là một cách diễn đạt partial application rõ ràng của tham số `policy`.

**Phân biệt khái niệm:** không nên gán nhãn “partial application” cho mọi factory trả lambda nếu không có ý nghĩa “cố định một phần đầu vào của phép toán”. Nhưng trên thực tế, factory có thể thực hiện cả validation/chuẩn hóa và bind policy trong cùng một bước.

## 25. Validation: lúc bind hay lúc tính kết quả?

Giả sử policy giảm giá có tỷ lệ hợp lệ từ 0 đến 100. Có hai cách:

```java
import java.util.function.LongUnaryOperator;

static LongUnaryOperator discountWith(int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Bad percent");
    }
    return price -> {
        if (price < 0) {
            throw new IllegalArgumentException("Bad price");
        }
        // Công thức minh họa cần xét overflow ở miền rộng.
        return price - (price * percent / 100L);
    };
}
```

Hoặc đẩy validation vào hàm gốc:

```java
static long discounted(long price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid input");
    }
    return price - (price * percent / 100L);
}

static LongUnaryOperator discountWithLateValidation(int percent) {
    return price -> discounted(price, percent);
}
```

Với `discountWith(150)`, cách thứ nhất báo lỗi **ngay khi tạo hàm**. Với `discountWithLateValidation(150)`, factory có thể trả lambda; lỗi chỉ xuất hiện khi gọi `applyAsLong`.

### Có nên validate sớm?

- Nếu policy do người dùng vừa nhập và cần phản hồi lỗi cấu hình ngay, **validate lúc tạo** rất hữu ích.
- Nếu code chuyển đổi tổng quát như `curry(f)`, nó không biết domain để validate giá trị từng tầng; lỗi thường do hàm gốc định nghĩa lúc áp dụng.
- Nếu phép kiểm tra cần dữ liệu chưa có, chỉ có thể thực hiện ở tầng nhận đủ input.
- Nếu policy là một value object đã validate ở constructor, factory có thể chỉ cần `requireNonNull`.

### Cảnh báo số học

Hai ví dụ giảm giá ở đây chỉ minh họa **thời điểm validation**, không phải công thức tiền tệ production: `price * percent` có thể tràn `long`. Với tiền, sử dụng miền được bảo đảm hoặc số học chính xác, chính sách rounding/scale rõ.

## 26. Null, Optional và lỗi có kiểu

Một helper partial application tổng quát cho phép bind `null` về mặt cú pháp nếu không kiểm tra:

```java
static <A, B, R> java.util.function.Function<B, R>
        bindFirst(
            java.util.function.BiFunction<A, B, R> f,
            A first) {
    java.util.Objects.requireNonNull(f, "f");
    return second -> f.apply(first, second);
}
```

Nếu `first` là null, helper trả closure hợp lệ về mặt cấu trúc; callback gốc có thể từ chối null lúc chạy.

Nên xác định contract:

- **Null là lỗi cấu hình?** Kiểm tra ngay lúc bind.
- **Null là giá trị nghiệp vụ hợp lệ?** Cho phép và ghi rõ.
- **Không có giá trị là một nhánh lựa chọn?** Dùng `Optional<T>` hoặc ADT phù hợp.
- **Lỗi là tình huống dự kiến cần hiển thị?** Có thể trả `Result/Either` thay vì ném exception.

### `Optional.map` không curry hóa mapper

```java
java.util.Optional<String> maybe =
    java.util.Optional.of("Java");

var normalized = maybe.map(String::toUpperCase);
```

`Optional.map` **nhận một hàm bậc cao** để biến đổi giá trị trong ngữ cảnh. Nó không tự làm partial application hay currying. Nhưng một mapper **đã cấu hình bằng partial application** có thể được truyền vào `map`:

```java
java.util.function.Function<String, String> addPrefix =
    bindFirst(
        (java.util.function.BiFunction<String, String, String>)
            (prefix, value) -> prefix + value,
        "[COURSE] "
    );

var labeled = maybe.map(addPrefix);
```

Tính tương đương của các phép `map` liên tiếp cần callback thuần và phù hợp luật của ngữ cảnh; không suy rằng mọi callback nhận bởi `map` đều không có side effect.

## 27. Cấu hình theo tenant, lớp học hoặc ngữ cảnh request

Một ứng dụng nhiều lớp học có thể dùng hai chính sách điểm đạt:

```java
record Policy(String group, int passingScore) {}

Policy standard = new Policy("standard", 70);
Policy advanced = new Policy("advanced", 85);
```

Thay vì sửa một biến global `currentPassingScore` rồi xử lý:

```java
// Tránh: static int currentPassingScore;
```

ta tạo:

```java
java.util.function.IntPredicate passesStandard =
    score -> score >= standard.passingScore();

java.util.function.IntPredicate passesAdvanced =
    score -> score >= advanced.passingScore();
```

Mỗi rule giữ một policy riêng; nó không cần hỏi "lớp học hiện hành" là gì ở mỗi lời gọi.

### Snapshot và cấu hình động khác nhau

Nếu chính sách advanced được đổi từ 85 sang 90, closure capture record cũ **không tự cập nhật**. Điều đó có thể **đúng** nếu đang đánh giá một đợt bài làm theo snapshot nhất quán. Nếu ứng dụng yêu cầu luôn dùng chính sách mới nhất, phải có cơ chế refresh/version rõ.

**Không giải quyết bằng cách để mỗi callback đọc database ngay khi chấm** nếu muốn một đợt đánh giá có tính nhất quán. Hãy quyết định thời điểm chụp policy và cách lưu phiên bản kết quả theo yêu cầu miền.

## 28. Thứ tự và side effect trong composition

Trong mô hình hàm thuần:

\[
g\circ f
\]

có nghĩa chạy \(f\) rồi đưa kết quả qua \(g\). Với callback có hiệu ứng, thứ tự và số lần gọi phải được giữ đúng.

```java
import java.util.function.Function;

Function<Integer, Integer> stepOne = n -> {
    System.out.println("One");
    return n + 1;
};

Function<Integer, Integer> stepTwo = n -> {
    System.out.println("Two");
    return n * 2;
};

int result = stepOne.andThen(stepTwo).apply(3);
```

Kết quả:

```text
One
Two
```

Giá trị `result = 8`. Nếu đổi thứ tự thành `stepTwo.andThen(stepOne)`, kết quả và thứ tự log khác.

### Curry/partial application và I/O

Một factory có thể bind một `Repository` rồi trả `Function<Id,Entity>`. Điều đó giống DI về mặt hình thức, nhưng callback vẫn **đọc trạng thái bên ngoài**. Nó không phải phép tính thuần chỉ vì `Repository` được capture và method có kiểu `Function`.

Phân chia:

```text
[Shell] đọc policy / dữ liệu từ DB
        |
        v
[Value] Policy + Submission snapshot
        |
        v
[Pure core] evaluate(policy, bonus, submission)
        |
        v
[Value] Decision
        |
        v
[Shell] lưu kết quả / audit / thông báo
```

Curry và partial application phù hợp trong **pure core** để cấu hình behavior; hạ tầng vẫn cần transaction, retry, idempotency và xử lý lỗi riêng.

## 29. Concurrency, retention và cấu hình mutable

Một closure chỉ giữ các primitive/String/record bất biến và dùng callback thuần **thường dễ chia sẻ để gọi đồng thời**. Nhưng những bảo đảm đồng thời phụ thuộc cả dữ liệu capture và cách công bố tham chiếu theo Java Memory Model.

### Bẫy capture MutableMap

```java
java.util.Map<String, Integer> thresholds =
    new java.util.HashMap<>();

thresholds.put("advanced", 85);

java.util.function.Predicate<Integer> pass =
    value -> value >= thresholds.get("advanced");
```

Nếu thread khác sửa map hoặc xóa khóa, cùng input có thể cho kết quả khác hoặc exception. Không an toàn giả định `HashMap` dùng chung có thể đọc/ghi đồng thời mà không có synchronization.

Chụp cấu hình:

```java
int fixedThreshold = thresholds.get("advanced");

java.util.function.Predicate<Integer> stablePass =
    value -> value >= fixedThreshold;
```

Đoạn này đọc một giá trị và capture primitive; để an toàn khi **chụp trong lúc writer khác đang sửa**, vẫn cần synchronization/atomic snapshot phù hợp.

### Bẫy giữ request quá lâu

Nếu một lambda cache global capture cả `RequestContext` chứa body, token hoặc ORM session, reference mạnh của closure giữ chúng còn reachable. Hãy capture **giá trị cấu hình nhỏ cần thiết**, không giữ một graph mutable/nhạy cảm chỉ để tránh truyền một tham số.

### Updater có thể chạy lại

Các API như `AtomicReference.updateAndGet` có thể gọi callback nhiều lần khi CAS thất bại. Nếu callback curry/partial application chứa gửi email hoặc mutation bên ngoài, việc retry có thể nhân đôi hiệu ứng. Một **hàm thuần trên snapshot** mới là lựa chọn an toàn cho updater.

## 30. Hiệu năng và khả năng đọc: khi nào chọn kỹ thuật nào?

| Nhu cầu | Cách thường dễ hiểu |
| --- | --- |
| Dùng một lần với 2–3 đối số | Method trực tiếp |
| Tạo rule từ ngưỡng và dùng nhiều lần | Factory trả `Predicate` |
| Bind first/second của `BiFunction` | Helper `bindFirst` / `bindSecond` |
| Dùng API dạng chuỗi unary function | `curry` |
| Bind hai vị trí không liền nhau | Factory có tên hoặc helper bind vị trí |
| Hợp thành nhiều bước một đối số | `andThen`, `compose` |
| Xử lý primitive ở vòng lặp lớn | `IntUnaryOperator` hoặc chuyên biệt |
| Rule có nhiều operation/metadata | Strategy class hoặc domain service |
| I/O, retry, transaction | Service/port trong imperative shell |
| Policy thay đổi động | Versioned snapshot/refresh rõ |

### Không lạm dụng hàm lồng nhiều cấp

```java
Function<A, Function<B, Function<C, Function<D, R>>> f = ...;
```

là ví dụ chữ ký **mang tính ký hiệu**, không phải code độc lập có khai báo các type A/B/C/D/R. Trong dự án Java, độ sâu kiểu có thể khiến thông báo lỗi khó đọc. Một record `Policy` và một `Function<Input,Output>` thường rõ hơn khi các tham số cùng thuộc cấu hình.

### Hiệu năng

- Tạo closure/lambda có chi phí tùy JVM; JIT có thể tối ưu nhưng không được coi là cam kết không allocation.
- Generic `Function<Integer,Integer>` có thể boxing; primitive specialization giúp khi workload phù hợp.
- Bind config một lần có thể giảm việc parse/validate lặp lại, nhưng cache function giữ reference lâu hơn.
- Không tối ưu trước khi đo. Với nghiệp vụ có I/O, latency mạng/database có thể áp đảo chi phí lambda.
- Quan trọng nhất là **không thay đổi semantics của hiệu ứng, validation hoặc transaction chỉ để giảm vài object nhỏ**.

## 31. Bài lab Java 17: cùng một phép đánh giá, ba hình thức gọi

Ta thiết kế chức năng **đánh giá bài làm** theo chính sách của từng lớp học. Mỗi lần đánh giá cần:

- `Policy`: tên lớp, điểm tối thiểu để đạt, điểm tối đa và phiên bản chính sách.
- `bonus`: điểm cộng không âm cho đợt đánh giá.
- `Submission`: mã bài làm và điểm thô.

Kết quả là `Decision` gồm mã bài làm, lớp, phiên bản policy, điểm gốc, điểm sau cộng (giới hạn bởi điểm tối đa) và trạng thái đạt.

### Công thức miền

Với các giá trị hợp lệ:

\[
finalScore=\min(maxScore,\ rawScore+bonus).
\]

Sau đó:

\[
passed=(finalScore\ge passingScore).
\]

Số học `Math.addExact` phát hiện tràn `int` thay vì im lặng quay vòng.

### Ba hình thức mong muốn

1. **Trực tiếp:**

   `evaluate(policy, bonus, submission)`.

2. **Partial application:**

   Cố định `policy` và `bonus` để nhận `Function<Submission,Decision>`.

3. **Currying:**

   `curried.apply(policy).apply(bonus).apply(submission)`.

Cả ba cần **trả cùng Decision theo giá trị** với đầu vào hợp lệ, trong khi lời gọi qua từng tầng và chữ ký hàm khác nhau.

## 32. Mã Java 17 hoàn chỉnh

Tạo file `CurryingAndPartialLab.java` trong một dự án Java 17+ rồi dùng nội dung sau.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public class CurryingAndPartialLab {

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    record Policy(
            String cohort,
            int passingScore,
            int maxScore,
            long revision) {

        Policy {
            cohort = Objects.requireNonNull(
                cohort, "cohort"
            ).strip();

            if (cohort.isEmpty()
                    || maxScore <= 0
                    || maxScore > 100
                    || passingScore < 0
                    || passingScore > maxScore
                    || revision < 0) {
                throw new IllegalArgumentException(
                    "Invalid scoring policy"
                );
            }
        }
    }

    record Submission(
            String id,
            int rawScore) {

        Submission {
            id = Objects.requireNonNull(id, "id").strip();

            if (id.isEmpty() || rawScore < 0) {
                throw new IllegalArgumentException(
                    "Invalid submission"
                );
            }
        }
    }

    record Decision(
            String submissionId,
            String cohort,
            long policyRevision,
            int rawScore,
            int finalScore,
            boolean passed) {}

    // Phép tính miền: Policy, bonus, Submission -> Decision.
    static Decision evaluate(
            Policy policy,
            int bonus,
            Submission submission) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(submission, "submission");

        if (bonus < 0) {
            throw new IllegalArgumentException(
                "Negative bonus"
            );
        }

        if (submission.rawScore() > policy.maxScore()) {
            throw new IllegalArgumentException(
                "Score above policy maximum"
            );
        }

        int boosted = Math.addExact(
            submission.rawScore(), bonus
        );

        int bounded = Math.min(
            boosted, policy.maxScore()
        );

        return new Decision(
            submission.id(),
            policy.cohort(),
            policy.revision(),
            submission.rawScore(),
            bounded,
            bounded >= policy.passingScore()
        );
    }

    // Partial application: cố định tham số đầu của 3.
    static <A, B, C, R> BiFunction<B, C, R> bindFirst3(
            TriFunction<A, B, C, R> f,
            A fixedFirst) {
        Objects.requireNonNull(f, "f");

        return (second, third) ->
            f.apply(fixedFirst, second, third);
    }

    // Partial application: cố định tham số đầu của 2.
    static <A, B, R> Function<B, R> bindFirst2(
            BiFunction<A, B, R> f,
            A fixedFirst) {
        Objects.requireNonNull(f, "f");

        return second ->
            f.apply(fixedFirst, second);
    }

    // Có thể cố định tham số giữa mà không curry hóa.
    static <A, B, C, R> BiFunction<A, C, R> bindMiddle3(
            TriFunction<A, B, C, R> f,
            B fixedMiddle) {
        Objects.requireNonNull(f, "f");

        return (first, third) ->
            f.apply(first, fixedMiddle, third);
    }

    // Chuyển hình dạng (A,B,C)->R sang A->B->C->R.
    static <A, B, C, R>
            Function<A, Function<B, Function<C, R>>>
            curry3(TriFunction<A, B, C, R> f) {
        Objects.requireNonNull(f, "f");

        return first -> second -> third ->
            f.apply(first, second, third);
    }

    // Chuyển hình dạng ngược lại.
    static <A, B, C, R> TriFunction<A, B, C, R>
            uncurry3(
                Function<A, Function<B, Function<C, R>>>
                    curried) {
        Objects.requireNonNull(curried, "curried");

        return (first, second, third) ->
            curried.apply(first)
                .apply(second)
                .apply(third);
    }

    static Policy standard() {
        return new Policy(
            "standard", 70, 100, 7L
        );
    }

    static Policy advanced() {
        return new Policy(
            "advanced", 85, 100, 2L
        );
    }

    static List<Submission> sampleSubmissions() {
        return List.of(
            new Submission("S-1", 68),
            new Submission("S-2", 89),
            new Submission("S-3", 99)
        );
    }

    public static void main(String[] args) {
        Policy standard = standard();
        Policy advanced = advanced();
        Submission one = new Submission("S-1", 68);
        Submission almostMaximum =
            new Submission("S-3", 99);

        // 1. Không bind tham số: gọi trực tiếp.
        TriFunction<Policy, Integer, Submission, Decision>
            direct = CurryingAndPartialLab::evaluate;

        Decision directDecision =
            direct.apply(standard, 5, one);

        // 2. Partial: cố định policy rồi bonus.
        BiFunction<Integer, Submission, Decision>
            afterPolicy = bindFirst3(
                direct, standard
            );

        Function<Submission, Decision> partial =
            bindFirst2(afterPolicy, 5);

        // 3. Curry hóa cấu trúc trước, sau đó mới apply.
        Function<Policy,
            Function<Integer,
                Function<Submission, Decision>>> curried =
                    curry3(direct);

        Function<Submission, Decision> viaCurry =
            curried.apply(standard).apply(5);

        Function<Submission, Decision> viaAdvanced =
            curried.apply(advanced).apply(5);

        // 4. Uncurry về dạng ba tham số.
        TriFunction<Policy, Integer, Submission, Decision>
            restored = uncurry3(curried);

        // 5. Cố định tham số GIỮA, không curry.
        BiFunction<Policy, Submission, Decision>
            fiveBonus = bindMiddle3(direct, 5);

        System.out.println(directDecision.equals(
            partial.apply(one)
        )); // true

        System.out.println(directDecision.equals(
            viaCurry.apply(one)
        )); // true

        System.out.println(directDecision.equals(
            restored.apply(standard, 5, one)
        )); // true

        System.out.println(directDecision.equals(
            fiveBonus.apply(standard, one)
        )); // true

        System.out.println(partial.apply(one).finalScore());
        // 73

        System.out.println(viaCurry.apply(one).passed());
        // true

        System.out.println(viaAdvanced.apply(one).passed());
        // false

        System.out.println(
            viaCurry.apply(almostMaximum).finalScore()
        ); // 100

        // Compose ở tầng KẾT QUẢ CUỐI.
        Function<Submission, String> display =
            partial.andThen(decision ->
                decision.submissionId()
                + "=" + decision.finalScore()
                + ":" + (decision.passed()
                    ? "PASS"
                    : "FAIL")
            );

        System.out.println(display.apply(one));
        // S-1=73:PASS

        // map một lần rồi sort Decision, không tính lại
        // Decision trong mỗi lần Comparator.compare.
        List<Decision> ranked =
            sampleSubmissions()
                .stream()
                .map(partial)
                .sorted(
                    Comparator.comparingInt(
                        Decision::finalScore
                    ).reversed()
                     .thenComparing(
                         Decision::submissionId
                     )
                )
                .toList();

        System.out.println(
            ranked.stream()
                .map(Decision::submissionId)
                .toList()
        ); // [S-3, S-2, S-1]

        System.out.println(one.rawScore()); // 68
        System.out.println(directDecision.policyRevision());
        // 7
    }
}
```

### Vì sao đây là ví dụ “có thể chạy”?

- Chỉ dùng Java SE 17: `record`, lambda, functional interfaces, `Stream.toList` và `Math.addExact`.
- `TriFunction` được định nghĩa trong chính class, không phụ thuộc thư viện ngoài.
- Các record có constructor compact để validation.
- `Policy` và `Submission` là value objects chứa String/primitive.
- Toàn bộ các phép tính nằm trong method `evaluate`, không cần database, logger hoặc network.
- Đầu ra `Decision` là record, so sánh bằng `equals` theo giá trị.
- Function đã cấu hình không sửa `Policy` hoặc `Submission`.
- Chương trình minh họa cả bind tham số đầu, bind tham số giữa, curry và uncurry.

## 33. Giải thích kết quả và kiểu ở từng bước

### Bảng kiểu

| Biến | Kiểu | Thông tin đã cố định |
| --- | --- | --- |
| `direct` | `TriFunction<Policy,Integer,Submission,Decision>` | Chưa cố định tham số |
| `afterPolicy` | `BiFunction<Integer,Submission,Decision>` | Đã cố định Policy |
| `partial` | `Function<Submission,Decision>` | Đã cố định Policy và bonus |
| `curried` | `Function<Policy,Function<Integer,Function<Submission,Decision>>>` | Mới thay đổi hình dạng |
| `viaCurry` | `Function<Submission,Decision>` | Đã apply Policy và bonus trong chuỗi curried |
| `fiveBonus` | `BiFunction<Policy,Submission,Decision>` | Chỉ cố định bonus ở giữa |
| `restored` | `TriFunction<Policy,Integer,Submission,Decision>` | Không cố định tham số; chuyển về dạng nhiều đối số |

### Tính tay

Với `Policy("standard",70,100,7)`, bonus `5` và `Submission("S-1",68)`:

\[
boosted=68+5=73,\quad finalScore=\min(73,100)=73.
\]

Vì \(73\ge 70\), kết quả là `passed=true`. Nếu dùng policy `advanced` có ngưỡng 85, `finalScore` vẫn bằng 73 nhưng `passed=false`.

Với `Submission("S-3",99)`:

\[
boosted=99+5=104,\quad finalScore=\min(104,100)=100.
\]

Các lời gọi `direct`, `partial`, `viaCurry` và `restored` đều dùng chính **phép tính miền `evaluate`** trên cùng giá trị, nên trả các `Decision` bằng nhau.

### Phép sắp xếp

Với ba bài làm theo `standard` và bonus 5:

| ID | Điểm gốc | Điểm sau cộng và chặn trần |
| --- | ---: | ---: |
| S-1 | 68 | 73 |
| S-2 | 89 | 94 |
| S-3 | 99 | 100 |

Sắp giảm theo điểm cuối cho danh sách ID `[S-3, S-2, S-1]`. Nếu có cùng điểm cuối, mã ID tăng dần là tie-breaker.

### Hạn chế của ví dụ miền

Ví dụ minh họa cấu trúc hàm và quy tắc chấm, không tự chứng minh một quy trình đánh giá giáo dục công bằng hoặc đầy đủ: hệ thống thực cần chính sách phúc khảo, quyền sửa điểm, lưu vết thay đổi, đồng thuận về rounding/điểm tối đa và phiên bản tiêu chí.

## 34. Kiểm thử JUnit 5 cho partial application và currying

JUnit 5 là dependency **ngoài Java SE**. Các test dưới đây giả định cùng package với `CurryingAndPartialLab`; nếu dự án dùng package khác, cần điều chỉnh visibility và imports.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.BiFunction;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class CurryingAndPartialLabTest {

    private final CurryingAndPartialLab.TriFunction<
        CurryingAndPartialLab.Policy,
        Integer,
        CurryingAndPartialLab.Submission,
        CurryingAndPartialLab.Decision> direct =
            CurryingAndPartialLab::evaluate;

    @Test
    void directPartialAndCurriedHaveSameValue() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        BiFunction<
            Integer,
            CurryingAndPartialLab.Submission,
            CurryingAndPartialLab.Decision> afterPolicy =
                CurryingAndPartialLab.bindFirst3(
                    direct, policy
                );

        Function<
            CurryingAndPartialLab.Submission,
            CurryingAndPartialLab.Decision> partial =
                CurryingAndPartialLab.bindFirst2(
                    afterPolicy, 5
                );

        var curried =
            CurryingAndPartialLab.curry3(direct);

        var viaCurry =
            curried.apply(policy).apply(5);

        var expected = direct.apply(
            policy, 5, submission
        );

        assertEquals(expected, partial.apply(submission));
        assertEquals(expected, viaCurry.apply(submission));
        assertEquals(73, expected.finalScore());
        assertTrue(expected.passed());
    }

    @Test
    void bindingMiddleParameterWorksWithoutCurrying() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-2", 89);

        var fixedBonus =
            CurryingAndPartialLab.bindMiddle3(direct, 5);

        assertEquals(
            direct.apply(policy, 5, submission),
            fixedBonus.apply(policy, submission)
        );
    }

    @Test
    void uncurryRestoresBehaviorOnValidInputs() {
        var policy = CurryingAndPartialLab.advanced();
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        var curried =
            CurryingAndPartialLab.curry3(direct);

        var restored =
            CurryingAndPartialLab.uncurry3(curried);

        assertEquals(
            direct.apply(policy, 5, submission),
            restored.apply(policy, 5, submission)
        );
    }

    @Test
    void differentPoliciesRemainIndependent() {
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);
        var curried =
            CurryingAndPartialLab.curry3(direct);

        var standardRule =
            curried.apply(
                CurryingAndPartialLab.standard()
            ).apply(5);

        var advancedRule =
            curried.apply(
                CurryingAndPartialLab.advanced()
            ).apply(5);

        assertTrue(standardRule.apply(submission).passed());
        assertFalse(advancedRule.apply(submission).passed());
        assertEquals(68, submission.rawScore());
    }

    @Test
    void finalScoreIsCappedAtPolicyMaximum() {
        var policy = CurryingAndPartialLab.standard();
        var submission =
            new CurryingAndPartialLab.Submission("S-3", 99);

        var rule = CurryingAndPartialLab
            .curry3(direct)
            .apply(policy)
            .apply(5);

        assertEquals(
            100,
            rule.apply(submission).finalScore()
        );
    }

    @Test
    void invalidScoreAndBonusAreRejected() {
        var policy = new CurryingAndPartialLab.Policy(
            "restricted", 70, 80, 3L
        );

        var aboveMax =
            new CurryingAndPartialLab.Submission("S-2", 89);

        assertThrows(
            IllegalArgumentException.class,
            () -> direct.apply(policy, 5, aboveMax)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> direct.apply(
                CurryingAndPartialLab.standard(),
                -1,
                new CurryingAndPartialLab.Submission(
                    "S-1", 68
                )
            )
        );
    }

    @Test
    void overflowIsDetectedRatherThanWrapped() {
        var submission =
            new CurryingAndPartialLab.Submission("S-1", 68);

        assertThrows(
            ArithmeticException.class,
            () -> direct.apply(
                CurryingAndPartialLab.standard(),
                Integer.MAX_VALUE,
                submission
            )
        );
    }

    @Test
    void compositionAppliesToTheFinalStage() {
        var rule = CurryingAndPartialLab
            .curry3(direct)
            .apply(CurryingAndPartialLab.standard())
            .apply(5);

        var display = rule.andThen(
            decision -> decision.submissionId()
                + "=" + decision.finalScore()
        );

        assertEquals(
            "S-1=73",
            display.apply(
                new CurryingAndPartialLab.Submission(
                    "S-1", 68
                )
            )
        );
    }
}
```

### Test kiểm chứng điều gì?

1. Partial application và currying cho cùng Decision với input hợp lệ.
2. Có thể bind tham số giữa **mà không cần** curry.
3. Uncurry giữ nghĩa giá trị của phép tính gốc.
4. Policy của lớp A/B độc lập nhau và không sửa input.
5. Giới hạn điểm tối đa hoạt động đúng.
6. Invalid input, invalid bonus và overflow được phát hiện.
7. `andThen` được áp lên tầng kết quả `Decision`, không áp sai tầng `Function`.

Các test này **chưa chạy trên máy** trong phạm vi soạn thảo tài liệu; chúng là ví dụ để người học thêm vào dự án có JUnit 5. Khi chạy thực tế, cần cấu hình dependency và phiên bản Java phù hợp.

## 35. Kiểm thử luật curry/uncurry bằng nhiều giá trị

Một cách kiểm tra bằng JUnit không cần thư viện property-based ngoài:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.function.BiFunction;
import org.junit.jupiter.api.Test;

class CurryLawsTest {
    @Test
    void curryAndUncurryAgreeForAddition() {
        BiFunction<Integer, Integer, Integer> add =
            Math::addExact;

        var curried = curry(add);
        var restored = uncurry(curried);

        for (int a = -20; a <= 20; a++) {
            for (int b = -20; b <= 20; b++) {
                assertEquals(
                    add.apply(a, b),
                    curried.apply(a).apply(b)
                );
                assertEquals(
                    add.apply(a, b),
                    restored.apply(a, b)
                );
            }
        }
    }
}
```

Ở đây `curry`/`uncurry` là hai helper generic đã định nghĩa trong phần 9–10; để chạy test này độc lập, cần đưa chúng vào class chứa test hoặc vào một class tiện ích được import. Mã kiểm thử **minh họa luật**, còn chương trình runnable ở phần 32 dùng phiên bản `curry3`/`uncurry3`.

### Dạng property tổng quát

Với `f` thuần:

\[
\forall a,b:\quad curry(f)(a)(b)=f(a,b).
\]

Với `g:A\rightarrow(B\rightarrow C)` thuần:

\[
\forall a,b:\quad curry(uncurry(g))(a)(b)=g(a)(b).
\]

Đây là equality **theo hành vi trên giá trị**, không đòi hai hàm có cùng reference hay serialization.

### Cẩn thận với miền có exception

Nếu `f=Math::addExact`, không thể lấy mọi `int` và mặc định luôn có kết quả `int`; có thể tràn. Test property phải:

- Sinh dữ liệu ở miền không tràn, hoặc
- Xác định yêu cầu về **exception tương đương** cho input tràn.

Trong test trên, `a,b∈[-20,20]` nên không tràn.

### Với hàm có side effect?

Đổi `f` sang hàm tăng counter, luồng callback có thể chạy lại khi test so nhiều biểu diễn, khiến counter khác nhau theo số lần test gọi. Không kết luận sai rằng luật bị phá chỉ vì **test tự gọi mỗi biểu diễn nhiều lần trên cùng mutable state**; nhưng cũng không được dùng luật giá trị để khẳng định các chương trình hiệu ứng tương đương hoàn toàn.

## 36. Hành trình refactor một use case thực tế

Một service ban đầu:

```java
for (Submission submission : submissions) {
    Decision decision = evaluate(
        currentPolicy,
        currentBonus,
        submission
    );
    results.add(decision);
}
```

Nếu `currentPolicy` và `currentBonus` là giá trị ổn định cho cả đợt, có thể viết:

```java
TriFunction<Policy, Integer, Submission, Decision> evaluateF =
    CurryingAndPartialLab::evaluate;

BiFunction<Integer, Submission, Decision> stage =
    CurryingAndPartialLab.bindFirst3(
        evaluateF, policySnapshot
    );

Function<Submission, Decision> configured =
    CurryingAndPartialLab.bindFirst2(
        stage, bonusSnapshot
    );

List<Decision> results = submissions.stream()
    .map(configured)
    .toList();
```

Đoạn này là snippet trong context đã khai báo `Policy`, `Submission`, `Decision`, `TriFunction`, `policySnapshot`, `bonusSnapshot` và `submissions` thích hợp, không phải một file độc lập.

### Điều gì thực sự cải thiện?

- Ngữ cảnh chấm được **chụp một lần** và áp dụng nhất quán cho nhiều bài.
- Pipeline chỉ cần nhận một `Function<Submission,Decision>`.
- Test có thể truyền input khác vào cùng rule.
- Không cần truy cập biến global hay service có state ẩn trong callback.
- Các bước lưu DB và audit có thể ở **sau pipeline**, không xen lẫn trong `map`.

### Có nhất thiết phải curry?

Không. Nếu chỉ muốn tạo evaluator theo policy + bonus:

```java
static Function<Submission, Decision> evaluatorFor(
        Policy policy, int bonus) {
    return submission -> evaluate(
        policy, bonus, submission
    );
}
```

Mẫu này thường **dễ đọc hơn** dùng nhiều helper generic. Currying đáng giá khi API/cấu trúc yêu cầu cung cấp tham số theo từng tầng, nhiều chỗ muốn dùng các intermediate function khác nhau hoặc cần thao tác với một chuỗi unary function.

### Ranh giới của refactor

Nếu `currentPolicy` là entity mutable hoặc được load lại ở mỗi phần tử với yêu cầu thời gian thực, đổi sang snapshot có thể **thay đổi nghiệp vụ**. Trước khi refactor, quyết định rõ yêu cầu nhất quán của một batch và cách policy revision được ghi nhận trong kết quả.

## 37. Các lỗi hay gặp khi phân biệt partial và curry

| Lỗi/ngộ nhận | Vì sao sai | Cách diễn đạt đúng |
| --- | --- | --- |
| “Partial application và currying là một” | Một bên bind giá trị, bên kia đổi hình dạng hàm | Phân biệt thao tác với cấu trúc |
| “Partial application phải bind tham số đầu” | Có thể bind giữa/cuối | `bindSecond`, `bindMiddle3` |
| “Currying bắt buộc đã bind một giá trị” | Có thể curry mà chưa gọi tầng nào | `curry(f)` vẫn chờ mọi đối số |
| “Hàm gốc bị biến đổi sau partial” | Helper trả closure mới, không sửa hàm gốc | `g(b)=f(a0,b)` |
| “Lambda trả lambda luôn là partial application” | Chưa chắc có đối số gốc đã được cố định | Xét ngữ nghĩa input |
| “Curry luôn làm chương trình thuần” | Callback có thể I/O/mutation | Audit effect tại mỗi tầng |
| “BiFunction và Function lồng nhau có cùng chữ ký” | `apply(a,b)` khác `apply(a).apply(b)` | Chuyển bằng curry/uncurry |
| “Gọi curry là thực thi f ngay” | Helper có thể chỉ tạo lambda | Xem implementation và effects |
| “Truyền `expensive()` sẽ lazy vì factory trả lambda” | Java đánh giá đối số trước method call | Tách việc tính cấu hình |
| “Bind null luôn bị từ chối” | Helper generic có thể capture null | Nêu contract null/validation |
| “Currying được phép đổi thứ tự tham số tùy ý” | Thứ tự tầng vẫn gắn với nghĩa tham số | Thiết kế API và test |
| “`andThen` trên outer Function chạy sau kết quả cuối” | Outer trả Function trung gian | Ghép vào tầng cuối |
| “Dùng `final List` là closure bất biến” | List mutable qua alias | Snapshot/deep values |
| “DI repository là pure function” | Repository vẫn đọc state ngoài | Shell/port và pure core |
| “`==` chứng minh hai lambda tương đương” | Identity không phải ngữ nghĩa | Test kết quả trên input |
| “Hai curry/uncurry luôn cùng side effects” | Thời điểm/đường gọi có thể khác | Luật giá trị cần giả định thuần |
| “Currying luôn tối ưu hiệu năng” | Có thể boxing/nested closures | Đo workload |
| “Mọi lời gọi map chắc chắn chạy” | Stream lazy/short-circuit/optimization | Không giấu audit trong map |
| “Đã có function factory thì không cần transaction” | Closure không giải quyết DB concurrency | Versioned write/transaction |
| “Cùng policy record nghĩa là mới nhất” | Snapshot có thể stale | Lưu revision/refresh policy |

## 38. Checklist chọn và triển khai kỹ thuật

### Về ý nghĩa

- [ ] Có một hàm nhiều tham số gốc mà ta muốn **cố định bớt đối số**?
- [ ] Ta thực sự muốn **chuyển chữ ký** sang unary functions hay chỉ cần một factory đơn giản?
- [ ] Những đối số nào được cấp sớm, đối số nào thay đổi cho mỗi lần chạy?
- [ ] Cần bind tham số đầu/giữa/cuối; thứ tự tham số đã có ý nghĩa miền rõ?
- [ ] Có test chứng minh direct, partial và curried đồng nghĩa trên dữ liệu hợp lệ?
- [ ] Với hàm không giao hoán, có test tránh đảo thứ tự tham số?

### Về dữ liệu và hiệu ứng

- [ ] Các giá trị capture là immutable, không giữ List/Map/bean mutable qua alias?
- [ ] Factory có I/O, clock, random, log hoặc validation nào chạy ngay?
- [ ] Callback cuối có effect ẩn qua getter, repository hoặc service?
- [ ] Trong Stream, có dựa vào số lần `map`/`peek` được thực thi không?
- [ ] Khi policy đổi, rule đã cấu hình được refresh hay giữ revision cũ?
- [ ] Có boundary để kiểm tra stale data/version khi ghi kết quả?
- [ ] Thread safety/safe publication của callback và dữ liệu capture có rõ?
- [ ] Closure có giữ request/connection/secret lâu hơn cần thiết không?

### Về API và bảo trì

- [ ] Kiểu `Function<A,Function<B,R>>` còn đọc được với đội ngũ?
- [ ] `IntUnaryOperator` hoặc `BiFunction` có thể diễn đạt rõ hơn?
- [ ] Có thể dùng domain method có tên thay vì chuỗi helper generic không?
- [ ] Có tách lỗi cấu hình khỏi lỗi input/overflow không?
- [ ] Có test cho null, tham số sai, overflow và kết quả tại biên?
- [ ] Đã đo chi phí boxing/closure khi thật sự là bottleneck chưa?
- [ ] Lưu **dữ liệu policy** thay vì cố serialize lambda nếu cần audit/version?

## 39. Bài tập thực hành

### Bài 1 — Định nghĩa

Giải thích vì sao `Function<Integer,Function<Integer,Integer>>` biểu diễn một hàm curried, trong khi `IntUnaryOperator addFive` chỉ là một hàm đã áp dụng một phần.

### Bài 2 — Cố định tham số thứ nhất

Với `BiFunction<Integer,Integer,Integer> sum=Math::addExact`, hãy viết helper tạo `Function<Integer,Integer>` cộng 12.

### Bài 3 — Cố định tham số thứ hai

Với `subtract(a,b)=a-b`, hãy tạo hàm `x -> x - 7` mà **không** viết lại phép trừ bên trong callback.

### Bài 4 — So sánh hai vị trí

`bindFirst(subtract,10)` và `bindSecond(subtract,10)` cho giá trị nào khi input bằng 3?

### Bài 5 — Curry và chưa bind

Giải thích vì sao sau khi gọi `curry(add)`, ta chưa thể nói rằng tham số 5 đã được cố định.

### Bài 6 — Curry một BiFunction

Viết type và cách dùng generic `curry` để chuyển `BiFunction<String,String,String>` thành `Function<String,Function<String,String>>`.

### Bài 7 — Uncurry

Từ `Function<String,Function<Integer,String>>` tạo lại `BiFunction<String,Integer,String>` bằng helper `uncurry`.

### Bài 8 — Curry ba tham số

Với `TriFunction<String,String,String,String> surround` có nội dung `prefix + text + suffix`, hãy gọi qua `curry3` để tạo `"[Java]"`.

### Bài 9 — Bind tham số ở giữa

Với `evaluate(policy,bonus,submission)`, hãy tạo `BiFunction<Policy,Submission,Decision>` có bonus cố định 5.

### Bài 10 — Thứ tự kiểu

Giải thích khác biệt giữa `Function<A,Function<B,R>>` và `Function<B,Function<A,R>>`. Có tự động hoán đổi tham số được không?

### Bài 11 — Compose vào tầng cuối

Một hàm `curriedAdd` có kiểu `Function<Integer,Function<Integer,Integer>>`. Hãy tạo hàm `Function<Integer,String>` với giá trị đầu là cộng 5 rồi thêm prefix “Total: ”.

### Bài 12 — Closure capture List

Một closure capture một `ArrayList<String>`; caller thêm phần tử sau khi tạo. Kết quả với cùng input có thể đổi không? Cách sửa?

### Bài 13 — Effectively final

Biến local `List<String> data` không bị gán lại nhưng callback gọi `data.add(x)`. Nó có phải hàm thuần không?

### Bài 14 — Thời điểm thực thi

Nếu `curry(f)` chỉ trả lambda không gọi `f`, thì `f` được thực thi khi nào đối với biểu thức `curry(f).apply(a).apply(b)`?

### Bài 15 — Đối số đắt

`addBy(expensive())` có trì hoãn chạy `expensive` đến khi gọi `applyAsInt` không? Vì sao?

### Bài 16 — Validation

Nếu factory `discountWith(150)` kiểm tra policy ngay, lỗi phát sinh lúc nào? Nếu chỉ callback bên trong kiểm tra thì sao?

### Bài 17 — Quy tắc chấm điểm

Với policy đạt 70/100, bonus 5 và raw 68, điểm cuối và trạng thái là gì?

### Bài 18 — So sánh hai policy

Với raw 68, bonus 5, policy standard đạt 70 và advanced đạt 85, kết quả `passed` tương ứng là gì?

### Bài 19 — Clamp điểm

Với raw 99, bonus 5, maximum 100, tại sao điểm cuối là 100 chứ không phải 104?

### Bài 20 — Test luật

Viết một test để kiểm tra `uncurry(curry(f)).apply(a,b)` bằng `f.apply(a,b)` với nhiều số nguyên nhỏ hợp lệ.

### Bài 21 — Overflow

`evaluate(policy,Integer.MAX_VALUE,submissionRaw68)` xử lý thế nào nếu dùng `Math.addExact`?

### Bài 22 — Concurrency

Một closure đã bind policy nhưng đọc `HashMap` mutable ở mỗi invocation. Có thể coi toàn bộ hành vi độc lập thread không?

### Bài 23 — Lazy Stream

Callback được tạo bằng partial application rồi truyền vào `Stream.map`. Có thể ghi audit chắc chắn cho từng phần tử trong callback không?

### Bài 24 — Performance

Khi cần xử lý hàng triệu `int`, giữa `Function<Integer,Integer>` curried và `IntUnaryOperator` đã cấu hình, nên đánh giá điều gì?

### Bài 25 — Kiến trúc

Một service vừa nạp policy từ DB, vừa chấm điểm, vừa lưu kết quả. Hãy xác định phần nào có thể tách thành `Function<Submission,Decision>` thuần theo snapshot và phần nào thuộc shell.

### Bài 26 — Chọn kỹ thuật

Một method có ba tham số chỉ gọi một lần. Có nên mặc định curry nó thành ba tầng không? Trình bày ưu, nhược.

## 40. Hướng dẫn giải bài tập

**Bài 1.** `Function<Integer,Function<Integer,Integer>>` nhận một Integer rồi trả Function nhận Integer thứ hai: hình dạng curried. `addFive` đã giữ một đối số cụ thể và chỉ còn chờ số nguyên khác: hành vi sau partial application. Hai khái niệm liên hệ nhưng không trùng định nghĩa.

**Bài 2.** `Function<Integer,Integer> add12=bindFirst(sum,12);`, trong đó helper bindFirst nhận một `BiFunction` và giá trị cố định. `add12.apply(3)=15`.

**Bài 3.** Dùng `Function<Integer,Integer> minusSeven=bindSecond(subtract,7);`. Đây là partial application vào tham số thứ hai.

**Bài 4.** `bindFirst(subtract,10).apply(3)=7`; `bindSecond(subtract,10).apply(3)=-7`. Phép trừ không giao hoán.

**Bài 5.** `curry(add)` chỉ chuyển hình dạng sang `A→(B→R)`. Đến khi gọi `.apply(5)` thì giá trị 5 mới được bind vào tầng đầu.

**Bài 6.** `Function<String,Function<String,String>> curried=curry(join);`, gọi `curried.apply("[INFO] ").apply("Ready")`. `join` là `BiFunction<String,String,String>`.

**Bài 7.** `BiFunction<String,Integer,String> binary=uncurry(curried);`. Lời gọi `binary.apply("x",3)` tương đương `curried.apply("x").apply(3)` trên input hợp lệ và nếu callback thuần.

**Bài 8.** `curry3(surround).apply("[").apply("Java").apply("]")` → `"[Java]"`.

**Bài 9.** `BiFunction<Policy,Submission,Decision> fixed=bindMiddle3(direct,5);` với `direct` kiểu `TriFunction<Policy,Integer,Submission,Decision>`.

**Bài 10.** Hai kiểu nhận tham số theo thứ tự khác nhau. Không thể hoán đổi tự động nếu không xây phép chuyển đổi như `b -> a -> f.apply(a).apply(b)`; với tác dụng phụ và evaluation timing còn phải xét thêm.

**Bài 11.** `Function<Integer,String> show=curriedAdd.apply(5).andThen(n -> "Total: "+n);`. `andThen` trên hàm đã bind mới áp vào giá trị số cuối.

**Bài 12.** Có, List mutable thay đổi sẽ khiến callback đọc trạng thái mới. Snapshot bằng `List.copyOf` khi phần tử immutable và việc copy được thực hiện trên nguồn ổn định; với bean mutable cần snapshot sâu theo field cần thiết.

**Bài 13.** Không thuần: mutation của List là side effect quan sát được. Effectively final chỉ cấm gán lại biến local được capture.

**Bài 14.** Khi gọi `apply(b)` ở tầng cuối, nếu implementation curry chỉ chứa `return a -> b -> f.apply(a,b)`. Nhưng factory/đối số có thể có hiệu ứng riêng trước đó; phải đọc code.

**Bài 15.** Không. Java đánh giá `expensive()` trước khi gọi `addBy`. Factory trả lambda không làm việc tính đối số trở thành lazy.

**Bài 16.** Factory validate sớm sẽ ném exception khi gọi `discountWith(150)`. Nếu validate ở callback, có thể tạo function nhưng chỉ lỗi khi gọi `applyAsLong`.

**Bài 17.** `68+5=73`, không vượt max 100; vì `73≥70` nên `passed=true`.

**Bài 18.** Cùng điểm cuối 73. Standard ngưỡng 70 cho `true`, advanced ngưỡng 85 cho `false`.

**Bài 19.** Công thức giới hạn `min(maxScore, rawScore+bonus)` cho `min(100,104)=100`.

**Bài 20.** Duyệt các cặp `a,b` nhỏ, so `f.apply(a,b)` và `uncurry(curry(f)).apply(a,b)` bằng `assertEquals`. Với arithmetic checked, chọn miền không tràn hoặc test exception tương đương.

**Bài 21.** `Math.addExact(68,Integer.MAX_VALUE)` tràn `int` và ném `ArithmeticException`, không quay vòng sang số âm.

**Bài 22.** Không. Map mutable có thể thay dưới chân closure; cần snapshot cấu hình bất biến với quy tắc đồng bộ/safe publication phù hợp.

**Bài 23.** Không. `Stream.map` là intermediate lazy; tùy terminal và optimization callback có thể không chạy cho mọi phần tử. Audit bắt buộc phải là hiệu ứng riêng ở shell với hợp đồng số lần thực thi.

**Bài 24.** Đo boxing/unboxing, allocation/closure, JIT, throughput, GC, readability và behavior. `IntUnaryOperator` có thể tránh boxing trong vòng xử lý primitive; không suy benchmark nếu chưa đo.

**Bài 25.** `[R]` tải policy và bài làm, snapshot và validate; `[P]` dùng `evaluate(policy,bonus,submission)` hoặc function đã bind; `[W]` lưu/audit. DB write vẫn cần transaction/version nếu có writer cạnh tranh.

**Bài 26.** Không cần mặc định. Currying có thể hữu ích khi cần nhận cấu hình qua từng tầng hoặc nhiều intermediate function, nhưng method trực tiếp thường rõ, ít loại generic và dễ debug hơn với lời gọi một lần.

## 41. Tổng kết

**Partial application** và **currying** là hai công cụ gần nhau trong hợp thành hàm, nhưng có mục đích khác:

- **Partial application:** giữ trước một hay nhiều **giá trị đối số** của phép tính, tạo hàm chờ các đối số còn thiếu. Có thể bind tham số **đầu, giữa hoặc cuối**; không cần curry hóa toàn bộ hàm.
- **Currying:** biến một hàm nhiều tham số như \(f:A\times B\rightarrow C\) thành chuỗi hàm một tham số \(A\rightarrow(B\rightarrow C)\). Bản thân thao tác chuyển đổi **không bắt buộc bind giá trị nào**.
- **Kết hợp:** một khi hàm đã curry hóa, gọi các tầng đầu với đối số cụ thể là một cách áp dụng một phần; nhưng đó **không phải cách duy nhất** làm partial application.

Trong Java 17+, `BiFunction`, `Function`, `TriFunction` tự định nghĩa, closure và các helper `bindFirst`/`bindSecond`/`curry`/`uncurry` giúp hiện thực các mô hình đó. `compose` và `andThen` cần gắn đúng **tầng kiểu**: gọi trên hàm ngoài sẽ biến đổi kết quả dạng Function trung gian, còn muốn định dạng `Decision`/`Integer` cuối cùng thì ghép ở hàm **sau khi đã bind những tham số cần thiết**.

Các luật tương đương như \(uncurry(curry(f))(a,b)=f(a,b)\) có ý nghĩa rõ nhất với **hàm thuần** và miền đầu vào hợp lệ. Lambda trả lambda không xóa side effect, không bảo đảm dữ liệu capture bất biến, không tạo transaction và không thay đổi việc Java đánh giá đối số theo giá trị. Khi chính sách đến từ DB/clock hoặc state mutable, hãy nêu rõ snapshot, phiên bản, thời điểm cập nhật, xử lý lỗi và trách nhiệm của tầng I/O.

**Nguyên tắc cuối:** hãy hỏi **“Mình đang đổi hình dạng hàm hay đang cố định một số đối số? Những đối số nào đã có giá trị? Bước nào thực thi ngay, bước nào chạy lúc gọi hàm? Các giá trị capture có ổn định và thuần theo hợp đồng không?”**. Trả lời được bốn câu hỏi ấy là nền tảng để sử dụng partial application và currying **đúng nghĩa, dễ kiểm thử và không lạm dụng** trong thiết kế phần mềm.




