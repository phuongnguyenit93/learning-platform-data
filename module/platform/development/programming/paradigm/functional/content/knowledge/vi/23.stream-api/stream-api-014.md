# Stream kiểu nguyên thủy, boxing và chuyển đổi giữa các dạng

Trong Java, hai đoạn mã dưới đây có thể đều cộng các số nguyên, nhưng **mô hình kiểu và chi phí thực thi** khác nhau:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = List.of(1, 2, 3, 4); // Java 9+.
int first = values.stream().mapToInt(Integer::intValue).sum();
int second = IntStream.of(1, 2, 3, 4).sum();

System.out.println(first);  // 10
System.out.println(second); // 10
```

`values.stream()` là `Stream<Integer>`: phần tử thuộc kiểu **tham chiếu** `Integer`. Ngược lại, `IntStream` chuyên xử lý `int` nguyên thủy, với các thao tác như `mapToLong`, `sum` và `summaryStatistics` được thiết kế để hạn chế việc tạo đối tượng wrapper cho từng phần tử.

Chọn một dạng Stream phù hợp không chỉ là tối ưu hiệu năng. Nó còn ảnh hưởng đến **kiểu callback**, khả năng chứa `null`, phép tổng hợp, cách chuyển đổi dữ liệu và những lỗi dễ gặp khi tính toán số học.

Bài học thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là hiểu Stream theo phong cách hàm: chuỗi phép biến đổi, hàm bậc cao, đánh giá lười, dữ liệu không bị sửa bởi `map`/`filter` thông thường và cách suy luận về tác dụng phụ. Ta sẽ phân biệt rõ những điều **kiểu dữ liệu bảo đảm** với những quyết định cần đưa ra về tính đúng đắn, độ chính xác, thứ tự và chi phí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Stream<Integer>`, `Stream<Long>`, `Stream<Double>` với `IntStream`, `LongStream` và `DoubleStream`.
2. Giải thích **boxing**, **unboxing** và vì sao primitive stream giúp tránh một số đối tượng wrapper.
3. Tạo primitive stream từ `range`, mảng nguyên thủy, tập dữ liệu đối tượng và giá trị đơn lẻ.
4. Dùng chính xác `mapToInt`, `mapToLong`, `mapToDouble`, `mapToObj`, `boxed` và các phép chuyển đổi giữa các primitive stream.
5. Phân biệt `map` với `flatMap`/`flatMapToInt` khi callback trả về một Stream khác.
6. Chọn callback chuyên biệt như `IntUnaryOperator`, `ToIntFunction<T>` hoặc `IntFunction<R>`.
7. Hiểu kết quả của `sum`, `average`, `min`, `max`, `summaryStatistics`, `toArray` và các phép gom dữ liệu.
8. Tránh nhầm lẫn giữa giá trị vắng mặt trong `OptionalInt`/`OptionalDouble` và kết quả số bằng `0`.
9. Phát hiện rủi ro `null`, tràn `int`/`long`, chuyển kiểu thu hẹp và sai số `double`.
10. Cân nhắc khi nào primitive stream đáng dùng, khi nào cần trở về Stream đối tượng, và cách kiểm thử pipeline.

## 2. Ba primitive stream và các kiểu tương ứng

Java Stream API có một kiểu Stream tham chiếu tổng quát và ba kiểu stream chuyên biệt:

| Dạng | Phần tử | Một số thao tác đặc trưng | Kiểu Optional tương ứng |
| --- | --- | --- | --- |
| `Stream<T>` | Đối tượng/tham chiếu `T` | `map`, `filter`, `collect` | `Optional<T>` |
| `IntStream` | `int` | `sum`, `average`, `mapToLong` | `OptionalInt` |
| `LongStream` | `long` | `sum`, `average`, `asDoubleStream` | `OptionalLong` |
| `DoubleStream` | `double` | `sum`, `average`, `mapToInt` | `OptionalDouble` |

Có thể đọc các kiểu:

```java
import java.util.stream.*;

Stream<Integer> boxed = Stream.of(1, 2, 3);
IntStream integers = IntStream.of(1, 2, 3);
LongStream longs = LongStream.of(1L, 2L, 3L);
DoubleStream decimals = DoubleStream.of(1.5, 2.5, 3.5);
```

Ba dòng `IntStream`, `LongStream` và `DoubleStream` mang **giá trị số nguyên thủy** ở API của pipeline. Chúng không có tham số generic như `IntStream<Integer>`.

### Tại sao không có `Stream<int>`?

Generic của Java yêu cầu **kiểu tham chiếu** ở vị trí đối số kiểu. Vì `int` là kiểu nguyên thủy, cú pháp:

```java
// Sai: Java không cho dùng primitive làm generic type argument.
// Stream<int> numbers;
```

không hợp lệ. `Stream<Integer>` là phương án dùng wrapper, còn `IntStream` là API chuyên biệt.

### Tại sao chỉ ba primitive stream?

Java có nhiều kiểu nguyên thủy như `boolean`, `byte`, `short`, `char` và `float`, nhưng Stream API chuyên biệt chủ yếu cung cấp `IntStream`, `LongStream`, `DoubleStream`. Ví dụ dữ liệu `byte` có thể được biểu diễn như `int` khi xử lý; điều đó **không có nghĩa** mọi conversion đều không cần kiểm tra miền số.

## 3. Boxing và unboxing là gì?

**Boxing** chuyển giá trị primitive sang wrapper; **unboxing** lấy primitive từ wrapper tương ứng:

```java
int primitive = 42;
Integer wrapped = primitive; // Autoboxing.
int again = wrapped;         // Auto-unboxing.
```

Trong một Stream đối tượng, các phần tử `Integer` mang ngữ nghĩa của đối tượng. Khi phép tính cần cộng, so sánh bằng toán tử số học hoặc gọi `intValue()`, Java phải truy cập giá trị primitive.

```java
import java.util.stream.Stream;

int result = Stream.of(10, 20, 30)
    .map(x -> x + 1)            // Integer -> Integer, có boxing/unboxing.
    .reduce(0, Integer::sum);  // Kết quả primitive cuối cùng.

System.out.println(result); // 63
```

Với primitive stream:

```java
import java.util.stream.IntStream;

int result = IntStream.of(10, 20, 30)
    .map(x -> x + 1)   // int -> int.
    .sum();

System.out.println(result); // 63
```

Trong trường hợp thứ hai, pipeline số học **không cần tạo một `Integer` cho mỗi kết quả trung gian**. Điều này có thể giảm cấp phát và chi phí chuyển wrapper, nhất là trên dữ liệu lớn.

**Không nên khẳng định** primitive stream không tạo bất kỳ đối tượng nào: bản thân pipeline, lambda, bộ tích lũy hay các cấu trúc phụ vẫn có thể là đối tượng. Lợi ích chính là tránh **box/unbox từng phần tử tại những bước có thể dùng primitive**.

### Unboxing `null` gây lỗi

```java
Integer maybeNumber = null;

// Khi thực thi sẽ ném NullPointerException:
// int number = maybeNumber;
```

Primitive stream **không thể biểu diễn phần tử `null`**. Khi chuyển từ `Stream<Integer>` sang `IntStream`, phải xác định chính sách với dữ liệu thiếu — không chỉ gọi `mapToInt` rồi hy vọng các giá trị đều có mặt.

## 4. Tạo `IntStream`, `LongStream` và `DoubleStream`

### Từ các giá trị có sẵn

```java
import java.util.stream.*;

int a = IntStream.of(2, 4, 6).sum();       // 12
long b = LongStream.of(10L, 20L).sum();    // 30
double c = DoubleStream.of(1.5, 2.5).sum(); // 4.0
```

