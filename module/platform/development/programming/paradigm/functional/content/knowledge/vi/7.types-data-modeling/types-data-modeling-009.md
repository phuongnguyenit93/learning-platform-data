# Kiểu tham số (parametric polymorphism) và hàm tổng quát

Giả sử ta viết ba hàm cùng một ý tưởng:

```java
static String firstString(java.util.List<String> values) {
    return values.get(0);
}

static Integer firstInteger(java.util.List<Integer> values) {
    return values.get(0);
}

static Order firstOrder(java.util.List<Order> values) {
    return values.get(0);
}
```

Ba hàm chỉ khác **kiểu phần tử**, trong khi cách chọn phần tử hoàn toàn giống nhau. Việc phải nhân bản logic cho mỗi kiểu dễ tạo trùng lặp, khiến sửa lỗi khó và làm API thiếu khả năng hợp thành. Ta có thể nói chính xác hơn: “Với **bất kỳ kiểu phần tử** `T` nào, nếu danh sách có ít nhất một phần tử thì tôi trả về một giá trị thuộc chính kiểu `T` ấy.”

```java
static <T> T first(java.util.List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException(
            "Expected non-empty list"
        );
    }
    return values.get(0);
}
```

Đây là **hàm tổng quát** (*generic function*) dựa trên **đa hình tham số** (*parametric polymorphism*): cấu trúc thuật toán giữ nguyên, còn kiểu `T` được chọn tại **điểm sử dụng**. Đặc biệt, chữ ký `<T> T first(List<T>)` bảo đảm **kiểu kết quả liên hệ với kiểu đầu vào**; nó không có nghĩa trả một `Object` bất kỳ và buộc người gọi tự ép kiểu.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Kiến thức này phục vụ tư duy lập trình hàm: hàm thuần, dữ liệu bất biến, các phép biến đổi hàm bậc cao, hợp thành, đệ quy, lazy evaluation và suy luận theo kiểu. Nó còn là nền tảng để hiểu vì sao các abstraction như `map`, `filter`, `fold`, `Optional`, Functor và Monad có thể sử dụng cùng một cấu trúc đối với nhiều kiểu giá trị mà không nhân đôi thuật toán.

Các ví dụ chính dùng **Java 17**, có đối chiếu với **TypeScript** và ký hiệu kiểu của ngôn ngữ hàm như **Haskell** khi giúp làm rõ ý nghĩa. Trừ khi có chú thích khác, các đoạn code nhỏ có thể cần đặt trong một class/method với import tương ứng; những chương trình độc lập sẽ ghi rõ tên file. Một số ví dụ cố tình **không biên dịch** để chỉ ra giới hạn hệ thống kiểu và được đánh dấu rõ.

## Mục tiêu học tập

Học xong bài này, bạn có thể:

1. Định nghĩa **parametric polymorphism** và phân biệt với **subtype polymorphism** và **ad-hoc polymorphism/overloading**.
2. Đọc và tự viết **chữ ký hàm generic** Java như `static <T> T first(List<T>)`, hiểu vai trò của `T`.
3. Phân biệt khai báo **generic method** với khai báo **generic class/interface/record**.
4. Giải thích cách compiler **suy luận kiểu** khi gọi hàm tổng quát và khi truyền method reference/lambda vào `Stream`.
5. Hiểu **kiểu đầu vào liên hệ với kiểu đầu ra** thông qua tham số kiểu chung, không đánh rơi thông tin vào `Object`.
6. Sử dụng `Function<A,B>`, `Predicate<T>`, `BiFunction<A,B,R>` và `compose` trong các hàm bậc cao tổng quát.
7. Phân biệt hàm tổng quát **thực sự độc lập với kiểu** và hàm generic có **ràng buộc kiểu** như `<T extends Comparable<? super T>>`.
8. Đọc và sử dụng **wildcards** `? extends T` và `? super T` theo nguyên tắc PECS, biết khi nào cần **named type parameter**.
9. Nhận diện **invariance** của `List<T>` trong Java và ảnh hưởng tới thiết kế API.
10. Hiểu **parametricity** và một số “định lý miễn phí” (*free theorems*) ở mức trực giác, cùng giới hạn do `null`, exceptions, reflection, side effects và equality.
11. Phân biệt **Java type erasure** với generics ở runtime và nhận biết unchecked casts, raw types, heap pollution.
12. Dùng generic value objects, `Optional<T>` và kiểu kết quả có phân biệt success/error một cách an toàn.
13. Giải thích vì sao Java không hỗ trợ **higher-kinded type parameters** theo cách trực tiếp như ký hiệu `F<_>` và những đánh đổi với Functor/Monad.
14. Thiết kế, kiểm thử và chọn abstraction vừa tổng quát vừa dễ đọc, không lạm dụng generics.

## 1. “Đa hình” gồm nhiều cơ chế khác nhau

Từ *polymorphism* nghĩa là một giao diện có thể áp dụng trong nhiều tình huống kiểu. Nhưng các cơ chế phổ biến **không giống nhau**:

| Hình thức | Cơ chế chính | Ví dụ Java | Câu hỏi thiết kế |
| --- | --- | --- | --- |
| **Parametric polymorphism** | Viết một thuật toán với biến kiểu `T` | `<T> List<T> copy(List<T>)` | Thuật toán có độc lập với kiểu phần tử không? |
| **Subtype polymorphism** | Một object của subtype dùng qua interface/base type | `Shape shape = new Circle()` | Hành vi nào được dispatch theo object runtime? |
| **Ad-hoc polymorphism** | Chọn implementation theo kiểu/overload | `print(int)`, `print(String)` | Có nhiều triển khai khác nhau cho từng kiểu không? |

### 1.1. Parametric polymorphism: cùng logic cho mọi `T`

```java
import java.util.List;

static <T> boolean isEmpty(List<T> values) {
    return values.isEmpty();
}

boolean a = isEmpty(List.of("A", "B"));
boolean b = isEmpty(List.of(1, 2, 3));
```

`isEmpty` không cần biết `T` là `String` hay `Integer`. Nó chỉ sử dụng thao tác `List.isEmpty()` mà hợp đồng của `List<T>` cung cấp.

### 1.2. Subtype polymorphism: hành vi có thể khác theo implementation

```java
interface Shape {
    double area();
}

record Square(double side) implements Shape {
    @Override
    public double area() {
        return side * side;
    }
}

record Circle(double radius) implements Shape {
    @Override
    public double area() {
        return Math.PI * radius * radius;
    }
}

static double area(Shape shape) {
    return shape.area();
}
```

Hàm `area` nhận `Shape`, gọi **hành vi đa hình** của mỗi subtype. Nó không cần là generic method, và mỗi implementation `area()` có logic khác nhau.

### 1.3. Overloading không phải generics

```java
static String describe(int x) {
    return "number=" + x;
}

static String describe(String x) {
    return "text=" + x;
}
```

Hai hàm có **implementation khác nhau** được chọn qua overload resolution. Không nên gọi đây là một hàm generic `<T> describe(T)` nếu chính thuật toán phụ thuộc mạnh vào việc `T` là kiểu nào.

### 1.4. Kết hợp nhiều cơ chế là bình thường

```java
import java.util.List;

static <T extends Shape> double sumAreas(List<T> shapes) {
    return shapes.stream()
        .mapToDouble(Shape::area)
        .sum();
}
```

Hàm `sumAreas` vừa generic theo subtype `T`, vừa gọi `Shape.area()` được dispatch theo implementation. **Có `<T>` không đồng nghĩa hàm độc lập hoàn toàn với hành vi của kiểu**: bound `extends Shape` cho phép sử dụng interface của `Shape`.

## 2. Cú pháp và phạm vi của tham số kiểu trong Java

Một generic method thường có cấu trúc:

```java
static <T> T identity(T value) {
    return value;
}
```

Đọc từ trái sang phải:

1. `static`: phương thức tĩnh (không bắt buộc cho generic method).
2. `<T>` **đứng trước return type**: khai báo biến kiểu `T` cho method.
3. `T` trước tên method: kiểu kết quả.
4. `T value`: kiểu đầu vào dùng **cùng biến kiểu**.

Vì `T` xuất hiện cả trong input và output, compiler có thể suy ra quan hệ:

```java
String s = identity("hello"); // T là String.
Integer n = identity(42);     // T là Integer.
```

### 2.1. Khác biệt giữa `<T> T identity(T)` và `Object identity(Object)`

```java
static Object weakIdentity(Object value) {
    return value;
}

static <T> T strongIdentity(T value) {
    return value;
}
```

`weakIdentity("A")` được nhìn qua kiểu tĩnh `Object`, cần cast nếu muốn gán `String`; trong khi `strongIdentity("A")` giữ quan hệ `String -> String` để compiler suy luận. `Object` không phải “generic hơn” chỉ vì nó là superclass của nhiều kiểu.

### 2.2. Phải khai báo `<T>` đúng vị trí

```java
// Đúng:
static <T> T echo(T value) {
    return value;
}

// Sai nếu không có type parameter T ở scope:
// static T echo(T value) { return value; }
```

`T` không phải tên kiểu tồn tại sẵn giống `String`; nó là **biến kiểu** cần được khai báo.

### 2.3. Có thể có nhiều tham số kiểu

```java
import java.util.Map;

static <K, V> Map.Entry<K, V> entry(K key, V value) {
    return Map.entry(key, value);
}

var e = entry("score", 42);
// Map.Entry<String, Integer>, suy luận từ đối số.
```

`K` và `V` độc lập. Nếu hai đối số phải cùng kiểu, cần **dùng chung `T`**; nếu có vai trò khác, dùng `K,V` hoặc `A,B` giúp hợp đồng chính xác.

### 2.4. Tránh đặt tên `T` cho mọi ý nghĩa

Quy ước phổ biến:

- `T`: một kiểu giá trị bất kỳ.
- `E`: phần tử của collection.
- `K`, `V`: khóa và giá trị của Map.
- `A`, `B`, `R`: đầu vào/đầu ra của hàm.

Các tên này là **quy ước**, không phải từ khóa bắt buộc. Với API có nhiều biến kiểu phức tạp, tên gợi nghĩa hơn cũng hợp lệ:

```java
static <Input, Output> java.util.List<Output> transform(
    java.util.List<Input> values,
    java.util.function.Function<? super Input, ? extends Output> fn
) {
    return values.stream().map(fn).toList();
}
```

### 2.5. Generic method khác generic class

```java
record Box<T>(T value) {}

final class Utilities {
    static <T> T first(java.util.List<T> input) {
        return input.get(0);
    }
}
```

- `Box<T>` khai báo `T` ở **cấp type**, dùng cho component/method của instance.
- `Utilities.first` khai báo `T` ở **cấp method**, mỗi lời gọi có thể suy ra kiểu khác.

Một static method trong generic class **không được phép tự dùng type parameter của instance** nếu không khai báo method type parameter riêng:

```java
class Container<T> {
    // Không hợp lệ:
    // static T give(T value) { return value; }

    // Hợp lệ: U riêng của method.
    static <U> U give(U value) {
        return value;
    }
}
```

## 3. Java generic method được chọn kiểu khi gọi

```java
import java.util.List;

static <T> T last(List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("Empty list");
    }
    return values.get(values.size() - 1);
}

String a = last(List.of("red", "blue"));
Integer b = last(List.of(1, 2, 3));
```

Đây là một method declaration duy nhất. Không phải ta đã tạo thủ công `lastString`, `lastInteger` và mọi biến thể khác.

### 3.1. Compiler suy luận kiểu qua tham số

Trong `last(List.of("red","blue"))`, input biểu lộ phần tử kiểu `String`, nên `T` thường suy ra `String`. Với input `List<Integer>`, `T` suy ra `Integer`.

Không nên diễn giải là “runtime tạo ra một class method riêng cho từng kiểu” theo nghĩa specialization như template C++. Java generics thông thường hoạt động qua **type erasure**; xem mục 12.

### 3.2. Có thể cung cấp type witness tường minh

```java
String name = Utilities.<String>first(
    List.of("An", "Bình")
);
```

Cú pháp `Utilities.<String>first(...)` đưa type argument `String` trực tiếp cho generic method. Thường compiler tự suy ra, nhưng type witness hữu ích khi inference khó hiểu hoặc input quá ít thông tin.

### 3.3. `List.of()` rỗng có thể phụ thuộc target type

```java
import java.util.List;

List<String> strings = List.of();
List<Integer> numbers = List.of();
```

Một factory generic như `List.of()` không có đối số để suy kiểu từ giá trị; compiler có thể sử dụng **target type** (ngữ cảnh gán) để xác định kiểu mong muốn. Ở những vị trí không có target rõ, nó có thể suy ra một kiểu rộng hơn như `Object`.

### 3.4. Generic types không dùng trực tiếp primitive làm type argument

```java
// Không hợp lệ:
// List<int> numbers;

// Hợp lệ:
List<Integer> numbers = List.of(1, 2, 3);
```

`List<Integer>` chứa reference tới wrapper `Integer`; boxing/unboxing có thể phát sinh. Với đường xử lý số lớn, Java có `IntStream`, `LongStream` và các primitive functional interfaces, nhưng chúng không phải là `List<int>`.

### 3.5. Một khai báo generic không hứa hàm total

`first(List<T>)` hoạt động với nhiều kiểu `T` nhưng **không được định nghĩa cho danh sách rỗng** nếu thiết kế bằng exception. Parametric polymorphism liên quan **kiểu**; nó không tự chứng minh thuật toán xử lý mọi **giá trị** hợp lệ của các kiểu đó.

Nếu muốn API tổng quát và total hơn trên danh sách rỗng, có thể trả `Optional<T>`:

```java
import java.util.List;
import java.util.Optional;

static <T> Optional<T> firstOrEmpty(List<T> values) {
    return values.isEmpty()
        ? Optional.empty()
        : Optional.of(values.get(0));
}
```

`Optional.of` từ chối null. Nếu API cho phép collection chứa null, cần xác định **vắng mặt khác gì phần tử null** trước khi chọn `Optional<T>` làm hợp đồng.

## 4. Không phải lúc nào type parameter cũng hữu ích

Hai cách nhận input:

```java
static void printAny(Object value) {
    System.out.println(value);
}

static <T> void printGeneric(T value) {
    System.out.println(value);
}
```

Nếu `T` chỉ xuất hiện **một lần trong tham số** và không có ràng buộc quan hệ với input khác hoặc return type, generic method có thể **không thêm lợi ích kiểu đáng kể**. `printAny(Object)` đã đủ cho một API log thông thường.

Tương tự:

```java
static <T> int length(java.util.List<T> input) {
    return input.size();
}
```

Nếu không quan tâm phần tử `T`, chữ ký sau có thể biểu đạt ý định trực tiếp hơn:

```java
static int length(java.util.List<?> input) {
    return input.size();
}
```

### 4.1. Khi nào cần named type parameter?

Dùng `<T>` khi phải **liên kết từ hai vị trí trở lên**:

```java
static <T> T choose(
    boolean condition,
    T whenTrue,
    T whenFalse
) {
    return condition ? whenTrue : whenFalse;
}
```

`T` liên hệ kiểu của cả hai nhánh với kiểu trả về. Cần chú ý Java có thể chọn một **kiểu chung** cho hai đối số khác kiểu; khai báo này không ép hai runtime class phải giống hệt nhau.

### 4.2. Wildcard để nói “tôi không cần biết tên kiểu”

```java
import java.util.List;

static int count(List<?> values) {
    return values.size();
}
```

`List<?>` có nghĩa một List có **một kiểu phần tử không xác định**. Ta có thể quan sát `size` hoặc đọc thành `Object`, nhưng không được tùy ý thêm một phần tử khác null vì không biết kiểu phần tử thực.

### 4.3. Generic type parameter không làm runtime cast an toàn

```java
// Phản mẫu:
// @SuppressWarnings("unchecked")
// static <T> T unsafe(Object value) {
//     return (T) value;
// }
```

Phương thức trên chỉ **giả vờ** có quan hệ kiểu giữa input và output. Cast `(T)` có thể không được kiểm chứng đầy đủ tại vị trí đó vì type erasure, dẫn đến `ClassCastException` ở nơi sử dụng. Tính tổng quát an toàn đến từ **cấu trúc thuật toán bảo toàn kiểu**, không phải từ một ép kiểu unchecked.

## 5. Hàm tổng quát có thể suy luận được điều gì từ `T`?

Trong hệ thống kiểu parametric lý tưởng, một hàm:

\[
f : \forall T.\; T \to T
\]

được viết sao cho **không biết chi tiết của `T`**. Nếu hàm hoàn toàn thuần, total và không có khả năng tạo một giá trị `T` “từ không khí”, sự hạn chế này cho ta một suy luận rất mạnh: với một đầu vào `T`, hành vi tổng quát tự nhiên nhất là **trả lại chính giá trị đó**.

### 5.1. Ví dụ `identity`

```java
import java.util.function.Function;

static <T> T identity(T value) {
    return value;
}

static <T> Function<T, T> identityFunction() {
    return Function.identity();
}
```

Đây là những ví dụ thuận lợi cho **tính đa hình thật sự**: hàm không hỏi một giá trị là String, List, hay Order; nó chỉ chuyển tiếp `T`.

### 5.2. Nhưng Java cho phép những “lối thoát” khỏi suy luận thuần

```java
static <T> T alwaysNull(T value) {
    return null;
}

static <T> T fail(T value) {
    throw new IllegalStateException("No result");
}
```

Cả hai có thể biên dịch trên Java nhưng không phải implementation `identity`. Do đó không được khẳng định “chỉ nhìn chữ ký `<T> T f(T)` trong Java là chứng minh f trả chính input”.

Java còn cho phép side effects, equality, reflection, runtime type checks, casting và state, nên những **định lý miễn phí** cần phát biểu **kèm giả định**.

### 5.3. Vì sao điều này quan trọng cho thiết kế API?

Một chữ ký generic liên kết đầu vào và đầu ra giúp người đọc **giới hạn phạm vi những việc hàm có thể làm**, trước cả khi đọc implementation. Chẳng hạn một hàm:

```java
static <A, B> java.util.List<B> map(
    java.util.List<A> source,
    java.util.function.Function<? super A, ? extends B> f
) {
    return source.stream().map(f).toList();
}
```

không được giả định rằng `A` hay `B` có thể cộng, so sánh, serialize hoặc xử lý như số. Nếu implementation muốn dùng những phép đó, nó phải có **interface/bound phù hợp**, hoặc phải dùng một callback do caller cung cấp.

### 5.4. Parametricity khác “một chương trình không có lỗi”

Ngay cả một hàm có chữ ký rất đẹp vẫn có thể:

- Ném exception khi input rỗng.
- Trả `null` nếu không có kết quả.
- Sửa cấu trúc mutable được truyền vào.
- Gọi global state để quyết định output.
- Lạm dụng reflection/unchecked cast.

Chữ ký giúp tăng mức **ràng buộc trước khi chạy**, nhưng phần hợp đồng như non-null, immutability, exception, purity, thread safety và hiệu năng **không tự xuất hiện chỉ nhờ `<T>`**.

## 6. Một “free theorem” dễ hiểu: map và identity

Trong mô hình toán học của một danh sách và ánh xạ thuần khiết:

\[
\operatorname{map}(\mathrm{id}, xs)=xs
\]

về **chuỗi giá trị**, vì áp dụng hàm identity cho mỗi phần tử không thay đổi giá trị nào.

```java
import java.util.List;
import java.util.function.Function;

List<String> original = List.of("An", "Bình");

List<String> mapped = original.stream()
    .map(Function.identity())
    .toList();

System.out.println(mapped.equals(original)); // true
```

Điều cần đọc đúng:

1. Hai list có **cùng giá trị và thứ tự** theo `List.equals`.
2. Không có bảo đảm chúng **cùng object identity** (`mapped == original`).
3. `Stream.toList()` trả list unmodifiable; nếu input mutable thì **mutability contract khác** ngay cả khi các phần tử hiện tại có cùng giá trị.
4. Nếu phần tử là object mutable, `map(identity)` **không deep-copy** chúng.

Vì thế luật `map(id, xs)=xs` trong toán học cần được chuyển thành **đúng loại tương đương** trong Java: thường là equality của giá trị dãy, **không phải** identity hay toàn bộ API behavior khi một vế có thể bị sửa.

### 6.1. Luật hợp thành map

Với hai hàm thuần và total `f:A->B`, `g:B->C`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

```java
import java.util.List;
import java.util.function.Function;

Function<String, Integer> length = String::length;
Function<Integer, Integer> doubleIt = x -> x * 2;

List<String> source = List.of("a", "java", "fp");

List<Integer> separate = source.stream()
    .map(length)
    .map(doubleIt)
    .toList();

List<Integer> composed = source.stream()
    .map(length.andThen(doubleIt))
    .toList();

System.out.println(separate.equals(composed)); // true
```

Nhưng nếu `f`/`g` đọc clock, cập nhật counter hoặc có lỗi phụ thuộc số lần gọi, tương đương đầy đủ của **hành vi quan sát** có thể đòi thêm giả định. Trong Stream, một terminal khác còn có thể bỏ qua bước `map` không cần thiết.

### 6.2. “Free theorem” đến từ quan hệ kiểu, không phải tên hàm

Một quy tắc generic như `map` không phải gọi là Functor chỉ vì đặt tên `map`. Functor yêu cầu **các luật bảo toàn identity và composition** cho một cấu trúc có cách ánh xạ trên phần tử, trong một mô hình ngữ nghĩa xác định. Kiểu và cách thực thi cung cấp **khả năng** biểu diễn abstraction, còn luật phải được xác lập/kiểm thử theo hợp đồng.

### 6.3. Hãy phát biểu giới hạn của trực giác parametricity

Ở các ngôn ngữ có kiểu thuần hơn, các định lý tự do có thể chứng minh rất mạnh từ kiểu. Trong Java, một phương thức `<T>` vẫn có quyền gọi `Object.toString()`, `getClass()`, `equals()` hoặc reflection/casting. Vì vậy, không chuyển mọi phát biểu toán học thành **đảm bảo compiler Java** mà không nêu tiền đề.

## 7. Hàm tổng quát trong lập trình hàm bậc cao

Java sử dụng các functional interfaces để đưa hành vi vào giá trị. Generics giữ mối quan hệ giữa **kiểu của input, kiểu của hàm được truyền và kiểu output**.

### 7.1. `map`: biến đổi kiểu từ `A` sang `B`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

static <A, B> List<B> mapList(
    List<? extends A> values,
    Function<? super A, ? extends B> mapper
) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(mapper, "mapper");
    List<B> result = new ArrayList<>(values.size());
    for (A value : values) {
        result.add(mapper.apply(value));
    }
    return List.copyOf(result);
}
```

Hàm trên:

- Nhận nguồn có phần tử tương thích với kiểu `A`.
- Nhận mapper có thể xử lý `A` (hoặc supertype của `A`), và trả `B` (hoặc subtype của `B`).
- Trả `List<B>` theo đúng loại đầu ra.
- Dùng buffer mutable **nội bộ**, rồi đóng băng kết quả bằng `List.copyOf`.

**Điều kiện quan trọng:** `List.copyOf` từ chối `null` ở output. Nếu mapper có thể trả null và hợp đồng yêu cầu giữ null, implementation này **không phù hợp** dù signature generic vẫn đúng. Hãy chọn policy null rõ thay vì mặc định mọi mapper trả non-null.

### 7.2. `filter`: giữ nguyên kiểu `T`

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
    List<T> values,
    Predicate<? super T> predicate
) {
    return values.stream()
        .filter(predicate)
        .toList();
}
```

`select` không biến `T` thành kiểu khác; nó **chọn một phần tử con của dãy** theo predicate, nên output vẫn là `List<T>`. Từ chữ ký, ta biết không thể kỳ vọng nó trả về `List<Integer>` khi nguồn là `List<String>`, trừ phi có sự thay đổi kiểu ở một bước khác.

### 7.3. `fold`: tích lũy kiểu `R` khác `T`

```java
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <T, R> R foldLeft(
    List<? extends T> values,
    R initial,
    BiFunction<? super R, ? super T, ? extends R> step
) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(step, "step");
    R accumulator = initial;
    for (T item : values) {
        accumulator = step.apply(accumulator, item);
    }
    return accumulator;
}
```

`R` là kiểu trạng thái tích lũy, `T` là kiểu phần tử. Chúng **không cần trùng nhau**:

```java
int totalChars = foldLeft(
    List.of("a", "java", "fp"),
    0,
    (sum, text) -> sum + text.length()
);
System.out.println(totalChars); // 7
```

Hàm tổng quát đưa logic **tích lũy** ra khỏi cấu trúc vòng lặp; caller cấp phép kết hợp với kiểu đúng. Tuy nhiên, `foldLeft` ở đây **tuần tự**. Không được tự chuyển sang parallel reduce nếu `step` không có luật kết hợp phù hợp và identity/combiner đúng.

### 7.4. `zip`: nhiều tham số kiểu

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;

static <A, B, R> List<R> zipWith(
    List<A> left,
    List<B> right,
    BiFunction<? super A, ? super B, ? extends R> fn
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    Objects.requireNonNull(fn, "fn");

    int n = Math.min(left.size(), right.size());
    List<R> result = new ArrayList<>(n);
    for (int i = 0; i < n; i++) {
        result.add(fn.apply(left.get(i), right.get(i)));
    }
    return List.copyOf(result);
}

List<String> labeled = zipWith(
    List.of("A", "B"),
    List.of(10, 20, 30),
    (name, score) -> name + "=" + score
);

System.out.println(labeled); // [A=10, B=20]
```

Quy tắc với độ dài không bằng nhau là **lấy độ dài nhỏ hơn**. Đây là **quyết định nghiệp vụ/API**, không được suy tự động từ generics. Nếu cần bắt buộc cùng độ dài, phải kiểm tra và báo lỗi rõ. Nếu callback trả null, `List.copyOf` sẽ từ chối.

### 7.5. Càng tổng quát càng cần mô tả phần không có trong kiểu

Chữ ký `zipWith` cho biết mối quan hệ giữa `A, B, R`, nhưng không mô tả:

- Cách xử lý nguồn có độ dài khác nhau.
- Chính sách phần tử null.
- Có giữ encounter order không.
- Có thể ném exception khi callback ném không.
- Có sao chép cấu trúc nguồn không.
- Có cho chạy song song không.

Generics **không thay thế hợp đồng hành vi**. Chúng là một lớp ràng buộc mạnh bổ sung.

## 8. Generic composition: lý do kiểu tham số giúp nối pipeline an toàn

Hợp thành hai hàm:

\[
f:A\to B,\qquad g:B\to C
\]

cho một hàm:

\[
g\circ f:A\to C.
\]

Trong Java:

```java
import java.util.Objects;
import java.util.function.Function;

static <A, B, C> Function<A, C> compose(
    Function<? super A, ? extends B> first,
    Function<? super B, ? extends C> second
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");
    return value -> second.apply(first.apply(value));
}
```

### 8.1. Ví dụ thay đổi kiểu qua từng stage

```java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Boolean> positive = n -> n > 0;

Function<String, Boolean> isPositiveInteger =
    compose(parse, positive);

System.out.println(isPositiveInteger.apply("12")); // true
System.out.println(isPositiveInteger.apply("-2")); // false
```

`String -> Integer` nối với `Integer -> Boolean` hợp lệ. Nếu lấy một `Function<LocalDate, Boolean>` làm stage thứ hai, compiler từ chối vì `Integer` không thể đi vào hàm nhận `LocalDate` mà không có phép chuyển đổi.

### 8.2. `Function.andThen` và `compose` đã có sẵn

```java
Function<String, Boolean> viaJdk =
    parse.andThen(positive);

Function<String, Boolean> viaCompose =
    positive.compose(parse);
```

Không nhất thiết phải tự viết helper mới khi `Function` đã có API phù hợp. Mục tiêu của `compose` tự viết trong bài là **đọc rõ quan hệ kiểu A–B–C**.

### 8.3. Dấu `? super` và `? extends` làm helper linh hoạt hơn

Một `Function<Object, Integer>` có thể nhận cả `String`; một `Function<Integer, StringBuilder>` có output là subtype của `CharSequence`. Wildcards giúp chấp nhận những hàm **tương thích bằng subtype** mà không bắt kiểu generic khớp tuyệt đối:

```java
Function<Object, Integer> lengthOfDescription =
    x -> x.toString().length();

