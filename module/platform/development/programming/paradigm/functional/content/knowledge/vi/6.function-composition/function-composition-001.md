# Hợp thành hàm (composition) và điều kiện khớp kiểu đầu vào–đầu ra

Trong lập trình hàm, một bài toán lớn thường được giải bằng **những phép biến đổi nhỏ, có đầu vào–đầu ra rõ ràng**, sau đó nối chúng thành một luồng xử lý. Ta gọi phép nối ấy là **hợp thành hàm** (*function composition*). Đây không đơn thuần là cách viết ngắn một biểu thức; nó là công cụ để thiết kế API dễ kiểm tra kiểu, dễ kiểm thử, và giảm nhu cầu lưu trạng thái trung gian có thể bị sửa.

Hãy hình dung hệ thống nhận chuỗi mã hàng `"  java  "`, chuẩn hóa thành `"JAVA"`, tìm giá và định dạng báo giá:

~~~text
"  java  "
    |
    v
strip()                  String -> String
    |
    v
"java"
    |
    v
upperCase()              String -> String
    |
    v
"JAVA"
    |
    v
lookupPrice()            String -> Optional<Money>
    |
    v
Some(Money) / None
    |
    v
formatOrExplain()        Optional<Money> -> String
~~~

Một điểm quan trọng: không phải cứ có hai hàm là nối được trực tiếp. **Giá trị trả về của hàm trước phải tương thích với kiểu tham số mà hàm sau đòi hỏi.** Ví dụ `String -> Integer` không thể nối thẳng với `Boolean -> String` nếu thiếu một phép chuyển đổi có nghĩa.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối các nền tảng *pure function, dữ liệu bất biến, hàm bậc cao*, và tạo tiền đề để hiểu *Functor/Monad, lazy evaluation, xử lý tác dụng phụ* cũng như đánh đổi khi dùng phong cách hàm trong Java.

**Kết quả học tập**

- Đọc và viết đúng ký hiệu \(g\circ f\), hiểu thứ tự thực thi \(f\) trước, \(g\) sau.
- Kiểm tra điều kiện ghép nối bằng kiểu `A -> B`, `B -> C` và quan hệ kiểu con trong Java.
- Dùng `java.util.function.Function<T,R>`, `.andThen()`, `.compose()` và `Function.identity()` đúng ngữ nghĩa.
- Phân biệt **khớp kiểu**, **khớp miền giá trị**, và **khớp ý nghĩa nghiệp vụ**.
- Nêu và kiểm chứng các luật **đơn vị** và **kết hợp** của phép hợp thành, đồng thời hiểu chúng không cho phép đảo thứ tự tùy tiện.
- Giải thích lỗi thường gặp do generics, boxing/unboxing, `null`, exception và callback có tác dụng phụ.
- Hợp thành các bước có thể thất bại bằng `Optional.map`/`flatMap` hoặc một kiểu `Result` có lỗi tường minh.
- Xây chương trình Java 17 tự chứa, kiểm thử với JUnit Jupiter và bài tập theo nhiều mức độ.

Các đoạn code dùng **Java 17**. Những đoạn được ghi *minh họa lỗi biên dịch* là ví dụ **không được đặt nguyên xi vào tệp Java chạy**.

## 1. Tư duy “đầu ra của bước này là đầu vào của bước tiếp theo”

Trong phong cách mệnh lệnh, ta có thể viết:

~~~java
String input = "  java  ";
String stripped = input.strip();
String upper = stripped.toUpperCase(java.util.Locale.ROOT);
int length = upper.length();

System.out.println(length); // 4
~~~

Đây là code hợp lệ và dễ đọc. Nhưng ba phép biến đổi có thể được diễn đạt như **ba hàm riêng**, không cần phụ thuộc vào biến dùng chung:

~~~java
java.util.function.Function<String, String> strip = String::strip;
java.util.function.Function<String, String> upper =
    value -> value.toUpperCase(java.util.Locale.ROOT);
java.util.function.Function<String, Integer> length = String::length;

java.util.function.Function<String, Integer> pipeline =
    strip.andThen(upper).andThen(length);

System.out.println(pipeline.apply("  java  ")); // 4
~~~

Ở đây:

~~~text
strip  : String -> String
upper  : String -> String
length : String -> Integer

pipeline : String -> Integer
~~~

Các biến `stripped`, `upper` có thể hữu ích khi debug; viết dưới dạng pipeline làm nổi bật **quan hệ giữa các bước**. Hai cách không đối lập tuyệt đối: có thể dùng biến trung gian để diễn giải, rồi đóng gói thành hàm tái sử dụng.

### 1.1. Vì sao ghép những hàm nhỏ?

Hàm nhỏ có:

- **Hợp đồng hẹp:** một đầu vào, một đầu ra dễ mô tả.
- **Tính tái sử dụng:** chuẩn hóa chuỗi có thể dùng trong nhiều đường xử lý.
- **Khả năng kiểm thử độc lập:** kiểm `strip`, `upper`, `length` trước khi kiểm pipeline.
- **Khả năng thay thế có kiểm soát:** thay bước định dạng mà không sửa logic parse.
- **Khả năng suy luận cục bộ:** khi các hàm thuần, kết quả không phụ thuộc lịch sử gọi.

Tuy nhiên, chia thành hàng chục hàm không có tên rõ chỉ để “có nhiều hàm” có thể **làm code khó đọc hơn**. Hợp thành tốt cần cả kiểu, tên, ngữ nghĩa và ranh giới tác dụng phụ.

## 2. Ký hiệu toán học: \(g\circ f\) là gì?

Giả sử:

\[
f:A\to B,\qquad g:B\to C.
\]

Phép hợp thành \(g\circ f\) là một hàm mới:

\[
g\circ f:A\to C,
\]

được định nghĩa bởi:

\[
(g\circ f)(x)=g(f(x)).
\]

**Thứ tự thực thi là từ trong ra ngoài:** tính `f(x)` trước, sau đó chuyển kết quả cho `g`. Dấu \(\circ\) được đọc là **“g hợp thành với f”**, không có nghĩa gọi `g` trước.

~~~text
      f                 g
A ----------> B ----------------> C
|                                ^
|           g ∘ f                |
+--------------------------------+
~~~

### 2.1. Ví dụ trên số nguyên

Cho:

\[
f(x)=x+3,\qquad g(y)=2y.
\]

Khi đó:

\[
(g\circ f)(5)=g(f(5))=g(8)=16.
\]

Trong khi:

\[
(f\circ g)(5)=f(g(5))=f(10)=13.
\]

Hai phép đều hợp lệ về kiểu `Integer -> Integer`, nhưng **không bằng nhau**. Hợp thành hàm nhìn chung **không giao hoán**.

~~~java
java.util.function.Function<Integer, Integer> addThree = x -> x + 3;
java.util.function.Function<Integer, Integer> timesTwo = x -> 2 * x;

System.out.println(addThree.andThen(timesTwo).apply(5)); // 16
System.out.println(timesTwo.andThen(addThree).apply(5)); // 13
~~~

### 2.2. “Kết quả đầu ra” khác “kiểu đầu ra”

Ký hiệu `f: A -> B` nói rằng **kiểu kết quả của f là B**. Nó không khẳng định mọi giá trị `B` đều có thể xuất hiện, hoặc `g` sẽ xử lý đúng mọi giá trị `B` nếu `g` có **tiền điều kiện chưa đưa vào kiểu**.

Ví dụ:

~~~text
f : String -> Integer     // f có thể trả 0
g : Integer -> Integer    // g thực hiện 100 / x
~~~

Tuy `Integer` khớp `Integer`, pipeline vẫn có thể gặp chia cho 0. Ta cần phân biệt:

1. **Type compatibility:** biên dịch có ghép được không?
2. **Domain validity:** kết quả có nằm trong miền được hàm sau xử lý hợp lệ không?
3. **Business semantics:** thứ tự và ý nghĩa biến đổi có đúng yêu cầu không?

## 3. Điều kiện khớp kiểu cơ bản

Với:

\[
f:A\to B,\quad g:C\to D,
\]

ta có thể tạo \(g\circ f\) nếu giá trị loại `B` **có thể truyền hợp lệ** vào tham số kiểu `C` của `g`.

Trong hệ kiểu đơn giản, ta thường ghi `B = C`. Trong Java có **quan hệ kiểu con và conversion hợp lệ**, nên điều kiện có thể rộng hơn: kết quả của `f` cần **gán/nhận được vào đầu vào** của `g` theo ràng buộc API generic và static type.

### 3.1. Bằng kiểu đúng nhau

~~~java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, String> label = number -> "N=" + number;

Function<String, String> describe =
    parse.andThen(label);

System.out.println(describe.apply("42")); // N=42
~~~

Đầu ra của `parse` là `Integer`; đầu vào của `label` cũng là `Integer`.

### 3.2. Kiểu không khớp: không thể ghép trực tiếp

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Boolean, String> labelBoolean = b -> b ? "YES" : "NO";

// KHÔNG BIÊN DỊCH:
// Function<String, String> invalid = parse.andThen(labelBoolean);
~~~

Lý do: `labelBoolean` nhận `Boolean`, trong khi `parse` trả `Integer`.

Cách đúng là **định nghĩa một phép biến đổi có nghĩa**:

~~~java
Function<Integer, Boolean> isPositive = x -> x > 0;
Function<String, String> valid =
    parse.andThen(isPositive).andThen(labelBoolean);

System.out.println(valid.apply("7")); // YES
~~~

Không nên ép kiểu `Integer` sang `Boolean` hoặc đổi mọi kiểu thành `Object` để “né compiler”: làm vậy bỏ đi lợi ích kiểm chứng giao diện của pipeline.

### 3.3. Kiểu con có thể được chấp nhận

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> showNumber =
    n -> "Number=" + n;

Function<String, String> pipeline =
    parse.andThen(showNumber);
~~~

`Integer` là một loại `Number`; `showNumber` nhận được giá trị `Integer`. Lưu ý cách Java **kiểm tra generic compatibility** không đồng nghĩa mọi parameterized type đều covariant; việc ghép được ở đây nhờ chữ ký biến thiên kiểu của `Function.andThen`.

### 3.4. Bảng phân tích kiểu

| Hàm thứ nhất `f` | Hàm thứ hai `g` | `g ∘ f` trực tiếp? | Lý do |
| --- | --- | --- | --- |
| `String -> Integer` | `Integer -> Boolean` | Có | `Integer` trùng |
| `String -> Integer` | `Number -> String` | Có | `Integer` có thể là `Number` |
| `String -> Number` | `Integer -> String` | Không an toàn | `Number` có thể là `Double` |
| `String -> Optional<Integer>` | `Integer -> String` | Không | Cần xử lý context `Optional` |
| `String -> Integer` | `Boolean -> String` | Không | Thiếu phép `Integer -> Boolean` |
| `Order -> Money` | `Money -> Receipt` | Có về type | Vẫn phải kiểm nghiệp vụ và invariant |

**Quy tắc kiểm nhanh:** đọc từ trái qua phải và hỏi “giá trị do bước hiện tại trả ra có chắc là loại mà bước sau nhận được không?”. Đừng chỉ nhìn **tên hàm**.

## 4. `Function<T,R>` trong Java: hàm như một giá trị

`java.util.function.Function<T,R>` là một **functional interface** có phương thức chính:

~~~java
R apply(T input);
~~~

Tham số generic `T` là **input type**, `R` là **result type**.

~~~java
Function<String, Integer> count = String::length;
int n = count.apply("FP"); // 2
~~~

Ta có thể gán một lambda/method reference cho biến, truyền nó vào method khác, hoặc trả nó ra như một giá trị. Đó là nền tảng **hàm bậc cao**.

### 4.1. `andThen`: làm bước hiện tại trước

~~~java
Function<String, String> trim = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> pipeline = trim.andThen(count);
System.out.println(pipeline.apply("  FP  ")); // 2
~~~

Trong lời gọi `trim.andThen(count)`:

~~~text
input -> trim -> count -> output
~~~

`andThen(after)` có thể được đọc là: **“làm chính tôi, rồi làm after”**.

### 4.2. `compose`: làm bước được truyền vào trước

~~~java
Function<String, String> trim = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> pipeline = count.compose(trim);
System.out.println(pipeline.apply("  FP  ")); // 2
~~~

Trong `count.compose(trim)`:

~~~text
input -> trim -> count -> output
~~~

`compose(before)` có thể được đọc là: **“làm before, rồi làm chính tôi”**.

### 4.3. Hai cách diễn đạt cùng một phép

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> count = String::length;

Function<String, Integer> a = strip.andThen(count);
Function<String, Integer> b = count.compose(strip);

System.out.println(a.apply(" abc ")); // 3
System.out.println(b.apply(" abc ")); // 3
~~~

Về toán học, cả hai là \(count\circ strip\). Trong Java, đó là các **đối tượng `Function`** được tạo từ lời gọi API, không yêu cầu `a == b` hay `a.equals(b)` theo object identity.

### 4.4. `andThen` và `compose` không thực hiện ngay

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
Function<String, Integer> pipeline = strip.andThen(length);
// Chưa có chuỗi đầu vào, nên chưa chạy strip/length.

int result = pipeline.apply(" hi "); // Lúc này mới chạy.
~~~

Việc **tạo function pipeline** khác việc **áp dụng pipeline cho dữ liệu**. Điều này quan trọng khi trong callback có I/O hoặc khi pipeline được thực thi nhiều lần.

## 5. Thứ tự từ trong ra ngoài và từ trái qua phải