### Từ khoảng số nguyên

```java
import java.util.stream.IntStream;

int fromZero = IntStream.range(0, 5).sum();
int inclusive = IntStream.rangeClosed(1, 5).sum();

System.out.println(fromZero);  // 10: 0 + 1 + 2 + 3 + 4
System.out.println(inclusive); // 15: 1 + 2 + 3 + 4 + 5
```

- `range(startInclusive, endExclusive)` **không gồm cận trên**.
- `rangeClosed(startInclusive, endInclusive)` **gồm cận trên**.
- `LongStream` cũng có `range` và `rangeClosed` cho kiểu `long`.
- `DoubleStream` không có `range` tương ứng trong API chuẩn; nếu cần dãy `double`, phải định nghĩa cách tạo và bước nhảy hợp lý.

Đừng tạo dãy số thực bằng việc cộng lặp một bước `0.1` rồi mặc định chính xác tuyệt đối. Nếu cần các mốc rời rạc, có thể tạo `IntStream.range` rồi ánh xạ sang giá trị `double` với quy tắc rõ ràng.

```java
double[] fractions = IntStream.rangeClosed(0, 4)
    .mapToDouble(n -> n / 10.0)
    .toArray();

// [0.0, 0.1, 0.2, 0.3, 0.4] theo biểu diễn double.
```

### Từ mảng primitive

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] scores = {70, 80, 90};

IntStream stream = Arrays.stream(scores);
int total = stream.sum(); // 240
```

`Arrays.stream(int[])` trả `IntStream`; tương tự có overload cho `long[]` và `double[]`:

```java
long[] ids = {1L, 2L, 3L};
double[] rates = {0.5, 1.5};

long idSum = Arrays.stream(ids).sum();
double rateSum = Arrays.stream(rates).sum();
```

### Lỗi hay gặp: `Stream.of(int[])`

```java
import java.util.stream.Stream;

int[] scores = {70, 80, 90};

// Stream.of(scores) là Stream<int[]> với một phần tử là cả mảng.
long arraysCount = Stream.of(scores).count(); // 1
```

Nếu muốn **từng phần tử số**, dùng `Arrays.stream(scores)` hoặc `IntStream.of(scores)`:

```java
int total = java.util.stream.IntStream.of(scores).sum(); // 240
```

Đây là khác biệt quan trọng giữa một **mảng nguyên thủy như một đối tượng** và một **luồng các primitive trong mảng**.

### Tạo dãy bằng `iterate` và `generate`

```java
import java.util.stream.IntStream;

int[] powersOfTwo = IntStream.iterate(1, n -> n * 2)
    .limit(5)
    .toArray();

// [1, 2, 4, 8, 16]
```

`IntStream.iterate` và `IntStream.generate` có thể tạo các stream không có giới hạn nếu không giới hạn số phần tử. Trong ví dụ, `limit(5)` giúp dừng việc tính. Không nên tạo stream vô hạn rồi áp dụng terminal operation như `sum()` mà không có điều kiện kết thúc.

## 5. Chuyển `Stream<Integer>` sang `IntStream`: `mapToInt`

Đây là hướng chuyển phổ biến khi dữ liệu đến từ collection hoặc API trả wrapper:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> scores = Arrays.asList(10, 20, 30);

int total = scores.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 60
```

`scores.stream()` có kiểu `Stream<Integer>`, còn:

```java
.mapToInt(Integer::intValue)
```

sử dụng một `ToIntFunction<Integer>` để tạo `IntStream`. Trong lambda/method reference này, một phần tử `Integer` được chuyển sang `int`.

### Đọc đúng chữ ký callback

Trên `Stream<T>`, phương thức:

```java
IntStream mapToInt(ToIntFunction<? super T> mapper);
```

đòi callback từ `T` sang `int`. Với `Stream<Integer>`, một cách tương đương là:

```java
int total = scores.stream()
    .mapToInt(x -> x)
    .sum();
```

Java tự unbox `Integer` thành `int` vì kiểu kết quả của `ToIntFunction.applyAsInt` là primitive.

### `null` cần một chính sách rõ

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

List<Integer> values = Arrays.asList(10, null, 30);

int sumOfPresent = values.stream()
    .filter(Objects::nonNull)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sumOfPresent); // 40
```

Ở đây `filter(Objects::nonNull)` diễn đạt chính sách **bỏ qua giá trị thiếu**. Nhưng không phải nghiệp vụ nào cũng được phép bỏ qua:

- Nếu `null` nghĩa là “không ghi nhận”, bỏ qua có thể hợp lệ.
- Nếu `null` nghĩa là “dữ liệu bị lỗi”, nên **báo lỗi rõ** trước khi tính tổng.
- Nếu `null` cần được thay bằng giá trị mặc định, chính sách ấy phải được công bố và kiểm thử.

Không tự coi `null` là `0` trong những trường hợp mà `0` có ý nghĩa nghiệp vụ khác.

## 6. Chuyển `Stream<T>` thành số nguyên thủy từ thuộc tính

Nhiều chương trình không có `Stream<Integer>` sẵn, mà có `Stream<T>` của các đối tượng miền:

```java
import java.util.Arrays;
import java.util.List;

final class Product {
    private final String sku;
    private final int quantity;