Function<Number, String> show =
    n -> "length=" + n;

Function<String, String> result =
    compose(lengthOfDescription, show);

System.out.println(result.apply("java")); // length=4
```

Ở đây `A` có thể là `String`, `B` là `Integer` hoặc kiểu tương thích, `C` là `String`; compiler kết hợp ràng buộc từ hai callback và ngữ cảnh gán.

### 8.4. Không phải mọi phép hợp thành đều giữ được type information tùy ý

Nếu code bắt đầu bằng raw `Function` hoặc cast unchecked, compiler không còn đủ bằng chứng kiểu để đảm bảo kết nối. Đó là lý do **không dùng raw types** khi xây generic pipeline.

## 9. Generic record và mô hình dữ liệu bất biến

Một generic type cho phép mô tả một **hình dạng dữ liệu chung**, không quyết định sẵn kiểu của những giá trị mà nó giữ.

```java
import java.util.Objects;

record Pair<A, B>(A first, B second) {
    Pair {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");
    }
}

Pair<String, Integer> score = new Pair<>("An", 95);
Pair<Integer, Boolean> flag = new Pair<>(7, true);
```

`Pair<A,B>` là một **generic record**. Compiler bảo đảm `first()` có kiểu `A`, `second()` có kiểu `B`. Nhờ record và các component bất biến trong ví dụ, `Pair` hoạt động thuận tiện như một **value object**.

### 9.1. Generic record không tự làm nested value bất biến

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>(List.of("A"));
Pair<List<String>, Integer> value = new Pair<>(mutable, 1);

mutable.add("B");
System.out.println(value.first()); // [A, B]
```

Record có final fields nhưng giữ **reference** đến List mutable; generics không deep-copy giá trị. Muốn immutable theo value, dùng constructor chuyên biệt/snapshot hoặc một record có component kiểu **đã bất biến theo hợp đồng**.

### 9.2. Generic class và phương thức map trên một value

```java
import java.util.Objects;
import java.util.function.Function;

record Box<T>(T value) {
    <R> Box<R> map(Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(mapper, "mapper");
        return new Box<>(mapper.apply(value));
    }
}

Box<String> name = new Box<>("An");
Box<Integer> size = name.map(String::length);
System.out.println(size.value()); // 2
```

`T` là tham số kiểu ở **cấp record**. `R` được khai báo riêng ở **cấp method `map`**, vì phép biến đổi có thể thay đổi kiểu chứa trong Box từ `T` sang `R`.

### 9.3. Một container tổng quát có thể dùng callback mà không biết `T`

```java
Box<Integer> number = new Box<>(10);

Box<String> described = number
    .map(n -> n + 5)
    .map(n -> "value=" + n);

System.out.println(described.value()); // value=15
```

Trong mọi bước, kiểu output của `map` đi theo return type của mapper. Đó là sức mạnh của **hàm tổng quát kết hợp với hàm bậc cao và mô hình dữ liệu**.

## 10. Giới hạn kiểu (*type bounds*): một hàm tổng quát biết được những gì?

Một hàm chỉ khai báo `<T>` thường không biết gì về phép cộng, sắp xếp hoặc truy cập field cụ thể của `T`. Nếu cần một **khả năng chung** được một interface bảo đảm, ta thêm **bound**.

### 10.1. `<T extends Comparable<? super T>>`

```java
import java.util.List;
import java.util.NoSuchElementException;

static <T extends Comparable<? super T>> T maximum(
    List<T> values
) {
    if (values.isEmpty()) {
        throw new NoSuchElementException("Empty list");
    }

    T best = values.get(0);
    for (int i = 1; i < values.size(); i++) {
        T next = values.get(i);
        if (next.compareTo(best) > 0) {
            best = next;
        }
    }
    return best;
}
```

Ở đây:

- `T extends Comparable<? super T>` cho phép gọi `compareTo` với đối tượng `T`.
- `? super T` chấp nhận một kiểu mà `T` có thể so sánh với chính nó hoặc **một supertype phù hợp**, không buộc interface phải là `Comparable<T>` tuyệt đối.
- Hàm vẫn tổng quát trên các loại `T` có **khả năng so sánh tương thích**, nhưng không áp dụng cho mọi kiểu bất kỳ.

```java
String maxWord = maximum(List.of("Java", "Kotlin", "Scala"));
Integer maxNumber = maximum(List.of(4, 9, 2));

System.out.println(maxWord);   // Scala (thứ tự String)
System.out.println(maxNumber); // 9
```

### 10.2. Bound không đồng nghĩa một thuật toán “tự đúng”

`Comparable` cho phép gọi `compareTo` nhưng implementation của kiểu có thể không nhất quán hoặc có side effects. Nếu `compareTo` không tạo một thứ tự hợp lệ theo contract, `maximum` có thể không cho kết quả theo ý định.

Hãy phân biệt:

- **Tính hợp lệ về kiểu**: compiler cho phép gọi `compareTo`.
- **Luật của quan hệ so sánh**: tính nhất quán, tính bắc cầu, chính sách null.
- **Yêu cầu nghiệp vụ**: nếu có nhiều phần tử bằng nhau, muốn giữ phần tử đầu hay cuối?

Hàm trên chọn phần tử xuất hiện **đầu tiên** trong trường hợp cùng mức tối đa vì chỉ thay `best` khi `compareTo > 0`, không thay khi bằng 0.

### 10.3. Một hàm generic có bound theo interface nghiệp vụ

```java
interface Identified {
    String id();
}

record Customer(String id, String name)
    implements Identified {}

record Invoice(String id, long totalCents)
    implements Identified {}

static <T extends Identified> java.util.List<String> ids(
    java.util.List<T> values
) {
    return values.stream()
        .map(Identified::id)
        .toList();
}
```

`ids` hoạt động với Customer, Invoice và các subtype khác của Identified. Nhưng nó không thể tự xử lý một `List<Integer>` vì Integer không cung cấp hợp đồng `id()`.

### 10.4. Multiple bounds

```java
interface HasCode {
    String code();
}

interface Auditable {
    String auditTag();
}

static <T extends HasCode & Auditable> String describe(T value) {
    return value.code() + "@" + value.auditTag();
}
```

Bound dạng `T extends A & B` đòi kiểu `T` thỏa **cả hai interface**. Nếu có một class bound cụ thể, class phải đứng **trước** các interface. Đây là ràng buộc khả năng, không phải một phép **kế thừa implementation chung** mới.

### 10.5. Có khi callback tốt hơn bound

Nếu chỉ cần lấy một khóa so sánh, API:

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.Function;

static <T, K extends Comparable<? super K>> T maximumBy(
    List<T> values,
    Function<? super T, ? extends K> key
) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("Empty");
    }

    T best = values.get(0);
    K bestKey = key.apply(best);
    for (int i = 1; i < values.size(); i++) {
        T candidate = values.get(i);
        K candidateKey = key.apply(candidate);
        if (candidateKey.compareTo(bestKey) > 0) {
            best = candidate;
            bestKey = candidateKey;
        }
    }
    return best;
}
```

cho phép so sánh một kiểu `T` không tự implement `Comparable`, miễn caller cung cấp **key có thể so sánh**. Ví dụ:

```java
record Product(String name, long priceCents) {}

Product maxPrice = maximumBy(
    List.of(
        new Product("A", 100),
        new Product("B", 250)
    ),
    Product::priceCents
);

System.out.println(maxPrice.name()); // B
```

Hàm vẫn generic trên `T`, chỉ ràng buộc `K`. Hợp đồng null của `key` cần nêu rõ: nếu callback trả null, `candidateKey.compareTo` hoặc `bestKey` có thể gây lỗi. `Comparator` truyền vào có thể là lựa chọn linh hoạt hơn khi cần null ordering hoặc quy tắc đặc thù.

### 10.6. `Comparable<? super T>` không phải tất cả về variance

Ký hiệu `? super T` trong bound chỉ một **quan hệ subtype** của kiểu argument `Comparable`. Nó không có nghĩa Java hỗ trợ thay `List<Integer>` bằng `List<Number>` ở mọi nơi. Invariance/wildcards cho container được bàn ở mục tiếp theo.

## 11. Invariance của Java generics và ý nghĩa của wildcards

Nhiều người mới học nghĩ rằng:

> Vì `Integer extends Number` nên `List<Integer> extends List<Number>`.

Điều đó **không đúng** trong Java. Các generic type như `List<T>` mặc định **invariant** theo type argument.

### 11.1. Tại sao `List<Integer>` không thể coi là `List<Number>`?

Giả sử Java cho phép:

```java
// Code cố tình KHÔNG biên dịch:
//
// List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers;
// numbers.add(3.14); // Double được phép trong List<Number>.
// Integer x = integers.get(0); // Giả định sai.
```

Nếu `numbers` là alias tới `integers`, việc thêm `Double` phá hợp đồng `List<Integer>`. Java ngăn tình huống ấy bằng invariance.

### 11.2. Covariant read: `? extends T`

```java
import java.util.List;

static double sumNumbers(List<? extends Number> values) {
    double sum = 0.0;
    for (Number value : values) {
        sum += value.doubleValue();
    }
    return sum;
}

double a = sumNumbers(List.of(1, 2, 3));
double b = sumNumbers(List.of(1.5, 2.5));
```

`List<? extends Number>` nghĩa là: “List chứa **một kiểu cụ thể nào đó** là Number hoặc subtype của Number.” Có thể **đọc** phần tử như Number, nhưng không được tùy tiện `add(new Double(...))` vào vì kiểu phần tử thật có thể là `Integer`.

### 11.3. Contravariant write: `? super T`

```java
import java.util.ArrayList;
import java.util.List;

static void addIntegers(List<? super Integer> target) {
    target.add(1);
    target.add(2);
}

List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

addIntegers(numbers);
addIntegers(objects);
```

`List<? super Integer>` chứa một kiểu **Integer hoặc supertype** như Number/Object. Vì thế có thể **thêm Integer** an toàn, nhưng khi đọc ra, compiler chỉ bảo đảm kiểu `Object` — không biết target có thật sự là `List<Integer>` hay `List<Object>`.

### 11.4. Nguyên tắc PECS

**Producer Extends, Consumer Super**:

- Nếu một tham số generic **cung cấp/produces** giá trị `T` cho bạn đọc, cân nhắc `? extends T`.
- Nếu một tham số **nhận/consumes** giá trị `T` do bạn đưa vào, cân nhắc `? super T`.

```java
import java.util.List;

static <T> void copyInto(
    List<? extends T> source,
    List<? super T> destination
) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Nguồn sản xuất các giá trị tương thích `T`; đích nhận `T`. Chữ ký cho phép:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> src = List.of(1, 2, 3);
List<Number> dst = new ArrayList<>();

copyInto(src, dst);
System.out.println(dst); // [1, 2, 3]
```

### 11.5. PECS không phải luật áp dụng máy móc theo tên class

Một `List<T>` có cả `get` và `add`, nhưng khi truyền vào hàm, **vai trò của tham số trong hàm ấy** mới quyết định nên dùng extends/super. Nếu cần vừa đọc `T` vừa ghi `T` lên cùng đối tượng, có thể cần `List<T>` invariant và ràng buộc chặt hơn.

### 11.6. Tại sao `Function<? super A, ? extends B>`?

Trong:

```java
static <A, B> java.util.List<B> mapValues(
    java.util.List<A> values,
    java.util.function.Function<? super A, ? extends B> fn
) {
    return values.stream().map(fn).toList();
}
```

Function **tiêu thụ** một `A` → `? super A` ở input, và **sản xuất** một `B` → `? extends B` ở output. Đây là áp dụng PECS ở chính các type arguments của functional interface.

Ví dụ một hàm có thể nhận `Object` vẫn xử lý được `String`:

```java
import java.util.List;
import java.util.function.Function;

Function<Object, String> show = String::valueOf;

List<String> strings = mapValues(
    List.of(1, 2, 3),
    show
);
```

`Function<Object,String>` chấp nhận `Integer` vì mọi Integer là Object. Hàm không bị từ chối chỉ vì tên type argument đầu tiên không giống `Integer`.

### 11.7. Wildcard capture: vì sao đôi lúc cần helper method?

```java
import java.util.List;

static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) return;
    swapCaptured(values);
}

private static <T> void swapCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

`List<?>` biểu diễn một kiểu phần tử **không được đặt tên**. Helper `<T>` cho compiler một tên để liên kết các thao tác `get/set` với **cùng kiểu phần tử chưa biết**, tránh cast unchecked.

Lưu ý: `swapFirstTwo` cố ý **sửa thứ tự** nên chỉ hợp lệ với một List hỗ trợ `set`. Nếu truyền `List.of(...)`, nó sẽ ném `UnsupportedOperationException` khi cố cập nhật; generic type không chứng minh collection mutable.

### 11.8. `List<? extends T>` và `List<T>` đều có nơi phù hợp

Nếu hàm chỉ đọc, khai báo `? extends T` có thể tăng linh hoạt. Nhưng đẩy wildcards vào **mọi vị trí** khiến người đọc khó hiểu và type inference phức tạp. Với một API chỉ cần chính xác `List<T>` cùng kiểu input/output, phiên bản invariant ngắn gọn có thể tốt hơn.

## 12. Java type erasure: generics ở compile time và runtime

Java generics thường được triển khai bằng **type erasure**. Type arguments như `String` và `Integer` ở `List<String>` và `List<Integer>` chủ yếu được kiểm tra ở compile time. Ở runtime, hai list không trở thành hai runtime class khác nhau chỉ nhờ type arguments.

### 12.1. Không thể kiểm tra `instanceof List<String>`

```java
import java.util.List;

Object value = List.of("A");

if (value instanceof List<?>) {
    System.out.println("Some list");
}

// Không hợp lệ:
// if (value instanceof List<String>) { ... }
```

Runtime không mang đầy đủ type argument `String` trên từng object List để làm kiểu kiểm tra `instanceof List<String>` theo cách này.