Hai ký hiệu diễn đạt cùng thứ tự:

~~~text
Toán học: h(g(f(x)))
Hợp thành: h ∘ g ∘ f
Luồng dữ liệu: x -> f -> g -> h
~~~

Trong Java:

~~~java
Function<String, String> f = String::strip;
Function<String, String> g =
    s -> s.toUpperCase(java.util.Locale.ROOT);
Function<String, Integer> h = String::length;

Function<String, Integer> forward =
    f.andThen(g).andThen(h);

Function<String, Integer> backward =
    h.compose(g).compose(f);

System.out.println(forward.apply("  hello "));  // 5
System.out.println(backward.apply("  hello ")); // 5
~~~

### 5.1. Vì sao `h.compose(g).compose(f)` đúng?

`h.compose(g)` là \(h\circ g\). Sau đó `(h∘g).compose(f)` là \((h\circ g)\circ f\), cùng thứ tự với \(h\circ(g\circ f)\). Không được hiểu `.compose()` như `.andThen()` rồi đảo nhầm.

### 5.2. Cách nhớ

| Java | Hàm chạy trước | Hàm chạy sau |
| --- | --- | --- |
| `f.andThen(g)` | `f` | `g` |
| `g.compose(f)` | `f` | `g` |
| `f.andThen(g).andThen(h)` | `f` | `g`, rồi `h` |
| `h.compose(g).compose(f)` | `f` | `g`, rồi `h` |

Khi đọc code trong một pipeline dài, hãy vẽ sơ đồ **đường đi của giá trị** thay vì cố nhớ vị trí dấu ngoặc.

## 6. Variance trong `Function`: tại sao `Integer -> Number` ghép được?

Chữ ký rút gọn từ Java `Function`:

~~~java
// Phương thức mặc định trên Function<T,R>:
// <V> Function<T,V> andThen(
//     Function<? super R, ? extends V> after);
//
// <V> Function<V,R> compose(
//     Function<? super V, ? extends T> before);
~~~

Hai wildcard có chủ đích:

- `? super R`: hàm sau có thể nhận **R hoặc một kiểu cha của R**.
- `? extends V`: hàm sau có thể trả **V hoặc một kiểu con của V**.

Đây là một ứng dụng của nguyên tắc thực dụng **“đầu vào được tiêu thụ, đầu ra được tạo”** (*consumer super, producer extends*), thường được gọi là **PECS**.

### 6.1. Bước sau được phép nhận kiểu rộng hơn

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> label = n -> "[" + n + "]";

Function<String, String> output = parse.andThen(label);
System.out.println(output.apply("17")); // [17]
~~~

`label` nhận `Number` nên nó nhận được một `Integer`. Đây là **an toàn kiểu** mà không cần cast.

### 6.2. Bước sau không được giả định kiểu hẹp hơn

~~~java
Function<String, Number> choose = s ->
    s.contains(".")
        ? (Number) Double.valueOf(s)
        : Integer.valueOf(s);
Function<Integer, String> intOnly = i -> "int=" + i;

// KHÔNG BIÊN DỊCH:
// Function<String, String> wrong = choose.andThen(intOnly);
~~~

Kết quả của `choose` có thể là `Double`, không thể chuyển cho function chỉ nhận `Integer`.

Sửa theo yêu cầu:

~~~java
Function<Number, String> anyNumber = n -> "number=" + n;
Function<String, String> safe = choose.andThen(anyNumber);
~~~

Hoặc đưa **kiểm tra kiểu** thành bước tường minh trả `Optional<Integer>`/`Result<Integer>` nếu nghiệp vụ thật sự chỉ chấp nhận số nguyên.

### 6.3. Generics Java bất biến ở vị trí type argument

Không được suy:

~~~java
// KHÔNG BIÊN DỊCH:
// List<Number> numbers = new ArrayList<Integer>();
~~~

`List<Integer>` không phải subtype của `List<Number>` vì có thể cho phép thêm một `Double` vào list vốn chỉ nhận `Integer`. Các wildcard trong `Function.andThen/compose` được thiết kế để **cho phép ghép an toàn khi input/output phù hợp**, không thay đổi quy tắc bất biến của Java generics nói chung.

## 7. Type compatibility không thay hợp đồng miền giá trị

Giả sử:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> reciprocal = n -> 100 / n;

Function<String, Integer> pipeline =
    parse.andThen(reciprocal);
~~~

Pipeline **biên dịch được** vì `Integer` khớp `Integer`. Nhưng:

~~~text
pipeline.apply("5")   -> 20
pipeline.apply("0")   -> ArithmeticException
pipeline.apply("abc") -> NumberFormatException
~~~

Điều kiện về kiểu là **cần**, nhưng **chưa đủ** để hàm tổng hợp được xác định trên mọi `String`.

### 7.1. Ba hợp đồng cần đánh giá

| Hợp đồng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Kiểu | Output của `f` có truyền vào `g` được không? | `Integer` có thể đi vào `Number` |
| Miền | Mọi output có nằm trong miền `g` chấp nhận không? | `100 / n` cần `n != 0` |
| Ngữ nghĩa | Thứ tự biến đổi có đúng chính sách không? | Tax sau discount hay trước? |

Trong các hệ thống có dữ liệu ngoài không đáng tin, ta nên đưa ranh giới lỗi vào kiểu như `Optional`, `Result`, hoặc validated domain object thay vì buộc mọi caller nhớ hàng loạt tiền điều kiện ngầm.

## 8. Hàm đồng nhất (`identity`) và luật đơn vị

**Hàm đồng nhất** trên kiểu `A` là:

\[
id_A:A\to A,\qquad id_A(x)=x.
\]

Nó không sửa, không thêm, không xóa ý nghĩa của giá trị.

Với \(f:A\to B\):

\[
f\circ id_A=f
\quad\text{và}\quad
id_B\circ f=f.
\]

Nói cách khác, ghép `identity` **trước** hay **sau** một phép biến đổi không đổi kết quả.

Java có:

~~~java
import java.util.function.Function;

Function<String, String> id = Function.identity();
Function<String, Integer> length = String::length;

Function<String, Integer> left = id.andThen(length);
Function<String, Integer> right =
    length.andThen(Function.identity());

System.out.println(left.apply("FP"));  // 2
System.out.println(right.apply("FP")); // 2
~~~

### 8.1. Luật trên **giá trị**, không trên object `Function`

~~~java
Function<String, Integer> first = String::length;
Function<String, Integer> second =
    first.andThen(Function.identity());

System.out.println(first.apply("abc").equals(second.apply("abc")));
// true
~~~

Không có yêu cầu `first == second` hoặc `first.equals(second)` phải đúng. Java không định nghĩa `Function.equals` như một phép chứng minh tương đương toán học giữa hai lambda.

### 8.2. Identity dùng khi nào?

- Tạo một pipeline mặc định **không biến đổi** nếu không có bước tùy chọn.
- Làm phần tử trung hòa khi **fold** danh sách functions bằng phép hợp thành.
- Kiểm thử luật của một implementation `map`/`compose`.
- Đặt một hàm `Function<T,T>` rõ ràng ở API cần biến đổi tùy chọn.

~~~java
static <T> Function<T, T> combine(
        java.util.List<Function<T, T>> steps) {
    Function<T, T> result = Function.identity();
    for (Function<T, T> step : steps) {
        result = result.andThen(step);
    }
    return result;
}
~~~

Hàm này áp dụng cho **các bước đồng kiểu `T -> T`**; nó không tự biểu diễn được pipeline có các bước chuyển `String -> Integer -> Boolean` bằng một `List<Function<T,T>>`.

## 9. Tính kết hợp (*associativity*) của composition

Với:

\[
f:A\to B,\quad g:B\to C,\quad h:C\to D,
\]

ta có:

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Với mọi \(x\in A\) được các bước xử lý hợp lệ, hai vế cùng là:

\[
h(g(f(x))).
\]

### 9.1. Cách viết trong Java

~~~java
Function<String, String> f = String::strip;
Function<String, Integer> g = String::length;
Function<Integer, String> h = n -> "Length=" + n;

Function<String, String> left =
    f.andThen(g).andThen(h);

Function<String, String> right =
    f.andThen(g.andThen(h));

System.out.println(left.apply("  abc  "));  // Length=3
System.out.println(right.apply("  abc  ")); // Length=3
~~~

Ta **thay cách đặt ngoặc**, không thay thứ tự của `f`, `g`, `h`.

### 9.2. Tính kết hợp không phải tính giao hoán

~~~text
Associativity:
  (f then g) then h == f then (g then h)
  Thứ tự vẫn là f -> g -> h.

Commutativity:
  f then g == g then f
  Không đúng nói chung.
~~~

Ví dụ `add(3)` và `multiply(2)` cho kết quả khác nhau nếu đảo thứ tự, như phần 2.

### 9.3. Vì sao luật kết hợp quan trọng?

- Pipeline dài có thể chia thành các **pipeline con**.
- Một nhóm có thể phụ trách `normalize`, nhóm khác phụ trách `classify`.
- Ta có thể tổ chức code thành module mà không thay **thứ tự các phép biến đổi**.
- Với những hàm thuần và được xác định trên miền phù hợp, có thể **reason bằng phép thay thế biểu thức**.

Tuy vậy, luật toán học **không cam kết** mọi cách tối ưu runtime, parallelization hoặc xử lý exception đều tương đương. Việc ghép nhóm giữ thứ tự hàm **khác** việc chạy các hàm độc lập ở nhiều thread hoặc bỏ qua callback.

## 10. Vì sao composition không cho phép đảo thứ tự?

Trong nghiệp vụ:

~~~text
subtotal: 100 đơn vị
discount: 10%
tax:      8%
~~~

**Quy tắc A**: giảm giá rồi tính thuế trên net:

~~~text
100 - 10 = 90
VAT trên 90 = 7,2
Tổng trước rounding = 97,2
~~~

**Quy tắc B**: tính thuế trên subtotal rồi giảm 10 đơn vị:

~~~text
VAT trên 100 = 8
100 + 8 - 10 = 98
~~~

Các bước có thể cùng nhận/trả một kiểu `Money` nhưng **thứ tự policy** tạo giá trị khác nhau. Nếu tính bằng đơn vị tiền nhỏ nhất, phải định nghĩa rõ điểm làm tròn trước khi kết luận số cuối.

### 10.1. Ví dụ code làm rõ chiều

~~~java
Function<Integer, Integer> subtractTen = x -> x - 10;
Function<Integer, Integer> addEight = x -> x + 8;

System.out.println(
    subtractTen.andThen(addEight).apply(100)
); // 98
~~~

Ví dụ số học này chỉ diễn tả **thứ tự hai phép cộng/trừ hằng số**; một VAT thật phải tính trên tax base và dùng rounding policy riêng.

### 10.2. Khớp kiểu không chứng minh thay thế được

Hai hàm có cùng chữ ký `Money -> Money` nhưng một hàm hiểu input là **subtotal chưa thuế**, hàm kia hiểu input là **tổng đã bao gồm VAT**. Ghép được theo compiler chưa bảo đảm logic đúng. Nếu miền phức tạp, dùng **kiểu domain khác nhau** như `Subtotal`, `DiscountedAmount`, `TaxedTotal`, hoặc một policy value rõ.

## 11. Tính thuần khiết làm hợp thành dễ suy luận

Hai bước:

~~~java
Function<String, String> strip = String::strip;
Function<String, String> upper =
    s -> s.toUpperCase(java.util.Locale.ROOT);
~~~

Với input khác null và `String` ổn định, chúng **không sửa input** và không đọc trạng thái bên ngoài. Phép hợp thành:

~~~java
Function<String, String> normalized =
    strip.andThen(upper);
~~~

cho cùng giá trị với cùng input. Điều này hỗ trợ:

- **Test bằng bảng input–output**.
- **Hợp thành các hàm con** rồi dùng lại nhiều nơi.
- **Memoization có điều kiện** nếu key/value bất biến.
- **Reasoning cục bộ** mà không cần quan sát database hoặc clock.

### 11.1. Callback có side effect vẫn có thể được hợp thành

~~~java
Function<Integer, Integer> logged = x -> {
    System.out.println("Processing " + x);
    return x + 1;
};

Function<Integer, Integer> doubled = x -> x * 2;
Function<Integer, Integer> pipeline =
    logged.andThen(doubled);
~~~

Java **không cấm** hàm có side effect. Nhưng gọi `pipeline.apply(3)` sẽ ghi log. Việc thay pipeline bằng kết quả số, cache nó hoặc thực thi lại có thể đổi số lần logging; **type correctness không đồng nghĩa purity**.

### 11.2. Đừng đặt I/O bắt buộc trong pipeline tính toán

Nếu `map`/`Stream` chỉ nhằm tính giá trị, việc ghi database hoặc gửi email trong callback tạo coupling về **thứ tự, số lần thực thi và retry**. Một cách kiến trúc thực tế:

~~~text
Imperative shell:
  đọc request, DB, clock -> immutable values
                       |
                       v
Functional core:
  normalize -> validate -> calculate -> decision
                       |
                       v
Imperative shell:
  ghi transaction, audit, gửi thông báo
~~~

Hàm thuần không làm database tự thành một thao tác không có tác dụng phụ. Nó giúp **định vị effect ở những chỗ có thể kiểm soát**.

### 11.3. Mutation cục bộ không tự làm một hàm mất purity

~~~java
static java.util.List<String> normalized(
        java.util.List<String> input) {
    java.util.List<String> scratch = new java.util.ArrayList<>();
    for (String value : input) {
        scratch.add(value.strip());
    }
    return java.util.List.copyOf(scratch);
}
~~~