    Product(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() { return sku; }
    int quantity() { return quantity; }
}

List<Product> products = Arrays.asList(
    new Product("A", 2),
    new Product("B", 3),
    new Product("C", 5)
);

int totalQuantity = products.stream()
    .mapToInt(Product::quantity)
    .sum();

System.out.println(totalQuantity); // 10
```

Thay vì `map(Product::quantity)` tạo một `Stream<Integer>`, `mapToInt(Product::quantity)` tạo `IntStream` trực tiếp.

### Một chuỗi kiểu có ý nghĩa

```text
Stream<Product>
   |
   | mapToInt(Product::quantity)
   v
IntStream
   |
   | filter(q -> q > 2)
   v
IntStream
   |
   | sum()
   v
int
```

Mỗi mũi tên mang một hợp đồng kiểu:

- `Product::quantity`: `Product → int`.
- `filter` trên `IntStream`: `int → boolean`.
- `sum`: phép tổng hợp terminal trả `int`.

Đó là hợp thành hàm bậc cao theo kiểu, không cần viết vòng lặp quản lý biến tích lũy ở mã gọi.

## 7. Chuyển trở lại Stream đối tượng: `boxed` và `mapToObj`

### `boxed()`: dùng wrapper tương ứng

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> numbers = IntStream.rangeClosed(1, 5)
    .boxed()
    .collect(Collectors.toList());

System.out.println(numbers); // [1, 2, 3, 4, 5]
```

`IntStream.boxed()` tạo `Stream<Integer>`; `LongStream.boxed()` tạo `Stream<Long>`; `DoubleStream.boxed()` tạo `Stream<Double>`.

Boxing có lý do chính đáng khi cần:

- Đưa kết quả vào `List<Integer>`, `Set<Integer>` hoặc `Map<K,Integer>`.
- Dùng một API generic bắt buộc nhận `Stream<T>`.
- Ghép với một pipeline trả đối tượng.
- Dùng collector chỉ được định nghĩa cho Stream tham chiếu.

Nhưng hãy tránh `boxed()` ngay trước `mapToInt(Integer::intValue)` nếu không có bước xử lý nào thực sự cần wrapper.

### `mapToObj`: chuyển từng số thành đối tượng tùy ý

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = IntStream.rangeClosed(1, 3)
    .mapToObj(n -> "Mã-" + n)
    .collect(Collectors.toList());

System.out.println(labels); // [Mã-1, Mã-2, Mã-3]
```

Ở đây kết quả là `Stream<String>`; không có lý do phải tạo `Integer` trung gian trước khi tạo chuỗi.

### `map` trên `IntStream` không đổi sang kiểu tùy ý

```java
import java.util.stream.IntStream;

// Không hợp lệ: IntStream.map yêu cầu callback int -> int.
// IntStream.of(1, 2).map(n -> "Mã-" + n);

// Hợp lệ:
String[] labels = IntStream.of(1, 2)
    .mapToObj(n -> "Mã-" + n)
    .toArray(String[]::new);
```

**Quy tắc:** `map` của primitive stream thường **giữ cùng loại primitive**. Muốn về Stream đối tượng, dùng `mapToObj`; muốn đổi sang loại primitive khác, dùng `mapToLong` hoặc `mapToDouble` theo API tương ứng.

## 8. Chuyển đổi giữa ba primitive stream

Có thể hình dung các phép chuyển kiểu phổ biến:

```mermaid
flowchart TB
  O["Stream<T>"] -->|"mapToInt"| I["IntStream"]
  O -->|"mapToLong"| L["LongStream"]
  O -->|"mapToDouble"| D["DoubleStream"]
  I -->|"boxed"| BI["Stream<Integer>"]
  L -->|"boxed"| BL["Stream<Long>"]
  D -->|"boxed"| BD["Stream<Double>"]
  I -->|"asLongStream / mapToLong"| L
  I -->|"asDoubleStream / mapToDouble"| D
  L -->|"asDoubleStream / mapToDouble"| D
  D -->|"mapToInt"| I
  D -->|"mapToLong"| L
```

Các mũi tên không có nghĩa **mọi chuyển đổi đều giữ nguyên thông tin**. Chuyển kiểu thu hẹp hoặc chuyển số nguyên lớn sang `double` có thể làm mất dữ liệu.

### `int → long`

```java
import java.util.stream.IntStream;

long total = IntStream.of(1_000_000_000, 1_000_000_000, 1_000_000_000)
    .asLongStream()
    .sum();

System.out.println(total); // 3000000000
```

`asLongStream()` mở rộng `int` sang `long`. Mọi giá trị `int` đều biểu diễn chính xác bằng `long`.

Khi cần biến đổi giá trị cùng lúc:

```java
long total = IntStream.of(3, 4, 5)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(total); // 50
```

Chú ý ép `(long) n` **trước phép nhân** để phép nhân xảy ra trong `long`. Viết `n * n` rồi mới ép sang long có thể đã tràn `int` trước khi chuyển.

### `int → double`

```java
double total = IntStream.of(2, 4, 6)
    .asDoubleStream()
    .average()
    .getAsDouble(); // Chỉ dùng vì biết stream không rỗng.

System.out.println(total); // 4.0
```

Một giá trị `int` có thể chuyển chính xác sang `double` vì miền số nguyên `int` nằm trong vùng nguyên biểu diễn chính xác của `double`.

### `long → double` có thể mất độ chính xác

```java
import java.util.stream.LongStream;

long large = 9_007_199_254_740_993L; // 2^53 + 1.

double converted = LongStream.of(large)
    .asDoubleStream()
    .findFirst()
    .getAsDouble(); // Chỉ dùng vì stream không rỗng.

// converted không thể biểu diễn chính xác giá trị long ban đầu.
```

`double` thường chỉ bảo toàn chính xác các số nguyên có trị tuyệt đối không vượt `2^53`, trong khi `long` có miền lớn hơn nhiều. Nếu mã định danh hoặc tổng tiền lớn phải giữ chính xác, **đừng chuyển long sang double chỉ để dùng `average`/`sum` dễ hơn**.

### Thu hẹp `double/long → int` cần chính sách

```java
import java.util.stream.LongStream;

int[] safe = LongStream.of(1L, 2L, 3L)
    .mapToInt(Math::toIntExact)
    .toArray();

// [1, 2, 3]
```

`Math.toIntExact` ném `ArithmeticException` nếu `long` nằm ngoài miền `int`. Điều này rõ ràng hơn ép `(int) value` nếu nghiệp vụ không cho phép mất bit.

Với `double`, phải quyết định **làm tròn**, **cắt phần thập phân**, **từ chối NaN/infinity** và **giới hạn miền**. Ví dụ minh họa một chính sách chặt chẽ:

```java
import java.util.stream.DoubleStream;

static int requireExactInt(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        throw new IllegalArgumentException(
            "Value cannot be represented as an exact int"
        );
    }
    return (int) value;
}

int[] integers = DoubleStream.of(1.0, 2.0, 3.0)
    .mapToInt(value -> requireExactInt(value))
    .toArray();
```

Hàm kiểm tra trên được viết để **đặt trong một lớp Java**. Chỉ dùng `(int) value` trực tiếp khi phép thu hẹp và quy tắc làm tròn/cắt thực sự là ý định nghiệp vụ; ép kiểu số có thể mất phần thập phân hoặc xử lý giá trị ngoài miền theo quy tắc ngôn ngữ, không phải tự báo lỗi.

## 9. Những functional interface chuyên biệt phía sau mỗi phép map

Tên phương thức cho ta biết **kiểu callback** mà Java yêu cầu:

| Pipeline | Phương thức | Functional interface điển hình |
| --- | --- | --- |
| `Stream<T> → Stream<R>` | `map` | `Function<? super T, ? extends R>` |
| `Stream<T> → IntStream` | `mapToInt` | `ToIntFunction<? super T>` |
| `Stream<T> → LongStream` | `mapToLong` | `ToLongFunction<? super T>` |
| `Stream<T> → DoubleStream` | `mapToDouble` | `ToDoubleFunction<? super T>` |
| `IntStream → IntStream` | `map` | `IntUnaryOperator` |
| `IntStream → LongStream` | `mapToLong` | `IntToLongFunction` |
| `IntStream → DoubleStream` | `mapToDouble` | `IntToDoubleFunction` |
| `IntStream → Stream<R>` | `mapToObj` | `IntFunction<? extends R>` |
| `LongStream → IntStream` | `mapToInt` | `LongToIntFunction` |
| `DoubleStream → LongStream` | `mapToLong` | `DoubleToLongFunction` |

Điều này liên hệ trực tiếp tới **target typing** của lambda Java:

```java
import java.util.function.IntUnaryOperator;
import java.util.function.ToIntFunction;

ToIntFunction<String> length = String::length;
IntUnaryOperator square = n -> n * n;

int result = java.util.stream.Stream.of("a", "java")
    .mapToInt(length)
    .map(square)
    .sum();

System.out.println(result); // 1 + 16 = 17
```

Nếu pipeline đổi từ `Stream<String>` sang `IntStream`, kiểu của lambda tiếp theo cũng đổi. Khi compiler báo lỗi trong lambda, hãy kiểm tra **kiểu Stream được tạo bởi bước trước**.

### Vì sao primitive specialization tồn tại?

`IntUnaryOperator` có SAM `int applyAsInt(int operand)`. Nó truyền/nhận `int`, không yêu cầu wrapper `Integer` trong chữ ký. Tương tự, `IntPredicate` có `boolean test(int)`, `IntConsumer` có `void accept(int)`.

Sự chuyên biệt giúp tránh một số chi phí của generics với wrapper, nhưng không buộc callback phải thuần. Một `IntConsumer` vẫn có thể ghi log, cập nhật cache hoặc sửa biến chia sẻ.

## 10. Filter, map và flatMap ở các dạng primitive

### Filter giữ dạng Stream

```java
import java.util.stream.IntStream;

int[] evenSquares = IntStream.rangeClosed(1, 5)
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toArray();