### 12.2. Không thể tạo `new T()` trực tiếp

```java
// Không hợp lệ:
// static <T> T create() {
//     return new T();
// }
```

Một generic method không biết constructor của mọi kiểu `T`, và do erasure không có một runtime class của `T` để gọi mặc định. Nếu cần tạo giá trị, hãy nhận **factory**:

```java
import java.util.Objects;
import java.util.function.Supplier;

static <T> T createWith(Supplier<? extends T> factory) {
    return Objects.requireNonNull(factory, "factory").get();
}

StringBuilder builder = createWith(StringBuilder::new);
```

Supplier chuyển **khả năng tạo giá trị** từ caller vào hàm tổng quát; không cần reflection hoặc cast không kiểm tra.

### 12.3. Không tạo generic array tùy ý

```java
// Không hợp lệ:
// static <T> T[] createArray(int n) {
//     return new T[n];
// }
```

Mảng Java có **runtime component type** và là covariant; generics chủ yếu bị erase và invariant, nên phối hợp tùy tiện sẽ mất an toàn kiểu. Ưu tiên `List<T>` hoặc nhận `IntFunction<T[]>` làm array factory:

```java
import java.util.function.IntFunction;

static <T> T[] makeArray(
    int size,
    IntFunction<T[]> factory
) {
    if (size < 0) {
        throw new IllegalArgumentException("Negative size");
    }
    return factory.apply(size);
}

String[] values = makeArray(3, String[]::new);
```

### 12.4. Overloading bị ảnh hưởng bởi erasure

```java
// Không hợp lệ trong cùng một class:
//
// static void log(List<String> values) { }
// static void log(List<Integer> values) { }
//
// Cả hai có cùng erased parameter type List.
```

Không thể phân biệt hai overload này chỉ bằng `List<String>` và `List<Integer>`, vì signature sau erasure có cùng kiểu `List`.

### 12.5. Raw types phá kiểm tra kiểu

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();
List raw = words;        // Raw type: cảnh báo.
raw.add(123);            // Unchecked operation.

// Có thể ném ClassCastException khi đọc:
// String first = words.get(0);
```

Đây là **heap pollution**: một reference khai báo `List<String>` trỏ tới list chứa một `Integer` do thao tác raw/unchecked bên ngoài hợp đồng generic.

Trong code mới, tránh raw types và unchecked casts nếu có thể. Khi phải tương tác API legacy, giới hạn vùng cast, validate dữ liệu và mô tả giả định.

### 12.6. Generic reflection không tái tạo hoàn toàn giá trị kiểu của object

Reflection có thể đọc **metadata về khai báo generic** của field/method (khi thông tin còn trong class file), nhưng không đồng nghĩa mỗi instance `new ArrayList<String>()` tự lưu type argument `String` để runtime kiểm tra mọi phần tử. Nếu cần một **runtime type token** cho một API, có thể yêu cầu caller truyền `Class<T>` hoặc một cấu trúc mô tả kiểu đầy đủ hơn tùy thư viện.

### 12.7. `Class<T>` dùng để cast có kiểm tra

```java
import java.util.Objects;

static <T> T checkedCast(Object value, Class<T> type) {
    return Objects.requireNonNull(type, "type").cast(value);
}

String text = checkedCast("A", String.class);
// checkedCast(123, String.class) ném ClassCastException.
```

`Class<T>` kiểm tra được một runtime class reifiable như `String.class`. Nó không tự giải quyết việc kiểm tra đầy đủ `List<String>` vì không tồn tại literal `List<String>.class`.

## 13. Các giới hạn khác của generics cần biết

### 13.1. Primitive type arguments không hợp lệ

```java
// Không hợp lệ:
// Optional<int> count;

// Hợp lệ:
java.util.Optional<Integer> count =
    java.util.Optional.of(10);
```

Nếu cần tránh boxing cho optional nguyên thủy, Java có `OptionalInt`, `OptionalLong`, `OptionalDouble`. Đây là các kiểu riêng, không phải `Optional<int>`.

### 13.2. Generic exceptions không hoạt động như generic records

```java
// Java không cho một subclass của Throwable
// khai báo type parameter:
//
// class MyError<T> extends Exception { ... }
```

Nếu muốn mô hình lỗi theo kiểu tổng quát, thường nên dùng **giá trị kết quả** như `Result<T,E>` hoặc exception classes không generic. Nên chọn đúng ngữ nghĩa: một exception là **control flow thất bại**, còn `Result<T,E>` là **dữ liệu biểu diễn thành công hoặc thất bại**.

### 13.3. Type parameter không bảo đảm non-null

```java
static <T> T echo(T value) {
    return value;
}

String text = echo(null); // Có thể null.
```

Java generic reference types không có non-null guarantee mặc định. Nếu API cần non-null, dùng `Objects.requireNonNull`, annotations/static analysis phù hợp hoặc mô hình Optional/Result rõ.

### 13.4. Không thể dùng overloaded method generic để phân biệt chỉ type arguments

Ngay cả khi người gọi có `List<String>` và `List<Integer>`, erasure khiến hai overload `consume(List<String>)` và `consume(List<Integer>)` trùng erased signature. Thay vì hack bằng raw types, hãy đặt tên method đúng nghiệp vụ hoặc truyền parser/mapper làm đối số.

### 13.5. Không dùng `T` như một kiểu động thần kỳ

`T` là một **biến kiểu ở compile time**. Nó không cung cấp phép:

```java
// Các thao tác giả định không hợp lệ:
// if (value instanceof T) { ... }
// T x = new T();
// T[] xs = new T[10];
```

Muốn xử lý theo khả năng, thiết kế **bounds/callbacks/type tokens** rõ ràng. Đây là cách vẫn giữ tính tổng quát mà không giả định runtime cung cấp điều không tồn tại.

## 14. Algebraic data types với tham số kiểu: `Optional<T>` và `Result<T,E>`

Một lợi ích rất lớn của parametric polymorphism là ta có thể mô hình hóa **ngữ cảnh chung** như “có hoặc không có giá trị” mà không nhân bản kiểu theo từng miền dữ liệu.

### 14.1. `Optional<T>` giữ mối quan hệ kiểu

```java
import java.util.Optional;

Optional<String> maybeName = Optional.of("An");
Optional<Integer> maybeLength =
    maybeName.map(String::length);

System.out.println(maybeLength.orElse(0)); // 2
```

`Optional.map` là generic method: từ `Optional<T>` và `Function<T,R>` nó tạo `Optional<R>`. Đây là một ví dụ gần với cách suy nghĩ Functor: **biến đổi giá trị bên trong một ngữ cảnh mà vẫn giữ nguyên hình dạng ngữ cảnh**.

Nhưng `Optional<T>` không có nghĩa mọi kiểu `T` luôn có non-null; API `Optional` được thiết kế để biểu diễn giá trị có mặt/không có mặt. `Optional.of(null)` ném lỗi, `Optional.ofNullable(null)` trả empty.

### 14.2. `Optional<T>` không thể giải thích vì sao thất bại

Nếu parse một số nguyên từ text, trả `Optional<Integer>` có thể diễn đạt “thành công hoặc thất bại” ở mức đơn giản, nhưng không chứa:

- Field nào có lỗi.
- Định dạng sai hay phạm vi không hợp lệ.
- Message hoặc error code cho UI.

Khi cần lý do, một kiểu tổng quát dạng `Result<T,E>` là lựa chọn:

\[
\operatorname{Result}<T,E>
=\operatorname{Ok}(T)\;|\;\operatorname{Err}(E).
\]

Nó là **sum type**: giá trị là **một trong hai nhánh**, mỗi nhánh mang một kiểu payload. Java 17 có `sealed interface` và record để mô tả mô hình này.

### 14.3. Vì sao cần hai type parameter?

`T` là **kiểu giá trị thành công**, `E` là **kiểu lỗi**. Nếu generic chỉ theo `T` và lỗi luôn là String, ta buộc mọi domain dùng message String; nếu luôn là Exception, ta trộn lỗi miền nghiệp vụ với control flow. Hai tham số cho phép:

- `Result<Integer, ParseIssue>`.
- `Result<Order, ValidationErrors>`.
- `Result<Profile, HttpError>`.

Nhờ đó một phép `map` có thể thay `T` thành `R` mà **giữ nguyên kiểu lỗi `E`**; `flatMap` có thể xâu chuỗi phép tính cùng kiểu lỗi.

### 14.4. Một kiểu nhiều nhánh không tự chứng minh các luật

Việc có `Result<T,E>` không tự biến mọi phép xử lý thành monad đúng luật. Các phương thức `map`/`flatMap` phải được cài đúng và có các luật tương ứng, nhất là nếu có side effects. Tuy nhiên, mô hình kiểu này giúp giảm các trạng thái sai như “vừa có value vừa có error” mà một record chứa hai field nullable dễ tạo ra.

## 15. Case study Java 17: parse dữ liệu với `Result<T,E>` tổng quát

Bài toán: hệ thống nhận các dòng nhập hàng dạng text. Mỗi dòng có SKU, số lượng và đơn giá cents. Ta muốn:

1. Parse một số nguyên dương và một số cents không âm.
2. Trả lỗi miền có cấu trúc thay vì ném một chuỗi exception khó phân biệt.
3. Dùng **cùng một container Result** cho nhiều kiểu giá trị; không cần `ParseIntResult`, `ParseLongResult` riêng.
4. Dùng `map` cho phép biến đổi không thất bại thêm, `flatMap` để xâu chuỗi các phép kiểm tra có thể lỗi.
5. Áp dụng cùng logic cho nhiều dòng bằng một **hàm bậc cao generic**.
6. Không sửa input; các record/giá trị trả ra giữ kiểu an toàn.
7. Test cả trường hợp thành công và lỗi mà không cast unchecked.

### 15.1. Chương trình độc lập

Tạo file `GenericResultDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class GenericResultDemo {
    private GenericResultDemo() {}

    sealed interface Result<T, E>
        permits Result.Ok, Result.Err {

        <R> Result<R, E> map(
            Function<? super T, ? extends R> mapper
        );

        <R> Result<R, E> flatMap(
            Function<? super T, ? extends Result<R, E>> next
        );

        <R> R fold(
            Function<? super T, ? extends R> whenOk,
            Function<? super E, ? extends R> whenErr
        );

        record Ok<T, E>(T value) implements Result<T, E> {
            public Ok {
                Objects.requireNonNull(value, "value");
            }

            @Override
            public <R> Result<R, E> map(
                Function<? super T, ? extends R> mapper
            ) {
                return new Ok<>(
                    Objects.requireNonNull(mapper, "mapper")
                        .apply(value)
                );
            }

            @Override
            public <R> Result<R, E> flatMap(
                Function<? super T, ? extends Result<R, E>> next
            ) {
                return Objects.requireNonNull(
                    Objects.requireNonNull(next, "next")
                        .apply(value),
                    "result"
                );
            }

            @Override
            public <R> R fold(
                Function<? super T, ? extends R> whenOk,
                Function<? super E, ? extends R> whenErr
            ) {
                return Objects.requireNonNull(
                    whenOk, "whenOk"
                ).apply(value);
            }
        }

        record Err<T, E>(E error) implements Result<T, E> {
            public Err {
                Objects.requireNonNull(error, "error");
            }

            @Override
            public <R> Result<R, E> map(
                Function<? super T, ? extends R> mapper
            ) {
                Objects.requireNonNull(mapper, "mapper");
                return new Err<>(error);
            }

            @Override
            public <R> Result<R, E> flatMap(
                Function<? super T, ? extends Result<R, E>> next
            ) {
                Objects.requireNonNull(next, "next");
                return new Err<>(error);
            }

            @Override
            public <R> R fold(
                Function<? super T, ? extends R> whenOk,
                Function<? super E, ? extends R> whenErr
            ) {
                return Objects.requireNonNull(
                    whenErr, "whenErr"
                ).apply(error);
            }
        }
    }

    record RawLine(String sku, String quantity, String unitCents) {}

    record ParseIssue(String field, String message) {
        ParseIssue {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(message, "message");
        }
    }

    record ValidLine(String sku, int quantity, long unitCents) {
        ValidLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0 || unitCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(unitCents, (long) quantity);
        }
    }

    static Result<Integer, ParseIssue> positiveInt(
        String input,
        String field
    ) {
        if (input == null) {
            return new Result.Err<>(
                new ParseIssue(field, "Missing number")
            );
        }
        try {
            int value = Integer.parseInt(input);
            if (value <= 0) {
                return new Result.Err<>(
                    new ParseIssue(field, "Must be positive")
                );
            }
            return new Result.Ok<>(value);
        } catch (NumberFormatException exception) {
            return new Result.Err<>(
                new ParseIssue(field, "Invalid integer")
            );
        }
    }

    static Result<Long, ParseIssue> nonnegativeLong(
        String input,
        String field
    ) {
        if (input == null) {
            return new Result.Err<>(
                new ParseIssue(field, "Missing number")
            );
        }
        try {
            long value = Long.parseLong(input);
            if (value < 0) {
                return new Result.Err<>(
                    new ParseIssue(field, "Must be nonnegative")
                );
            }
            return new Result.Ok<>(value);
        } catch (NumberFormatException exception) {
            return new Result.Err<>(
                new ParseIssue(field, "Invalid long")
            );
        }
    }

    static Result<ValidLine, ParseIssue> parse(RawLine raw) {
        if (raw == null || raw.sku() == null ||
            raw.sku().isBlank()) {
            return new Result.Err<>(
                new ParseIssue("sku", "Required")
            );
        }

        // flatMap giữ nguyên kiểu lỗi ParseIssue.
        return positiveInt(raw.quantity(), "quantity")
            .flatMap(quantity ->
                nonnegativeLong(raw.unitCents(), "unitCents")
                    .map(unitCents ->
                        new ValidLine(
                            raw.sku(), quantity, unitCents
                        )
                    )
            );
    }

    static <A, B, E> List<Result<B, E>> mapResults(
        List<A> source,
        Function<? super A, ? extends Result<B, E>> mapper
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(mapper, "mapper");
        return source.stream().map(mapper).toList();
    }

    public static void main(String[] args) {
        List<RawLine> raw = List.of(
            new RawLine("BOOK", "2", "1200"),
            new RawLine("PEN", "0", "150"),
            new RawLine("ERASER", "3", "50"),
            new RawLine("BAG", "wrong", "1000")
        );

        List<Result<ValidLine, ParseIssue>> results =
            mapResults(raw, GenericResultDemo::parse);

        List<String> rendered = results.stream()
            .map(result -> result.fold(
                line -> "OK: " + line.sku() +
                    " " + line.amountCents(),
                error -> "ERROR: " + error.field() +
                    " " + error.message()
            ))
            .toList();

        for (String text : rendered) {
            System.out.println(text);
        }

        if (!rendered.equals(List.of(
            "OK: BOOK 2400",
            "ERROR: quantity Must be positive",
            "OK: ERASER 150",
            "ERROR: quantity Invalid integer"
        ))) {
            throw new AssertionError("Unexpected results");
        }

        System.out.println("PASS");
    }
}
```

### 15.2. Cách chạy

Với JDK 17, trong thư mục chứa file:

```bash
javac GenericResultDemo.java
java GenericResultDemo
```

Output mong đợi:

```text
OK: BOOK 2400
ERROR: quantity Must be positive
OK: ERASER 150
ERROR: quantity Invalid integer
PASS
```

### 15.3. Phân tích mối liên hệ kiểu

Sơ đồ:

```text
RawLine
   |
   | parse(RawLine)
   v