Với input ổn định, phần tử không null và không có mutable alias thoát ra ngoài, `scratch` chỉ là **chi tiết implementation**. Hành vi có thể là phép biến đổi thuần theo giá trị. Bài học FP không đòi xóa mọi vòng lặp; nó đòi **kiểm soát phụ thuộc và tác dụng phụ có thể quan sát**.

## 12. Primitive specialization, boxing và giới hạn của `Function`

`Function<Integer,Integer>` dùng wrapper `Integer`. Với những đường xử lý số nguyên dày đặc, boxing/unboxing có thể tạo overhead; Java cung cấp functional interfaces chuyên biệt như:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator addTwo = x -> x + 2;
IntUnaryOperator square = x -> x * x;

IntUnaryOperator pipeline =
    addTwo.andThen(square);

System.out.println(pipeline.applyAsInt(3)); // 25
~~~

`IntUnaryOperator` có `.compose()`, `.andThen()` và `.identity()` tương tự khi input/output đều là `int`.

### 12.1. Các functional interfaces liên quan

| Interface | Ý nghĩa | Có compose/andThen chuyên biệt? |
| --- | --- | --- |
| `Function<T,R>` | `T -> R` | Có cả hai |
| `UnaryOperator<T>` | `T -> T` | Thừa hưởng từ `Function<T,T>` |
| `IntUnaryOperator` | `int -> int` | Có cả hai, trả `IntUnaryOperator` |
| `LongUnaryOperator` | `long -> long` | Có cả hai |
| `DoubleUnaryOperator` | `double -> double` | Có cả hai |
| `IntFunction<R>` | `int -> R` | Không có `.andThen()` như `Function` |
| `ToIntFunction<T>` | `T -> int` | Không có `.andThen()` như `Function` |
| `Predicate<T>` | `T -> boolean` | Có `and`, `or`, `negate` theo logic |
| `Consumer<T>` | `T -> void` | Có `andThen` để tuần tự hóa effects |
| `BiFunction<T,U,R>` | Hai input `T,U -> R` | Có `andThen` trên output |

**Không suy rằng mọi functional interface Java đều có `compose()`**. Cần xem chính API mà kiểu đó cung cấp.

### 12.2. Chuyên biệt hóa không thay ngữ nghĩa số học

~~~java
IntUnaryOperator doubleIt = x -> x * 2;
System.out.println(doubleIt.applyAsInt(Integer.MAX_VALUE));
// -2 theo wraparound của int Java.
~~~

Nếu yêu cầu **không cho tràn**, dùng `Math.multiplyExact(x,2)` và đưa lỗi vào hợp đồng, hoặc dùng `BigInteger` cho miền số lớn. Dùng `IntUnaryOperator` giúp tránh boxing trong một số trường hợp, **không tự đảm bảo tính toán chính xác vô hạn**.

### 12.3. Autoboxing không chữa null

~~~java
Function<String, Integer> maybe = s -> null;
Function<Integer, Integer> plusOne = n -> n + 1;
Function<String, Integer> joined = maybe.andThen(plusOne);

// joined.apply("x") ném NullPointerException
// khi unbox null thành int trong plusOne.
~~~

Hai function **khớp type** `Integer`, nhưng giá trị `null` không hợp lệ với bước sau. Nếu “không tìm thấy” là trạng thái hợp lệ, dùng kiểu context như `Optional<Integer>` thay vì `null`.

## 13. `Predicate`, `Consumer` và `BiFunction`: hợp thành có nghĩa khác nhau

### 13.1. `Predicate`: kết hợp các điều kiện

~~~java
import java.util.function.Predicate;

Predicate<String> notBlank = s -> !s.isBlank();
Predicate<String> shortEnough = s -> s.length() <= 12;

Predicate<String> valid = notBlank.and(shortEnough);
System.out.println(valid.test("ABC")); // true
~~~

`Predicate.and` dùng **short-circuit AND**: nếu `notBlank` trả `false`, bước sau không cần chạy. Đây là **kết hợp logic trên cùng input**, không giống \(g\circ f\) nối output của một hàm vào input của hàm khác.

### 13.2. `Consumer`: nối thứ tự tác dụng phụ

~~~java
import java.util.function.Consumer;

Consumer<String> print = System.out::println;
Consumer<String> printLength =
    s -> System.out.println(s.length());

Consumer<String> both = print.andThen(printLength);
both.accept("FP");
// In "FP", sau đó in "2".
~~~

`Consumer` không trả giá trị để truyền sang consumer sau; `andThen` ở đây **thực thi hai hành động trên cùng input, theo thứ tự**. Nếu hành động đầu ném exception, hành động sau không chạy.

Đừng dùng `Consumer.andThen` như thể đó là pure function composition có thể memoize vô điều kiện.

### 13.3. `BiFunction`: kết quả của hai tham số đi tiếp

~~~java
import java.util.function.BiFunction;

BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;
Function<Integer, String> format = n -> "sum=" + n;

BiFunction<Integer, Integer, String> labeled =
    sum.andThen(format);

System.out.println(labeled.apply(2, 3)); // sum=5
~~~

`BiFunction.andThen` nối **output `R`** sang function sau; nó không biến `BiFunction<T,U,R>` thành một `Function<T,R>` cho tới khi ta **cố định** hoặc cung cấp tham số thứ hai.

### 13.4. Cố định một tham số (*partial application*)

~~~java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> f, B fixed) {
    java.util.Objects.requireNonNull(f, "f");
    return a -> f.apply(a, fixed);
}

BiFunction<Integer, Integer, Integer> add = Integer::sum;
Function<Integer, Integer> addTax = bindSecond(add, 8);

System.out.println(addTax.apply(10)); // 18
~~~

Ta tạo một function một tham số từ một function hai tham số, rồi có thể `.andThen` nó với bước khác. Điều này giúp biến **cấu hình cố định** thành closure, nhưng nếu `fixed` là mutable object hoặc một service động, phần phụ thuộc ẩn vẫn cần được xét khi nói về purity.

## 14. Method reference và suy luận kiểu

Java cho phép viết một bước bằng lambda hoặc method reference:

~~~java
Function<String, String> strip1 = s -> s.strip();
Function<String, String> strip2 = String::strip;

Function<String, Integer> length = String::length;
~~~

Hai cách `strip1` và `strip2` diễn tả cùng phép biến đổi trên `String` không null. Method reference thường gọn hơn khi logic chỉ chuyển tiếp một lời gọi.

### 14.1. `String::valueOf` có nhiều overload

~~~java
Function<Integer, String> printInt = String::valueOf;
Function<Boolean, String> printBool = String::valueOf;
~~~

Compiler dùng **target type** của `Function` để chọn overload phù hợp. Khi một pipeline dài dùng generic wildcard phức tạp, có thể cần khai báo **type trung gian** để thông báo ý định rõ hơn.

~~~java
Function<Integer, String> toText = String::valueOf;
Function<String, Integer> charCount = String::length;

Function<Integer, Integer> countDigits =
    toText.andThen(charCount);
~~~

Ở đây `countDigits.apply(-12)` trả `3` vì chuỗi `"-12"` có ba ký tự UTF-16, **không phải hai chữ số**. Type matching đúng chưa bảo đảm tên hàm diễn đạt đúng semantics.

### 14.2. Generic method giúp dựng pipeline

~~~java
static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    java.util.Objects.requireNonNull(first, "first");
    java.util.Objects.requireNonNull(second, "second");
    return a -> second.apply(first.apply(a));
}
~~~

Với:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Number, String> label = n -> "N=" + n;
Function<String, String> pipeline = chain(parse, label);
~~~

Helper `chain` mô tả **bước đầu tạo B, bước sau tiêu thụ B**; nhờ wildcard, nó nhận được một số quan hệ subtype an toàn. Tuy nhiên, đối với trường hợp thông thường, `first.andThen(second)` đã đủ và ngắn hơn; không cần tự tạo framework nếu không có quy tắc bổ sung.

### 14.3. Đôi khi cần lambda thay vì method reference

Khi logic có kiểm tra điều kiện, chuyển context, hoặc nhiều bước trong một đoạn nhỏ:

~~~java
Function<String, Integer> parsePositive = text -> {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }
    return value;
};
~~~

Lambda rõ hơn method reference trong ví dụ này. Nhưng nếu lỗi đầu vào dự kiến từ người dùng, nên cân nhắc trả `Result<PositiveQuantity>` thay vì buộc caller bắt exception khi hợp thành.

## 15. Khi kết quả có ngữ cảnh: vì sao không thể nối thẳng `Optional<T>`?

Đôi khi một bước không thể trả `T` trực tiếp vì kết quả **có thể không tồn tại**:

~~~java
import java.util.Optional;

static Optional<Integer> parseIntSafely(String text) {
    if (text == null || !text.matches("[0-9]{1,8}")) {
        return Optional.empty();
    }
    return Optional.of(Integer.parseInt(text));
}
~~~

Chữ ký:

~~~text
parseIntSafely : String -> Optional<Integer>
plusOne        : Integer -> Integer
~~~

Không thể nối trực tiếp:

~~~java
Function<String, Optional<Integer>> parse =
    text -> parseIntSafely(text);
Function<Integer, Integer> plusOne = x -> x + 1;

// KHÔNG BIÊN DỊCH:
// Function<String, Integer> wrong = parse.andThen(plusOne);
~~~

Lý do: `parse` trả **`Optional<Integer>`**, trong khi `plusOne` nhận **`Integer`**. `Optional<Integer>` là **một context khác**, không thể tự unbox thành `Integer`.

### 15.1. `Optional.map`: biến đổi giá trị khi có mặt

~~~java
Optional<Integer> maybe = parseIntSafely("12");
Optional<Integer> next = maybe.map(n -> n + 1);

System.out.println(next); // Optional[13]
~~~

`map` chạy callback nếu có value; với `Optional.empty()`, kết quả vẫn empty.

~~~text
Some(12) --map(+1)--> Some(13)
None     --map(+1)--> None
~~~

Ta đã **nâng** (*lift*) phép `Integer -> Integer` lên làm phép `Optional<Integer> -> Optional<Integer>`.

### 15.2. `Optional.flatMap`: bước tiếp theo cũng trả `Optional`

~~~java
static Optional<Integer> positive(int number) {
    return number > 0
        ? Optional.of(number)
        : Optional.empty();
}

Optional<Integer> result =
    parseIntSafely("12").flatMap(n -> positive(n));
~~~

Nếu dùng `.map(n -> positive(n))`, kiểu trả sẽ là:

~~~text
Optional<Optional<Integer>>
~~~

`flatMap` không thêm một lớp `Optional` nữa:

~~~text
Optional<Integer>
  .flatMap(Integer -> Optional<Integer>)
      -> Optional<Integer>
~~~

### 15.3. Các giới hạn cần biết

- `Optional` phân biệt **có giá trị hoặc vắng mặt**, không tự ghi **lý do thất bại**.
- `Optional.map` dùng ngữ nghĩa tương đương `ofNullable` cho giá trị callback trả về: callback trả `null` dẫn tới `Optional.empty()`. Điều này có thể che một lỗi mapper nếu `null` không được phép theo hợp đồng.
- `Optional.flatMap` yêu cầu callback trả **một `Optional` khác null**; nếu mapper trả `null`, Java ném `NullPointerException`.
- Nếu parse cần giải thích `quantity.invalid`, `sku.required`, `catalog.missing`, nên dùng **kiểu lỗi tường minh** thay vì biến mọi lỗi thành empty.
- `Optional` không làm callback trong `map` thành pure; callback vẫn có thể ghi I/O.

### 15.4. Phép nối kiểu mới

~~~text
String
  -- parse --> Optional<Integer>
  -- map(+1) --> Optional<Integer>
  -- map(format) --> Optional<String>
  -- orElse(...) --> String
~~~

Mỗi bước có **kiểu đầu vào/đầu ra của context** được xác định rõ, không ép `Optional` thành value theo cách ngầm định.

## 16. `Result<T>`: hợp thành khi cần giải thích lỗi

Giả sử nhập `"abc"` làm số lượng. `Optional.empty()` chỉ cho biết **không có số lượng**, nhưng không cho biết là **thiếu trường**, **không phải số**, hay **vượt giới hạn**.

Ta có thể dùng kiểu kết quả có hai nhánh:

~~~text
Result<T>
  = Ok(T)
  | Fail(Issue)

Issue(path, code)
  Ví dụ Issue("quantity", "invalid")
~~~

Các phép:

~~~text
map    : Result<A> × (A -> B)         -> Result<B>
flatMap: Result<A> × (A -> Result<B>) -> Result<B>
~~~

Trên `Ok`, gọi callback. Trên `Fail`, **không gọi callback** mà giữ lỗi để trả cho caller.

### 16.1. Pipeline fail-fast

~~~text
raw input
    |
    v
normalize : Raw -> Result<Normalized>
    |
    | Fail ---------------------------> Fail
    |
    v
parse : Normalized -> Result<Valid>
    |
    | Fail ---------------------------> Fail
    |
    v
price : Valid -> Result<Quote>
    |
    | Fail ---------------------------> Fail
    |
    v
   Ok<Quote>
~~~

`flatMap` nối các bước **phụ thuộc vào kết quả hợp lệ của bước trước**, nên dừng khi gặp `Fail`.

### 16.2. Khác với validation tích lũy