// [4, 16]
```

`IntStream.filter` nhận `IntPredicate`, còn `IntStream.map` nhận `IntUnaryOperator`. Chuỗi này không cần boxing từng phần tử.

### `IntStream.flatMap`: một số sinh nhiều số

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(1, 3, 2)
    .flatMap(n -> IntStream.range(0, n))
    .toArray();

// [0, 0, 1, 2, 0, 1]
```

Callback của `IntStream.flatMap` có dạng `int → IntStream`. Nó tạo một stream con cho mỗi giá trị đầu vào rồi nối các phần tử của các stream con. API quản lý việc đóng stream con theo hợp đồng `flatMap`.

### `Stream<T>.flatMapToInt`: nhiều số từ một đối tượng

```java
import java.util.Arrays;
import java.util.List;

final class Batch {
    private final int[] quantities;

    Batch(int... quantities) {
        this.quantities = quantities.clone();
    }

    int[] quantities() {
        return quantities.clone();
    }
}

List<Batch> batches = Arrays.asList(
    new Batch(2, 3),
    new Batch(5)
);

int total = batches.stream()
    .flatMapToInt(batch -> Arrays.stream(batch.quantities()))
    .sum();

System.out.println(total); // 10
```

Ở đây:

\[
Stream<Batch> \to IntStream
\]

`flatMapToInt` dùng callback `Batch → IntStream`, không phải `Batch → int`. Nó phù hợp khi một đối tượng chứa **nhiều** số cần đưa vào một dãy chung.

Nếu chỉ lấy **một số** từ đối tượng, `mapToInt` đơn giản và thường rõ nghĩa hơn.

## 11. Terminal operations cho primitive stream

Primitive stream có những phép tổng hợp trực tiếp, không cần `reduce` trên wrapper:

```java
import java.util.stream.IntStream;

int sum = IntStream.of(3, 5, 7).sum();            // 15
long count = IntStream.of(3, 5, 7).count();        // 3
double average = IntStream.of(3, 5, 7)
    .average().getAsDouble();                      // 5.0
int min = IntStream.of(3, 5, 7).min().getAsInt(); // 3
int max = IntStream.of(3, 5, 7).max().getAsInt(); // 7
```

Các phép gọi `getAsDouble()`/`getAsInt()` phía trên chỉ an toàn vì **các stream trong ví dụ đều không rỗng**. Với dữ liệu có thể rỗng, hãy kiểm tra `OptionalDouble`/`OptionalInt` như phần tiếp theo.

### Mỗi terminal operation tiêu thụ một stream

Không dùng lại cùng đối tượng stream sau terminal operation:

```java
import java.util.stream.IntStream;

IntStream numbers = IntStream.of(1, 2, 3);
int total = numbers.sum(); // 6

// Sai: stream này đã được tiêu thụ.
// long count = numbers.count();
```

Muốn tính nhiều thống kê trên **cùng một lần duyệt**, dùng `summaryStatistics` hoặc một collector phù hợp.

### Không phải mọi phép tổng hợp đều có cùng kiểu kết quả

| Phép tính trên `IntStream` | Kiểu kết quả |
| --- | --- |
| `sum()` | `int` |
| `count()` | `long` |
| `average()` | `OptionalDouble` |
| `min()`, `max()` | `OptionalInt` |
| `findFirst()`, `findAny()` | `OptionalInt` |
| `reduce(identity, op)` | `int` |
| `reduce(op)` | `OptionalInt` |
| `summaryStatistics()` | `IntSummaryStatistics` |
| `toArray()` | `int[]` |

Tương tự, `LongStream` có `OptionalLong` cho `min/max/find` và `OptionalDouble` cho `average`; `DoubleStream` dùng `OptionalDouble` cho nhiều phép tìm giá trị.

## 12. `OptionalInt` và `OptionalDouble`: kết quả vắng mặt không phải số 0

Với Stream rỗng, không có giá trị nhỏ nhất, lớn nhất hay trung bình theo nghĩa thông thường:

```java
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt max = IntStream.empty().max();
OptionalDouble avg = IntStream.empty().average();

System.out.println(max.isPresent()); // false
System.out.println(avg.isPresent()); // false
```

`sum()` của Stream rỗng trả `0` vì phép cộng có giá trị đơn vị `0`. Nhưng `average()` không có giá trị trung bình cho tập rỗng, nên trả `OptionalDouble.empty()`.

### Xử lý rõ chính sách khi không có dữ liệu

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble mean = IntStream.of(10, 20).average();

if (mean.isPresent()) {
    System.out.println(mean.getAsDouble()); // 15.0
} else {
    System.out.println("Không có dữ liệu để tính trung bình");
}
```

Hoặc dùng `orElse` nếu fallback được nghiệp vụ cho phép:

```java
double displayValue = IntStream.empty()
    .average()
    .orElse(0.0);
```

Điều này **không biến trung bình của tập rỗng thành 0 theo toán học**. Nó chỉ nói rằng khi hiển thị hoặc khi theo hợp đồng, chương trình dùng giá trị mặc định `0.0`.

### `OptionalInt` không phải `Optional<Integer>`

Các kiểu có cách sử dụng gần nhau nhưng khác API:

```java
java.util.OptionalInt primitive = java.util.OptionalInt.of(42);
java.util.Optional<Integer> boxed = java.util.Optional.of(42);

int a = primitive.getAsInt();
int b = boxed.get();
```

Không có lý do phải đổi qua lại chỉ để lấy một số, trừ khi API đích yêu cầu kiểu Optional đối tượng.

## 13. `summaryStatistics`: tính nhiều chỉ số trong một lượt

`IntStream.summaryStatistics()` tạo một `IntSummaryStatistics` với số lượng, tổng, nhỏ nhất, lớn nhất và trung bình:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats = IntStream.of(10, 20, 30, 40)
    .summaryStatistics();

System.out.println(stats.getCount());   // 4
System.out.println(stats.getSum());     // 100
System.out.println(stats.getMin());     // 10
System.out.println(stats.getMax());     // 40
System.out.println(stats.getAverage()); // 25.0
```

Đây là cách thay cho việc tạo bốn Stream giống nhau để tính `count`, `sum`, `min`, `max` riêng. Đặc biệt, `IntSummaryStatistics.getSum()` trả về `long` và bộ tích lũy cộng theo `long`, khác với `IntStream.sum()` trả về `int`; điều này mở rộng miền giá trị tổng, dù `long` cũng có giới hạn.

Các kiểu tương ứng:

- `IntSummaryStatistics` cho `IntStream`.
- `LongSummaryStatistics` cho `LongStream`.
- `DoubleSummaryStatistics` cho `DoubleStream`.

### Lưu ý với Stream rỗng

`IntSummaryStatistics` có `getCount() == 0` và `getSum() == 0` khi không có phần tử, nhưng `getMin()` và `getMax()` dùng giá trị khởi tạo đặc biệt của bộ tích lũy; không nên hiển thị chúng như cực trị thật nếu `count == 0`.

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics empty = IntStream.empty().summaryStatistics();

if (empty.getCount() == 0) {
    System.out.println("Không có giá trị min/max");
}
```

### Bộ thống kê không phải value object bất biến

`IntSummaryStatistics` là **bộ tích lũy có trạng thái mutable** (có các phương thức như `accept` và `combine`). Stream API quản lý nó khi tổng hợp; sau khi nhận về, nếu muốn truyền qua lõi bất biến, có thể tạo một **snapshot** chứa các giá trị cần dùng.

Vì vậy, sử dụng primitive stream để tính toán không đồng nghĩa mọi đối tượng kết quả cũng bất biến.

## 14. `sum` và nguy cơ tràn số nguyên

`IntStream.sum()` trả `int`, không phải `long`. Điều này có thể dẫn đến tràn số:

```java
import java.util.stream.IntStream;