Result<ValidLine, ParseIssue>
   |
   | mapResults qua List
   v
List<Result<ValidLine, ParseIssue>>
   |
   | fold(result)
   v
List<String> để hiển thị
```

Các generic parameters mang ý nghĩa:

- `Result<T,E>`: `T` là giá trị thành công, `E` là lỗi.
- `Result.map`: từ `Result<T,E>` và `T -> R` sang `Result<R,E>`.
- `Result.flatMap`: từ `Result<T,E>` và `T -> Result<R,E>` sang `Result<R,E>`, cho phép dừng ở lỗi đầu tiên.
- `Result.fold`: hợp nhất hai nhánh thành một kiểu output `R`.
- `mapResults`: giữ nguyên wrapper Result khi áp dụng converter cho từng phần tử của `List<A>`.

Không cần ép kiểu `(ValidLine)` hay `(ParseIssue)`: **những quan hệ đã được mã hóa trong generic signatures**.

### 15.4. Vì sao `flatMap` cần thiết ở `parse`?

`positiveInt` trả `Result<Integer,ParseIssue>`, không trả `Integer` trần. Nếu dùng `map` với một callback **cũng trả Result**, kết quả có thể thành **hai tầng**:

\[
\operatorname{Result}<\operatorname{Result}<T,E>,E>.
\]

`flatMap` chọn nhánh thành công rồi nối thẳng kết quả `Result` của bước tiếp theo, giữ một tầng ngữ cảnh. Nếu nhánh hiện tại là `Err`, nó đi qua lỗi mà không gọi bước sau.

### 15.5. Những hạn chế và quyết định hợp đồng

1. `Result.Ok` và `Err` từ chối payload null theo constructor, nhưng `map` có thể ném lỗi nếu mapper trả null. Đây là **policy cụ thể** của ví dụ.
2. `parse` trả **lỗi đầu tiên** theo thứ tự SKU → quantity → unitCents; không tích lũy mọi lỗi cùng lúc. Muốn validation tích lũy lỗi, cần kiểu/abstraction khác.
3. `Long.parseLong` và `Integer.parseInt` có chính sách về định dạng và overflow theo API Java; input có định dạng tiền tệ dấu phẩy/thập phân cần parser domain riêng.
4. `ValidLine.amountCents()` dùng `Math.multiplyExact`. Phép tính có thể ném lỗi ở một giá trị quá lớn; trong code này **không được chuyển lỗi overflow thành `ParseIssue`** nếu không bổ sung nhánh chuyển đổi có chủ đích.
5. Record chứa `String` và primitive phù hợp làm immutable value cho ví dụ; một record chứa `List<MutableItem>` sẽ cần xử lý alias riêng.
6. `mapResults` sử dụng Stream tuần tự trên input List, không làm I/O và không thay đổi source; kết quả `toList()` unmodifiable về cấu trúc.

## 16. Biến `Result<T,E>` thành công cụ chuyên biệt hóa

Một kiểu generic có thể trở thành phần của nhiều **domain-specific aliases** về mặt tư duy, nhưng Java không có cú pháp type alias đơn giản như TypeScript. Ta có thể giữ cụ thể:

```java
Result<ValidLine, ParseIssue> parsed;
Result<Customer, ValidationIssue> customer;
Result<Invoice, StorageIssue> invoice;
```

Ở đây `Customer`, `ValidationIssue`, `Invoice` và `StorageIssue` là **kiểu miền minh họa**, không được khai báo trong chương trình `GenericResultDemo.java`; code này minh họa cách đọc kiểu, không phải một đoạn được ghép chạy trực tiếp.

Một abstraction như `Result` dùng chung cho nhiều domain mà vẫn giữ kiểu lỗi riêng. Tuy nhiên, không nên lập ra `Result<T,E>` chỉ để thay thế mọi exception trong ứng dụng. Lỗi I/O không phục hồi, bug lập trình, hủy task và validation failure có những semantics khác nhau.

### 16.1. Biến đổi lỗi cũng cần type parameter

`Result<T,E>` hiện tại có `map` để biến đổi **giá trị thành công**. Nếu thêm `mapError`:

```java
// Ký hiệu chữ ký mong muốn:
// <F> Result<T, F> mapError(
//     Function<? super E, ? extends F> mapper
// );
```

ta có thể chuyển error type `E` sang `F` mà giữ `T`. Implementation phải xử lý cả hai nhánh và bảo toàn luật tương ứng. Đây là ví dụ parametric polymorphism trên **cả hai tham số kiểu**, không chỉ một `T`.

### 16.2. Không đồng nhất Result với exception handling

`flatMap` trong ví dụ **không tự bắt mọi exception** do callback ném. Nếu mapper ném `NullPointerException` hoặc lỗi số học, exception vẫn đi ra. Kiểu `Result<T,E>` chỉ biểu diễn các thất bại được **chủ động chuyển thành nhánh `Err`** theo API.

## 17. TypeScript và Haskell: cùng ý tưởng, khác cơ chế kiểu

Parametric polymorphism không phải tính năng riêng của Java. Nhiều ngôn ngữ dùng **type parameters** hoặc **quantified types** để diễn đạt một thuật toán áp dụng cho các kiểu khác nhau.

### 17.1. TypeScript: hàm generic

```ts
function identity<T>(value: T): T {
  return value;
}

const a = identity("Hello"); // string
const b = identity(42);      // number
```

`<T>` khai báo một biến kiểu như Java. TypeScript suy luận type argument từ giá trị truyền vào. Nhưng **type annotations của TypeScript bị loại khỏi JavaScript khi biên dịch**, và hệ thống kiểu của TypeScript không cung cấp runtime validation tự động cho JSON hoặc dữ liệu không đáng tin.

### 17.2. TypeScript: generic map tự viết

```ts
function mapArray<A, B>(
  values: ReadonlyArray<A>,
  transform: (value: A) => B
): B[] {
  const result: B[] = [];
  for (const value of values) {
    result.push(transform(value));
  }
  return result;
}

const lengths = mapArray(
  ["An", "Bình", "Chi"],
  text => text.length
);

console.log(lengths); // [2, 4, 3]
```

`ReadonlyArray<A>` ngăn hàm sửa cấu trúc array qua tham số **theo kiểm tra kiểu** nhưng không tự làm object phần tử deep immutable. Hàm `mapArray` tạo output `B[]` mutable, nên nếu API cần immutable view có thể khai báo return `ReadonlyArray<B>`; đó vẫn chỉ là ràng buộc kiểu ở TypeScript, không phải `Object.freeze` tại runtime.

### 17.3. TypeScript `unknown` khác `any`

```ts
function unsafe(value: any) {
  return value.notReallyThere().whatever;
}

function safer(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  return value.trim();
}
```

`any` bỏ qua rất nhiều kiểm tra kiểu. `unknown` đòi **narrow/validate** trước khi dùng như một kiểu cụ thể. Generic `<T>` không nên được sử dụng như một cách thay `unknown` rồi cast để né validation input không đáng tin.

### 17.4. TypeScript có conditional types và structural typing

Trong TypeScript, generic có thể tương tác với **structural typing**, union types, constraints `T extends ...` và conditional types. Điều này mạnh nhưng không đồng nghĩa Java generics hoạt động y hệt:

```ts
function getId<T extends { id: string }>(value: T): string {
  return value.id;
}

console.log(getId({ id: "C-1", name: "An" })); // C-1
```

Kiểu của object cần có property `id: string` phù hợp, không bắt buộc khai báo `implements SomeInterface` như Java. Nhưng dữ liệu runtime được đưa vào từ nơi không được kiểm tra vẫn cần validate.

### 17.5. Haskell: ký hiệu `forall` và kiểu đa hình

Đọc một số chữ ký quen thuộc:

```haskell
id :: a -> a

map :: (a -> b) -> [a] -> [b]

fst :: (a, b) -> a

const :: a -> b -> a
```

Ở đây `a` và `b` là type variables. Dạng `id :: a -> a` được hiểu đa hình theo kiểu `forall a. a -> a` trong hệ thống kiểu tương ứng; caller có thể áp dụng `id` cho những kiểu khác nhau.

`map` nhận một hàm `a -> b` và danh sách `[a]` rồi trả danh sách `[b]`. Trong Java, biểu diễn tương ứng gần nhất với một hàm bậc cao có `Function<? super A, ? extends B>` và `List<A>`.

### 17.6. Đừng chuyển mọi ký hiệu Haskell vào Java theo chữ

- Haskell dùng currying và function application theo cú pháp khác.
- Java có method overloading, nominal interfaces, reference types, `null` và exceptions.
- TypeScript dùng structural typing và biên dịch loại kiểu khỏi JS.
- Java type erasure giới hạn những gì có thể kiểm tra ở runtime.

**Tư duy chung** là “một thuật toán, nhiều kiểu đầu vào có quan hệ được diễn đạt rõ”, nhưng cách compiler/runtimes thực thi khác nhau.

## 18. Parametricity: điều có thể suy từ kiểu, và điều không thể suy

Parametricity có thể được hiểu như một **nguyên lý đồng nhất**: nếu một hàm nói rằng nó hoạt động với mọi kiểu `T` mà không được cấp phép quan sát đặc điểm riêng của `T`, thì cách xử lý `T` của nó bị giới hạn.

### 18.1. `T -> T` gần với identity trong mô hình thuần và total

```haskell
identity :: a -> a
identity x = x
```

Nếu loại trừ divergence, bottom, exception, unsafe casts và các khả năng quan sát đặc biệt, một hàm total của kiểu `forall a. a -> a` không thể tự tạo một giá trị `a` mới không phụ thuộc đầu vào: nó gần như bị ép phải **trả lại input**.

Với Java, không được bỏ qua các ngoại lệ:

```java
static <T> T nullInstead(T x) {
    return null;
}

static <T> T failInstead(T x) {
    throw new IllegalStateException();
}
```

Hai ví dụ này nhắc rằng **chữ ký Java không phải bằng chứng hình thức của purity/totality**.

### 18.2. `List<T> -> List<T>` chưa xác định được thuật toán

Một hàm tổng quát:

```java
static <T> java.util.List<T> transform(
    java.util.List<T> input
) {
    // Chưa biết làm gì.
    return input;
}
```

có thể hợp lệ nếu:

- Trả danh sách gốc.
- Trả danh sách rỗng.
- Đảo thứ tự phần tử.
- Lấy một prefix/suffix theo vị trí.
- Lặp lại phần tử một số lần.

Tất cả đều có thể hoạt động **mà không cần biết T là gì**. Vì vậy không thể suy từ type signature `List<T> -> List<T>` rằng hàm đó là identity.

### 18.3. `map` yêu cầu thêm luật

Một hàm:

\[
\forall A,B.\;(A\to B)\to List<A>\to List<B>
\]

không tự bị bắt buộc phải map từng phần tử giữ nguyên thứ tự. Ví dụ nó có thể **bỏ tất cả phần tử** và trả danh sách rỗng, vẫn đúng kiểu; hoặc đảo thứ tự sau khi áp dụng mapper.

Để đặc trưng cho hành vi ánh xạ mà ta muốn, cần thêm **hợp đồng**:

1. Giữ nguyên số phần tử và encounter order.
2. Áp dụng mapper lên từng phần tử theo semantics đã chọn.
3. Tuân luật identity và composition (với điều kiện tương đương phù hợp).

Đó là lý do **kiểu mạnh và luật đại số bổ sung nhau** chứ không thay thế nhau.

### 18.4. Phát biểu kiểu làm rõ dữ liệu có thể đi đâu

```java
static <A, B> B transform(A input) {
    // Không có B, không có callback hay factory.
    // Không thể tạo một B bất kỳ một cách an toàn/total.
    throw new UnsupportedOperationException();
}
```

Nếu ta muốn tạo `B` từ `A`, API nên yêu cầu **khả năng chuyển đổi**:

```java
import java.util.function.Function;

static <A, B> B transform(
    A input,
    Function<? super A, ? extends B> conversion
) {
    return conversion.apply(input);
}
```

Từ chữ ký, caller thấy rõ **ai chịu trách nhiệm cung cấp phép chuyển `A -> B`**. Điều này tốt hơn một helper dựa vào reflection/unchecked cast để đoán output.

### 18.5. Hàm generic và tác dụng phụ là hai chiều thiết kế khác nhau

Một phương thức `<T> void log(T x)` generic nhưng có side effect. Một hàm `int add(int a,int b)` không generic nhưng có thể pure. **Parametric polymorphism không đồng nghĩa functional purity**. FP tận dụng cả hai để xây các pipeline dễ suy luận: kiểu giữ quan hệ dữ liệu, purity kiểm soát hành vi.

## 19. Java không có higher-kinded type parameters trực tiếp

Trong mô hình Haskell, ta có thể nói về một **type constructor** `F` nhận một kiểu:

\[
F : \mathrm{Type}\to\mathrm{Type}.
\]

Ví dụ:

- `List<T>` nhận một `T` và tạo một kiểu List của T.
- `Optional<T>` nhận một `T` và tạo một kiểu Optional của T.
- `Result<T,E>` có hai tham số kiểu; khi cố định `E`, ta có thể xem nó như một type constructor một tham số trên `T` ở mức mô hình.

### 19.1. Functor map có chữ ký theo constructor

Trừu tượng:

\[
\operatorname{map}_F :
(A\to B) \to F<A>\to F<B>.
\]

Ý nghĩa: ánh xạ hàm bên trong ngữ cảnh `F`, giữ nguyên loại ngữ cảnh. Với List:

```java
java.util.List<String> words = java.util.List.of("ab", "java");
java.util.List<Integer> lengths =
    words.stream().map(String::length).toList();