Một form có ba trường độc lập đều sai có thể muốn trả **ba lỗi** trong cùng response; một `Result.flatMap` fail-fast điển hình chỉ trả lỗi của bước phụ thuộc thất bại sớm nhất.

Để tích lũy lỗi, có thể dùng mô hình `Validation<Errors,T>` với phép kết hợp **Applicative** hoặc thu thập `Issue` từ nhiều validator độc lập trước khi xây giá trị valid. Đây là **một quy tắc hợp thành khác**, không phải `flatMap` tự đổi thành accumulate khi đặt tên khác.

### 16.3. Điều kiện để các luật hợp thành có ý nghĩa

Các callback nên là **hàm được xác định trên miền hợp lệ và không có side effect gây nhiễu**. Một `Result` có `map/flatMap` nhưng callback ghi database hoặc ném lỗi không dự kiến **không làm pipeline tự total hay pure**.

## 17. Một case study: từ chuỗi đầu vào đến báo giá

Ta xây một chương trình Java 17 hoàn chỉnh, trong đó người dùng nhập **mã hàng** và **số lượng dạng chuỗi**. Hệ thống có một **bảng giá snapshot bất biến**, cùng chính sách giảm giá và thuế.

### 17.1. Hợp đồng của ví dụ

- `sku` sau `strip` và `toUpperCase(Locale.ROOT)` phải khớp `[A-Z0-9_-]{1,20}`.
- `quantityText` là số thập phân 1–10 chữ số, có giá trị từ `1` đến `Integer.MAX_VALUE`.
- Nếu thiếu trường hoặc dữ liệu sai, trả `Fail(Issue(path,code))`; không đổi thành quantity 0.
- Nếu SKU hợp lệ nhưng không có trong catalog, trả `Fail(Issue("sku","not_found"))`.
- Giá theo **đơn vị tiền nhỏ nhất** được lưu bằng `BigInteger` không âm, không trộn currency trong ví dụ.
- Discount bps và tax bps nằm trong 0–10000; tax tính trên net sau discount.
- Hai điểm làm tròn là **HALF_UP trên tổng discount** và **HALF_UP trên tax**, theo số nguyên.
- `evaluate(raw,catalog,policy)` không đọc clock, I/O hoặc global mutable state và không sửa đầu vào.
- `catalog` và `policy` là **giá trị đã chụp** từ ranh giới bên ngoài; không đọc giá live trong từng callback.

~~~text
RawOrder(String sku, String quantityText)
                   |
                   v
normalize : RawOrder -> Result<NormalizedOrder>
                   |
                   v
parse     : NormalizedOrder -> Result<Order>
                   |
                   v
quote     : Order -> Result<Quote>
                   |
                   v
          Result<Quote>
                   |
                   v
       map(format) -> Result<String>
~~~

### 17.2. Dòng dữ liệu và ranh giới kiểu

~~~text
RawOrder
  - sku = " java "
  - quantityText = "2"

normalize:
  Ok(NormalizedOrder("JAVA","2"))

parse:
  Ok(Order(Sku("JAVA"), 2))

lookup:
  price = 1000 minor units

quote policy:
  subtotal = 2000
  discount 10% = 200
  net = 1800
  tax 8% = 144
  total = 1944

format:
  "JAVA x2 total=1944"
~~~

### 17.3. Tại sao cần `Result` thay vì một `Function<String,String>` khổng lồ?

Một API `String -> String` duy nhất có thể giấu quá nhiều trạng thái: đầu vào lỗi hay đúng, SKU không tìm thấy, policy nào đã áp, có làm tròn hay không. Với các **kiểu trung gian**, compiler giúp xác nhận rằng:

- Chưa `normalize` thì chưa có `NormalizedOrder`.
- Chưa `parse` thì chưa có `Order` với quantity đã validate.
- Chưa lookup thành công thì chưa có `Quote`.
- `Fail` được truyền tiếp thay vì một bước sau nhận `null` rồi lỗi ngẫu nhiên.

Đây là **hợp thành có kiểm soát bằng kiểu**, chứ không chỉ một chuỗi lambda ngắn.

## 18. Java 17 hoàn chỉnh: `CompositionOrderDemo`

Lưu nội dung dưới vào tệp `CompositionOrderDemo.java` nếu muốn tự thực hành trong một dự án Java 17. Trong bài này, code được trình bày như nội dung học tập; bước tạo/kiểm thử tài liệu không tự chạy chương trình.