int overflowed = IntStream.of(
    1_500_000_000,
    1_500_000_000
).sum();

// Kết quả bị tràn theo số học int; không phải 3000000000.
```

Nếu miền dữ liệu có thể vượt `Integer.MAX_VALUE` ở **tổng**, chuyển từng giá trị lên `long` trước khi cộng:

```java
long safeTotalForThisInput = IntStream.of(
    1_500_000_000,
    1_500_000_000
).asLongStream().sum();

System.out.println(safeTotalForThisInput); // 3000000000
```

Nếu mỗi giá trị cần nhân trước khi cộng, phải nâng kiểu **trước phép nhân**:

```java
long totalSquares = IntStream.of(50_000, 60_000)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(totalSquares); // 6100000000
```

Viết `map(n -> n*n).asLongStream()` **không sửa được** tràn số đã xảy ra trong `int` tại bước `map`.

### `LongStream.sum()` cũng có thể tràn

`long` có miền lớn hơn `int` nhưng vẫn hữu hạn. Nếu hệ thống cần tổng chính xác cho những giá trị rất lớn, có thể dùng `BigInteger`:

```java
import java.math.BigInteger;
import java.util.stream.LongStream;

BigInteger exactTotal = LongStream.of(
    Long.MAX_VALUE,
    Long.MAX_VALUE
).mapToObj(BigInteger::valueOf)
 .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(exactTotal);
// 18446744073709551614
```

Ở đây ta **cố ý chuyển sang Stream đối tượng** vì `BigInteger` không phải primitive và phép cộng cần độ chính xác lớn. Đó là quyết định đúng về **tính đúng đắn**, dù phát sinh đối tượng.

### Tiền tệ cần nhiều hơn việc tránh boxing

Với tiền VND hoặc loại tiền có đơn vị nhỏ nhất, có thể dùng số nguyên theo đơn vị thích hợp; nhưng vẫn cần giới hạn tổng và quy tắc làm tròn. Khi sử dụng nhiều loại tiền tệ, tỷ giá hoặc phần thập phân, có thể cần `BigDecimal`/mô hình tiền chuyên biệt. Không chọn `DoubleStream` chỉ vì nó tính `average` thuận tiện.

## 15. `DoubleStream` và sai số dấu phẩy động

`double` sử dụng biểu diễn dấu phẩy động nhị phân, nên nhiều số thập phân không thể biểu diễn chính xác. Ví dụ:

```java
import java.util.stream.DoubleStream;

double total = DoubleStream.of(0.1, 0.2).sum();

System.out.println(total);
// Có thể cho kết quả gần 0.3 nhưng không nên dùng == để kiểm tra
// phép tính số thực tổng quát với giả định chính xác thập phân.
```

Không nhất thiết cùng một phép tính số thực cho **cùng bit kết quả** khi thay thứ tự nhóm phép cộng. Do tính kết hợp không đúng tuyệt đối của số học dấu phẩy động:

\[
(a+b)+c \quad\text{có thể khác}\quad a+(b+c).
\]

Trong xử lý song song, bộ tích lũy có thể kết hợp các phần ở thứ tự khác. Vì vậy các phép tổng hợp `double` cần được đánh giá theo sai số chấp nhận được, không dùng trực tiếp định luật đại số số thực như một bảo đảm bit-for-bit.

### NaN, Infinity và dữ liệu đo

`DoubleStream` có thể chứa `Double.NaN` và `Double.POSITIVE_INFINITY`:

```java
import java.util.stream.DoubleStream;

double[] validMeasurements = DoubleStream.of(
    1.2, Double.NaN, 3.4, Double.POSITIVE_INFINITY
).filter(Double::isFinite)
 .toArray();

// [1.2, 3.4]
```

`filter(Double::isFinite)` thể hiện một chính sách **loại giá trị không hữu hạn**. Tuy nhiên, dữ liệu NaN/infinity có thể biểu thị lỗi đo hoặc sự cố cần được báo cáo; không phải hệ thống nào cũng được phép bỏ qua mà không ghi nhận.

### Kiểm tra số thực nên có dung sai thích hợp

```java
static boolean approximatelyEqual(
        double actual,
        double expected,
        double tolerance) {
    return Math.abs(actual - expected) <= tolerance;
}
```

Helper trên chỉ phù hợp khi cả giá trị và dung sai đã được xác định đúng miền bài toán; với số rất lớn/nhỏ, có thể cần **dung sai tương đối**, xử lý NaN/infinity hoặc cách so sánh khác.

Khi yêu cầu **tiền chính xác**, nên chọn cấu trúc dữ liệu biểu diễn số thập phân hoặc đơn vị nguyên chính xác thay vì dung sai số thực.

## 16. Thu thập dữ liệu: mảng primitive hay List wrapper?

Primitive stream hỗ trợ `toArray()` trực tiếp:

```java
import java.util.stream.IntStream;

int[] squares = IntStream.rangeClosed(1, 4)
    .map(n -> n * n)
    .toArray();

// [1, 4, 9, 16]
```

`toArray()` của `IntStream` trả `int[]`, không phải `Integer[]`.

Khi API cần `List<Integer>`:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> squares = IntStream.rangeClosed(1, 4)
    .map(n -> n * n)
    .boxed()
    .collect(Collectors.toList());

System.out.println(squares); // [1, 4, 9, 16]
```

Khi API cần `Integer[]`:

```java
Integer[] boxedArray = IntStream.of(1, 2, 3)
    .boxed()
    .toArray(Integer[]::new);
```

### Vì sao `IntStream.collect(Collectors.toList())` không hợp lệ?

`Collectors.toList()` là collector dành cho `Stream<T>`, còn `IntStream.collect` dùng **một hợp đồng chuyên biệt**:

```java
<R> R collect(
    Supplier<R> supplier,
    ObjIntConsumer<R> accumulator,
    BiConsumer<R, R> combiner
);
```

Nó không có overload nhận `Collector<? super Integer,...>` như `Stream<T>.collect`. Do đó, nếu muốn dùng các collector tổng quát như `Collectors.groupingBy` hay `Collectors.toList`, thường cần chuyển về `Stream<Integer>` qua `boxed()` hoặc `mapToObj`.

### Tích lũy trực tiếp không cần boxing từng phần tử

```java
import java.util.stream.IntStream;

StringBuilder joined = IntStream.of(1, 2, 3)
    .collect(
        StringBuilder::new,
        (builder, n) -> {
            if (builder.length() > 0) builder.append(",");
            builder.append(n);
        },
        (left, right) -> {
            if (right.length() > 0) {
                if (left.length() > 0) left.append(",");
                left.append(right);
            }
        }
    );

System.out.println(joined); // 1,2,3
```

Đây là một ví dụ về `IntStream.collect` dùng bộ tích lũy mutable **cục bộ cho phép tổng hợp**. Khi Stream chạy song song, combiner phải ghép đúng ý nghĩa các phần riêng biệt. Nếu mục tiêu chỉ là nối chuỗi đơn giản, bản dễ đọc hơn có thể là:

```java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

String joined = IntStream.of(1, 2, 3)
    .mapToObj(Integer::toString)
    .collect(Collectors.joining(","));

System.out.println(joined); // 1,2,3
```

Lựa chọn sau tạo chuỗi cho từng phần tử vì **đầu ra thật sự là chuỗi**, không phải vì sơ suất boxing số.

## 17. `mapToObj`, `boxed` và `Collectors` trong dữ liệu nghiệp vụ

Giả sử cần lập báo cáo số lượng đặt hàng theo một quy tắc:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<Integer> quantities = Arrays.asList(1, 2, 2, 3, 3, 3);