```

Với Optional:

```java
java.util.Optional<String> maybe = java.util.Optional.of("java");
java.util.Optional<Integer> count = maybe.map(String::length);
```

### 19.2. Vì sao Java không viết được `interface Functor<F<_>>` đơn giản?

Generic type parameters trong Java đại diện cho **kiểu cụ thể**, không đại diện trực tiếp cho **type constructor có thể nhận type argument** một cách tổng quát. Cú pháp minh họa dưới đây không hợp lệ:

```java
// Cú pháp lý tưởng hóa, KHÔNG phải Java hợp lệ:
//
// interface Functor<F<_>> {
//     <A, B> F<B> map(F<A> source, Function<A, B> f);
// }
```

Vì thế các thư viện FP trên Java nếu muốn generic trên “ngữ cảnh `F`” thường dùng **encoding, type witness, wrapper hoặc thư viện đặc thù**. Những kỹ thuật này có đánh đổi về độ phức tạp, type inference và khả năng đọc.

### 19.3. Không cần HKT để dùng FP thực tế

Trong nhiều ứng dụng, dùng trực tiếp:

- `List<T>` với `Stream.map`.
- `Optional<T>` với `map`/`flatMap`.
- `CompletableFuture<T>` với `thenApply`/`thenCompose`.
- Một `Result<T,E>` domain có `map`/`flatMap`.

đã đủ để biểu diễn pipeline biến đổi dữ liệu và hiệu ứng theo mức độ cần thiết. Không cần đưa một encoding higher-kinded nặng vào mọi codebase chỉ vì học về Functor/Monad.

### 19.4. Luật vẫn quan trọng hơn việc đặt tên

Khi nói một kiểu có hành vi Functor-like, kiểm tra các luật:

\[
\operatorname{map}(\mathrm{id},x)=x
\]

\[
\operatorname{map}(g\circ f,x)
=\operatorname{map}(g,\operatorname{map}(f,x)).
\]

Trong Java, “bằng nhau” cần được hiểu theo **semantics tương ứng**: equality của nội dung, exceptions, null policy, order và side effects có thể ảnh hưởng. Một wrapper custom gọi method `map` mà không bảo toàn luật không nên được mặc định xem như Functor đúng nghĩa.

### 19.5. Monad và generic bind

Một kiểu ngữ cảnh `M<T>` nếu có phép:

\[
\operatorname{flatMap} :
M<A>\to(A\to M<B>)\to M<B>
\]

thì ta có thể **xâu chuỗi các phép tính trả về cùng loại ngữ cảnh**. `Result<T,E>` trong ví dụ giữ `E` qua nhiều bước. Nhưng một môn học chuyên sâu về Monad còn cần hiểu **luật identity/associativity** và tác động của execution strategy; chỉ biết generic signature chưa đủ để kết luận mọi API `flatMap` là một Monad đúng luật.

## 20. Tính bất biến, aliasing và generics

Generics giúp bảo vệ **kiểu phần tử**, không ngăn mutation.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> alias = source;

alias.add("B");
System.out.println(source); // [A, B]
```

`List<String>` bảo đảm compiler không cho thêm một `Integer` qua API typed bình thường, nhưng cả hai biến vẫn trỏ cùng mutable list.

### 20.1. Generic record có thể giữ mutable component

```java
record Holder<T>(T value) {}

List<String> mutable = new ArrayList<>();
Holder<List<String>> holder = new Holder<>(mutable);
mutable.add("X");

System.out.println(holder.value()); // [X]
```

`Holder<T>` chỉ có final component reference. Nó không deep-copy `T`, không biết `T` có mutable hay không.

### 20.2. `List.copyOf` là shallow structural snapshot

```java
List<String> fixed = List.copyOf(mutable);
```

Với String bất biến, kết quả là snapshot theo giá trị phần tử phù hợp. Nhưng với `List<MutableCustomer>`, copy list không clone từng object mutable; alias ở cấp phần tử vẫn có thể quan sát mutation.

### 20.3. Hàm tổng quát không thể tự deep-copy mọi `T`

```java
// Không có "universal deep clone" an toàn,
// total, đúng semantics cho mọi T:
//
// static <T> T deepClone(T value) { ??? }
```

Một số giá trị chứa socket, lock, database connection, cyclic graph hoặc identity nghiệp vụ. Không thể tự suy cách copy chúng từ biến kiểu `T`. Nếu API cần sao chép, nhận một **copier**:

```java
import java.util.Objects;
import java.util.function.UnaryOperator;

static <T> T duplicate(
    T value,
    UnaryOperator<T> copier
) {
    return Objects.requireNonNull(copier, "copier")
        .apply(value);
}
```

Đây chỉ là **delegation** cho copier, không có bằng chứng rằng copier thật sự deep-copy. Hợp đồng copy/ownership phải được khai báo và kiểm thử đối với kiểu cụ thể.

### 20.4. Pure generic function vẫn có thể dùng mutation cục bộ

Một builder `ArrayList<R>` được tạo trong `mapList`, chỉ được sửa bên trong hàm rồi trả một snapshot unmodifiable có thể có **hành vi quan sát thuần** nếu mapper thuần và input ổn định. Trái lại, nếu mapper sửa input hoặc state global, hàm generic không còn thuần theo nghĩa tương ứng.

### 20.5. Kết hợp ranh giới dữ liệu và kiểu

Một design thường dễ suy luận:

```text
Untrusted external input
          |
          v
Parse / Validate
          |
          v
Result<ValidDomain, ParseIssue>
          |
          v
Immutable domain values
          |
          v
Generic map / fold / compose
          |
          v
Immutable output / explicit effects
```

Generics giữ mối liên hệ kiểu; validation đưa dữ liệu vào miền hợp lệ; immutable values hạn chế alias mutation; pure functions giúp kiểm thử và hợp thành. Đây là những **lớp bảo vệ bổ sung nhau**, không lớp nào thay thế toàn bộ các lớp còn lại.

## 21. Đánh đổi hiệu năng, khả năng đọc và thiết kế API

Generics là công cụ thiết kế kiểu; **không tự động nhanh hơn** code cho một kiểu cụ thể. Khi xem hiệu năng, cần phân biệt chi phí thuật toán, boxing, allocation, kiểu dữ liệu đầu vào, JIT và độ dễ tối ưu của từng runtime.

### 21.1. Boxed generics và primitive streams

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3);

int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sum); // 6
```

`List<Integer>` chứa wrapper; `mapToInt` giúp xử lý các phần tiếp theo dưới dạng `IntStream`. Nếu nguồn vốn là `int[]`:

```java
int[] raw = {1, 2, 3};
int sum = java.util.Arrays.stream(raw).sum();
```

hai cách có representation nguồn khác nhau. Không nên kết luận “generics luôn chậm” hoặc “primitive streams luôn nhanh” nếu chưa đo trên workload tương đương. Với đường nóng có hàng triệu phần tử, boxing và cache locality **có thể** ảnh hưởng đáng kể.

### 21.2. Java erasure thường giữ một mô hình implementation chung

`List<String>` và `List<Integer>` không cần hai phiên bản thủ công của class List. Nhưng nếu cần primitive specialization, thư viện thường cung cấp API riêng như `IntStream`. Việc compiler/runtime có tối ưu inline hay loại bỏ allocation phụ thuộc implementation; không có luật “sử dụng `<T>` sẽ không gây overhead”.

### 21.3. Một hàm generic quá rộng có thể giấu policy

```java
// Rất tổng quát nhưng caller phải đoán nhiều policy:
// <T, R> R process(T data, Function<T, R> processor)
```

Nếu nghiệp vụ thực sự là `validateOrder` hoặc `parseInvoice`, một API domain có tên rõ có thể **dễ đọc và dễ kiểm thử hơn** helper `process` chung chung. Generic functions hữu ích nhất khi **cấu trúc thuật toán thật sự lặp lại độc lập với kiểu**, không phải khi ta muốn “xóa” mọi thuật ngữ nghiệp vụ.

### 21.4. Named type parameters giúp nhìn thấy cấu trúc dữ liệu

```java
static <Request, Response> java.util.List<Response> executeAll(
    java.util.List<Request> requests,
    java.util.function.Function<? super Request, ? extends Response> execute
) {
    return requests.stream().map(execute).toList();
}
```

Tên `Request` và `Response` giúp đọc ý định của abstraction. Nhưng nếu method có side effects `execute`, code này không mặc định an toàn để parallel; nếu mapper có null, `Stream.toList()` hỗ trợ null trong Java 17, khác với `List.copyOf` ở ví dụ trước.

### 21.5. Khi nào nên tạo generic method?

Hãy cân nhắc tạo nếu:

1. Có **cùng một thuật toán** được áp dụng cho nhiều kiểu.
2. Quan hệ kiểu giữa input và output có thể được compiler bảo vệ.
3. Callback/behavior cần được tách khỏi traversal/aggregation.
4. Số overload lặp lại code đáng kể.
5. Hợp đồng null, exceptions, mutability và concurrency có thể được mô tả rõ.

Không bắt buộc generic nếu chỉ có một miền cụ thể, hoặc logic phụ thuộc mạnh vào các thao tác riêng của một kiểu mà không có interface/bound tự nhiên.

## 22. Chương trình kiểm thử luật Java generic độc lập

Một bộ kiểm tra nhỏ giúp kiểm chứng **đẳng thức giá trị** của map, identity, composition, filter và fold trên input cụ thể. Nó không chứng minh mọi trường hợp, nhưng minh họa cách biến các luật thành test có thể chạy.

Tạo file `GenericLawsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;

public final class GenericLawsDemo {
    private GenericLawsDemo() {}

    static <A, B> List<B> map(
        List<A> source,
        Function<? super A, ? extends B> fn
    ) {
        List<B> result = new ArrayList<>(source.size());
        for (A item : source) {
            result.add(fn.apply(item));
        }
        return List.copyOf(result);
    }