~~~java
import java.math.BigInteger;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionOrderDemo {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000);

    // Hai hàm thuần có cùng kiểu String -> String.
    private static final Function<String, String> STRIP =
        String::strip;
    private static final Function<String, String> UPPER =
        text -> text.toUpperCase(Locale.ROOT);
    private static final Function<String, String> NORMALIZE_SKU =
        STRIP.andThen(UPPER);

    record Issue(String path, String code) {
        Issue {
            Objects.requireNonNull(path, "path");
            Objects.requireNonNull(code, "code");
            if (path.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException("Invalid Issue");
            }
        }
    }

    // Khai báo một context thành công/thất bại.
    sealed interface Result<T> permits Ok, Fail {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper
        );
        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper
        );
    }

    record Ok<T>(T value) implements Result<T> {
        Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped Result"
            );
        }
    }

    record Fail<T>(Issue issue) implements Result<T> {
        Fail {
            Objects.requireNonNull(issue, "issue");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Fail<>(issue);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Fail<>(issue);
        }
    }

    // Raw dữ liệu có thể thiếu field (null).
    record RawOrder(String sku, String quantityText) {}

    // Sau normalize, SKU có format hợp lệ, quantityText có mặt.
    record NormalizedOrder(String sku, String quantityText) {
        NormalizedOrder {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantityText, "quantityText");
            if (!sku.matches("[A-Z0-9_-]{1,20}")
                    || quantityText.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid NormalizedOrder"
                );
            }
        }
    }

    record Sku(String value) {
        Sku {
            Objects.requireNonNull(value, "value");
            if (!value.matches("[A-Z0-9_-]{1,20}")) {
                throw new IllegalArgumentException("Invalid SKU");
            }
        }
    }

    record Order(Sku sku, int quantity) {
        Order {
            Objects.requireNonNull(sku, "sku");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
        }
    }

    record Catalog(Map<Sku, BigInteger> unitCents) {
        Catalog {
            Objects.requireNonNull(unitCents, "unitCents");
            for (Map.Entry<Sku, BigInteger> entry :
                    unitCents.entrySet()) {
                Objects.requireNonNull(entry.getKey(), "SKU key");
                BigInteger amount =
                    Objects.requireNonNull(entry.getValue(), "price");
                if (amount.signum() < 0) {
                    throw new IllegalArgumentException(
                        "Negative unit price"
                    );
                }
            }
            unitCents = Map.copyOf(unitCents);
        }
    }

    record PricingPolicy(int discountBps, int taxBps) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "Rate outside 0..10000"
                );
            }
        }
    }

    record Quote(
        Sku sku,
        int quantity,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger netCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Quote {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(netCents, "netCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");

            if (quantity <= 0
                    || subtotalCents.signum() < 0
                    || discountCents.signum() < 0
                    || netCents.signum() < 0
                    || taxCents.signum() < 0
                    || totalCents.signum() < 0
                    || !subtotalCents.equals(
                        discountCents.add(netCents))
                    || !totalCents.equals(
                        netCents.add(taxCents))) {
                throw new IllegalArgumentException(
                    "Quote does not reconcile"
                );
            }
        }
    }

    private static <T> Result<T> fail(String path, String code) {
        return new Fail<>(new Issue(path, code));
    }

    // Step 1: RawOrder -> Result<NormalizedOrder>.
    static Result<NormalizedOrder> normalize(RawOrder raw) {
        if (raw == null) {
            return fail("order", "required");
        }
        if (raw.sku() == null || raw.sku().isBlank()) {
            return fail("sku", "required");
        }

        String sku = NORMALIZE_SKU.apply(raw.sku());
        if (!sku.matches("[A-Z0-9_-]{1,20}")) {
            return fail("sku", "invalid");
        }

        if (raw.quantityText() == null
                || raw.quantityText().isBlank()) {
            return fail("quantity", "required");
        }

        return new Ok<>(new NormalizedOrder(
            sku, raw.quantityText().strip()
        ));
    }

    // Step 2: NormalizedOrder -> Result<Order>.
    static Result<Order> parse(NormalizedOrder normalized) {
        Objects.requireNonNull(normalized, "normalized");
        String text = normalized.quantityText();

        if (!text.matches("[0-9]{1,10}")) {
            return fail("quantity", "invalid");
        }

        BigInteger amount = new BigInteger(text);
        if (amount.signum() <= 0
                || amount.compareTo(
                    BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
            return fail("quantity", "out_of_range");
        }

        return new Ok<>(new Order(
            new Sku(normalized.sku()),
            amount.intValueExact()
        ));
    }

    // HALF_UP trên số không âm và mẫu số dương.
    private static BigInteger roundedRate(
            BigInteger cents, int bps) {
        BigInteger numerator = cents.multiply(
            BigInteger.valueOf(bps)
        );
        BigInteger[] qr =
            numerator.divideAndRemainder(BPS);
        return qr[1].shiftLeft(1).compareTo(BPS) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Step 3: Order -> Result<Quote>, dùng các snapshot.
    static Result<Quote> quote(
            Order order,
            Catalog catalog,
            PricingPolicy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        BigInteger unit = catalog.unitCents().get(order.sku());
        if (unit == null) {
            return fail("sku", "not_found");
        }

        BigInteger subtotal = unit.multiply(
            BigInteger.valueOf(order.quantity())
        );
        BigInteger discount = roundedRate(
            subtotal, policy.discountBps()
        );
        BigInteger net = subtotal.subtract(discount);
        BigInteger tax = roundedRate(net, policy.taxBps());
        BigInteger total = net.add(tax);

        return new Ok<>(new Quote(
            order.sku(), order.quantity(),
            subtotal, discount, net, tax, total
        ));
    }

    // Ghép ba bước phụ thuộc qua flatMap.
    static Result<Quote> evaluate(
            RawOrder raw,
            Catalog catalog,
            PricingPolicy policy) {
        if (catalog == null) {
            return fail("catalog", "required");
        }
        if (policy == null) {
            return fail("policy", "required");
        }

        return normalize(raw)
            .flatMap(CompositionOrderDemo::parse)
            .flatMap(order -> quote(order, catalog, policy));
    }

    // Function thuần Quote -> String để map trên Result.
    static final Function<Quote, String> FORMAT =
        quote -> quote.sku().value()
            + " x" + quote.quantity()
            + " total=" + quote.totalCents();

    static Result<String> evaluateText(
            RawOrder raw,
            Catalog catalog,
            PricingPolicy policy) {
        return evaluate(raw, catalog, policy).map(FORMAT);
    }

    public static void main(String[] args) {
        Catalog catalog = new Catalog(Map.of(
            new Sku("JAVA"), BigInteger.valueOf(1_000),
            new Sku("FP"), BigInteger.valueOf(500)
        ));
        PricingPolicy policy = new PricingPolicy(1_000, 800);

        RawOrder good = new RawOrder(" java ", "2");
        System.out.println(evaluate(good, catalog, policy));
        // Ok chứa Quote:
        // subtotal=2000, discount=200, net=1800,
        // tax=144, total=1944.

        System.out.println(
            evaluateText(good, catalog, policy)
        ); // Ok[value=JAVA x2 total=1944]

        System.out.println(
            evaluate(new RawOrder("JAVA", "0"), catalog, policy)
        ); // Fail[issue=Issue[path=quantity, code=out_of_range]]

        System.out.println(
            evaluate(new RawOrder("UNKNOWN", "2"), catalog, policy)
        ); // Fail[issue=Issue[path=sku, code=not_found]]
    }
}
~~~

### 18.1. Điểm học chính: có cả `andThen`, `map`, `flatMap`

Trong cùng một chương trình:

~~~text
STRIP.andThen(UPPER)
  String -> String -> String

normalize(raw).flatMap(parse)
  Result<NormalizedOrder> -> Result<Order>

...flatMap(order -> quote(order,catalog,policy))
  Result<Order> -> Result<Quote>

...map(FORMAT)
  Result<Quote> -> Result<String>
~~~

Không có bước nào cần ép `Result<Order>` thành `Order` bằng cast không kiểm soát.

### 18.2. Ba trường hợp và kết quả

| Input | Kết quả | Bước quyết định |
| --- | --- | --- |
| `sku=" java "`, `qty="2"` | `Ok(Quote total=1944)` | Cả ba bước hợp lệ |
| `sku="JAVA"`, `qty="0"` | `Fail(quantity.out_of_range)` | `parse` |
| `sku="UNKNOWN"`, `qty="2"` | `Fail(sku.not_found)` | `quote` |
| `sku=null`, `qty="2"` | `Fail(sku.required)` | `normalize` |
| `sku="JAVA"`, `qty="abc"` | `Fail(quantity.invalid)` | `parse` |

### 18.3. Vì sao `Catalog` cần snapshot?

`Catalog(Map<Sku,BigInteger>)` dùng `Map.copyOf` để không giữ mutable map do caller sở hữu. `Sku` và `BigInteger` bất biến, nên các phần tử không thể bị caller chỉnh giá từ bên ngoài sau khi snapshot được tạo.

**Giới hạn:** khi nguồn map bị luồng khác sửa **ngay trong lúc** constructor đang duyệt và copy, không thể khẳng định snapshot nhất quán chỉ nhờ `Map.copyOf`. Lớp I/O phải chụp giá dưới lock/transaction hoặc nhận một immutable catalog đã được publish đúng cách.

### 18.4. Vì sao `quote` trả `Result`?

Mã SKU có thể đúng cú pháp nhưng **không có trong bảng giá**. Đây là lỗi miền dự kiến của bước lookup. Nếu `quote` trả trực tiếp `Quote`, nó phải chọn giữa:

- Ném exception cho SKU không tồn tại.
- Trả `null` rồi bắt caller tự kiểm.
- Trả một `Quote` giả với giá 0.

`Result<Quote>` với `Fail(sku.not_found)` là một cách mô hình rõ hơn trong pipeline này. Với ứng dụng khác, có thể dùng `Optional<Quote>` nếu **chỉ** cần có/không mà không cần lý do.

### 18.5. Cùng kiểu nhưng khác nghĩa vẫn phải được review

`NORMALIZE_SKU` dùng `toUpperCase(Locale.ROOT)` cho mã kỹ thuật. Nếu trường là **tên người, địa chỉ hoặc dữ liệu đa ngôn ngữ**, cách chuyển hoa/chuẩn hóa có thể cần quy tắc khác. Compiler chỉ kiểm `String -> String`; **chính sách chuẩn hóa** phải được ghi rõ theo miền.

### 18.6. Điều gì nằm ngoài phạm vi case study?

- Chưa quản lý nhiều currency hoặc thuế suất theo jurisdiction.
- `PricingPolicy` chỉ chứa hai tỷ lệ, chưa có version/effective date.
- Một lỗi được trả theo **fail-fast**, chưa tích lũy nhiều lỗi độc lập cùng lúc.
- Chưa có HTTP decoder, DB transaction, audit, idempotency và retry.
- Chưa có giới hạn kích thước payload ở lớp decoder; regex giới hạn SKU/quantity được chạy **sau khi chuỗi đã vào bộ nhớ**.
- Chưa đo allocation/performance trên tải thật.

Những điểm này là ranh giới cần bổ sung khi đưa bài vào sản phẩm, không phải bằng chứng rằng hợp thành hàm chỉ là khái niệm hàn lâm.

## 19. Kiểm thử composition với JUnit Jupiter 5

Bộ kiểm thử cần phân biệt **ba đối tượng**:

1. **Kết quả giá trị đúng** cho một chuỗi hàm.
2. **Luật hợp thành** đúng với các hàm thuần được chọn.
3. **Nhánh lỗi và tác dụng phụ** hoạt động theo hợp đồng (`Fail` không gọi callback).

Đặt file `CompositionOrderDemoTest.java` cùng package với `CompositionOrderDemo`; cần khai báo **JUnit Jupiter 5** trong dự án. Mã dưới minh họa các ca kiểm thử, chưa phải kết quả một lần chạy thực tế.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import org.junit.jupiter.api.Test;

class CompositionOrderDemoTest {

    private static CompositionOrderDemo.Catalog catalog() {
        return new CompositionOrderDemo.Catalog(Map.of(
            new CompositionOrderDemo.Sku("JAVA"),
            BigInteger.valueOf(1_000),
            new CompositionOrderDemo.Sku("FP"),
            BigInteger.valueOf(500)
        ));
    }

    private static CompositionOrderDemo.PricingPolicy policy() {
        return new CompositionOrderDemo.PricingPolicy(1_000, 800);
    }

    private static CompositionOrderDemo.Quote mustQuote(
            CompositionOrderDemo.Result<
                CompositionOrderDemo.Quote> result) {
        if (result instanceof CompositionOrderDemo.Ok<?> ok) {
            return (CompositionOrderDemo.Quote) ok.value();
        }
        fail("Expected Ok, got " + result);
        throw new AssertionError("unreachable");
    }

    private static CompositionOrderDemo.Issue mustIssue(
            CompositionOrderDemo.Result<?> result) {
        if (result instanceof CompositionOrderDemo.Fail<?> bad) {
            return bad.issue();
        }
        fail("Expected Fail, got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void andThenAndComposeUseSameOrder() {
        Function<String, String> strip = String::strip;
        Function<String, Integer> length = String::length;

        var first = strip.andThen(length);
        var second = length.compose(strip);

        assertEquals(3, first.apply("  abc  "));
        assertEquals(first.apply("  abc  "),
            second.apply("  abc  "));
    }

    @Test
    void mathematicalOrderIsNotCommutative() {
        Function<Integer, Integer> addThree = x -> x + 3;
        Function<Integer, Integer> timesTwo = x -> x * 2;

        assertEquals(16,
            addThree.andThen(timesTwo).apply(5));
        assertEquals(13,
            timesTwo.andThen(addThree).apply(5));
    }

    @Test
    void identityDoesNotChangeFunctionValues() {
        Function<String, String> strip = String::strip;
        Function<String, String> identity = Function.identity();

        assertEquals(strip.apply("  fp "),
            identity.andThen(strip).apply("  fp "));
        assertEquals(strip.apply("  fp "),
            strip.andThen(identity).apply("  fp "));
    }

    @Test
    void associativityKeepsSameOrderOfSteps() {
        Function<String, String> strip = String::strip;
        Function<String, Integer> length = String::length;
        Function<Integer, String> label = n -> "L=" + n;

        var a = strip.andThen(length).andThen(label);
        var b = strip.andThen(length.andThen(label));

        assertEquals("L=3", a.apply("  abc "));
        assertEquals(a.apply("  abc "), b.apply("  abc "));
    }

    @Test
    void broaderNumberConsumerAcceptsIntegerResult() {
        Function<String, Integer> parse = Integer::parseInt;
        Function<Number, String> show = n -> "N=" + n;

        var combined = parse.andThen(show);
        assertEquals("N=42", combined.apply("42"));
    }

    @Test
    void primitiveCompositionAvoidsBoxingInApi() {
        IntUnaryOperator addTwo = x -> x + 2;
        IntUnaryOperator square = x -> x * x;

        assertEquals(25,
            addTwo.andThen(square).applyAsInt(3));
        assertEquals(11,
            addTwo.compose(square).applyAsInt(3));
        // compose: square(3)=9, rồi addTwo(9)=11.
    }

    @Test
    void successfulPipelineComputesExactQuote() {
        var result = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(" java ", "2"),
            catalog(),
            policy()
        );
        var quote = mustQuote(result);

        assertEquals(new CompositionOrderDemo.Sku("JAVA"),
            quote.sku());
        assertEquals(2, quote.quantity());
        assertEquals(BigInteger.valueOf(2_000),
            quote.subtotalCents());
        assertEquals(BigInteger.valueOf(200),
            quote.discountCents());
        assertEquals(BigInteger.valueOf(1_800),
            quote.netCents());
        assertEquals(BigInteger.valueOf(144),
            quote.taxCents());
        assertEquals(BigInteger.valueOf(1_944),
            quote.totalCents());
    }

    @Test
    void outputFormattingUsesResultMap() {
        var actual = CompositionOrderDemo.evaluateText(
            new CompositionOrderDemo.RawOrder("  jAvA ", "2"),
            catalog(),
            policy()
        );

        assertEquals(
            new CompositionOrderDemo.Ok<>(
                "JAVA x2 total=1944"
            ),
            actual
        );
    }

    @Test
    void missingAndMalformedFieldsHaveTypedErrors() {
        var noSku = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(null, "2"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("sku", "required"),
            mustIssue(noSku)
        );

        var badQuantity = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "abc"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("quantity", "invalid"),
            mustIssue(badQuantity)
        );
    }

    @Test
    void quantityZeroAndIntegerOverflowAreNotSuccess() {
        var zero = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "0"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "quantity", "out_of_range"
            ),
            mustIssue(zero)
        );

        var tooLarge = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder(
                "JAVA", "2147483648"
            ),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "quantity", "out_of_range"
            ),
            mustIssue(tooLarge)
        );
    }

    @Test
    void unknownSkuIsNotMisrepresentedAsZeroPrice() {
        var result = CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("UNKNOWN", "1"),
            catalog(), policy()
        );
        assertEquals(
            new CompositionOrderDemo.Issue("sku", "not_found"),
            mustIssue(result)
        );
    }

    @Test
    void missingContextIsExplicit() {
        var order =
            new CompositionOrderDemo.RawOrder("JAVA", "2");

        assertEquals(
            new CompositionOrderDemo.Issue(
                "catalog", "required"
            ),
            mustIssue(CompositionOrderDemo.evaluate(
                order, null, policy()
            ))
        );
        assertEquals(
            new CompositionOrderDemo.Issue(
                "policy", "required"
            ),
            mustIssue(CompositionOrderDemo.evaluate(
                order, catalog(), null
            ))
        );
    }

    @Test
    void successAndFailureAreStableByValue() {
        var raw =
            new CompositionOrderDemo.RawOrder("JAVA", "2");

        assertEquals(
            CompositionOrderDemo.evaluate(raw, catalog(), policy()),
            CompositionOrderDemo.evaluate(raw, catalog(), policy())
        );

        var invalid =
            new CompositionOrderDemo.RawOrder("JAVA", "oops");
        assertEquals(
            CompositionOrderDemo.evaluate(invalid, catalog(), policy()),
            CompositionOrderDemo.evaluate(invalid, catalog(), policy())
        );
    }

    @Test
    void failureDoesNotExecuteLaterMappers() {
        var counter = new AtomicInteger();
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue(
                    "quantity", "invalid"
                )
            );

        var mapped = bad.map(number -> {
            counter.incrementAndGet();
            return number + 1;
        });
        var bound = bad.flatMap(number -> {
            counter.incrementAndGet();
            return new CompositionOrderDemo.Ok<>(number + 1);
        });

        assertEquals(0, counter.get());
        assertEquals(bad, mapped);
        assertEquals(bad, bound);
    }

    @Test
    void catalogCopiesMutableSourceMap() {
        var sku = new CompositionOrderDemo.Sku("JAVA");
        Map<CompositionOrderDemo.Sku, BigInteger> source =
            new HashMap<>();
        source.put(sku, BigInteger.valueOf(1_000));

        var snapshot = new CompositionOrderDemo.Catalog(source);
        source.put(sku, BigInteger.valueOf(9_999));

        var actual = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "1"),
            snapshot,
            new CompositionOrderDemo.PricingPolicy(0, 0)
        ));

        assertEquals(BigInteger.valueOf(1_000),
            actual.totalCents());
    }

    @Test
    void halfUpPolicyIsAppliedAtExactBoundary() {
        var one = new CompositionOrderDemo.Catalog(Map.of(
            new CompositionOrderDemo.Sku("X"),
            BigInteger.ONE
        ));
        var rate = new CompositionOrderDemo.PricingPolicy(
            5_000, 800
        );
        var quote = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("X", "1"),
            one, rate
        ));

        assertEquals(BigInteger.ONE,
            quote.discountCents());
        assertEquals(BigInteger.ZERO,
            quote.netCents());
        assertEquals(BigInteger.ZERO,
            quote.totalCents());
    }

    @Test
    void invalidQuoteCannotBeConstructedByAccident() {
        var valid = mustQuote(CompositionOrderDemo.evaluate(
            new CompositionOrderDemo.RawOrder("JAVA", "2"),
            catalog(), policy()
        ));

        assertThrows(IllegalArgumentException.class,
            () -> new CompositionOrderDemo.Quote(
                valid.sku(), valid.quantity(),
                valid.subtotalCents(),
                valid.discountCents(),
                valid.netCents(),
                valid.taxCents(),
                BigInteger.ONE
            ));
    }

    @Test
    void mapIdentityAndCompositionLawsHold() {
        CompositionOrderDemo.Result<Integer> good =
            new CompositionOrderDemo.Ok<>(3);
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue("x", "bad")
            );

        Function<Integer, Integer> plusTwo = x -> x + 2;
        Function<Integer, String> label = x -> "N=" + x;

        for (var item : java.util.List.of(good, bad)) {
            assertEquals(item, item.map(Function.identity()));
            assertEquals(
                item.map(plusTwo).map(label),
                item.map(plusTwo.andThen(label))
            );
        }
    }

    @Test
    void flatMapIdentityAndAssociativityLawsHold() {
        Function<Integer, CompositionOrderDemo.Result<Integer>> f =
            x -> new CompositionOrderDemo.Ok<>(x + 2);
        Function<Integer, CompositionOrderDemo.Result<String>> g =
            x -> new CompositionOrderDemo.Ok<>("N=" + x);

        CompositionOrderDemo.Result<Integer> good =
            new CompositionOrderDemo.Ok<>(3);
        CompositionOrderDemo.Result<Integer> bad =
            new CompositionOrderDemo.Fail<>(
                new CompositionOrderDemo.Issue("x", "invalid")
            );

        assertEquals(f.apply(3),
            new CompositionOrderDemo.Ok<>(3).flatMap(f));

        for (var item : java.util.List.of(good, bad)) {
            assertEquals(item,
                item.flatMap(x -> new CompositionOrderDemo.Ok<>(x)));
            assertEquals(
                item.flatMap(f).flatMap(g),
                item.flatMap(x -> f.apply(x).flatMap(g))
            );
        }
    }
}
~~~

### 19.1. Test thứ tự bằng một quan sát có chủ đích

Trong chương trình nghiệp vụ, callback có side effect làm purity kém đi. **Trong test**, ta có thể dùng một danh sách cục bộ ghi lại thứ tự để xác minh `.andThen()`:

~~~java
java.util.List<String> trace = new java.util.ArrayList<>();

Function<Integer, Integer> f = n -> {
    trace.add("f");
    return n + 1;
};
Function<Integer, Integer> g = n -> {
    trace.add("g");
    return n * 2;
};