Map<Integer, Long> frequency = quantities.stream()
    .collect(Collectors.groupingBy(
        number -> number,
        Collectors.counting()
    ));

System.out.println(frequency.get(3)); // 3
```

Ở đây cần **Map với khóa `Integer`**, nên Stream đối tượng là tự nhiên.

Nếu dữ liệu bắt đầu từ `IntStream`, có thể boxing tại điểm cần collector:

```java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

Map<Integer, Long> frequency = IntStream.of(1, 2, 2, 3, 3, 3)
    .boxed()
    .collect(Collectors.groupingBy(
        number -> number,
        Collectors.counting()
    ));
```

Dùng primitive stream cho mọi giai đoạn không phải mục tiêu tự thân. **Hợp đồng đầu ra** có thể yêu cầu Map, List hoặc object miền; lúc đó việc tạo wrapper là có chủ đích.

### Với danh sách đối tượng, có thể gom trực tiếp

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, int quantity) {} // Java 16+.

List<Item> items = List.of(
    new Item("A", 2),
    new Item("B", 3),
    new Item("A", 4)
);

Map<String, Integer> totals = items.stream()
    .collect(Collectors.groupingBy(
        Item::category,
        Collectors.summingInt(Item::quantity)
    ));

System.out.println(totals.get("A")); // 6
```

`Collectors.summingInt` nhận `ToIntFunction<Item>`, giúp tổng hợp các số từ đối tượng mà không cần dựng hẳn một `IntStream` trước đó. Tuy nhiên, kết quả ở Map vẫn là `Integer` vì hợp đồng collector.

Ví dụ này dùng `record` và `List.of`, yêu cầu **Java 16+**. Các phần cơ bản của Stream API từ `java.util.stream` đã có từ **Java 8**.

## 18. Lazy evaluation và việc chỉ dùng Stream một lần

Stream không phải một tập hợp dữ liệu đã chứa sẵn kết quả. Các thao tác trung gian như `map`, `mapToInt`, `filter` và `boxed` thường **xây dựng pipeline lười**, sau đó terminal operation kích hoạt việc duyệt.

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.rangeClosed(1, 3)
    .map(n -> {
        System.out.println("Đang tính " + n);
        return n * 2;
    });

// Chưa có dòng "Đang tính ..." nào do map được in bởi đoạn trên.

int total = prepared.sum();
// Lúc này pipeline được duyệt và in cho các phần tử được xử lý.

System.out.println(total); // 12
```

Lambda in log trong ví dụ chỉ nhằm quan sát thời điểm đánh giá. Khi thiết kế pipeline, nên giữ các callback **không can thiệp trạng thái bên ngoài**: thứ tự, số lần và tối ưu hóa có thể khác tùy terminal operation hoặc chiến lược chạy.

### `Stream` không phải collection dùng lại tùy ý

```java
int[] data = {2, 4, 6};

int total = java.util.Arrays.stream(data).sum();
long count = java.util.Arrays.stream(data).count();
```

Hai lời gọi `Arrays.stream(data)` tạo **hai stream độc lập**, nên hợp lệ. Nếu gán một stream vào biến rồi gọi `sum` trước, không thể tái sử dụng biến ấy để gọi `count` sau.

### Tác dụng phụ trong pipeline dễ gây hiểu nhầm

Không nên dùng `peek` để thực hiện các cập nhật trạng thái **cần bảo đảm xảy ra**. Một số terminal operation có thể tối ưu để không cần duyệt qua những bước trung gian trong trường hợp kết quả đã xác định, và pipeline song song còn có khác biệt về thứ tự.

Nếu muốn ghi log, lưu kết quả hay gọi dịch vụ, đặt tác dụng phụ tại **ranh giới có kiểm soát**, thay vì giấu trong callback mà mã nghiệp vụ mặc định là thuần.

## 19. Parallel stream, thứ tự và trách nhiệm của accumulator

Primitive stream cũng có `parallel()`:

```java
import java.util.stream.IntStream;

long total = IntStream.rangeClosed(1, 1_000_000)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(total); // 500000500000
```

Ở đây phép cộng trên `long` không tràn cho tập ví dụ; phép tổng hợp chuẩn xử lý việc kết hợp phần tử. Nhưng **parallel không luôn nhanh hơn**: overhead phân chia, phối hợp, bộ nhớ, cache và đặc tính workload đều ảnh hưởng kết quả.

### Không chia sẻ accumulator mutable tùy tiện

Ví dụ nguy hiểm:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = new ArrayList<>();

// Không an toàn: ArrayList bị sửa đồng thời từ nhiều thread.
// IntStream.range(0, 10_000).parallel()
//     .forEach(values::add);
```

Thay vì mutate collection chung, dùng terminal operation có quy tắc tổng hợp và kết hợp đúng:

```java
int[] values = IntStream.range(0, 10_000)
    .parallel()
    .toArray();
```

### Tính kết hợp và số học

Các phép reduce song song yêu cầu toán tử kết hợp theo hợp đồng. Phép cộng `int` modulo 32 bit có tính kết hợp theo ngữ nghĩa tràn của `int`, nhưng **có thể không đúng giá trị toán học cần thiết**. Phép cộng `double` không kết hợp chính xác theo số thực, do sai số dấu phẩy động.

Không nên suy luận rằng “chạy song song cho cùng bit kết quả” chỉ vì một phép toán **trông giống** phép cộng. Nếu cần tính đúng hoặc tính tái lập nghiêm ngặt, cần chọn kiểu số, thứ tự và thuật toán phù hợp.

### `findFirst` và `findAny`

`findFirst` cố gắng giữ phần tử đầu tiên theo encounter order nếu stream có thứ tự; `findAny` cho phép chọn một phần tử bất kỳ, đặc biệt hữu ích khi không cần thứ tự ở pipeline song song.

Dùng `findAny` khi nghiệp vụ thực sự không quan tâm phần tử nào được chọn; đừng dùng nó rồi giả định sẽ trả cùng phần tử như `findFirst`.

## 20. Hiệu năng: primitive stream có ích khi nào?

Lợi ích đáng kể nhất xuất hiện ở **đường xử lý nhiều phần tử số**, đặc biệt khi:

- Dữ liệu vốn là `int[]`, `long[]` hoặc `double[]`.
- Pipeline chỉ gồm phép toán số học/filter/map/aggregate.
- Dữ liệu lớn và số lần boxing/unboxing đáng kể.
- Kết quả cuối là số, mảng primitive hoặc thống kê.
- Có thể giữ mọi bước trên primitive stream mà không phải quay lại wrapper sớm.

Ví dụ:

```java
int[] measurements = {10, 20, 30, 40};

long total = java.util.Arrays.stream(measurements)
    .filter(n -> n >= 20)
    .asLongStream()
    .sum();

System.out.println(total); // 90
```

Một vòng lặp `for` truyền thống có thể còn nhanh hơn hoặc rõ hơn trong một số tình huống. Stream API là một **cách diễn đạt pipeline**, không phải cam kết hiệu năng vượt vòng lặp.

### Khi nào không nên ép dùng primitive stream?

- Kết quả cần `Map<K,V>` hoặc mô hình đối tượng nhiều trường.
- Dữ liệu có `null` với ý nghĩa nghiệp vụ quan trọng.
- Cần số chính xác cao như `BigDecimal` hoặc `BigInteger`.
- Pipeline chủ yếu đọc/ghi I/O, không phải tính toán CPU trên nhiều số.
- Việc boxing chỉ diễn ra ở một vài phần tử nhỏ, không ảnh hưởng đáng kể.
- Chuyển đổi qua lại làm mã khó đọc hơn mà không đo được lợi ích.