    static <T> List<T> filter(
        List<T> source,
        Predicate<? super T> rule
    ) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            if (rule.test(item)) {
                result.add(item);
            }
        }
        return List.copyOf(result);
    }

    static <T, R> R foldLeft(
        List<T> source,
        R initial,
        BiFunction<? super R, ? super T, ? extends R> step
    ) {
        R result = initial;
        for (T item : source) {
            result = step.apply(result, item);
        }
        return result;
    }

    static <A, B, C> Function<A, C> compose(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second
    ) {
        return value -> second.apply(first.apply(value));
    }

    static void same(Object actual, Object expected, String label) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                label + ": expected=" + expected +
                ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        List<Integer> data = List.of(1, 2, 3, 4);

        // Luật map(identity,xs) == xs về giá trị.
        same(
            map(data, Function.identity()),
            data,
            "map identity"
        );

        Function<Integer, Integer> plusTwo = x -> x + 2;
        Function<Integer, String> describe = x -> "n=" + x;

        // Luật map(g,map(f,xs)) == map(g∘f,xs).
        List<String> separate = map(map(data, plusTwo), describe);
        List<String> joined = map(
            data, compose(plusTwo, describe)
        );
        same(separate, joined, "map composition");

        // Filtering giữ cùng kiểu phần tử.
        same(
            filter(data, x -> x % 2 == 0),
            List.of(2, 4),
            "filter even"
        );

        // Fold có accumulator kiểu khác.
        int chars = foldLeft(
            List.of("a", "java", "fp"),
            0,
            (total, word) -> total + word.length()
        );
        same(chars, 7, "fold length");

        // Dữ liệu rỗng không biến identity law thành lỗi.
        same(
            map(List.<String>of(), Function.identity()),
            List.of(),
            "map empty"
        );

        System.out.println("ALL GENERIC LAW CHECKS PASSED");
    }
}
```

Chạy với Java 17:

```bash
javac GenericLawsDemo.java
java GenericLawsDemo
```

Output mong đợi:

```text
ALL GENERIC LAW CHECKS PASSED
```

### 22.1. Tại sao đây không phải proof tổng quát?

Test chạy trên vài giá trị cụ thể; nó không kiểm tra tất cả `T`, tất cả giá trị và mọi callback. Những luật như map identity và composition có thể được lập luận theo cấu trúc toán học, rồi bổ sung test cho implementation cụ thể.

Nếu mapper trả null, `List.copyOf` trong test helper sẽ ném lỗi; như vậy luật được kiểm chứng trong **miền mapper trả giá trị non-null** theo implementation hiện tại. Nếu đổi sang collector cho phép null, cần định nghĩa lại contract và test liên quan.

### 22.2. Những nhóm test nên bổ sung

- `List.of()` rỗng, singleton và list nhiều phần tử.
- Mapper có kiểu kết quả khác kiểu input.
- Input với duplicate và encounter order quan trọng.
- Các giá trị giới hạn gây overflow nếu bước tính toán có số học.
- Null policy khi input/mapper có thể null.
- Failure propagation của `Result<T,E>`.
- Mutable element aliasing nếu output hứa bất biến sâu.
- Sự khác biệt giữa map tuần tự và parallel khi callback có effect.

### 22.3. Property-based tests cần seed và luật rõ

Có thể sinh danh sách `Integer` với một seed xác định và kiểm thử map identity, composition và filter. Khi thất bại, giữ lại **seed + input rút gọn** để tái hiện. Property-based testing tăng phạm vi kiểm tra, nhưng không thay thế việc xác lập luật đúng về kiểu, null và hiệu ứng.

## 23. Những sai lầm phổ biến khi viết generic code

| Sai lầm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng `Object` thay `<T>` khi output phải cùng kiểu input | Mất quan hệ kiểu, tăng cast | `<T> T identity(T)` |
| Thêm `<T>` dù `T` chỉ dùng một lần vô ích | API dài mà không ràng buộc thêm | `List<?>` hoặc `Object` khi phù hợp |
| Dùng raw `List` | Unchecked operations, heap pollution | `List<T>`, `List<?>` |
| Ép kiểu `(T) value` mà không kiểm chứng | Runtime ClassCastException ở nơi xa | Bound/factory/checked type token |
| Cho rằng `List<Integer>` là subtype của `List<Number>` | Phá type safety khi ghi | Invariance; dùng wildcards theo vai trò |
| Dùng `? extends T` cho List cần thêm `T` | Không biết element type cụ thể để ghi | `? super T` nếu là consumer |
| Dùng `? super T` rồi đọc như `T` | Chỉ chắc chắn có Object | Đọc như Object hoặc đổi API |
| Viết wildcards khắp nơi | Type inference khó và code khó đọc | Named `T` khi cần liên hệ nhiều vị trí |
| Dùng `Comparable<T>` quá chặt khi cần supertype | Từ chối một số kiểu so sánh hợp lệ | `Comparable<? super T>` |
| Cho rằng generic bound kiểm chứng luật so sánh | Comparator có thể bất nhất | Test transitivity/contract |
| Dùng `List.copyOf` rồi nghĩ deep immutable | Nested mutable references vẫn chia sẻ | Immutable elements/value conversion |
| Dùng `new T()` trong Java | Không có constructor/type token chung cho `T` | `Supplier<? extends T>` |
| Dùng `new T[n]` | Generic array creation bị cấm | `IntFunction<T[]>` hoặc List |
| Kiểm tra `instanceof List<String>` | Erasure khiến không reifiable | `List<?>` + validate elements |
| Overload bằng `List<String>`/`List<Integer>` | Erased signatures trùng | Tên method khác hoặc callback |
| Coi generics là runtime schema validation | Java erasure/TS type erasure | Parse/validate tại boundary |
| Coi generic method luôn pure | Side effects vẫn có thể tồn tại | Kiểm tra callback/state |
| Coi generic method luôn total | Null, empty, errors vẫn có thể thất bại | Optional/Result/validation |
| Gọi `Optional<T>` là container chứa được null | Optional.of(null) ném lỗi | ofNullable và null policy |
| Gọi `Result<T,E>` là bắt mọi exception | Chỉ biểu diễn Err được chủ động tạo | Policy conversion exceptions rõ |
| Dùng `map` khi callback trả `Result` rồi vô tình nested | Tạo `Result<Result<T,E>,E>` | `flatMap` khi semantics yêu cầu nối ngữ cảnh |
| Cho rằng `map` đúng kiểu thì chắc chắn đúng luật Functor | Kiểu chưa đủ chỉ định behavior | Identity/composition laws |
| Hiểu `forall T. List<T>->List<T>` bắt buộc identity | Còn reverse, drop, duplicate... | Phân biệt tự do tham số và luật hàm cụ thể |
| Quên boxing với `List<Integer>` | Memory/CPU có thể tăng | Primitive data path khi đáng đo |
| Ghi helper generic với tên mơ hồ `process` | Làm mất ý định nghiệp vụ | Domain API với tên rõ |
| Trộn lỗi parse với overflow tiền | Lỗi không được mô hình hóa đúng | Error policy, exact arithmetic |
| Đo benchmark bỏ validation ở bản generic | So hai contract khác nhau | Đo cùng semantics |
| Dùng Java record generic rồi tin mọi payload deep immutable | Record final fields chỉ giữ reference | Defensive copy/ownership phù hợp |
| Bỏ qua giới hạn HKT Java | API khái niệm không biểu diễn trực tiếp | Dùng concrete contexts/encoding có cân nhắc |
| Dùng `@SuppressWarnings("unchecked")` khắp nơi | Che lỗi thiết kế kiểu | Thu hẹp vùng cast, kiểm tra biên |
| Tưởng type inference luôn là `T` mình mong | Target type và overload ảnh hưởng suy luận | Đọc lỗi compiler, type witness khi cần |

## 24. Bài tập thực hành có lời giải

Các bài tập được sắp từ khai báo generic, quan hệ kiểu, wildcards và bounds đến các tình huống FP thực tế. Các snippet sử dụng những kiểu Java phổ biến; nếu cần thực thi, đặt chúng vào class/method có các import thích hợp. Những đoạn được đánh dấu **không biên dịch** là ví dụ để phân tích compiler, không phải code người học cần chạy nguyên trạng.

### Bài 1 — generic method là gì?

```java
static <T> T echo(T value) {
    return value;
}
```

**Hỏi:** `<T>` có ý nghĩa gì, và `echo("A")` có kiểu kết quả nào?

**Đáp án:** `<T>` khai báo type parameter của method. `T` trước tên method và `T` của input là cùng một biến kiểu. Với `echo("A")`, compiler suy luận `T` là `String` nên có thể gán kết quả vào `String` mà không cast.

### Bài 2 — `Object` và generic khác nhau thế nào?

```java
static Object weak(Object value) { return value; }
static <T> T strong(T value) { return value; }
```

**Đáp án:** `weak` trả static type `Object`, làm mất quan hệ cụ thể với input. `strong` bảo toàn quan hệ input-output `T -> T` ở compile time. Nó không tự deep-copy hoặc kiểm tra non-null.

### Bài 3 — phân biệt cấp method và class

```java
record Holder<T>(T value) {
    <R> Holder<R> map(
        java.util.function.Function<? super T, ? extends R> f
    ) {
        return new Holder<>(f.apply(value));
    }
}
```

**Hỏi:** `T` và `R` được khai báo ở đâu?

**Đáp án:** `T` thuộc **record Holder**; `R` thuộc **generic method map**, vì phép map có thể trả một Holder chứa kiểu khác.

### Bài 4 — một static method trong generic class

```java
class Box<T> {
    // static T make(T value) { return value; }
}
```

**Hỏi:** tại sao dòng comment không hợp lệ và sửa thế nào?

**Đáp án:** Static method không truy cập type parameter `T` thuộc instance của class. Viết `static <U> U make(U value) { return value; }`, khai báo type parameter riêng của method.

### Bài 5 — hai tham số kiểu độc lập

```java
static <A, B> java.util.Map.Entry<A, B> pair(A a, B b) {
    return java.util.Map.entry(a, b);
}
```

**Hỏi:** `pair("score", 10)` có quan hệ kiểu gì?

**Đáp án:** `A=String`, `B=Integer` theo suy luận. Return type là `Map.Entry<String,Integer>`. `Map.entry` không chấp nhận null key/value; đây là hợp đồng của factory được dùng.

### Bài 6 — generic method có total không?

```java
static <T> T first(java.util.List<T> items) {
    return items.get(0);
}
```

**Hỏi:** hàm có hoạt động với mọi `List<T>` hợp lệ không?

**Đáp án:** Không, nó ném `IndexOutOfBoundsException` khi list rỗng. Generics chỉ giúp liên kết **kiểu phần tử**. Nếu muốn biểu diễn vắng mặt, thiết kế `Optional<T>` hoặc kiểm tra rồi ném exception có mô tả rõ.

### Bài 7 — `List<?>` hay `<T>`?

```java
static <T> int size(java.util.List<T> values) {
    return values.size();
}
```

**Hỏi:** có thể dùng chữ ký ngắn hơn nào?

**Đáp án:** `static int size(List<?> values)`. Không cần đặt tên `T` khi method chỉ cần kích thước và không liên kết type argument với vị trí nào khác.

### Bài 8 — quan hệ kiểu với `choose`

```java
static <T> T choose(boolean flag, T left, T right) {
    return flag ? left : right;
}
```

**Hỏi:** có bắt buộc hai input cùng runtime class không?

**Đáp án:** Không. Compiler có thể chọn một **common supertype** phù hợp với cả hai biểu thức theo ngữ cảnh. `T` mô tả quan hệ kiểu suy luận, không hứa identity runtime class.

### Bài 9 — generic map đầu vào–đầu ra

```java
static <A, B> java.util.List<B> map(
    java.util.List<A> source,
    java.util.function.Function<? super A, ? extends B> fn
) {
    return source.stream().map(fn).toList();
}
```

**Hỏi:** `map(List.of("a","abcd"), String::length)` trả kiểu gì?

**Đáp án:** `List<Integer>`, vì input `A=String`, hàm chuyển sang `B=Integer` (kết quả `int` được boxing khi cần). Kết quả về nội dung là `[1,4]`.

### Bài 10 — tại sao filter giữ nguyên `T`?

```java
static <T> java.util.List<T> filter(
    java.util.List<T> source,
    java.util.function.Predicate<? super T> test
) {
    return source.stream().filter(test).toList();
}
```

**Đáp án:** Filter chỉ **loại hoặc giữ** phần tử, không thay kiểu phần tử bằng mapper; output là một danh sách `T`. Việc dùng `? super T` cho predicate cho phép predicate nhận supertype.

### Bài 11 — fold có accumulator khác phần tử

**Đề:** dùng `foldLeft` để tổng độ dài của `List<String>`.

**Đáp án:**

```java
int total = foldLeft(
    java.util.List.of("a", "java", "fp"),
    0,
    (sum, text) -> sum + text.length()
);
System.out.println(total); // 7
```

`T` là String, `R` là Integer. Không cần ép String thành Integer: `BiFunction<R,T,R>` xử lý sự khác nhau.

### Bài 12 — `zipWith` và chiều dài không đều

```java
java.util.List<String> a = java.util.List.of("A", "B");
java.util.List<Integer> b = java.util.List.of(10, 20, 30);
```

**Hỏi:** `zipWith(a,b,(x,n)->x+n)` ở mục 7 trả gì?

**Đáp án:** `[A10,B20]`, vì phiên bản `zipWith` của bài chọn kích thước nhỏ hơn của hai list. Đây là **policy explicit** của implementation, không phải luật do generics quyết định.

### Bài 13 — xác định giới hạn `<T extends Comparable<? super T>>`

**Hỏi:** tại sao `maximum(List.of(3,8,2))` được biên dịch?

**Đáp án:** `Integer` implement Comparable tương thích nên đáp ứng bound. Phương thức có thể gọi `compareTo`. Nếu `T` không có quan hệ so sánh phù hợp, compiler từ chối trừ khi caller đưa comparator hoặc key extractor.

### Bài 14 — bounded generic không tự bảo đảm thứ tự hợp lệ

Một class implement `Comparable<ThisType>` nhưng `compareTo` phụ thuộc vào đồng hồ hoặc một biến mutable. `maximum` có chắc chọn đúng theo thứ tự thống nhất không?

**Đáp án:** Không. Bound bảo đảm **method tồn tại**, không chứng minh quan hệ so sánh nhất quán. Cần một comparator/ordering theo hợp đồng, tốt nhất là thuần và ổn định trong phép tính.

### Bài 15 — Java generic invariance

```java
java.util.List<Integer> ints = new java.util.ArrayList<>();
// java.util.List<Number> nums = ints; // Không biên dịch.
```

**Hỏi:** vì sao?

**Đáp án:** Nếu cho phép, caller qua `nums` có thể thêm `Double` vào list thực sự dành cho Integer. Java giữ `List<Integer>` và `List<Number>` invariant để ngăn heap pollution kiểu đó.

### Bài 16 — `? extends Number` được thêm Number không?

```java
static double sum(java.util.List<? extends Number> values) {
    double total = 0;
    for (Number x : values) total += x.doubleValue();
    return total;
}
```

**Hỏi:** có thể gọi `values.add(3.14)` không?

**Đáp án:** Không. List có thể thực sự là `List<Integer>`, nên thêm Double không an toàn. Có thể đọc phần tử như Number. Một số thao tác như thêm `null` được phép về mặt kiểu nhưng có thể vi phạm hợp đồng collection; tránh viết nếu không có nhu cầu rõ.

### Bài 17 — `? super Integer` đọc ra kiểu nào?

```java
static void writeTwo(
    java.util.List<? super Integer> destination
) {
    destination.add(1);
    destination.add(2);
}
```

**Hỏi:** nếu đọc `destination.get(0)`, compiler bảo đảm kiểu cụ thể nào?

**Đáp án:** Chỉ có thể bảo đảm kiểu `Object`. Danh sách có thể là `List<Integer>`, `List<Number>` hoặc `List<Object>`. Mục tiêu của `? super Integer` ở đây là **nhận các giá trị Integer để ghi**.

### Bài 18 — PECS trong phép copy

**Đề:** viết chữ ký hàm sao chép các phần tử `T` từ một List nguồn sang một List đích, cho phép nguồn `List<Integer>` và đích `List<Number>`.

**Đáp án:**

```java
static <T> void copy(
    java.util.List<? extends T> source,
    java.util.List<? super T> destination
) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Nguồn **produces T** → extends; đích **consumes T** → super. Thao tác làm mutation có chủ đích lên destination nên không phải pure function.

### Bài 19 — tại sao cần wildcard capture helper?

```java
static void swap(java.util.List<?> values) {
    // Không thể tùy ý:
    // values.set(0, values.get(1));
}
```

**Đáp án:** Mỗi biểu thức dựa trên một wildcard capture mà compiler cần xác nhận là **cùng kiểu phần tử không biết tên**. Helper `private static <T> void swapCaptured(List<T> values)` cho phép giữ phần tử vào local `T` rồi `set` an toàn trong cùng List.

### Bài 20 — `new T()` trong Java

```java
// Không hợp lệ:
// static <T> T make() { return new T(); }
```

**Đáp án:** Java không có constructor chung cho mọi T và generics bị erasure. Nhận `Supplier<? extends T> factory`, sau đó gọi `factory.get()`. Nếu factory có I/O/exception hoặc trả null, API phải mô tả hợp đồng ấy.

### Bài 21 — generic arrays

```java
// Không hợp lệ:
// static <T> T[] newArray(int size) {
//     return new T[size];
// }
```