System.out.println(f.andThen(g).apply(3)); // 8
System.out.println(trace);                // [f, g]
~~~

Đây là **test về thứ tự gọi của API**, không phải ví dụ để đặt logging làm hiệu ứng bắt buộc trong pure core.

### 19.2. Test “khớp kiểu” là việc compiler thực hiện

Một ví dụ không tương thích kiểu như:

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Boolean, String> show = String::valueOf;
// parse.andThen(show); // Lỗi type checking.
~~~

nên được dùng làm **bài tập phân tích kiểu** hoặc kiểm trong tài liệu riêng, không thể đặt trực tiếp vào một class JUnit cần biên dịch. **Unit test chạy tại runtime không thay thế kiểm tra kiểu tĩnh của compiler**.

### 19.3. Các test còn thiếu trong production

Mã kiểm thử minh họa không chứng minh:

- Mọi chuỗi Unicode/locale đều phù hợp với chính sách chuẩn hóa SKU.
- Input cực dài không gây memory exhaustion ở HTTP decoder.
- Tỷ lệ thuế/discount và rounding phù hợp pháp luật.
- Snapshot dữ liệu giá được chụp nhất quán trong lúc DB cập nhật.
- Retry, transaction, audit và thanh toán đúng một lần.
- Việc dùng `.andThen()` hoặc nhiều lambdas chắc chắn nhanh hơn code mệnh lệnh.

Những điều đó cần **đặc tả và kiểm thử riêng** ở tầng dữ liệu, hệ thống và vận hành.

## 20. Kiểm thử theo luật và metamorphic testing

Viết một test cho `"  java  "` chỉ kiểm **một** điểm đầu vào. Với những hàm thuần, ta có thể kiểm các **luật tổng quát** trên nhiều dữ liệu được sinh hợp lệ.

### 20.1. Luật identity

Cho `f: A -> B` thuần, với mọi `x` hợp lệ:

\[
f(x)=(f\circ id_A)(x)=(id_B\circ f)(x).
\]

Kiểm thử nên so **giá trị output**:

~~~java
Function<String, String> normalize =
    ((Function<String, String>) String::strip)
        .andThen(s -> s.toUpperCase(java.util.Locale.ROOT));

for (String input : java.util.List.of(
        "", " A ", "abc", "  123 ", "JAVA")) {
    assert normalize.apply(input).equals(
        normalize.andThen(Function.identity()).apply(input)
    );
}
~~~

Đây là đoạn minh họa ý tưởng thuộc tính; trong dự án nên dùng assertions JUnit và có thể sinh thêm input. **Không so `Function` objects bằng `==`** để kết luận luật.

### 20.2. Luật kết hợp

Cho ba hàm tương thích kiểu:

~~~text
f : A -> B
g : B -> C
h : C -> D
~~~

kiểm:

~~~text
f.andThen(g).andThen(h)
  == f.andThen(g.andThen(h))
~~~

trên các input hợp lệ. Nhớ **giữ nguyên thứ tự f -> g -> h**.

### 20.3. Property khi hợp thành một phép chuẩn hóa

Với một phép chuẩn hóa SKU ASCII mà quy tắc là `strip` rồi uppercase:

~~~text
normalize("  java  ") == "JAVA"
normalize("JAVA") == "JAVA"
normalize(normalize("  java  ")) == normalize("  java  ")
~~~

Property thứ ba là **idempotence**: áp dụng chuẩn hóa lần nữa không đổi kết quả. Luật này cần được chứng minh/kiểm trong **miền chuỗi và chính sách cụ thể**, không suy cho mọi hàm `String -> String` hay mọi quy tắc Unicode/locale.

### 20.4. Property của `Result.map`

Với `Result` của case study và callback thuần:

~~~text
m.map(id)                         == m
m.map(f).map(g)                   == m.map(g ∘ f)
Fail(issue).map(anyPureFunction)  == Fail(issue)
~~~

Với `Result.flatMap`:

~~~text
Ok(x).flatMap(f) == f(x)
m.flatMap(Ok)    == m
m.flatMap(f).flatMap(g)
    == m.flatMap(x -> f(x).flatMap(g))
~~~

Equality ở đây là theo **giá trị** (`equals` của record), không cần cùng reference. Các luật trên được kiểm trong miền **các hàm trả kết quả hợp lệ, không null và không có hiệu ứng không mong muốn**.

### 20.5. Property phải kể cả nhánh lỗi

Nếu `Fail` vô tình gọi callback thì test chỉ chạy với `Ok` sẽ không phát hiện.

~~~text
Given Fail(quantity.invalid)
When map/flatMap với callback có bộ đếm test
Then callbackCount = 0
And Issue vẫn là quantity.invalid
~~~

Đây là phép kiểm hợp đồng **short-circuit của context Result**, khác với `Function.andThen` thông thường, nơi hàm thứ hai được gọi khi hàm đầu hoàn thành bình thường và tạo giá trị cho nó.

### 20.6. Metamorphic relation: định dạng chỉ đổi cách biểu diễn

Trong case study:

~~~text
evaluate(raw,catalog,policy) -> Ok(quote)
evaluateText(raw,catalog,policy) -> Ok(format(quote))
~~~

Khi đầu vào hợp lệ, `evaluateText` không được tự thay discount, tax hay total; nó **nâng** `FORMAT` lên context kết quả bằng `.map`.

Nếu đầu vào lỗi:

~~~text
evaluate(...)    -> Fail(issue)
evaluateText(...) -> Fail(issue)
~~~

Vì `Fail.map` không gọi formatter, **lỗi vẫn được giữ nguyên**. Đây là một property hữu ích khi refactor cách hiển thị dữ liệu.

## 21. Khả năng hợp thành trong thiết kế một module thực tế

Hãy xem một luồng nhập dữ liệu:

~~~text
Network/CLI/file
      |
      v
Raw text/DTO
      |
      v
normalize -> validate -> parse -> domain transform
      |
      v
calculate -> summarize -> format
      |
      v
Output DTO / command
      |
      v
Network/DB/audit
~~~

Không phải mọi bước ở đây có thể nối bằng `Function.andThen` trực tiếp:

| Bước | Chữ ký ý tưởng | Nối như thế nào? |
| --- | --- | --- |
| Chuẩn hóa | `String -> String` | `andThen` |
| Đọc field hợp lệ | `Raw -> Result<Valid>` | `flatMap` với bước có thể lỗi |
| Đổi value đã hợp lệ | `Valid -> Domain` | `Result.map` |
| Tra catalog snapshot | `(Domain,Catalog) -> Result<Quote>` | `flatMap` và closure chụp catalog bất biến |
| Định dạng | `Quote -> String` | `Result.map` |
| Ghi database | `Command -> I/O outcome` | Shell/adapter có giao thức effect |

### 21.1. Chọn ranh giới “hàm thuần”

Những bước trên **giá trị đã chụp** có thể được kiểm thử mà không dựng HTTP server:

~~~java
Function<String, String> normalize = String::strip;
Function<String, Integer> count = String::length;
Function<String, Integer> reusable = normalize.andThen(count);
~~~

Việc lưu kết quả vào DB, phát sinh ID ngẫu nhiên hoặc đọc clock nên nằm trong những hàm có **tác dụng phụ được đặt tên**. Khi cần test, lớp shell có thể được thay bằng fake hoặc integration environment.

### 21.2. Không tạo một pipeline toàn `Object`

~~~java
Function<Object, Object> step1 = x -> x;
Function<Object, Object> step2 = x -> ((String) x).length();

Function<Object, Object> pipeline =
    step1.andThen(step2);
~~~

Code biên dịch nhưng caller có thể truyền `Integer` rồi gặp `ClassCastException`. Nối kiểu rộng `Object` để giảm lỗi compile thực chất đã chuyển **kiểm tra tĩnh thành lỗi runtime**.

Nếu output thật là `String` và bước sau nhận `String`, nên giữ `Function<T,String>` với đúng generic type, giúp compiler phát hiện mismatch trước khi chạy.

### 21.3. Closure có thể giúp cấu hình pipeline

~~~java
record Prefix(String text) {}

static Function<String, String> withPrefix(Prefix prefix) {
    java.util.Objects.requireNonNull(prefix, "prefix");
    return s -> prefix.text() + s;
}

Function<String, String> formatter =
    withPrefix(new Prefix("SKU: "))
        .andThen(String::strip);
~~~

`Prefix` chứa `String` bất biến, nên closure là một phép biến đổi dựa trên **giá trị cấu hình đã chụp**. Nếu chụp một `Map` mutable hoặc một repository live, phải xét lại tính thuần và tính ổn định của output.

### 21.4. Pipeline “cùng kiểu” và “đổi kiểu”

Một chuỗi các `UnaryOperator<String>` có thể đưa vào `List` rồi fold bằng identity:

~~~java
java.util.List<java.util.function.UnaryOperator<String>> steps =
    java.util.List.of(
        String::strip,
        s -> s.toUpperCase(java.util.Locale.ROOT),
        s -> "[" + s + "]"
    );

Function<String, String> combined = Function.identity();
for (var step : steps) {
    combined = combined.andThen(step);
}

System.out.println(combined.apply("  fp ")); // [FP]
~~~

Nhưng nếu bước thứ ba đổi `String -> Integer`, không thể nhét nó vào một `List<UnaryOperator<String>>`. **Thông tin kiểu ở mỗi ranh giới** là lý do có trường hợp biểu diễn pipeline bằng một chuỗi lời gọi typed trực tiếp dễ và an toàn hơn danh sách động không đồng nhất.

### 21.5. Composability không phải mục tiêu duy nhất

Thiết kế tốt còn phải xét:

- Độ rõ của tên và ranh giới nghiệp vụ.
- Chi phí validation và khả năng báo lỗi hữu ích.
- Độ chính xác số học, rounding và invariants.
- Phiên bản dữ liệu, concurrency và cache.
- Dễ debug, đo hiệu năng và khôi phục sau lỗi I/O.

Một API cực kỳ tổng quát nhưng buộc người đọc hiểu hàng loạt generic bounds đôi khi **kém hơn** vài method có tên rõ. Composition là **công cụ** chứ không phải một cuộc thi giảm số dòng.

## 22. Lazy evaluation, exception và chi phí thực thi

### 22.1. `Function.andThen` chỉ tạo lời ghép trước khi có input

~~~java
Function<String, String> first = s -> s.strip();
Function<String, Integer> second = String::length;

Function<String, Integer> composed =
    first.andThen(second);

// Chưa chạy first hoặc second.
Integer answer = composed.apply(" fp "); // Lúc này chạy cả hai.
~~~

Không nhầm với **lazy Stream pipeline**: việc `.map` chỉ mô tả transformation, và terminal operation mới quyết định traversal, short-circuit hay tối ưu bỏ qua bước không cần thiết.

### 22.2. Exception ở hàm đầu ngăn hàm sau chạy

~~~java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> square = x -> x * x;

Function<String, Integer> p = parse.andThen(square);

// p.apply("bad") ném NumberFormatException tại parse;
// square không được gọi.
~~~

Đây là **propagation bằng exception**, khác `Result.flatMap` **trả `Fail` như một giá trị**. Một pipeline phải định nghĩa lỗi của từng bước để caller biết xử lý thế nào.

### 22.3. `compose(null)` hoặc `andThen(null)` không hợp lệ

API `Function.compose`/`andThen` yêu cầu function được truyền vào khác null; Java ném `NullPointerException` nếu `before/after` là null. Đừng dùng null để biểu diễn “không có bước biến đổi”. Dùng:

~~~java
Function<String, String> optionalStep =
    Function.identity();
~~~

hoặc một `Optional<Function<T,T>>` với policy rõ nếu bước thật sự là tùy chọn.

### 22.4. Chuỗi cực dài có thể phát sinh nhiều lớp gọi lồng nhau

~~~java
Function<Integer, Integer> pipeline = Function.identity();
for (int i = 0; i < 100_000; i++) {
    pipeline = pipeline.andThen(x -> x + 1);
}
~~~

Đây là một hàm hợp thành cực sâu. Khi `apply`, các wrapper có thể tạo **chuỗi lời gọi lồng sâu**, gây overhead hoặc `StackOverflowError` tùy implementation/JIT/stack. Đừng coi tạo một `Function` object là cách tự động làm công việc 100.000 bước không cần stack.

Nếu số bước được tạo động và rất lớn, một **vòng lặp tuần tự trên danh sách function** có thể kiểm soát stack rõ hơn:

~~~java
static int runSteps(
        int input,
        java.util.List<java.util.function.IntUnaryOperator> steps) {
    int value = input;
    for (var step : steps) {
        value = step.applyAsInt(value);
    }
    return value;
}
~~~

Vòng lặp private không làm phép toán mất tính thuần nếu functions thuần và list đầu vào ổn định. Cần cân nhắc overflow/termination theo miền.

### 22.5. JIT có thể inline nhưng không cam kết zero-cost

Các lambda nhỏ có thể được tối ưu JIT trong hoàn cảnh phù hợp; compiler có thể inline nhiều lời gọi. Nhưng không nên khẳng định:

~~~text
Function composition luôn nhanh bằng một biểu thức trực tiếp.
~~~

hoặc:

~~~text
Mỗi lời gọi Function.andThen luôn cấp phát N object trên heap.
~~~

Hiệu năng phụ thuộc kiểu lambda, megamorphic call sites, warmup, escape analysis và workload. Nếu đường xử lý là hot path, dùng JMH/profiler để so direct code, `Function` pipeline và primitive-specialized operators.