### Đo thay vì đoán

Một phép benchmark cần lưu ý:

1. **JVM warm-up** và JIT compilation.
2. **Kết quả thật được dùng** để tránh đo phần tính toán bị loại bỏ.
3. Phân biệt **cấp phát/GC** và thời gian CPU.
4. Dùng công cụ như **JMH** cho benchmark đáng tin cậy, thay vì suy từ một lần `System.nanoTime()`.
5. Đo trên **khối lượng và dữ liệu giống thực tế**, gồm tỷ lệ lọc, kích thước collection và cấu trúc callback.

Lợi ích giảm boxing không có nghĩa Stream primitive hoàn toàn không phân bổ đối tượng; muốn đánh giá đúng phải quan sát toàn pipeline và công việc cuối.

## 21. Ví dụ ứng dụng: từ danh sách đơn hàng đến báo cáo

Giả sử báo cáo bán hàng cần hai thông tin: tổng số lượng và nhãn từng sản phẩm. Phần tính số lượng có thể dùng primitive stream, phần hiển thị nhãn dùng Stream đối tượng.

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.stream.Collectors;

final class OrderLine {
    private final String sku;
    private final int quantity;

    OrderLine(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() { return sku; }
    int quantity() { return quantity; }
}

List<OrderLine> lines = Arrays.asList(
    new OrderLine("BOOK", 2),
    new OrderLine("PEN", 5),
    new OrderLine("CASE", 3)
);

IntSummaryStatistics quantityStats = lines.stream()
    .mapToInt(OrderLine::quantity)
    .summaryStatistics();

List<String> labels = lines.stream()
    .map(line -> line.sku() + ": " + line.quantity())
    .collect(Collectors.toList());

System.out.println(quantityStats.getSum()); // 10
System.out.println(quantityStats.getMax()); // 5
System.out.println(labels); // [BOOK: 2, PEN: 5, CASE: 3]
```

**Vì sao có hai pipeline?** Hai phép tính có mục tiêu khác nhau. Dữ liệu nguồn là `List<OrderLine>` có thể duyệt nhiều lần; mỗi lời gọi `stream()` tạo một pipeline mới.

Từ đây, có thể thấy một nguyên tắc thiết kế:

- Dùng `mapToInt` khi **tạm rời mô hình đối tượng để tính số học**.
- Dùng `map` khi **biến một đối tượng thành đối tượng khác hoặc nhãn hiển thị**.
- Dùng `summaryStatistics` khi muốn **nhiều chỉ số số học trong một lượt**.
- Không đưa một bộ tích lũy mutable sang lõi bất biến nếu cần giữ dữ liệu ổn định; có thể trích thành một value object riêng.

### Tổng số lượng lớn

Nếu hệ thống có thể tổng cộng nhiều dòng hàng vượt miền `int`, thay:

```java
long totalQuantity = lines.stream()
    .mapToInt(OrderLine::quantity)
    .asLongStream()
    .sum();
```

Vẫn cần kiểm tra giới hạn `long` theo hợp đồng nếu quy mô đủ lớn, nhưng phép chuyển này tránh tràn `int` cho các tổng trong miền `long`.

## 22. Những lỗi và ngộ nhận phổ biến

| Ngộ nhận / lỗi | Thực tế | Cách cải thiện |
| --- | --- | --- |
| “`IntStream` là `Stream<Integer>` đổi tên” | Hai interface khác API và kiểu phần tử | Nhìn kiểu của từng bước |
| “`Stream<int>` hợp lệ” | Generic Java không nhận primitive làm type argument | Dùng `IntStream` hoặc `Stream<Integer>` |
| “`Stream.of(intArray)` tạo từng số” | Tạo `Stream<int[]>` chứa cả mảng | Dùng `Arrays.stream(intArray)` |
| “`boxed()` miễn phí” | Có thể cần tạo wrapper hoặc tăng chi phí chuyển đổi | Chỉ boxing khi API đích cần |
| “`IntStream` không tạo đối tượng nào” | Pipeline/accumulator vẫn có thể cấp phát | Đánh giá toàn bộ chi phí |
| “`map` có thể trả chuỗi trên `IntStream`” | `IntStream.map` nhận `int → int` | Dùng `mapToObj` |
| “`List.copyOf` và primitive stream có cùng vấn đề null” | Primitive stream không chứa null; source wrapper có thể | Đặt chính sách null trước khi unbox |
| “`sum()` luôn đủ chính xác” | `int` và `long` có thể tràn | Nâng kiểu đúng lúc hoặc `BigInteger` |
| “`map(n -> n*n).asLongStream()` tránh tràn” | Phép nhân `int` xảy ra trước khi nâng kiểu | `mapToLong(n -> (long)n*n)` |
| “`long → double` luôn chính xác” | Mất độ chính xác với số nguyên lớn | Giữ long hoặc kiểu số chính xác |
| “Trung bình tập rỗng là 0” | `average()` trả Optional rỗng | Xử lý absence tường minh |
| “`summaryStatistics` là immutable object” | Bộ thống kê có trạng thái tích lũy | Chụp giá trị nếu cần bất biến |
| “Cùng stream gọi `sum` rồi `count`” | Stream chỉ tiêu thụ một lần | Tạo stream mới hoặc dùng summary |
| “`peek` luôn chạy nên thích hợp lưu log bắt buộc” | Tối ưu có thể bỏ việc duyệt không cần thiết | Đặt hiệu ứng tại boundary |
| “`parallel()` lúc nào cũng nhanh hơn” | Có overhead, thứ tự và tương tác hiệu ứng | Đo workload và kiểm tra tính kết hợp |
| “`Collectors.toList()` áp dụng trực tiếp cho `IntStream`” | Primitive collect có chữ ký riêng | `boxed().collect(...)` hoặc collector chuyên biệt |
| “Mọi số đều phải chuyển về primitive” | Có miền cần BigDecimal, null hoặc object | Chọn theo ý nghĩa dữ liệu và API |

## 23. Quy trình chọn và chuyển kiểu Stream

Khi thiết kế một pipeline Java, có thể đi theo trình tự:

**Bước 1 — Xác định dữ liệu nguồn.** Mảng `int[]`, `List<Integer>` hay `List<Product>`? Kiểu nguồn quyết định dạng Stream khởi đầu.

**Bước 2 — Xác định kiểu đích thật sự cần.** Một tổng `long`, mảng `int[]`, `List<String>` hay `Map<K,V>`? Đừng chọn boxing trước khi biết đầu ra.

**Bước 3 — Đặt chính sách với giá trị thiếu.** Nếu nguồn là `Stream<Integer>` có thể chứa `null`, hãy quyết định bỏ qua, báo lỗi hay thay giá trị.

**Bước 4 — Chọn callback có kiểu đúng.** `mapToInt` khi trích một số `int`, `flatMapToInt` khi mỗi phần tử sinh nhiều số, `mapToObj` khi từ số tạo đối tượng.

**Bước 5 — Kiểm tra miền số.** Tổng có thể tràn `int` không? Phép nhân diễn ra trước hay sau khi nâng kiểu? `double` có làm mất chính xác không?

**Bước 6 — Chọn terminal operation.** `sum`, `average`, `summaryStatistics`, `toArray` hoặc collector, tùy mục tiêu và dạng Stream.

**Bước 7 — Giữ pipeline dễ đọc.** Không đổi `Stream<Integer> → IntStream → Stream<Integer>` nếu không có lý do.

**Bước 8 — Kiểm tra lazy evaluation và một lần tiêu thụ.** Nguồn có được duyệt lại không? Có terminal operation? Có tác dụng phụ ẩn?

**Bước 9 — Kiểm thử edge cases.** Stream rỗng, `null` nguồn, số lớn, `NaN`, dãy dài, thứ tự và kết quả song song.

**Bước 10 — Đo khi cần tối ưu.** Giữ tính đúng và hợp đồng nghiệp vụ trước; chỉ thay đổi thiết kế vì hiệu năng sau khi có phép đo đáng tin cậy.

## 24. Bài tập thực hành

### Bài 1 — `Stream<Integer>` hay `IntStream`?

Cho hai khai báo:

```java
var a = java.util.stream.Stream.of(1, 2, 3);
var b = java.util.stream.IntStream.of(1, 2, 3);
```

Hai biến lần lượt có dạng Stream gì? Phép `sum()` gọi trực tiếp được trên biến nào?

**Đáp án:** `a` là `Stream<Integer>`, `b` là `IntStream`. `sum()` có trên `IntStream`, không phải terminal operation của `Stream<Integer>`. Có thể chuyển `a.mapToInt(Integer::intValue).sum()`.

### Bài 2 — Mảng nguyên thủy là một phần tử hay nhiều phần tử?

```java
int[] data = {4, 5, 6};
long a = java.util.stream.Stream.of(data).count();
long b = java.util.Arrays.stream(data).count();
```

`a` và `b` bằng bao nhiêu?

**Đáp án:** `a == 1` vì `Stream.of(data)` chứa một đối tượng mảng; `b == 3` vì `Arrays.stream(data)` tạo `IntStream` gồm ba phần tử.

### Bài 3 — Khi nào dùng `mapToObj`?

Bạn có `IntStream.of(10, 20)` và muốn tạo các chuỗi `"Giá 10"`, `"Giá 20"`. Dùng `map` hay `mapToObj`?

**Đáp án:** `mapToObj(n -> "Giá " + n)` vì kiểu kết quả là `String`; `IntStream.map` chỉ trả `int`.

### Bài 4 — Tránh tràn số đúng chỗ

Tính tổng bình phương của `50_000` và `60_000`, kiểu kết quả là `long`. Vì sao `map(n -> n*n).asLongStream().sum()` nguy hiểm?

**Đáp án:** Phép `n*n` chạy trong `int` và có thể tràn trước khi nâng lên long. Dùng `mapToLong(n -> (long)n*n).sum()`; kết quả `6_100_000_000L`.

### Bài 5 — Stream rỗng và Optional

`IntStream.empty().average()` trả gì? Có nên coi nó là `0.0` theo nghĩa toán học không?

**Đáp án:** Trả `OptionalDouble.empty()`. Không có giá trị trung bình cho Stream rỗng; chỉ dùng `orElse(0.0)` khi tầng sử dụng có chính sách fallback rõ ràng.

### Bài 6 — Bỏ null hay báo lỗi?

`List<Integer> values = Arrays.asList(5, null, 7);`. `values.stream().mapToInt(Integer::intValue).sum()` có thể xảy ra điều gì?

**Đáp án:** Khi unbox phần tử null, pipeline ném `NullPointerException`. Có thể `filter(Objects::nonNull)` nếu bỏ dữ liệu thiếu là hợp đồng được chấp nhận; nếu null là lỗi, cần validate và báo lỗi thay vì âm thầm bỏ.

### Bài 7 — Chuyển về List

Từ `IntStream.rangeClosed(1, 3)`, viết cách tạo `List<Integer>`.

**Đáp án:**

```java
java.util.List<Integer> numbers =
    java.util.stream.IntStream.rangeClosed(1, 3)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
```

Kết quả gồm 1, 2, 3. Boxing hợp lý vì `List<Integer>` yêu cầu wrapper.

### Bài 8 — `mapToInt` hay `flatMapToInt`?

Mỗi đối tượng `Batch` chứa một mảng `int[] quantities`. Muốn nối tất cả số lượng của nhiều batch thành `IntStream` duy nhất, dùng phương thức nào trên `Stream<Batch>`?

**Đáp án:** `flatMapToInt(batch -> Arrays.stream(batch.quantities()))`, vì một batch sinh ra **nhiều** giá trị `int`. `mapToInt` chỉ cho mỗi batch tạo một `int`.

### Bài 9 — `LongStream` sang `DoubleStream`

Vì sao chuyển `9_007_199_254_740_993L` sang `double` có thể mất chính xác?

**Đáp án:** Giá trị đó lớn hơn `2^53`, trong khi `double` có độ chính xác hữu hạn cho số nguyên. `LongStream.asDoubleStream()` không giữ được mọi giá trị `long` chính xác; dùng kiểu nguyên hoặc kiểu số chính xác nếu không được mất bit.

### Bài 10 — Một Stream hay nhiều thống kê?

Cần số lượng, tổng, min và max từ một danh sách số. Có thể gọi `sum` rồi `count` trên cùng biến `IntStream` không? Cách phù hợp là gì?

**Đáp án:** Không; terminal operation tiêu thụ stream. Dùng `summaryStatistics()` để tính nhiều chỉ số một lượt, hoặc tạo stream mới cho mỗi phép nếu có lý do.

### Bài 11 — Parallel có làm biến đổi callback thành thuần?

Pipeline `IntStream.range(...).parallel().forEach(n -> sharedList.add(n))` có an toàn với `ArrayList` không?

**Đáp án:** Không. `ArrayList` bị sửa đồng thời không đồng bộ; có thể sai dữ liệu hoặc lỗi. Dùng collector/toArray được thiết kế phù hợp, hoặc một cấu trúc điều phối có hợp đồng thread safety rõ.

### Bài 12 — Chọn API đúng hơn về ý nghĩa

Bạn có dữ liệu tiền tệ dạng `BigDecimal` và cần cộng chính xác. Có nên đổi tất cả sang `double` để dùng `DoubleStream.sum()` không?

**Đáp án:** Không, nếu miền yêu cầu độ chính xác thập phân. Dùng `Stream<BigDecimal>.reduce(BigDecimal.ZERO, BigDecimal::add)` hoặc mô hình tiền tương ứng. Tính đúng quan trọng hơn việc giữ pipeline primitive.

## 25. Tổng kết

**Primitive stream** (`IntStream`, `LongStream`, `DoubleStream`) cho phép xử lý trực tiếp các giá trị số nguyên thủy với callback và terminal operation chuyên biệt. So với `Stream<Integer>`/`Stream<Long>`/`Stream<Double>`, chúng giúp tránh nhiều phép boxing/unboxing trung gian và cung cấp sẵn `sum`, `average`, `summaryStatistics` cùng `toArray` trả mảng primitive.

Các phép chuyển đổi nên được chọn theo **ý nghĩa và hợp đồng kiểu**: `Stream<T>.mapToInt` khi trích giá trị số; `IntStream.mapToObj` khi xây đối tượng; `boxed` khi phải dùng API generic; `asLongStream` hoặc `mapToLong` để mở rộng kiểu trước những phép tính có thể vượt `int`. Tuy nhiên, chuyển `long` sang `double` có thể mất chính xác, `sum` có thể tràn số, `OptionalDouble.empty()` không phải trung bình bằng 0 và primitive stream không biểu diễn phần tử `null`.

Trong thiết kế bằng hàm, hãy dùng primitive stream để diễn đạt pipeline số học rõ ràng, giữ các hàm biến đổi thuần khi có thể, quản lý hiệu ứng ngoài pipeline và đánh giá lười đúng cách. **Chọn dạng Stream để làm rõ dữ liệu và bảo toàn tính đúng trước, tối ưu hiệu năng bằng đo lường sau** — không phải mọi lần boxing đều sai, cũng không phải mọi phép tính số nên ép về primitive.