**Đáp án:** Generic array creation bị hạn chế do mảng có runtime component type và generic type variables bị erase. Có thể dùng `IntFunction<T[]>` rồi gọi `String[]::new` hoặc ưu tiên List khi không thực sự cần array.

### Bài 22 — tại sao `instanceof List<String>` không hợp lệ?

**Đáp án:** `List<String>` không reifiable như một runtime class có type argument cụ thể. Có thể dùng `instanceof List<?>` để kiểm tra object là một List, rồi validate từng phần tử nếu hệ thống thật sự cần kiểm tra chúng là String.

### Bài 23 — raw type và heap pollution

```java
java.util.List<String> words = new java.util.ArrayList<>();
java.util.List raw = words;
raw.add(123);
```

**Đáp án:** Raw List bỏ kiểm tra element type; một Integer được thêm vào List mà code typed nghĩ là `List<String>`. Khi lấy phần tử và cast ngầm về String, có thể ném `ClassCastException`. Đừng dùng raw types trong API mới.

### Bài 24 — tự suy type parameter của compose

Cho `Function<String,Integer> parse` và `Function<Integer,Boolean> positive`. `compose(parse,positive)` trả kiểu gì?

**Đáp án:** `Function<String,Boolean>`, với `A=String`, `B=Integer`, `C=Boolean`. Input và output stage trung gian được compiler liên kết qua `B`.

### Bài 25 — map của một generic record

```java
record Box<T>(T value) {
    <R> Box<R> map(
        java.util.function.Function<? super T, ? extends R> f
    ) {
        return new Box<>(f.apply(value));
    }
}
```

**Đề:** từ `Box<String>` đổi thành `Box<Integer>` chứa độ dài chuỗi.

**Đáp án:**

```java
Box<String> word = new Box<>("functional");
Box<Integer> length = word.map(String::length);
System.out.println(length.value()); // 10
```

Compiler suy ra `R=Integer` vì method reference trả int, được boxing khi cần. Record không tự bảo đảm immutable nếu component `T` là object mutable.

### Bài 26 — free theorem có ép List thành identity?

Một hàm có kiểu `<T> List<T> transform(List<T> input)` có bắt buộc trả đúng input không?

**Đáp án:** Không. Nó có thể đảo phần tử, trả list rỗng, lấy prefix hoặc duplicate input theo cấu trúc mà không biết T. Parametricity hạn chế khả năng **phân tích giá trị của T**, không tự xác định chính xác thuật toán khi input là một container.

### Bài 27 — luật map identity

```java
List<String> source = List.of("A", "B");
List<String> mapped = source.stream()
    .map(java.util.function.Function.identity())
    .toList();
```

**Hỏi:** có thể assert gì?

**Đáp án:** `source.equals(mapped)` phải true theo nội dung danh sách trong ví dụ. Không assert `source == mapped` vì không có bảo đảm cùng object. Với phần tử mutable, hai List vẫn có thể giữ alias tới cùng element.

### Bài 28 — `Result.map` khác `Result.flatMap`

Giả sử `parseInt: String -> Result<Integer,ParseIssue>`. Nếu một bước tiếp theo `validateInt: Integer -> Result<ValidInt,ParseIssue>`, nên dùng `map` hay `flatMap`?

**Đáp án:** Dùng **`flatMap`** để tránh `Result<Result<ValidInt,ParseIssue>,ParseIssue>` và giữ `Result<ValidInt,ParseIssue>`. `map` phù hợp khi callback trả một giá trị `R` trần thay vì một `Result<R,E>` mới.

### Bài 29 — sealed Result có bắt mọi exception không?

```java
Result<Integer, ParseIssue> value = parseInt("123");
```

Đây là một biểu thức minh họa; `parseInt`/`ParseIssue` là API miền giả định. **Hỏi:** nếu callback trong `map` ném `ArithmeticException` thì hệ thống tự biến thành `Err`?

**Đáp án:** Không. Generic type `Result<T,E>` không tự bắt exception. Chỉ những lỗi được API chủ động chuyển thành `Result.Err` mới xuất hiện trong nhánh `E`. Nếu muốn ánh xạ exception cụ thể sang lỗi miền, thiết kế rõ hàm chuyển đổi.

### Bài 30 — một thiết kế API đúng vai trò

Một nhóm có nhiều loại dữ liệu cần kiểm tra “có mã định danh hợp lệ”. Có hai lựa chọn:

```java
// A. Bound buộc mọi model implement Identified:
// static <T extends Identified> boolean valid(T value);

// B. Generic extractor:
// static <T> boolean valid(
//     T value, Function<? super T, String> getId
// );
```

**Hỏi:** chọn cách nào?

**Đáp án:** Cả hai có thể hợp lý:

- Chọn **A** nếu hệ thống miền có interface `Identified` ổn định và mọi model liên quan đều thực hiện hợp đồng đó.
- Chọn **B** nếu làm việc với DTO từ nhiều module/thư viện không thể ép chúng implement một interface chung; caller cung cấp phép lấy ID.

Trong cả hai trường hợp, phải định nghĩa null/blank ID, quy tắc validation và test. Không nên thêm `<T>` chỉ để làm API “trông generic” nếu không giải quyết một nhu cầu tái sử dụng cụ thể.

## 25. Checklist thiết kế và kiểm thử generic functions

### 25.1. Xác định đúng abstraction

1. **Thuật toán có thực sự dùng chung cho nhiều kiểu không?** Đừng generic hóa một trường hợp chỉ có một kiểu.
2. **Có phân biệt parametric, subtype và overloading không?** Mỗi cơ chế giải quyết bài toán khác nhau.
3. **Một type parameter có liên hệ hai vị trí trở lên không?** Nếu không, `?` hoặc một interface cụ thể có thể rõ hơn.
4. **Tên type parameters có giúp đọc luồng dữ liệu không?** Dùng `T`, `K/V`, `A/B/R` hoặc tên gợi nghĩa.
5. **Có dùng `Object` khi cần giữ quan hệ input-output không?** Tránh làm mất thông tin kiểu.
6. **Có generic method ở đúng scope không?** `<T>` đứng trước return type.
7. **Static method có khai báo type parameter riêng chưa?** Không dùng type parameter instance của class.
8. **Generic class/record có giữ payload mutable không?** Type parameter không biến object bất biến.
9. **Có thể tách cấu trúc thuật toán khỏi behavior callback không?** Đây là ứng dụng hữu ích của HOF tổng quát.

### 25.2. Bounds, variance và inference

10. **Cần khả năng cụ thể nào của T?** Dùng bound/interface hoặc callback thay vì cast.
11. **`Comparable<? super T>` có thích hợp không?** Đừng đòi `Comparable<T>` quá chặt khi không cần.
12. **Có nhầm `List<Integer>` với `List<Number>` không?** Java generic containers mặc định invariant.
13. **Tham số đang “produces” hay “consumes” T?** Áp dụng PECS theo vai trò.
14. **Có dùng `? extends T` rồi cố thêm T không?** Chỉ biết kiểu thực là subtype nào đó.
15. **Có dùng `? super T` rồi đọc thẳng như T không?** Chỉ chắc chắn Object.
16. **Có dùng named `<T>` khi cần liên hệ nhiều vị trí không?** Wildcards không thay thế mọi quan hệ kiểu.
17. **Có cần wildcard capture helper không?** Tên hóa capture để `get/set` cùng kiểu an toàn.
18. **Type inference có đang rõ ràng không?** Có thể thêm local variable typed/type witness thay vì unchecked cast.
19. **Đầu ra của hàm trước có nối được đầu vào hàm sau không?** Hợp thành cần type alignment.
20. **Có lợi ích từ primitive interfaces không?** Cân nhắc boxing và code clarity.

### 25.3. Runtime, lỗi và giới hạn generics

21. **Có phụ thuộc vào type argument tồn tại trên runtime instance không?** Java erasure không cung cấp `List<String>` reifiable.
22. **Có dùng `instanceof List<String>` không?** Không hợp lệ; kiểm tra `List<?>`/phần tử khi cần.
23. **Có cố `new T()` hoặc `new T[n]` không?** Dùng factory/array constructor.
24. **Có raw types hoặc unchecked casts không?** Giới hạn/loại bỏ để tránh heap pollution.
25. **Có overload chỉ khác type argument generic không?** Erasure có thể làm chữ ký trùng.
26. **Type parameter có bị lạm dụng như non-null guarantee không?** Java T vẫn có thể null.
27. **Có định nghĩa empty input/error policy không?** Generics không bảo đảm hàm total.
28. **Có nêu rõ chính sách mapper trả null không?** `Stream.toList` và `List.copyOf` có contract khác nhau.
29. **Có chuyển lỗi sai miền thành lỗi typed không?** `Result<T,E>` hữu ích khi domain cần error data.
30. **Có giả định `Result.map/flatMap` tự bắt mọi exception không?** Chỉ Err được tạo có chủ đích.

### 25.4. Parametricity, FP và luật

31. **Có phân biệt điều suy từ signature và điều cần luật không?** `List<T>->List<T>` không bắt buộc identity.
32. **Có nhận diện giới hạn của free theorems trong Java không?** Null, exceptions, reflection, effects phá giả định mạnh.
33. **Có kiểm tra map identity không?** Cần định nghĩa equality ở mức giá trị phù hợp.
34. **Có kiểm tra map composition không?** Các mapper cần thuần/total trong miền được xét.
35. **Có nhầm map kết quả với deep copy không?** Object con vẫn có alias nếu mapper giữ reference.
36. **Có biết `fold` tuần tự khác parallel reduce ở luật không?** Không song song hóa reducer tùy ý.
37. **Có phân biệt generic method với higher-kinded polymorphism không?** Java không có `F<_>` trực tiếp.
38. **Có dùng Functor/Monad như nhãn mà không kiểm tra laws không?** Cần identity/associativity/composition đúng.
39. **Callback nhận từ caller có tác dụng phụ không?** Generic signature không bảo đảm pure.
40. **Kết quả có phụ thuộc mutable state/capture không?** Hãy chủ động chọn snapshot hay live.

### 25.5. Mô hình dữ liệu, API và thực hành

41. **Một generic record có quyền sở hữu payload rõ không?** Constructor/accessor có thể làm lộ alias mutable.
42. **Có thể biểu diễn Success và Failure bằng sum type không?** Tránh hai field nullable mơ hồ.
43. **Có dùng `map` và `flatMap` đúng tầng ngữ cảnh không?** Không lồng Result/Optional ngoài ý muốn.
44. **Có dùng model value bất biến sau parse/validate không?** Giảm trạng thái sai và coupling.
45. **Có ưu tiên domain API có tên rõ khi abstraction tổng quát quá rộng không?** Không làm mất ý định nghiệp vụ.
46. **Có test empty/singleton/many items, duplicates và order không?** Kiểu không kiểm chứng dữ liệu cụ thể.
47. **Có test overflow/null/invalid input không?** Không để ngoại lệ không được mô hình hóa biến thành giá trị sai.
48. **Có đo performance khi lựa chọn boxed/generic vs primitive không?** Tránh định kiến không có số liệu.
49. **Có phân biệt type-check của TypeScript và validation runtime không?** Data JSON vẫn cần kiểm tra.
50. **Có mô tả phần nào chưa được compiler bảo đảm không?** Purity, thread safety, equality, ownership, latency và error semantics phải có hợp đồng riêng.

## 26. Kết luận: tổng quát hóa thuật toán, không đánh mất quan hệ kiểu

**Parametric polymorphism** cho phép một hàm hoặc một kiểu dữ liệu được định nghĩa theo **biến kiểu** thay vì cho đúng một kiểu cụ thể. Thay vì nhân bản `firstString`, `firstInteger` hay `firstOrder`, ta viết `<T> T first(List<T>)` và để compiler bảo vệ **mối quan hệ giữa loại phần tử vào và loại giá trị ra**.

Điểm mạnh này kết hợp tự nhiên với FP:

```text
List<A> + Function<A,B>
          |
          v
        map
          |
          v
       List<B>

List<T> + Predicate<T>
          |
          v
        filter
          |
          v
        List<T>

List<T> + accumulator R + step(R,T)->R
          |
          v
        fold
          |
          v
           R

Result<T,E> + Function<T,R>
          |
          v
          map
          |
          v
       Result<R,E>
```

Kiểu của từng phép cho thấy **dữ liệu có thể đi đâu** và cần caller cung cấp **hành vi nào**. Khi các mapper và combiner thuần khiết, ta có thể kiểm tra các luật identity/composition và hợp thành pipeline dễ suy luận.

Tuy vậy, generics **không phải giải pháp cho mọi vấn đề**:

- `<T>` không tự kiểm tra non-null hoặc đảm bảo hàm có kết quả ở mọi input.
- `List<T>` không tự bất biến, thread-safe hay deep-copy phần tử.
- Java erasure không biến `List<String>` thành kiểu runtime được kiểm tra toàn bộ.
- Bounds cho biết một thao tác có thể gọi, nhưng không chứng minh luật nghiệp vụ của implementation.
- Hàm tổng quát có thể chứa side effects, exceptions, reflection hoặc unchecked casts làm mất những suy luận mạnh về parametricity.
- Một API `map` không tự trở thành Functor đúng luật, và `flatMap` không tự đảm bảo Monad.

**Quy tắc thiết kế thực hành:** hãy dùng `<T>` khi cần **liên kết các vị trí kiểu**, dùng `?` khi không cần đặt tên kiểu, dùng **bounds** khi cần capability, dùng **wildcards theo vai trò producer/consumer**, và dùng **callback** khi muốn caller cung cấp khả năng mà hàm tổng quát không thể tự biết. Khi dữ liệu đến từ bên ngoài, đặt parsing/validation ở boundary và chuyển thành value object rõ bất biến; khi cần bảo toàn lỗi, dùng kiểu như `Result<T,E>` theo hợp đồng.

Một API generic tốt không phải API có nhiều dấu ngoặc nhọn nhất, mà là API **giữ được thông tin kiểu, không phát tán cast, diễn đạt đúng quan hệ dữ liệu và đủ dễ hiểu để kiểm thử**. Đó là nền tảng để tiếp tục học hàm bậc cao, Functor, Applicative, Monad và thiết kế phần mềm theo tư duy hàm mà vẫn kiểm soát được các đánh đổi trong Java thực tế.