### 22.6. Hệ quả của state mutable được closure capture

~~~java
int[] factor = {2};
Function<Integer, Integer> multiply = x -> x * factor[0];

System.out.println(multiply.apply(3)); // 6
factor[0] = 5;
System.out.println(multiply.apply(3)); // 15
~~~

`factor` là biến reference được capture (effectively final), nhưng **mảng được tham chiếu vẫn mutable**. Cùng input `3` cho kết quả khác vì đầu vào thật sự của function bao gồm `factor[0]` ẩn. Đừng suy từ “biến local được capture” rằng lambda luôn thuần hoặc bất biến.

### 22.7. Stream composition có điều kiện traversal khác

~~~java
long n = java.util.List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

Với nguồn có kích thước xác định, `count()` có thể tính số phần tử mà **không cần gọi `peek`**. Tương tự, `anyMatch` có thể short-circuit. Vì vậy, **tác dụng phụ bắt buộc** không nên được đặt trong callback trung gian của Stream rồi dựa vào số lần gọi như một hợp đồng.

Khác với `Function.andThen` trực tiếp được áp trên một giá trị, Stream có các tối ưu và cơ chế traversal riêng; không gom hai abstraction thành một mô hình thực thi duy nhất chỉ vì chúng đều dùng lambda.

## 23. Những ngộ nhận phổ biến về hợp thành hàm

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “`g ∘ f` là gọi g trước.” | Tính `f(x)` trước, rồi mới `g`. |
| “`f.andThen(g)` tương đương `f.compose(g)`.” | `andThen`: f rồi g; `compose`: g rồi f. |
| “Hai hàm trùng return type thì luôn ghép được.” | Phải so **output của hàm trước** với **input của hàm sau**. |
| “`Integer -> Number` và `Number -> Integer` an toàn như nhau.” | `Integer` đi vào consumer `Number` được; ngược lại không chắc. |
| “Có thể cast để giải quyết mọi mismatch.” | Cast có thể chuyển lỗi compile thành `ClassCastException` runtime. |
| “Nối được kiểu là đúng nghiệp vụ.” | Điều kiện miền, invariant và thứ tự rule vẫn phải đúng. |
| “Composition có tính giao hoán.” | Thường không; đổi thứ tự f và g có thể đổi output. |
| “Composition không có tính kết hợp.” | Có luật kết hợp về nhóm bước khi giữ thứ tự. |
| “Luật identity yêu cầu hai Function là cùng object.” | Luật nói về **kết quả theo giá trị**, không phải identity Java. |
| “`Function.identity()` biến null thành chuỗi rỗng.” | Identity trả nguyên input, kể cả null. |
| “Tạo `.andThen()` là lập tức chạy callback.” | Chỉ tạo function; callback chạy khi `apply`. |
| “`andThen` bảo đảm tổng thời gian bằng tổng độc lập các bước.” | JIT, allocation, GC và tài nguyên ảnh hưởng runtime. |
| “`Optional<Integer>` có thể đi thẳng vào `Integer -> String`.” | Cần `Optional.map`/`flatMap`/orElse xử lý context. |
| “`Optional.map` và `flatMap` giống hệt.” | `flatMap` tránh context lồng nhau khi mapper trả `Optional`. |
| “`Result.map` tự động tích lũy mọi lỗi.” | Fail-fast Result và accumulating Validation có luật riêng. |
| “Một lambda dùng trong `Result.map` luôn thuần.” | Callback vẫn có thể sửa state hoặc gọi I/O. |
| “`Predicate.and` giống `Function.andThen`.” | Predicate kiểm logic trên cùng input, có short-circuit. |
| “`Consumer.andThen` truyền giá trị trả về của consumer đầu.” | Consumer trả `void`; cả hai nhận cùng input theo thứ tự. |
| “Tất cả functional interfaces Java đều có `compose`.” | Cần xem API cụ thể; `IntFunction` không có `.compose` như Function. |
| “Generics Java tự covariant.” | `List<Integer>` không phải subtype của `List<Number>`; wildcard có vai trò riêng. |
| “Suy luận kiểu sẽ luôn chọn đúng overload.” | Có trường hợp cần target type/lambda để rõ ý định. |
| “Boxing không thay đổi tình huống null.” | Unboxing `null` gây `NullPointerException`. |
| “`record`/`final` khiến closure không thể đọc state mutable.” | Closure có thể giữ reference tới array/map mutable. |
| “Một pipeline đúng với input mẫu thì total.” | Còn phải xét null, overflow, parse lỗi, chia 0, thiếu SKU. |
| “Pure function cho phép đảo discount và tax.” | Purity không chứng minh phép toán giao hoán. |
| “`Stream.peek` luôn chạy một lần mỗi phần tử.” | Terminal operation/lazy optimization có thể bỏ traversal. |
| “Hàm hợp thành rất dài không bao giờ đầy stack.” | Wrapper gọi lồng sâu có thể gây overhead hoặc stack overflow. |
| “Nối hàm luôn nhanh hơn code có biến trung gian.” | Cần benchmark và độ rõ của code; không có bảo đảm chung. |
| “`Result` giải quyết timeout/transaction của database.” | I/O effect phải có giao thức ở shell. |

### 23.1. Chẩn đoán type mismatch theo ba câu hỏi

Khi compiler báo không thể dùng `.andThen()`/`.compose()`, kiểm:

1. **Hàm hiện tại nhận/trả kiểu gì?** Viết đầy đủ `Function<A,B>`.
2. **Hàm tiếp theo nhận/trả kiểu gì?** Viết `Function<C,D>`.
3. **Giá trị `B` có thể truyền vào tham số `C` không?** Nếu không, cần **một phép chuyển đổi hợp lệ có ý nghĩa**, không ép kiểu mù.

Nếu type phù hợp mà vẫn lỗi runtime, kiểm **null, precondition, parse, overflow, effect hoặc context**.

## 24. Bài tập thực hành có lời giải

Các bài tập đi từ phép hợp thành hai hàm, phân tích kiểu trong Java, đến hợp thành qua `Optional`/`Result`. Với code minh họa kiểu generic, giả sử đã import `java.util.function.*` và các kiểu liên quan.

### Bài 1 — Tính \(g \circ f\)

Cho \(f(x)=x+4\), \(g(x)=3x\). Tính \((g\circ f)(2)\).

**Lời giải:** `f(2)=6`, `g(6)=18`. Kết quả **18**. Thứ tự là `f` rồi `g`.

### Bài 2 — Tính \(f \circ g\)

Cùng hai hàm bài 1, tính \((f\circ g)(2)\).

**Lời giải:** `g(2)=6`, `f(6)=10`. Kết quả **10**, khác 18. Đây là phản ví dụ cho tính giao hoán.

### Bài 3 — Ghi đúng chữ ký của phép hợp thành

Cho `f: String -> Integer`, `g: Integer -> Boolean`. Kiểu của `g ∘ f`?

**Lời giải:** `String -> Boolean`, trong Java có thể là `Function<String,Boolean>`.

### Bài 4 — Vì sao không khớp kiểu?

Cho `f: String -> Integer`, `g: Boolean -> String`. Có thể nối `f.andThen(g)`?

**Lời giải:** Không. `Integer` không phải `Boolean`. Cần hàm trung gian `Integer -> Boolean`, ví dụ `n -> n > 0`, nếu điều đó đúng nghĩa nghiệp vụ.

### Bài 5 — Kiểu con ở output

Cho `parse: String -> Integer`, `show: Number -> String`. Có thể `parse.andThen(show)`?

**Lời giải:** Có. `Integer` là subtype của `Number`; `Function.andThen` cho phép `after` tiêu thụ một kiểu cha của output.

### Bài 6 — Sai chiều kiểu con

Cho `choose: String -> Number`, `onlyInt: Integer -> String`. Có ghép trực tiếp không?

**Lời giải:** Không an toàn, vì `choose` có thể trả `Double`. Có thể sửa bằng `Number -> String`, hoặc kiểm/giới hạn kết quả vào `Integer` với `Result<Integer>` trước khi gọi hàm chuyên biệt.

### Bài 7 — Đổi `andThen` thành `compose`

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;
Function<String, Integer> p = strip.andThen(length);
~~~

**Câu hỏi:** Viết cùng thứ tự bằng `compose`.

**Lời giải:**

~~~java
Function<String, Integer> p = length.compose(strip);
~~~

Nghĩa của cả hai là `length(strip(input))`.

### Bài 8 — Hai phép không giao hoán

~~~java
Function<Integer,Integer> add = n -> n + 2;
Function<Integer,Integer> square = n -> n * n;
~~~

Tính `add.andThen(square).apply(3)` và `square.andThen(add).apply(3)`.

**Lời giải:** `(3+2)^2=25`; `3^2+2=11`. Type giống nhau nhưng kết quả khác.

### Bài 9 — Hàm đồng nhất

Với `Function<String,String> strip`, `strip.andThen(Function.identity())` có đổi kết quả không?

**Lời giải:** Không đổi giá trị trên input hợp lệ. Luật right identity; không yêu cầu object `Function` mới chính là `strip`.

### Bài 10 — Tính kết hợp

~~~text
f: String -> String
g: String -> Integer
h: Integer -> Boolean
~~~

Hai biểu thức `f.andThen(g).andThen(h)` và `f.andThen(g.andThen(h))` có cùng kiểu gì?

**Lời giải:** Đều có kiểu `String -> Boolean` và cùng thứ tự `f -> g -> h`. Chúng tương đương theo kết quả trong miền các hàm được định nghĩa đúng; **không** đảo chỗ `f`, `g`, `h`.

### Bài 11 — Tạo pipeline chưa chạy

~~~java
Function<String,String> f = s -> {
    System.out.println("called");
    return s.strip();
};
Function<String,String> p = f.andThen(Function.identity());
~~~

**Câu hỏi:** Tạo biến `p` có in `"called"` chưa?

**Lời giải:** Chưa. `f` chạy khi `p.apply(input)` được gọi, không phải lúc `.andThen` tạo function mới.

### Bài 12 — Biên dịch được nhưng runtime lỗi

~~~java
Function<String,Integer> parse = Integer::parseInt;
Function<Integer,Integer> div = n -> 100/n;
~~~

`parse.andThen(div).apply("0")` có lỗi gì?

**Lời giải:** `ArithmeticException` do chia cho 0. Hai function khớp kiểu nhưng điều kiện miền của `div` không được bảo đảm. `"abc"` gây `NumberFormatException` tại `parse`.

### Bài 13 — Vì sao `Optional` không khớp?

~~~text
parse: String -> Optional<Integer>
show: Integer -> String
~~~

Vì sao không viết `parse.andThen(show)`?

**Lời giải:** Kết quả của `parse` là `Optional<Integer>`, không phải `Integer`. Có thể:

~~~java
String output = parse.apply("12")
    .map(show)
    .orElse("Invalid number");
~~~

Ở đây `parse` và `show` được giả định đã khai báo đúng chữ ký.

### Bài 14 — `map` hay `flatMap` với Optional?

~~~text
positive: Integer -> Optional<Integer>
~~~

Áp dụng lên `Optional<Integer>` nên dùng gì để không tạo `Optional<Optional<Integer>>`?

**Lời giải:** Dùng `.flatMap(positive)` hoặc `maybe.flatMap(n -> positive.apply(n))` tùy hình thức hàm. `.map(positive)` sẽ lồng context một tầng.

### Bài 15 — `Optional.map` khi callback trả null

`Optional.of(1).map(n -> (String)null)` cho kết quả gì?

**Lời giải:** `Optional.empty()`. Trong Java Optional, `map` dùng ngữ nghĩa `ofNullable`; việc một callback trả null có thể che bug nếu hợp đồng không cho phép null.

### Bài 16 — `Optional.flatMap` khi callback trả null

`Optional.of(1).flatMap(n -> null)` có trả `Optional.empty()` không?

**Lời giải:** Không. `flatMap` yêu cầu mapper trả một Optional khác null; Java ném `NullPointerException`. Cần trả `Optional.empty()` tường minh.

### Bài 17 — Lỗi có lý do

Một API phải phân biệt `"sku.required"`, `"sku.invalid"` và `"sku.not_found"`. Có nên dùng một `Optional.empty()` chung không?

**Lời giải:** Không đủ thông tin. Dùng `Result<Sku/Quote>` với `Issue(path,code)` hoặc một sealed outcome có nhánh lỗi rõ ràng.

### Bài 18 — `Result.map` không chạy trên Fail

Cho `Fail(quantity.invalid)` và callback `x -> x+1`. Kết quả `map` theo case study?

**Lời giải:** Vẫn là `Fail(quantity.invalid)`, callback không chạy. Đây là hợp đồng short-circuit của `Result`, không phải “hàm luôn được gọi đúng một lần”.

### Bài 19 — `Result.flatMap` tránh lồng context

~~~text
normalize : Raw -> Result<Normalized>
parse     : Normalized -> Result<Order>
~~~

**Câu hỏi:** Vì sao `normalize(raw).map(parse)` không phải luồng kết quả mong muốn?

**Lời giải:** Nó có thể tạo `Result<Result<Order>>`. Dùng `normalize(raw).flatMap(parse)` để nhận `Result<Order>` và truyền tiếp `Fail` nếu normalize thất bại.

### Bài 20 — Hai loại validation

Một form sai cả `name`, `quantity` và `price`. Có nên mong `Result.flatMap` tự tích lũy đủ ba lỗi?

**Lời giải:** Không. `Result.flatMap` thường **fail-fast**. Nếu ba validator độc lập và muốn trả đủ lỗi, dùng **Applicative-style accumulating Validation** hoặc gom danh sách Issue rồi mới dựng domain object.

### Bài 21 — Predicate khác composition

~~~java
Predicate<String> notBlank = s -> !s.isBlank();
Predicate<String> small = s -> s.length() <= 10;
Predicate<String> valid = notBlank.and(small);
~~~

`and` có truyền boolean của `notBlank` vào `small` không?

**Lời giải:** Không. Cả hai predicate nhận **cùng `String`**; `and` thực hiện short-circuit logic. Nếu `notBlank` false, `small` không cần chạy.

### Bài 22 — Consumer nối effect

`Consumer<String> save` và `Consumer<String> log` có thể dùng `.andThen()` không? Có thuần không?

**Lời giải:** Có thể nối thứ tự `save` rồi `log`, cùng nhận một input. Nhưng chúng gây I/O hoặc mutation theo chức năng; không được coi là phép biến đổi thuần có thể memoize vô điều kiện.

### Bài 23 — BiFunction và output

~~~java
BiFunction<Integer,Integer,Integer> sum = Integer::sum;
Function<Integer,String> show = n -> "sum=" + n;
~~~

**Câu hỏi:** Kết quả của `sum.andThen(show)` nhận bao nhiêu tham số?

**Lời giải:** Vẫn nhận **hai** tham số `(Integer,Integer)`, trả `String`; kiểu là `BiFunction<Integer,Integer,String>`. `andThen` chỉ nối trên **result**, không tự loại bỏ tham số.

### Bài 24 — Bind một tham số

Muốn biến `BiFunction<Integer,Integer,Integer> add` thành hàm `Integer -> Integer` luôn cộng 8, làm sao?

**Lời giải:** Dùng `Function<Integer,Integer> plusEight = x -> add.apply(x,8);`, hoặc helper `bindSecond(add,8)` trong bài. Nếu giá trị cố định là mutable object, phải xét closure capture và ownership.

### Bài 25 — Primitive composition

~~~java
IntUnaryOperator plusTwo = n -> n + 2;
IntUnaryOperator square = n -> n*n;
~~~

Tính `plusTwo.compose(square).applyAsInt(3)`.

**Lời giải:** `square` chạy trước: `9`, rồi `plusTwo`: **11**. Với `.andThen(square)` sẽ là **25**.

### Bài 26 — Overflow và khớp kiểu

`IntUnaryOperator doubleIt = n -> n*2` trên `Integer.MAX_VALUE` có trả số nguyên toán học chính xác không?

**Lời giải:** Không. Nó cho `-2` theo wraparound của `int`. Nếu muốn chính xác với số lớn, dùng `BigInteger`; nếu muốn báo lỗi tràn, dùng `Math.multiplyExact` và hợp đồng lỗi tương ứng.

### Bài 27 — Closure capture mutable array

~~~java
int[] factor = {2};
Function<Integer,Integer> multiply = x -> x * factor[0];
factor[0] = 5;
~~~

`multiply.apply(3)` trước và sau sửa array có cùng kết quả không?

**Lời giải:** Không. Trước sửa là `6`, sau sửa là `15`. Closure giữ reference tới **mảng mutable**, vì vậy hàm phụ thuộc state ngoài tham số `x`.

### Bài 28 — Case study báo giá

SKU `JAVA` giá 1000 đơn vị, quantity 2, discount 10%, tax 8% **trên net**. Tổng thanh toán?

**Lời giải:**

~~~text
subtotal = 2 × 1000 = 2000
discount = 200
net = 1800
tax = 144
total = 1944
~~~

Trong `CompositionOrderDemo`, `evaluate(new RawOrder(" java ","2"), ...)` trả `Ok(Quote total=1944)`.

### Bài 29 — Case study lỗi dữ liệu

Với `RawOrder("JAVA","2147483648")`, pipeline dừng ở đâu?

**Lời giải:** `normalize` tạo `NormalizedOrder` hợp lệ; `parse` thấy giá trị lớn hơn `Integer.MAX_VALUE` và trả `Fail(quantity.out_of_range)`. `quote` **không chạy**.

### Bài 30 — Hoán vị pipeline và quyền đổi thứ tự

Một pipeline dùng `normalize -> validate -> quote -> format`. Có thể chuyển `format` lên trước `quote` không nếu hai hàm đều trả `String` trong một phiên bản API?

**Lời giải:** Không thể kết luận chỉ từ kiểu. `format` có thể làm mất dữ liệu số chính xác hoặc chuyển domain value thành chuỗi hiển thị không còn phù hợp để tính toán. Cần xem **ngữ nghĩa và invariant**; thường format thuộc bước cuối.

### Bài 31 — Stream callback có chắc được gọi?

~~~java
long count = List.of(1,2,3).stream()
    .peek(System.out::println)
    .count();
~~~

**Lời giải:** Không thể dùng đoạn này để bảo đảm in ba dòng: `count()` có thể dùng kích thước nguồn mà không traversal qua `peek`. Các side effect bắt buộc phải ở boundary thích hợp.

### Bài 32 — Pipeline quá sâu

Vì sao hợp thành 100.000 `Function<Integer,Integer>` không mặc nhiên hiệu quả?

**Lời giải:** Có thể tạo nhiều wrapper, lời gọi lồng sâu, áp lực stack hoặc overhead runtime. Với pipeline rất dài sinh động, một vòng lặp trên danh sách `IntUnaryOperator` có thể dễ kiểm soát hơn; cần benchmark và xác định overflow.

### Bài 33 — Kiểm luật theo giá trị

Tại sao JUnit nên viết `assertEquals(f.apply(x), f.andThen(Function.identity()).apply(x))` thay vì `assertSame(f, f.andThen(Function.identity()))`?

**Lời giải:** Luật identity phát biểu **hai hàm cho cùng giá trị với cùng input**. Java không bắt buộc các `Function` là cùng object reference hoặc `equals` nhận diện tương đương toán học.

### Bài 34 — Thiết kế lại hàm khó nối

Một method nhận raw String, tự đọc DB, parse số, tính tổng, ghi log rồi trả một `long`. Đề xuất cách tách thành pipeline FP.

**Gợi ý lời giải:**

~~~text
Shell:
  decode request + snapshot catalog/policy

Core:
  normalize : Raw -> Result<Normalized>
  parse     : Normalized -> Result<ValidOrder>
  quote     : (ValidOrder,Catalog,Policy) -> Result<Quote>
  format    : Quote -> ResponseDto

Shell:
  persistence, audit, network response
~~~

Ghép các bước `Result` bằng `flatMap`, dùng `map` khi callback trả giá trị thuần. Mọi bước phải có **kiểu và lỗi rõ**, không phụ thuộc việc code dài hay ngắn.

## 25. Checklist thiết kế pipeline hợp thành hàm

### 25.1. Kiểu và thứ tự

1. **Đã viết chữ ký `A -> B` cho từng bước chưa?**
2. **Output của bước trước có truyền được vào input của bước sau không?**
3. **Đã phân biệt `f.andThen(g)` với `g.compose(f)` chưa?**
4. **Ký hiệu \(g\circ f\) có được đọc đúng là chạy f trước không?**
5. **Có đang giả định `Function<T,R>` là covariant/contravariant mọi chỗ không?**
6. **Có kiểm wildcard `? super` và `? extends` theo hướng tiêu thụ/sinh giá trị không?**
7. **Có cast sang `Object` chỉ để compiler không báo lỗi không?**
8. **Có cần một adapter chuyển kiểu mang ý nghĩa nghiệp vụ không?**
9. **Có type trung gian nào cần được đặt tên để người đọc hiểu không?**
10. **Có nhầm khớp generic type với việc tiền điều kiện được thỏa không?**

### 25.2. Luật hợp thành và tính thuần

11. **Có test identity `f ∘ id = id ∘ f = f` theo giá trị không?**
12. **Có test associativity mà giữ nguyên thứ tự f -> g -> h không?**
13. **Có tránh suy từ associativity sang commutativity không?**
14. **Có ghi rõ những bước không được đảo thứ tự như tax/discount hoặc decode/validate không?**
15. **Có phụ thuộc ẩn vào clock, random, config, database hoặc mutable state không?**
16. **Có closure capture mảng/Map/object mutable không?**
17. **Có side effect trong callback khiến retry/memoization đổi hành vi không?**
18. **Có phân biệt mutation private với sửa dữ liệu caller sở hữu không?**
19. **Có phân biệt value equality với reference identity của Function/DTO không?**
20. **Có test cùng input immutable cho cùng giá trị trên nhiều lần chạy không?**

### 25.3. Lỗi, null và context

21. **Có tiền điều kiện về null, rỗng, overflow hoặc quantity dương chưa được kiểm không?**
22. **Nhánh dữ liệu sai được biểu diễn thành lỗi có kiểu hay một exception có hợp đồng không?**
23. **Có đang truyền `Optional<T>` vào một hàm cần `T` không?**
24. **Nếu mapper trả Optional/Result, đã cân nhắc `flatMap` để không lồng context chưa?**
25. **`Fail` có truyền tiếp lỗi mà không chạy downstream callback không?**
26. **Có cần accumulating Validation thay vì Result fail-fast không?**
27. **Có dùng `Optional.empty()` để che nhiều nguyên nhân lỗi cần phân biệt không?**
28. **Có nguy cơ unbox `null` thành primitive hoặc cast sai kiểu không?**
29. **Có test parse lỗi, số quá giới hạn, SKU không tồn tại và policy thiếu không?**
30. **Có phân biệt lỗi miền với timeout/database failure không?**

### 25.4. Java, hiệu năng và kiến trúc

31. **Có chọn đúng interface `Function`, `Predicate`, `Consumer`, `BiFunction` hoặc primitive specialization không?**
32. **Có dựa vào việc `.andThen` luôn là phép thuần dù dùng `Consumer` không?**
33. **Tạo pipeline và `apply` có được phân biệt rõ không?**
34. **Có chuỗi function quá dài cần điều khiển bằng vòng lặp để tránh stack overhead không?**
35. **Có đặt I/O bắt buộc vào callback trung gian của Stream không?**
36. **Có dự đoán hiệu năng chỉ từ số lượng lambda mà không đo JIT/GC/boxing không?**
37. **Có giới hạn input length và kiểm dữ liệu ngoài trước khi allocate quá nhiều không?**
38. **Có tách functional core trên snapshot khỏi imperative shell I/O không?**
39. **Đã kiểm snapshot/cấu hình/policy được chụp nhất quán và có version khi cần chưa?**
40. **Có một sơ đồ pipeline ghi rõ kiểu kết quả, lỗi và những bước effectful không?**

Khi một pipeline khó hiểu, hãy **viết lại các chữ ký cạnh nhau** và đặt dấu mũi tên giữa từng type. Phần lớn lỗi composition sẽ lộ rõ trước khi phải chạy debugger.

## 26. Tổng kết: hợp thành bắt đầu từ hợp đồng kiểu

Ta xuất phát từ phép:

\[
f:A\to B,\quad g:B\to C
\quad\Longrightarrow\quad
g\circ f:A\to C,
\]

với:

\[
(g\circ f)(x)=g(f(x)).
\]

Trong Java:

~~~java
Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> a = strip.andThen(length);
Function<String, Integer> b = length.compose(strip);

// Cùng thứ tự biến đổi:
// input -> strip -> length -> Integer
~~~

Hai luật cốt lõi giúp ta ghép các bước theo cách dễ suy luận:

~~~text
Identity:
  id -> f == f -> id == f

Associativity:
  (f -> g) -> h == f -> (g -> h)
  Thứ tự luôn là f -> g -> h.
~~~

Nhưng chúng **không có nghĩa phép hợp thành giao hoán**. `g ∘ f` và `f ∘ g` thường khác nhau hoặc một chiều thậm chí **không tương thích kiểu**. Cũng không thể suy rằng code đã compile là luôn an toàn: miền giá trị, null, exception, tiền điều kiện, rounding và ý nghĩa nghiệp vụ vẫn cần được chứng minh.

Khi một bước trả `Optional<T>` hoặc `Result<T>`, kiểu đã có **ngữ cảnh**. Muốn nối bước tiếp theo, ta dùng `map` khi biến đổi giá trị thuần, `flatMap` khi callback tự trả một context tương ứng, và mô hình hóa nhánh lỗi phù hợp. Đây là cầu nối tự nhiên từ **function composition** sang **Functor/Monad** trong tư duy lập trình hàm.

~~~text
       A --f--> B --g--> C
       |                  ^
       +------ g ∘ f -----+

       Raw
        |
        v
     Result<Validated>
        |
        | flatMap (bước có thể lỗi)
        v
     Result<Domain>
        |
        | map (bước trả giá trị)
        v
     Result<Output>
        |
        v
     Imperative shell: I/O, audit, response
~~~

**Nguyên tắc thực hành:** mỗi khi ghép hai hàm, hãy trả lời ba câu hỏi — **“Kiểu đầu ra có khớp kiểu đầu vào không?”, “Giá trị đó có đáp ứng miền và invariant của bước sau không?”, “Thứ tự này có đúng ý nghĩa nghiệp vụ và ranh giới tác dụng phụ không?”**. Khi cả ba câu hỏi có câu trả lời rõ ràng, phép hợp thành mới thực sự trở thành nền tảng để xây phần mềm **dễ kiểm thử, dễ thay đổi và dễ suy luận theo Functional Programming**.
