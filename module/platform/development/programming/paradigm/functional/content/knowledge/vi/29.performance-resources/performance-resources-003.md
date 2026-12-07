# Lambda, boxing, đối tượng tạm và áp lực cấp phát bộ nhớ

Trong lập trình hàm với Java, những chuỗi `stream().map(...).filter(...).collect(...)` thường khiến mã ngắn và dễ suy luận. Nhưng nếu pipeline xử lý hàng triệu phần tử, đặc biệt trên đường nóng (*hot path*), câu hỏi quan trọng không chỉ là **“mã có đúng và thuần không?”** mà còn là **“có bao nhiêu công việc và đối tượng được tạo, sống bao lâu, có thể được JVM tối ưu đi không?”**.

Hãy nhìn hai cách tính tổng bình phương:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

int boxed = numbers.stream()
    .map(n -> n * n)
    .reduce(0, Integer::sum);

int primitive = numbers.stream()
    .mapToInt(n -> n * n)
    .sum();

System.out.println(boxed);     // 30
System.out.println(primitive); // 30
```

Chúng có kết quả giống nhau trên dữ liệu nhỏ, nhưng **kiểu trung gian** khác: `Stream<Integer>.map` trả phần tử wrapper `Integer`, còn `mapToInt` chuyển sang `IntStream` và các phép tính số học tiếp theo dùng primitive `int`. Khác biệt ấy có thể tạo thêm công việc boxing/unboxing và cấp phát ở cách thứ nhất, dù số object thực tế sau tối ưu của JVM không được quyết định chỉ bằng cú pháp nguồn.

Bài học thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu đánh đổi giữa **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và lazy evaluation** với khả năng xử lý của JVM, tránh tối ưu dựa trên trực giác sai. Các khái niệm Functor/Monad xuất hiện qua `map` và `flatMap`, nhưng điều ta cần đo là **toàn pipeline**, chứ không chỉ một phương thức riêng lẻ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **lambda expression**, **functional interface**, **lambda object** và **thời điểm thực thi callback**.
2. Phân tích ảnh hưởng của **capturing** và **non-capturing lambda** đến khả năng giữ tham chiếu và chi phí thực thi.
3. Giải thích **boxing/unboxing**, tính đặc thù của `Stream<Integer>` so với `IntStream`, cùng giới hạn của wrapper cache.
4. Nhận diện nguồn tạo đối tượng tạm: boxing, mapping object, `flatMap`, `Optional`, immutable copy, collection và chuỗi.
5. Phân biệt **allocation rate**, **retained heap**, **GC pressure**, **latency** và **throughput**.
6. Hiểu vì sao JIT, inlining, escape analysis và scalar replacement làm kết quả khác nhau giữa môi trường chạy.
7. Biết khi nào lazy pipeline giúp tránh cấp phát trung gian và khi nào terminal operation buộc materialize dữ liệu.
8. Dùng primitive stream và collector đúng cách, không phá độ chính xác hoặc tính thuần để tối ưu.
9. Thiết kế phép đo với JMH/JFR hoặc profiler dựa trên workload đại diện, hạn chế benchmark sai.
10. Lựa chọn giữa Stream, vòng lặp, immutable data structure và API tích lũy mutable cục bộ dựa trên chứng cứ.

## 2. Bốn loại chi phí không nên đánh đồng

Khi nhận xét “pipeline này tốn bộ nhớ”, cần hỏi **tốn theo nghĩa nào**:

| Khía cạnh | Ý nghĩa | Thường quan sát bằng |
| --- | --- | --- |
| CPU time | Thời gian chạy phép tính và overhead callback/pipeline | JMH throughput/average time, CPU profiler |
| Allocation rate | Bao nhiêu byte được cấp phát theo thời gian hoặc mỗi operation | JMH GC profiler, JFR allocation events |
| Retained heap | Bao nhiêu object còn được giữ sống tại một thời điểm | Heap profiling, retained size, heap dump |
| GC pressure | Công việc thu gom từ vòng đời và tỷ lệ object | GC logs, JFR, allocation/GC metrics |

Hai chương trình có cùng **retained heap** có thể khác xa **allocation rate**: chương trình thứ nhất tạo rất nhiều object ngắn sống rồi bỏ đi; chương trình thứ hai dùng ít object nhưng giữ chúng lâu.

Tương tự, **ít allocation hơn không bảo đảm độ trễ thấp hơn** nếu mã phải xử lý nhiều nhánh, cache miss, I/O hoặc đồng bộ. Muốn tối ưu, trước hết xác định chỉ số ảnh hưởng mục tiêu thực tế: p95/p99 latency, throughput, số request/giây, mức sử dụng CPU, bộ nhớ hay GC pause.

### Chi phí theo vòng đời

```text
Tạo đối tượng -> Sử dụng -> Còn sống hay trở thành rác?
       |              |                  |
       v              v                  v
   Allocation       CPU work        Retention / GC
```

Đối tượng tạm có vòng đời rất ngắn thường được JVM quản lý khá hiệu quả, nên **không phải mọi allocation đều là bug**. Nhưng lượng cấp phát quá lớn trên đường xử lý thường xuyên vẫn có thể làm tăng áp lực thu gom và ảnh hưởng thời gian phản hồi.

## 3. Lambda expression không nhất thiết cấp phát một object mới mỗi lần

Trong Java, lambda là biểu thức tạo ra giá trị của một **functional interface** theo ngữ cảnh (*target typing*):

```java
import java.util.function.IntUnaryOperator;
import java.util.function.Function;

IntUnaryOperator doubleIt = n -> n * 2;
Function<String, Integer> length = text -> text.length();

System.out.println(doubleIt.applyAsInt(4)); // 8
System.out.println(length.apply("java"));   // 4
```

Lambda không phải một chuỗi mã “tự chạy” ngay khi được khai báo; nó cung cấp hành vi có thể được gọi thông qua phương thức trừu tượng duy nhất (SAM) của interface.

### Tạo callback khác với gọi callback

```java
import java.util.function.IntSupplier;

IntSupplier work = () -> {
    System.out.println("Callback đang chạy");
    return 42;
};

// Đến đây thân lambda chưa chạy.
int value = work.getAsInt(); // Lúc này in và trả 42.
```

Đừng nhầm **thời điểm đánh giá biểu thức lambda** với **thời điểm chạy thân lambda**. Điều này cũng quan trọng khi phân tích latency và allocation: xây callback và thực thi callback là hai giai đoạn khác nhau.

### JVM xử lý lambda như thế nào?

Ở mức ngôn ngữ, Java không hứa mỗi lần đánh giá một lambda expression phải tạo một instance mới. Runtime thường dùng cơ chế liên quan đến `invokedynamic` và các chiến lược của JVM để liên kết một functional interface instance với implementation của lambda.

Vì vậy:

- **Không đúng** khi khẳng định “cứ gọi lambda là tạo một object”.
- **Không đúng** khi khẳng định “lambda luôn là singleton và không cấp phát”.
- **Không nên** suy luận chi phí từ `System.identityHashCode` hay kiểm tra `==` giữa hai lambda.
- JIT có thể inlining callback và loại bỏ một số allocation nếu điều kiện tối ưu cho phép.

Đây là lý do một phép benchmark phải đo **hành vi thực tế trên JVM mục tiêu**, không chỉ đếm số lần xuất hiện của cú pháp `->`.

## 4. Non-capturing lambda: không giữ dữ liệu từ scope ngoài

**Non-capturing lambda** không sử dụng biến cục bộ hoặc `this` từ môi trường bên ngoài:

```java
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = n -> n * n;
```

Một method reference không capture instance ngoài cũng tương tự về mặt dữ liệu được giữ:

```java
import java.util.function.ToIntFunction;

ToIntFunction<String> stringLength = String::length;
```

Với trường hợp non-capturing, runtime thường có cơ hội **tái sử dụng functional object** và JIT có thể tối ưu tốt. Tuy nhiên, việc dùng chung instance, danh tính object hay số byte cấp phát không phải một yêu cầu để chương trình Java hoạt động đúng.

### Không lấy identity làm điều kiện đúng sai

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator operator() {
    return n -> n + 1;
}
```

Không nên viết test kiểu:

```java
// Không phải hợp đồng của lambda:
// assertSame(operator(), operator());
```

Một implementation có thể tái sử dụng object hoặc tạo object khác mà **kết quả phép tính vẫn đúng**.

### Tính thuần không đồng nghĩa non-capturing

Một lambda non-capturing có thể gọi I/O:

```java
Runnable action = () -> System.out.println("side effect");
```

Nó không giữ local state bên ngoài, nhưng vẫn có hiệu ứng khi chạy. Ngược lại, một lambda capture một **giá trị bất biến** có thể vẫn là hàm thuần nếu mọi đầu vào ảnh hưởng đến kết quả đã được xác định rõ.

## 5. Capturing lambda: giữ thông tin của môi trường

Một capturing lambda dùng giá trị trong scope ngoài:

```java
import java.util.function.IntUnaryOperator;

int multiplier = 3;

IntUnaryOperator scale = n -> n * multiplier;
System.out.println(scale.applyAsInt(4)); // 12
```

Trong Java, biến cục bộ được capture phải **final hoặc effectively final**. Điều này ngăn gán lại biến cục bộ sau khi capture, nhưng **không bảo đảm mọi object được capture là bất biến**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> names = new ArrayList<>();
names.add("A");

Supplier<Integer> count = () -> names.size();

names.add("B");
System.out.println(count.get()); // 2
```

Biến `names` không được gán lại, nhưng **trạng thái bên trong `ArrayList` vẫn thay đổi**. Nếu có nhiều thread cùng sửa list mà không đồng bộ, callback còn có thể gây race.

### Capture có thể giữ object lâu hơn dự kiến

```java
import java.util.function.Supplier;

final class LargeContext {
    final byte[] buffer = new byte[10_000_000];
    String describe() { return "context"; }
}

LargeContext context = new LargeContext();

Supplier<String> supplier = () -> context.describe();
```

Nếu `supplier` được lưu trong listener registry, cache hoặc queue lâu sống, nó có thể **giữ `context` còn reachable** dù nơi tạo callback đã hoàn thành. Retained heap có thể tăng dù callback hiếm khi được gọi.

**Vấn đề ở đây không nhất thiết là số lambda object**, mà là **đồ thị object bị giữ sống qua tham chiếu capture**.

### Cách giảm thời gian sống của tham chiếu

- Chỉ capture những giá trị thực sự cần (ví dụ ID thay vì cả aggregate lớn).
- Hủy đăng ký listener và giải phóng callback khi hết lifecycle.
- Tránh đưa `this` có quá nhiều dependency vào callback tồn tại lâu.
- Không vội thay object bằng static mutable state để “khỏi capture”: đổi chỗ lưu state không biến lỗi biến mất.

## 6. Bound và unbound method references

Hai cú pháp gần nhau nhưng cơ chế capture có thể khác:

```java
import java.util.function.Function;
import java.util.function.Supplier;

String prefix = "Hello";

Supplier<String> bound = prefix::toUpperCase;
Function<String, String> unbound = String::toUpperCase;

System.out.println(bound.get());        // HELLO
System.out.println(unbound.apply("hi")); // HI
```

`prefix::toUpperCase` gắn với **đối tượng receiver cụ thể** ở thời điểm tạo method reference, nên phải giữ khả năng gọi receiver ấy. `String::toUpperCase` nhận receiver làm tham số khi gọi, nên không cần capture một instance bên ngoài.

Không phải method reference lúc nào nhanh hơn lambda tương đương. Cả hai thường được compiler/JVM tối ưu tốt; khác biệt có thể đến từ kiểu capture, đường gọi và mức inlining, không phải chỉ do có dấu `::` hay `->`.

### Capturing receiver mutable

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> words = new ArrayList<>();
Supplier<Integer> size = words::size;

words.add("x");
System.out.println(size.get()); // 1
```

Bound reference ở đây luôn quan sát **cùng list mutable**. Đừng hiểu method reference là snapshot dữ liệu.

## 7. Boxing và unboxing: khi primitive đi qua generic

Java generic dùng kiểu tham chiếu, vì vậy không thể khai báo `Stream<int>` hoặc `List<int>`. Ta có:

```java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

List<Integer> values = List.of(1, 2, 3);
Stream<Integer> boxedStream = values.stream();
IntStream primitiveStream = IntStream.of(1, 2, 3);
```

- `Integer` là wrapper của `int`.
- **Autoboxing** chuyển `int` sang `Integer` khi ngữ cảnh cần wrapper.
- **Unboxing** lấy giá trị `int` từ `Integer`.
- `IntStream` cung cấp API chuyên biệt cho số nguyên thủy.

```java
int primitive = 42;
Integer boxed = primitive; // Boxing.
int back = boxed;          // Unboxing.
```

### Wrapper cache không phải lý do dùng `==`

```java
Integer a = 100;
Integer b = 100;

System.out.println(a.equals(b)); // true
```

Runtime có thể tái sử dụng một số wrapper đã boxing, đặc biệt trong khoảng giá trị nhỏ được đặc tả. **Không nên kiểm tra equality bằng `a == b`** vì đó là so sánh tham chiếu. Các giá trị lớn hơn có thể tạo instance khác nhau.

```java
Integer x = 1000;
Integer y = 1000;

System.out.println(x.equals(y)); // true
// Không nên lấy x == y làm hợp đồng giá trị.
```

### Unboxing null

```java
Integer number = null;

// Khi thực thi có thể ném NullPointerException:
// int raw = number;
```

Khi biến `Stream<Integer>` sang `IntStream`, phải có chính sách với `null` nếu nguồn có thể chứa null. Đừng chuyển null thành 0 âm thầm nếu `0` là dữ liệu có nghĩa khác với “thiếu”.

## 8. Boxing theo từng phần tử trong một pipeline

Ví dụ hai cách tính tổng bình phương:

```java
import java.util.List;

List<Integer> xs = List.of(1, 2, 3, 4);

int viaWrappers = xs.stream()
    .map(n -> n * n)
    .reduce(0, Integer::sum);

int viaPrimitives = xs.stream()
    .mapToInt(n -> n * n)
    .sum();

System.out.println(viaWrappers);  // 30
System.out.println(viaPrimitives); // 30
```

Phân tích kiểu:

```text
Cách A:
Stream<Integer>
  --map(Integer -> Integer)--> Stream<Integer>
  --reduce(Integer, ...)----> Integer

Cách B:
Stream<Integer>
  --mapToInt(Integer -> int)--> IntStream
  --sum()-------------------> int
```

Cách A có thể cần unbox để nhân, sau đó box kết quả để phù hợp `Stream<Integer>`, và thao tác reduce trên wrapper. Cách B unbox đầu vào rồi giữ các bước tiếp theo trên primitive stream.

**Điều quan trọng:** `xs` đã là `List<Integer>` nên các phần tử nguồn **đã được biểu diễn bằng wrapper**. `mapToInt` không làm chúng biến mất khỏi list; nó chỉ giúp những bước tính số học **sau chuyển đổi** tránh nhiều boxing trung gian.

### Cắt đường boxed càng sớm càng hợp lý

```java
long total = xs.stream()
    .mapToLong(Integer::longValue)
    .map(n -> n * n)
    .sum();
```

Ở đây tính trong `long` từ đầu, tránh tràn `int` khi bình phương các giá trị lớn (dù tổng `long` vẫn có giới hạn). Chuyển đổi kiểu trước phép nhân là điều kiện về **tính đúng**, không chỉ hiệu năng.

## 9. Primitive stream và functional interface chuyên biệt

Java cung cấp ba stream nguyên thủy:

| Stream | Giá trị | Phép toán |
| --- | --- | --- |
| `IntStream` | `int` | `map`, `sum`, `average`, `mapToObj` |
| `LongStream` | `long` | `map`, `sum`, `asDoubleStream` |
| `DoubleStream` | `double` | `map`, `sum`, `average` |

Và các functional interface chuyên biệt:

| Interface | Phương thức SAM | Tránh wrapper ở chữ ký |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T)` | Không nhất thiết |
| `IntUnaryOperator` | `int applyAsInt(int)` | Có |
| `ToIntFunction<T>` | `int applyAsInt(T)` | Đầu ra int |
| `IntPredicate` | `boolean test(int)` | Đầu vào int |
| `IntConsumer` | `void accept(int)` | Đầu vào int |
| `IntFunction<R>` | `R apply(int)` | Đầu vào int |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Đầu vào/đầu ra long |

```java
import java.util.function.IntUnaryOperator;
import java.util.stream.IntStream;

IntUnaryOperator square = n -> n * n;

int[] result = IntStream.rangeClosed(1, 4)
    .map(square)
    .toArray();

// [1, 4, 9, 16]
```

Một pipeline primitive có thể giảm boxing theo phần tử. Nhưng nó **không loại bỏ mọi allocation**: pipeline có thể cần state, object kết quả, hoặc các cấu trúc khác.

### Kết quả object vẫn cần object

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = IntStream.rangeClosed(1, 3)
    .mapToObj(n -> "item-" + n)
    .collect(Collectors.toList());
```

Ở đây đầu ra là chuỗi và list, nên việc tạo `String`/collection là có chủ đích. Không có lý do ép mọi thứ về primitive nếu mục tiêu thật sự là đối tượng miền.

## 10. Không nên boxing rồi unboxing không cần thiết

Pipeline sau biến primitive sang wrapper rồi lại trở về primitive:

```java
import java.util.stream.IntStream;

long count = IntStream.range(0, 1000)
    .boxed()
    .mapToInt(Integer::intValue)
    .filter(n -> (n & 1) == 0)
    .count();

System.out.println(count); // 500
```

Nếu không có bước nào cần wrapper, viết:

```java
long count = IntStream.range(0, 1000)
    .filter(n -> (n & 1) == 0)
    .count();
```

Cách sau ngắn, thể hiện đúng miền primitive và không yêu cầu hai phép chuyển kiểu trung gian. Trong benchmark thực tế, JVM có thể tối ưu một phần boxing trong phiên bản đầu; nhưng tối ưu source này cũng **đơn giản hóa ý nghĩa**, không chỉ nhắm hiệu năng.

### Primitive API không chứa null

Nếu dữ liệu nguồn là `Stream<Integer>` có thể chứa null:

```java
import java.util.Arrays;
import java.util.Objects;

int total = Arrays.asList(1, null, 3).stream()
    .filter(Objects::nonNull)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 4
```

Việc bỏ null phải đúng hợp đồng. Nếu null nghĩa là dữ liệu lỗi, hãy validate và báo lỗi thay vì để pipeline “tối ưu” làm mất bản ghi.

## 11. Từ dữ liệu primitive gốc đến kết quả

Khi nguồn vốn là mảng `int[]`, không cần tạo wrapper cho từng giá trị:

```java
import java.util.Arrays;

int[] raw = {1, 2, 3, 4};

long sumOfSquares = Arrays.stream(raw)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(sumOfSquares); // 30
```

So với việc chuyển `int[]` thành `Integer[]` hoặc `List<Integer>` trước khi tính, `Arrays.stream(raw)` giữ biểu diễn primitive từ đầu pipeline.

### Những bẫy tạo Stream từ mảng

```java
int[] raw = {1, 2, 3};

long oneArray = java.util.stream.Stream.of(raw).count();
long threeInts = java.util.Arrays.stream(raw).count();

System.out.println(oneArray);  // 1
System.out.println(threeInts); // 3
```

`Stream.of(raw)` tạo `Stream<int[]>` với một phần tử là cả mảng; `Arrays.stream(raw)` tạo `IntStream` gồm từng số.

### Khi cần list wrapper

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> values = IntStream.range(0, 5)
    .boxed()
    .collect(Collectors.toList());
```

`List<Integer>` yêu cầu phần tử là wrapper; việc boxing ở **ranh giới đầu ra** này là hợp lý. Đừng cố tránh allocation bằng cách thay đổi API miền nếu caller thực sự cần collection đối tượng.

## 12. Optional và object tạm

`Optional<T>` biểu diễn có/không có giá trị và hỗ trợ `map`/`flatMap`:

```java
import java.util.Optional;

Optional<String> name = Optional.of(" An ");

String label = name
    .map(String::trim)
    .map(String::toUpperCase)
    .orElse("UNKNOWN");

System.out.println(label); // AN
```

Có thể nảy sinh `Optional` trung gian và object kết quả, nhưng JIT có thể loại bỏ một số allocation nếu chúng không cần escape. Không nên khẳng định mọi lần `map` tạo một heap object mới **còn tồn tại sau tối ưu**.

### Optional nguyên thủy

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble average = IntStream.of(10, 20, 30)
    .average();

System.out.println(average.orElse(0.0)); // 20.0
```

`OptionalInt`, `OptionalLong`, `OptionalDouble` dùng API chuyên biệt tránh wrapper `Integer`, `Long`, `Double` ở vị trí giá trị bên trong. Nhưng chúng vẫn là các kiểu object Optional chuyên biệt ở cấp API; không có bảo đảm “zero allocation” trong mọi ngữ cảnh.

### `Optional.stream()` và làm phẳng

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<Integer>> readings = List.of(
    Optional.of(1),
    Optional.empty(),
    Optional.of(3)
);

int sum = readings.stream()
    .flatMap(Optional::stream)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sum); // 4
```

`Optional.stream()` (Java 9+) rất rõ nghĩa: 0 hoặc 1 phần tử. Tuy nhiên, nó có thể làm nảy sinh các stream con; khi hiệu năng là trọng tâm và workload lớn, `mapMulti` (Java 16+) là một phương án cân nhắc, **không phải luật bắt buộc đổi API**.

## 13. `flatMap` và đối tượng Stream con

`Stream.flatMap` nhận một mapper trả một Stream cho từng phần tử:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = List.of("A", "B", "C");

List<String> combined = labels.stream()
    .flatMap(label -> IntStream.range(0, 2)
        .mapToObj(n -> label + n))
    .collect(Collectors.toList());

System.out.println(combined); // [A0, A1, B0, B1, C0, C1]
```

Về mặt khái niệm, callback tạo một **Stream con** cho mỗi nhãn rồi `flatMap` nối kết quả. Nếu số nhãn rất lớn và mỗi nhãn sinh ít phần tử, cấu trúc nhiều Stream con có thể tăng overhead; JVM vẫn có thể tối ưu một phần nên cần đo.

### `mapMulti` từ Java 16

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> combined = List.of("A", "B", "C")
    .<String>mapMulti((label, downstream) -> {
        downstream.accept(label + 0);
        downstream.accept(label + 1);
    })
    .collect(Collectors.toList());

System.out.println(combined); // [A0, A1, B0, B1, C0, C1]
```

`mapMulti` cho phép phát 0 đến nhiều phần tử qua một `Consumer`, không cần tạo Stream con tường minh trong mapper. Nó có thể giúp giảm allocation trên một số workload, nhưng không loại bỏ việc tạo **chuỗi đầu ra** hay **collection đích**.

### `flatMap` vẫn có lý do tồn tại

Nếu dữ liệu đã là các Stream con, mỗi nhánh có pipeline phức tạp hoặc cần quản lý đóng Stream con theo hợp đồng, `flatMap` thường dễ đọc hơn. Tối ưu bằng `mapMulti` chỉ có ích nếu cân nhắc được **độ rõ nghĩa, phiên bản Java và số đo thực tế**.

## 14. Lazy evaluation không có nghĩa tự động zero allocation

Một Stream pipeline có các **intermediate operations** lười:

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.range(0, 100)
    .map(n -> n * 2)
    .filter(n -> n % 3 == 0);

// Chưa duyệt phần tử vì chưa có terminal operation.
long count = prepared.count();
```

Thao tác `map` và `filter` không tạo sẵn một List kết quả trung gian cho từng bước. Khi terminal operation chạy, phần tử thường đi qua các bước theo nhu cầu thay vì dựng một mảng kết quả sau mỗi `map`.

Nhưng:

- Việc **xây pipeline** có thể tạo object mô tả stages/sinks.
- Callback có thể tạo **đối tượng tạm cho mỗi phần tử**.
- Terminal operation có thể giữ dữ liệu trong một collector.
- Các phép có trạng thái như `sorted` và `distinct` có thể phải giữ bộ đệm/trạng thái.
- Lazy không có nghĩa Stream có thể được tái sử dụng sau terminal operation.

### Short-circuit làm ít việc hơn

```java
int found = IntStream.range(0, 1_000_000)
    .map(n -> n * 2)
    .filter(n -> n >= 20)
    .findFirst()
    .orElse(-1);

System.out.println(found); // 20
```

Trong pipeline tuần tự này, `findFirst` có thể dừng sau khi tìm giá trị đầu tiên đạt điều kiện, nên không cần xử lý toàn bộ 1 triệu phần tử.

Không dùng `peek` hoặc side effect trong `map` để kỳ vọng mọi phần tử đều được xử lý. Một số terminal operations có thể tối ưu tránh duyệt các giai đoạn không cần thiết; tính thuần khiến kiểu tối ưu ấy không phá kết quả.

## 15. Khi nào terminal operation phải materialize?

`count`, `sum` hoặc `anyMatch` thường có thể chỉ giữ trạng thái tổng hợp nhỏ. Nhưng:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> labels = IntStream.range(0, 100_000)
    .mapToObj(n -> "id-" + n)
    .toList(); // Java 16+.
```

`toList()` tạo một List chứa 100.000 tham chiếu tới các chuỗi đầu ra. Những chuỗi này còn reachable qua List nên **không còn là object tạm dễ thu gom ngay**.

### `Stream.toList` khác `Collectors.toList`

- `Stream.toList()` (Java 16+) trả một List **không hỗ trợ sửa cấu trúc**.
- `Collectors.toList()` không cam kết kiểu triển khai, tính mutable hoặc thread-safety của List kết quả theo hợp đồng API.
- Cả hai đều cần lưu các phần tử đầu ra ở một dạng collection nào đó; không có lời hứa cấp phát bằng 0.

Nếu chỉ cần count, đừng materialize toàn bộ List rồi lấy `size()`:

```java
long count = IntStream.range(0, 100_000)
    .count();

System.out.println(count); // 100000
```

Nhưng nếu caller cần truy cập lại 100.000 phần tử, việc materialize chúng có thể **là chi phí cần thiết**, không phải lỗi.

## 16. Đối tượng tạm trong chuỗi ký tự

Một pipeline tạo nhiều chuỗi thường cấp phát nhiều object hơn pipeline chỉ cộng số:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> ids = List.of(1, 2, 3);

List<String> labels = ids.stream()
    .map(id -> "user-" + id)
    .collect(Collectors.toList());
```

Các chuỗi `"user-1"` v.v. là **đầu ra nghiệp vụ** được giữ trong List. Đừng gắn nhãn tất cả chúng là “rác tạm”; chỉ khi các object được tạo rồi bỏ ngay mà không đóng góp cho kết quả mới có nguy cơ allocation dư thừa.

### Ghép nhiều chuỗi: tránh reduce không phù hợp

```java
import java.util.List;
import java.util.stream.Collectors;

String joined = List.of("A", "B", "C").stream()
    .collect(Collectors.joining(","));

System.out.println(joined); // A,B,C
```

`Collectors.joining` dùng cơ chế tích lũy phù hợp với mục tiêu nối chuỗi, thay vì bắt người viết lặp lại việc tạo những chuỗi trung gian bằng `reduce("", (a,b) -> a + b)` trên tập lớn.

Cách `reduce` nối chuỗi có thể cấp phát nhiều kết quả trung gian và sao chép ký tự theo những bước lặp; không khẳng định mức độ chính xác chi phí nếu chưa đo. Với dữ liệu nhiều phần tử, nên ưu tiên collector được thiết kế cho việc nối chuỗi.

## 17. Immutable update có thể tạo allocation nhưng vẫn có lợi

Một cách cập nhật bất biến là tạo object mới:

```java
record OrderLine(String sku, int quantity) {
    OrderLine {
        if (sku == null || sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException();
        }
    }
}

OrderLine before = new OrderLine("BOOK", 2);
OrderLine after = new OrderLine(before.sku(), before.quantity() + 1);

System.out.println(before.quantity()); // 2
System.out.println(after.quantity());  // 3
```

Object mới có thể tăng cấp phát, nhưng giảm rủi ro aliasing, hỗ trợ suy luận theo giá trị và chia sẻ an toàn nếu toàn bộ graph bất biến.

### Copy chỉ điều cần thiết

```java
import java.util.ArrayList;
import java.util.List;

List<OrderLine> original = List.of(
    new OrderLine("A", 1),
    new OrderLine("B", 2)
);

ArrayList<OrderLine> copy = new ArrayList<>(original);
copy.set(0, new OrderLine("A", 3));

List<OrderLine> updated = List.copyOf(copy);
```

Ở đây ta copy **cấu trúc List**, không copy lại phần tử `OrderLine` không thay đổi. Đó là cách dùng tính bất biến để giảm chi phí **sao chép không cần thiết**.

Tuy nhiên, việc copy List dài vẫn là \(O(n)\) với cách dựng danh sách mới này. Nếu ứng dụng cần cập nhật nhiều lần trên danh sách rất lớn, cân nhắc **persistent data structure** có chia sẻ cấu trúc được thiết kế phù hợp, đồng thời đo overhead truy cập và phụ thuộc thư viện.

### `List.copyOf` không deep-copy

Nếu phần tử là object mutable, `List.copyOf` chỉ bảo vệ cấu trúc collection, không ngăn caller khác sửa phần tử. Không đánh đổi tính đúng để giảm allocation bằng cách chia sẻ những bean có setter không kiểm soát.

## 18. JIT, inlining và escape analysis: source code không nói hết chi phí

Nhìn một biểu thức `new` hoặc một lambda trong mã nguồn không đủ để kết luận **một object tương ứng sẽ luôn được cấp phát trên heap khi chạy**.

JVM có thể sử dụng nhiều tối ưu hóa, tùy phiên bản, mức nóng của code và ngữ cảnh:

- **Inlining:** đưa logic của method hoặc lambda vào vị trí gọi, giảm overhead của nhiều bước gọi.
- **Escape analysis:** phân tích xem một object có thoát khỏi phạm vi mà trình biên dịch có thể tối ưu được không.
- **Scalar replacement:** thay việc lưu một object trung gian bằng các giá trị thành phần nếu có thể chứng minh không cần object đó theo cách quan sát được.
- **Dead-code elimination:** loại bỏ phép tính mà kết quả không thể quan sát.
- **Specialization theo profiling:** tối ưu một đường gọi thường gặp rồi có thể deoptimize nếu giả định không còn đúng.

Ví dụ:

```java
record Pair(int a, int b) {}

static int calculate(int value) {
    Pair temporary = new Pair(value, value + 1);
    return temporary.a() + temporary.b();
}
```

`Pair` trong phương thức trên không được trả ra hoặc lưu vào cấu trúc tồn tại lâu. Một JIT có thể tối ưu để không cần cấp phát `Pair` thực trên heap, nhưng **không có hợp đồng ngôn ngữ buộc mọi JVM phải làm như vậy**.

### Escape trong callback

```java
import java.util.ArrayList;
import java.util.List;

static List<Pair> createAll(int n) {
    List<Pair> result = new ArrayList<>();
    for (int i = 0; i < n; i++) {
        result.add(new Pair(i, i + 1));
    }
    return result;
}
```

Các `Pair` được trả về qua List, nên chúng phải được biểu diễn bằng những giá trị quan sát được sau phương thức. Cơ hội loại bỏ từng object như ví dụ trước nhỏ hơn; **không nên dự đoán số allocation chính xác** mà không đo.

### Inlining quan trọng với Stream

Các bước `map`, `filter` và các functional interface tạo nhiều lớp gọi ở mã nguồn. Với JIT nóng, các bước ấy có thể được inline và tối ưu khá mạnh. Nhưng callback nhiều nhánh, đường gọi polymorphic, kích thước method hoặc thư viện thiếu thông tin profiling có thể hạn chế tối ưu.

Đó là một lý do **microbenchmark trước warm-up** có thể đưa ra kết luận sai.

## 19. GC pressure: nhiều object ngắn sống khác với memory leak

Khi liên tục tạo object tạm, nhiều object có thể trở thành rác rất nhanh. Các GC thế hệ hiện đại của JVM thường được tối ưu cho nhiều object sống ngắn, nhưng **chi phí tổng thể** vẫn phụ thuộc tốc độ cấp phát, số object còn sống và đặc điểm workload.

```text
Request 1:  objects -> reachable -> unused
Request 2:  objects -> reachable -> unused
Request 3:  objects -> reachable -> unused
                         |
                         v
                 GC cần quản lý vùng nhớ
```

Một pipeline có thể tạo nhiều object tạm, nhưng nếu chúng không được giữ lâu, heap sử dụng tại một thời điểm không quá lớn. Ngược lại, một lambda capture một object 100 MB được giữ trong listener registry có thể làm retained heap cao dù gần như không tạo rác mới.

### Các chỉ số cần xem cùng nhau

- **Bytes/op:** cấp phát trung bình cho mỗi hoạt động benchmark.
- **Allocations/second hoặc MB/s:** áp lực theo đơn vị thời gian.
- **Live set/retained size:** bộ nhớ đang được giữ bởi các tham chiếu.
- **GC count và pause:** số lần/độ dài thu gom, theo cấu hình JVM.
- **Latency percentiles:** p95/p99 của request thực.
- **Throughput:** số hoạt động xử lý được trong một khoảng thời gian.

Đừng tối ưu chỉ để biểu đồ GC “ít hơn” khi latency và throughput không cải thiện, hoặc đổi một allocation rẻ thành cơ chế pool/locking đắt và phức tạp.

### Không dùng `System.gc()` để so sánh hai pipeline

`System.gc()` là một **yêu cầu gợi ý** tới JVM, không phải phép đo allocation chính xác. Nó có thể làm benchmark méo mó và không bảo đảm mọi object được thu gom ngay. Hãy dùng công cụ profiling phù hợp.

## 20. Retained memory do callback được lưu lâu

Tình huống khác với boxing là **giữ tham chiếu ngoài dự kiến**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

final class Context {
    final byte[] payload = new byte[8_000_000];
    String currentLabel() { return "READY"; }
}

List<Supplier<String>> callbacks = new ArrayList<>();
Context context = new Context();

callbacks.add(() -> context.currentLabel());
```

Nếu `callbacks` tồn tại suốt vòng đời ứng dụng, `context` có thể còn reachable qua capturing lambda. Đây là **retention**, không nhất thiết là allocation mỗi lần gọi callback.

### Giảm retention có chủ đích

Nếu callback chỉ cần một nhãn bất biến, ta có thể snapshot nhãn:

```java
String labelSnapshot = context.currentLabel();

callbacks.add(() -> labelSnapshot);
```

Trong trường hợp này, callback giữ `String` thay vì `Context` có payload lớn. Nhưng **ngữ nghĩa đã thay đổi**: nhãn sẽ không cập nhật nếu context đổi. Chỉ áp dụng khi yêu cầu là **giữ giá trị tại thời điểm đăng ký**, không phải lấy giá trị mới nhất mỗi lần gọi.

Nếu cần dữ liệu động, giữ context có thể là lựa chọn đúng; khi đó phải quản lý **lifecycle của subscription/listener**, hủy đăng ký đúng lúc và cân nhắc cách chia sẻ state an toàn.

### Không dùng weak reference bừa bãi

`WeakReference` có thể giải quyết một số trường hợp retention, nhưng nó không thay thế API lifecycle. Dữ liệu có thể bị thu gom tại thời điểm không đoán trước; nếu callback bắt buộc phải hoạt động cho tới khi hủy, dùng weak reference có thể phá hợp đồng.

## 21. Stream so với vòng lặp: chọn theo workload

Cùng một phép tính có thể diễn đạt bằng primitive loop hoặc Stream:

```java
static long sumSquaresLoop(int[] values) {
    long sum = 0;
    for (int n : values) {
        sum += (long) n * n;
    }
    return sum;
}
```

```java
static long sumSquaresStream(int[] values) {
    return java.util.Arrays.stream(values)
        .mapToLong(n -> (long) n * n)
        .sum();
}
```

**Điều giống nhau:** cùng input, cùng quy tắc nhân nâng lên `long` trước khi tính, cùng loại đầu ra.

**Điều khác nhau:** cách biểu đạt vòng lặp và pipeline, overhead thư viện, khả năng JIT inline, cách triển khai và mã được thực thi thực tế.

Không có định luật “vòng lặp luôn nhanh hơn Stream” hay “Stream được JIT tối ưu nên luôn ngang vòng lặp”. Kết quả phụ thuộc:

- Kích thước mảng.
- Kiểu dữ liệu.
- Công việc của callback.
- Dạng pipeline (stateless/stateful).
- Phiên bản JVM, compiler flags, GC và phần cứng.
- Dữ liệu có nằm trong cache CPU không.
- Liệu chi phí tính toán hay I/O mới là nút thắt.

### Đánh đổi về khả năng đọc

Một pipeline rõ ràng:

```java
long total = java.util.Arrays.stream(values)
    .filter(n -> n > 0)
    .mapToLong(n -> (long) n * n)
    .sum();
```

có thể dễ kiểm tra hơn một vòng lặp nhiều biến điều kiện phức tạp. Nếu workload nhỏ hoặc không nằm trên hot path, đừng đánh đổi tính dễ bảo trì chỉ để giảm một allocation chưa được đo.

## 22. Lambda được tạo trong vòng lặp

Xét một danh sách callback, mỗi callback giữ một giá trị:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

List<IntSupplier> suppliers = new ArrayList<>();

for (int i = 0; i < 3; i++) {
    final int captured = i;
    suppliers.add(() -> captured * 2);
}

System.out.println(suppliers.get(0).getAsInt()); // 0
System.out.println(suppliers.get(2).getAsInt()); // 4
```

Mỗi callback cần nhớ một `captured` khác nhau. JVM có thể dùng một cơ chế biểu diễn/khởi tạo riêng cho các giá trị capture này; không nên giả định **mọi callback là một singleton**.

### Vì sao không capture trực tiếp `i`?

Biến `i` của vòng `for` được thay đổi ở mỗi lượt, nên không phải effectively final. Java sẽ không cho lambda capture trực tiếp `i` trong ví dụ kiểu:

```java
// Không biên dịch:
// for (int i = 0; i < 3; i++) {
//     suppliers.add(() -> i * 2);
// }
```

Việc tạo biến `final int captured = i` là cách thể hiện rõ giá trị của lượt hiện tại.

### Callback có được lưu không?

Nếu callback chỉ được tạo rồi gọi ngay, nó có thể ít tạo áp lực retained heap hơn một danh sách callback lưu hàng triệu instance khác nhau. Nếu ứng dụng cần lưu callback, hãy kiểm tra **có thực sự cần object chức năng cho từng phần tử** không, hay nên lưu **dữ liệu** rồi áp dụng một hàm chung lúc xử lý.

Đổi một triệu `Supplier<Integer>` thành một mảng số + một toán tử chung có thể giảm overhead, nhưng chỉ hợp lý nếu bảo toàn đúng nhu cầu hoãn tính và hiệu ứng khi gọi.

## 23. Mutable accumulator bên trong Collector không mâu thuẫn thiết kế hàm

Lập trình hàm trong Java không đồng nghĩa **cấm mọi mutation**. Nhiều collector dùng bộ tích lũy mutable cục bộ để hạn chế tạo object trung gian:

```java
import java.util.List;
import java.util.stream.Collectors;

String output = List.of("A", "B", "C").stream()
    .collect(Collectors.joining(","));

System.out.println(output); // A,B,C
```

Điều quan trọng là bộ tích lũy mutable được **đóng gói trong quá trình thu thập**, không bị lộ cho các callback khác sửa không kiểm soát.

### Khi tự viết Collector

```java
import java.util.stream.Collector;

final class Totals {
    long count;
    long sum;

    void add(int value) {
        count++;
        sum += value;
    }

    Totals combine(Totals other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}

Collector<Integer, Totals, Totals> collector =
    Collector.of(
        Totals::new,
        Totals::add,
        Totals::combine
    );
```

Dạng này tạo trạng thái tích lũy cho từng phạm vi `collect` và có combiner để ghép khi chạy song song. Nhưng lớp `Totals` trả ra là **mutable**; nếu cần value object bất biến ở ranh giới miền, dùng finisher tạo snapshot có field final/record.

### Đừng dùng identity mutable trong `reduce`

```java
// Không nên:
// stream.parallel().reduce(
//     new StringBuilder(),
//     (sb, text) -> sb.append(text),
//     (left, right) -> left.append(right)
// );
```

`reduce` có các yêu cầu về identity, statelessness và kết hợp khác với `collect`. Dùng accumulator mutable được chia sẻ sai cách có thể tạo race hoặc kết quả không đúng khi song song.

Với dữ liệu cần gom thành List, Map hoặc chuỗi, ưu tiên `collect`/collector có hợp đồng phù hợp thay vì cố tránh vài object bằng phép `reduce` sai luật.

## 24. Phép toán có trạng thái có thể tăng bộ nhớ trung gian

Không phải mọi intermediate operation đều xử lý từng phần tử với bộ nhớ cố định.

### `sorted`

```java
import java.util.List;

List<Integer> sorted = List.of(5, 2, 4, 1, 3).stream()
    .sorted()
    .toList(); // Java 16+.
```

Để đưa phần tử ra theo thứ tự đã sắp xếp, một `sorted` tổng quát thường cần bộ đệm phần tử trong quá trình xử lý. Mức sử dụng bộ nhớ có thể tăng theo kích thước nguồn.

### `distinct`

```java
List<Integer> unique = List.of(1, 2, 2, 3, 1).stream()
    .distinct()
    .toList();
```

Để loại phần tử trùng, triển khai thường cần nhớ những giá trị đã thấy hoặc sử dụng một cấu trúc khác tùy pipeline, thứ tự và kiểu dữ liệu.

### `limit` và nguồn vô hạn

```java
long count = java.util.stream.IntStream.iterate(0, n -> n + 1)
    .limit(100)
    .count();

System.out.println(count); // 100
```

`limit` có thể cắt công việc trên nguồn có khả năng tạo vô hạn; không nên gọi terminal operation buộc duyệt hết trên một Stream vô hạn mà không có điều kiện dừng.

**Nguyên tắc:** Từ khóa “lazy” không bảo đảm mọi operation có không gian \(O(1)\). Phân tích riêng các bước stateful và terminal operation.

## 25. Parallel Stream: thêm luồng không loại bỏ áp lực cấp phát

`parallel()` có thể tăng throughput cho một số phép tính đủ lớn, CPU-bound, có thể chia việc tốt:

```java
long total = java.util.stream.IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(n -> (long) n * n)
    .sum();
```

Nhưng parallel có thể cần:

- Chia công việc qua các partition.
- Nhiều accumulator/sink cục bộ.
- Ghép kết quả trung gian.
- Đồng bộ và phối hợp thread.
- Tăng pressure với cache CPU hoặc bộ nhớ.
- Khó quan sát thứ tự và tác dụng phụ.

Với pipeline rất nhỏ hoặc callback quá nhẹ, overhead chia việc có thể vượt lợi ích.

### Đừng chia sẻ List mutable qua `forEach`

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

// Không an toàn khi chạy song song:
// IntStream.range(0, 100_000).parallel()
//     .forEach(shared::add);
```

Thay vào đó:

```java
int[] values = java.util.stream.IntStream.range(0, 100_000)
    .parallel()
    .toArray();
```

Giá trị trả về được tổng hợp theo hợp đồng Stream API, không cần tự sửa một `ArrayList` dùng chung.

### Associativity và sai số

Tổng `long` có thể tràn; tổng `double` có thể khác ở các bit cuối khi thay thứ tự nhóm phép cộng. Tính đúng và yêu cầu tái lập phải được xét trước khi dùng parallel để “tăng hiệu năng”.

## 26. `orElse` và `orElseGet`: chi phí do đánh giá fallback

`Optional.orElse` nhận **giá trị**, nên biểu thức fallback được Java đánh giá trước khi gọi phương thức, ngay cả khi Optional có giá trị:

```java
import java.util.Optional;

static String loadDefault() {
    System.out.println("Tạo fallback");
    return "DEFAULT";
}

Optional<String> present = Optional.of("OK");

String first = present.orElse(loadDefault()); // In "Tạo fallback".
String second = present.orElseGet(() -> loadDefault());

System.out.println(first);  // OK
System.out.println(second); // OK
```

`orElseGet` nhận một `Supplier` và chỉ gọi nó khi Optional rỗng.

Nếu fallback tạo object đắt hoặc truy cập I/O, chọn sai API có thể làm **công việc không cần thiết**, không chỉ tăng allocation. Nhưng nếu fallback là hằng số `"UNKNOWN"`, `orElse("UNKNOWN")` đơn giản và dễ đọc hơn.

### Phân biệt callback lười với dữ liệu luôn được tính

`Optional.map` thực thi mapper ngay khi Optional có giá trị. Trong khi đó, `Stream.map` thường lười cho đến terminal operation. Sự khác biệt này ảnh hưởng số lần callback chạy và thời điểm công việc được thực hiện.

Không dùng callback có side effect bắt buộc trong pipeline chỉ vì nghĩ nó sẽ chạy một số lần cố định.

## 27. Cache và memoization: giảm tính lại nhưng tăng retention

Memoization là lưu kết quả theo input để không tính lại:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.function.IntUnaryOperator;

final class SquareCache {
    private final Map<Integer, Integer> values = new HashMap<>();

    int square(int n) {
        return values.computeIfAbsent(n, key -> key * key);
    }
}
```

Cách này có thể giảm tính toán lặp, nhưng:

- `HashMap<Integer,Integer>` cần wrapper/entry và retained heap.
- Cache lớn có thể giữ nhiều object lâu sống.
- Triển khai không thread-safe nếu được gọi đồng thời không đồng bộ.
- `key * key` có thể tràn `int` theo quy tắc ngôn ngữ.
- Cần chính sách eviction/TTL nếu miền input lớn.
- Dữ liệu cache có thể stale nếu phép tính phụ thuộc state ngoài.

Với phép bình phương `int` quá rẻ, cache trên có thể **chậm hơn và tốn bộ nhớ hơn** tính trực tiếp. Memoization có ý nghĩa khi phép tính thuần đủ đắt và dữ liệu đầu vào có tần suất lặp cao.

### Dữ liệu bất biến và cache

Khi cache một kết quả bất biến, người gọi khó làm hỏng nội dung cache bằng mutation. Nhưng điều này **không giải quyết** key cardinality, eviction, stale data hoặc race của cache.

## 28. Thiết kế benchmark JMH có thể so sánh

**JMH (Java Microbenchmark Harness)** là công cụ benchmark của hệ sinh thái Java, không nằm trong Java SE và cần thêm dependency/plugin build tương thích. Mẫu dưới đây so sánh ba cách tính **cùng tổng bình phương** trên cùng một mảng `int[]` đã được dựng trước.

```java
package example;

import java.util.Arrays;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class StreamAllocationBenchmark {

    @State(Scope.Thread)
    public static class Input {
        @Param({"1000", "100000"})
        public int size;

        int[] values;

        @Setup(Level.Trial)
        public void setup() {
            values = new int[size];
            for (int i = 0; i < size; i++) {
                values[i] = i % 100;
            }
        }
    }

    @Benchmark
    public long loopPrimitive(Input input) {
        long sum = 0;
        for (int n : input.values) {
            sum += (long) n * n;
        }
        return sum;
    }

    @Benchmark
    public long streamPrimitive(Input input) {
        return Arrays.stream(input.values)
            .mapToLong(n -> (long) n * n)
            .sum();
    }

    @Benchmark
    public long streamWithBoxing(Input input) {
        return Arrays.stream(input.values)
            .boxed()
            .map(n -> n * n)
            .mapToLong(Integer::longValue)
            .sum();
    }
}
```

### Vì sao benchmark này được thiết kế như vậy?

- Ba phương thức cùng nhận **một `int[]`** ở `@State`.
- `@Setup` tách bước tạo dữ liệu khỏi vùng đang đo.
- Giá trị `i % 100` tránh tràn `int` trong `n * n` của pipeline boxing; cả ba tạo **cùng kết quả**.
- Trả `long` giúp JMH quan sát kết quả thay vì một phép tính không dùng đến.
- Có warm-up, measurement và fork để giảm một số sai lệch.
- Hai kích thước input cho phép xem overhead pipeline có tương quan thế nào với số phần tử.

### Những điều benchmark này chưa chứng minh

- Nó không đại diện mọi phép tính số hoặc mọi máy.
- `streamWithBoxing` có thêm hai bước `boxed`/`map`/`mapToLong` so với `streamPrimitive`; số đo là **chi phí của pipeline tổng thể**, không tách riêng chính xác từng byte cho boxing.
- JVM có thể tối ưu loại bỏ nhiều wrapper trung gian.
- Không có phép đo concurrent server latency, I/O, memory retention hoặc tính đúng của số học tiền.
- Nếu muốn kết luận về List nguồn vốn đã boxed, cần một benchmark **riêng** với `List<Integer>` dựng trong setup và cùng phép tính/hợp đồng.

Đừng tuyên bố tốc độ “nhanh hơn X lần” khi chưa thực sự chạy benchmark trong môi trường mục tiêu.

## 29. Đo allocation bằng JMH và quan sát JFR

Ngoài thời gian chạy trung bình, ta cần **bytes allocated per operation**. JMH có GC profiler tích hợp trong hệ sinh thái của nó, thường được gọi qua lựa chọn `-prof gc` khi chạy benchmark.

Các chỉ số như `gc.alloc.rate.norm` (nếu được profiler/JVM hỗ trợ) giúp quan sát lượng cấp phát tương ứng với một benchmark operation. Một **operation** trong ví dụ xử lý **toàn bộ mảng**, không phải chỉ một phần tử.

### Cách đọc số liệu

Giả sử hai benchmark có cùng số phần tử và cùng kết quả:

| Phép đo | Cách hiểu |
| --- | --- |
| Thời gian/op thấp hơn | Benchmark này xử lý workload nhanh hơn trong môi trường đo |
| Bytes/op thấp hơn | Số byte cấp phát đo được cho mỗi operation thấp hơn |
| GC count thấp hơn | Ít lần thu gom trong thử nghiệm, chưa chắc latency tốt hơn |
| Throughput cao hơn | Nhiều phép xử lý hơn trong cùng thời gian |
| p99 latency tốt hơn | Độ trễ đuôi tốt hơn ở workload ứng dụng tương ứng |

**Không được suy từ một chỉ số ra mọi chỉ số khác.** Một cấu trúc giữ object lâu có thể có allocation rate thấp nhưng live heap cao. Một tối ưu dùng cache lớn có thể giúp CPU nhưng làm GC khó hơn theo thời gian.

### Java Flight Recorder (JFR)

JFR giúp quan sát các sự kiện JVM và ứng dụng, bao gồm một số thống kê/điểm lấy mẫu allocation tùy cấu hình và phiên bản. Nó phù hợp để tìm **đường call có allocation lớn** trong hệ thống thực.

Một quy trình:

1. Thu số liệu trên workload đại diện.
2. Xác định request hoặc luồng xử lý tạo nhiều byte.
3. Xem call tree, allocation site và mối quan hệ với GC.
4. Chỉnh một điểm có giả thuyết rõ.
5. Đo lại cùng workload, so cả CPU, throughput và latency.
6. Xác minh chức năng và độ chính xác không đổi.

JFR allocation events có thể dùng **sampling** hoặc những cơ chế ghi sự kiện phụ thuộc cấu hình; đừng coi một mẫu thống kê là đếm chính xác mọi object.

## 30. Những bẫy benchmark thường gặp

### 1. Không warm-up

JIT thường tối ưu mã sau khi chạy đủ nóng. Một lần đo đầu có thể tính cả class loading, verification, JIT compilation và khởi tạo thư viện.

### 2. Kết quả không được dùng

```java
// Cực kỳ dễ bị tối ưu bỏ công việc khi đo thủ công:
for (int i = 0; i < 1_000_000; i++) {
    int ignored = i * i;
}
```

Dùng JMH, trả kết quả hoặc tiêu thụ bằng `Blackhole` theo hợp đồng benchmark.

### 3. Đo cả tạo input ngoài ý định

Nếu benchmark tạo một List 100.000 phần tử ở trong method đang đo, kết quả có thể chủ yếu phản ánh việc tạo input, không phải pipeline. Có thể cần đo cả hai trong một **benchmark end-to-end riêng**, nhưng phải phân biệt rõ mục đích.

### 4. Dữ liệu không tương đương

So sánh một loop trên `int[]` với một Stream trên `List<Integer>` có thể trộn lẫn hiệu ứng của **nguồn dữ liệu khác nhau**, boxing và API. Muốn xem boxing của pipeline, nên cho cùng nguồn và cùng phép tính như mẫu ở phần trước.

### 5. Kết quả không cùng nghĩa

`int` overflow so với `long` đúng, hoặc `double` sai số so với `BigDecimal` chính xác không phải một so sánh công bằng về chức năng nếu nghiệp vụ yêu cầu cùng kết quả.

### 6. Thời gian chạy quá ngắn

Một đoạn thử microsecond bằng `System.nanoTime()` một lần dễ bị nhiễu bởi scheduler, GC và JIT. JMH giúp có phương pháp đo tốt hơn; nó không tự biến benchmark sai giả định thành đúng.

### 7. Chỉ đo trung bình

Ứng dụng server có thể cần p95/p99 request latency, trong khi microbenchmark average time không phản ánh hết queueing, GC pauses hoặc I/O.

### 8. Không kiểm tra độ tái lập

Phải ghi phiên bản JDK, loại GC, số thread, CPU, kích thước input, config benchmark và môi trường. So sánh hai kết quả từ các môi trường khác nhau mà không nêu sự khác biệt rất dễ gây hiểu nhầm.

## 31. Ví dụ nghiệp vụ: tổng giá trị đơn hàng

Giả sử hệ thống có dữ liệu đơn hàng bất biến:

```java
import java.util.List;

record OrderLine(String sku, int quantity, long unitPriceCents) {
    OrderLine {
        if (sku == null || sku.isBlank()
                || quantity < 0 || unitPriceCents < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}
```

Cần tính tổng tiền theo đơn vị cent, không tự đổi thành `double` chỉ vì `DoubleStream` tiện tính.

### Pipeline theo giá trị

```java
import java.util.List;

List<OrderLine> lines = List.of(
    new OrderLine("A", 2, 150L),
    new OrderLine("B", 3, 200L)
);

long total = lines.stream()
    .mapToLong(line ->
        Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        )
    )
    .reduce(0L, Math::addExact);

System.out.println(total); // 900
```

`Math.multiplyExact` và `Math.addExact` thể hiện chính sách **báo lỗi khi tràn `long`**. Khi chạy parallel, cách nhóm phép cộng có thể khác; với những input có tổng thành phần vượt miền `long` ở một số nhóm dù kết quả cuối trong miền, chính sách exception cũng cần xem xét. Nếu yêu cầu phải tính tổng toán học chính xác cho bất kỳ số lượng/giao dịch hợp lệ, một biểu diễn lớn hơn như `BigInteger` có thể phù hợp hơn.

### Không tạo object trung gian để rồi bỏ đi

Ví dụ kém cần thiết:

```java
// Chỉ để rồi cộng, không cần tạo một MoneyLine cho mỗi phần tử:
// lines.stream()
//   .map(line -> new MoneyLine(line.unitPriceCents() * line.quantity()))
//   .mapToLong(MoneyLine::cents)
//   .sum();
```

Nếu `MoneyLine` không bổ sung validation, đơn vị hoặc ngữ nghĩa, đây có thể là công việc trung gian không cần thiết. Nhưng nếu `MoneyLine` bảo vệ **bất biến tiền tệ** hoặc mang currency, việc tạo value object có thể là quyết định đúng; đừng loại bỏ abstraction có ý nghĩa chỉ vì microbenchmark.

### Kết quả cần lưu và kết quả chỉ dùng để tổng hợp

Nếu chỉ cần tổng, `mapToLong(...).sum()` hoặc `reduce` phù hợp. Nếu cần hiển thị từng dòng tiền, tạo các value object có tên và giữ trong List có thể chính là đầu ra cần thiết.

## 32. Đo đúng trước rồi tối ưu từng giả thuyết

Một quy trình tối ưu theo bằng chứng:

1. **Xác định mục tiêu:** latency, throughput, memory footprint hay GC.
2. **Đảm bảo tính đúng:** output và lỗi nghiệp vụ rõ, overflow/precision kiểm soát.
3. **Đo baseline:** workload đại diện, JDK/GC/CPU được ghi lại.
4. **Profile hotspot:** nhìn allocation site, retained heap và CPU.
5. **Đưa giả thuyết:** ví dụ “`Stream<Integer>.map` đang tạo nhiều wrapper trung gian”.
6. **Thử thay đổi nhỏ:** `mapToInt`, giữ primitive source, giảm `flatMap` con, giảm materialization.
7. **Giữ test hành vi:** so sánh kết quả, thứ tự, null/absence và ngoại lệ.
8. **Đo lại:** dùng cùng cấu hình và input.
9. **Đánh giá đánh đổi:** mã có khó đọc hơn hoặc thêm state/race không?
10. **Chỉ nhận tối ưu có ích:** không biến pipeline rõ ràng thành hệ thống phức tạp vì thay đổi không ổn định.

### Chọn công cụ theo câu hỏi

| Câu hỏi | Cách đánh giá |
| --- | --- |
| Một phép tính nhỏ có overhead bao nhiêu? | JMH với dữ liệu/cấu hình kiểm soát |
| Allocation đến từ method nào trên production-like workload? | JFR hoặc profiler phù hợp |
| Vì sao heap sau GC vẫn cao? | Heap dump, retained size và đường tham chiếu |
| GC có ảnh hưởng latency đuôi? | GC logs/JFR + request latency |
| Parallel Stream có giúp throughput? | Load test/capacity test với concurrency thực |
| Kết quả có còn đúng khi đổi pipeline? | Unit/property/integration tests |
| Hệ thống giảm memory tổng thể? | So live heap, allocation rate và peak footprint |

## 33. Những ngộ nhận dễ dẫn đến tối ưu sai

| Ngộ nhận | Thực tế cần nhớ |
| --- | --- |
| “Mỗi lambda luôn `new` một object” | Runtime/JIT có nhiều cơ hội tái sử dụng hoặc loại bỏ allocation |
| “Non-capturing lambda luôn singleton” | Không được dựa vào object identity trong hợp đồng |
| “Capturing lambda chắc chắn tạo rác mỗi lượt gọi” | Cần phân biệt tạo callback và gọi callback; đo thực tế |
| “Biến effectively final làm object capture bất biến” | Chỉ ngăn gán lại biến local, không ngăn sửa object |
| “Method reference luôn nhanh hơn lambda” | Khác biệt phụ thuộc target/capture/inlining |
| “Wrapper cache khiến boxing miễn phí” | Cache có giới hạn và boxing/unboxing vẫn có chi phí kiểu |
| “`Stream<Integer>` giống `IntStream`” | Một bên wrapper, một bên primitive API |
| “`IntStream` không tạo đối tượng nào” | Pipeline/collector/đầu ra vẫn có thể cấp phát |
| “`mapToInt` loại bỏ wrapper đã nằm trong List” | Nó chỉ đổi kiểu cho các bước tiếp theo |
| “`flatMap` luôn chậm hơn `mapMulti`” | Cần xét workload/JVM/khả năng đọc |
| “Lazy nghĩa là không dùng RAM” | Pipeline và stateful operations vẫn có trạng thái |
| “Mọi Stream đều dùng bộ nhớ O(1)” | `sorted`/`distinct`/`toList` có thể tăng theo dữ liệu |
| “`toList` không cấp phát vì immutable” | Kết quả vẫn cần lưu phần tử |
| “Không dùng bất biến sẽ nhanh hơn” | Mutation chia sẻ có rủi ro race/coupling và chi phí bảo trì |
| “`List.copyOf` sao chép sâu bean” | Chỉ sao chép cấu trúc theo hợp đồng, không deep-copy phần tử |
| “GC nhiều lần = chắc chắn memory leak” | Churn và retention là hai vấn đề khác nhau |
| “Cache luôn cải thiện hiệu năng” | Cache có allocation, retained memory và chi phí đồng bộ |
| “Thêm `parallel()` chắc chắn nhanh hơn” | Có overhead, tài nguyên và luật kết hợp |
| “JMH đo một lần là kết luận đủ” | Cần fork, warm-up, variance và input đại diện |
| “Tối ưu boxing có thể bỏ kiểm tra tràn” | Tính đúng số học luôn là ưu tiên |
| “`orElse` chỉ tính fallback khi empty” | Tham số đã được đánh giá trước khi gọi |
| “Bytes/op thấp thì p99 latency thấp” | Còn CPU, GC, contention, I/O và hệ thống tổng thể |

## 34. Checklist trước khi tối ưu lambda và memory

- [ ] Có **profile hoặc benchmark** chỉ ra điểm nóng thật không?
- [ ] Đã phân biệt **allocation rate** với **retained heap** chưa?
- [ ] Có biết lambda nào **capture state lớn/lâu sống** không?
- [ ] Có tạo callback lặp lại trong loop vì thật sự phải lưu từng hành vi không?
- [ ] Pipeline có boxing/unboxing không cần thiết ở giữa không?
- [ ] Nguồn là mảng primitive hay collection wrapper?
- [ ] Có thể giữ `IntStream`/`LongStream`/`DoubleStream` thêm một đoạn hợp lý không?
- [ ] Có tạo Stream con lặp lại qua `flatMap` dù chỉ cần phát vài phần tử không?
- [ ] Có materialize List/Map/chuỗi khi chỉ cần tổng/đếm không?
- [ ] Có dùng `sorted`/`distinct` khi dữ liệu hoặc nghiệp vụ không yêu cầu không?
- [ ] Có thử workload đủ lớn để thấy chi phí cố định của pipeline không?
- [ ] Có kiểm tra `null`, overflow, độ chính xác `double` và thứ tự không?
- [ ] JMH có setup tách khỏi phần đo, warm-up, fork và tiêu thụ kết quả không?
- [ ] Đã đo trên **JVM/GC/hardware gần production** chưa?
- [ ] Phép tối ưu có làm lộ mutable shared state hoặc phá luật collector không?
- [ ] Test nghiệp vụ, tính thuần và khả năng tái lập có còn đạt không?

## 35. Bài tập thực hành

### Bài 1 — Phân biệt tạo và gọi lambda

```java
java.util.function.IntSupplier supplier =
    () -> expensiveCalculation();
```

Tại dòng này, `expensiveCalculation()` đã chạy chưa?

**Đáp án:** Chưa. Thân lambda chạy khi caller gọi `supplier.getAsInt()` hoặc một cơ chế tương đương. Chi phí tạo callback (nếu có) khác chi phí thực hiện callback.

### Bài 2 — Capturing và effectively final

```java
List<String> values = new ArrayList<>();
Supplier<Integer> size = () -> values.size();
values.add("A");
```

Vì sao code có thể hợp lệ dù `values` bị thay đổi?

**Đáp án:** Biến local `values` không bị gán lại; object mà nó tham chiếu vẫn mutable. Lambda capture tham chiếu và đọc kích thước mới ở lúc gọi.

### Bài 3 — Retained heap

Một listener giữ callback đã capture một `Context` chứa 50 MB. Callback chỉ được gọi một lần mỗi ngày. Liệu đây có thể là vấn đề memory?

**Đáp án:** Có. Listener còn giữ callback thì context có thể còn reachable, tăng retained heap dù allocation/callback rất thấp. Cần kiểm soát lifecycle hoặc chỉ capture giá trị cần thiết.

### Bài 4 — Bound method reference

`object::method` và `Type::method` có luôn cùng cơ chế capture không?

**Đáp án:** Không. Bound reference có thể giữ receiver object; unbound instance reference nhận receiver ở tham số đầu tiên. Phải xét kiểu và target cụ thể.

### Bài 5 — Boxing trong Stream

So sánh:

```java
numbers.stream().map(n -> n * 2).reduce(0, Integer::sum);
numbers.stream().mapToInt(n -> n * 2).sum();
```

Biểu thức nào giữ primitive sau phép map?

**Đáp án:** Biểu thức thứ hai dùng `IntStream` sau `mapToInt`, tránh một số bước wrapper trung gian. Nếu `numbers` là `List<Integer>`, phần tử nguồn vẫn boxed.

### Bài 6 — Wrapper cache

Vì sao không dùng `Integer a == Integer b` để quyết định hai giá trị số có bằng nhau?

**Đáp án:** `==` so sánh identity tham chiếu của wrapper; caching có thể làm một vài giá trị dùng chung instance nhưng không phải hợp đồng equality tổng quát. Dùng `equals` hoặc unbox sau khi xử lý null.

### Bài 7 — Mảng nguyên thủy

`Stream.of(intArray)` và `Arrays.stream(intArray)` khác nhau ra sao?

**Đáp án:** `Stream.of(intArray)` là Stream có một phần tử mảng; `Arrays.stream(intArray)` là `IntStream` với từng giá trị số.

### Bài 8 — Optional nguyên thủy

`IntStream.average()` trả `OptionalDouble`. Có thể kết luận không tạo bất kỳ object nào không?

**Đáp án:** Không. `OptionalDouble` là kiểu chuyên biệt về API, còn allocation thực tế có thể được JVM tối ưu. Không có bảo đảm zero allocation cho mọi ngữ cảnh.

### Bài 9 — mapMulti

Vì sao `mapMulti` có thể giảm overhead trong pipeline mỗi phần tử tạo 0–2 kết quả?

**Đáp án:** Nó phát trực tiếp giá trị tới downstream thay vì cần tạo Stream con tường minh như `flatMap`. Tuy nhiên, JIT có thể tối ưu, nên phải đo và cân nhắc Java 16+.

### Bài 10 — Materialization

Tại sao `IntStream.range(0, n).mapToObj(...).toList()` có thể tạo retained heap đáng kể?

**Đáp án:** List giữ các phần tử kết quả, chẳng hạn nhiều String. Chúng còn reachable nên không phải toàn bộ là rác tạm có thể thu gom ngay.

### Bài 11 — Copy immutable

`List.copyOf(List<MutableBean>)` có làm bean bất biến không?

**Đáp án:** Không. Nó bảo vệ cấu trúc list nhưng phần tử mutable vẫn có thể bị sửa qua alias khác. Cần chuyển bean thành value object nếu lõi yêu cầu bất biến.

### Bài 12 — Collector và giảm allocation

Vì sao `Collectors.joining(",")` thường phù hợp hơn `reduce("", (a,b)->a+b)` để nối nhiều chuỗi?

**Đáp án:** Collector được thiết kế tích lũy chuỗi, tránh kiểu ghép và sao chép chuỗi trung gian lặp lại dễ xảy ra với reduce naïve. Kết quả thực tế vẫn phụ thuộc workload và JVM.

### Bài 13 — JMH

Trong benchmark, tạo mảng 100.000 phần tử bên trong mỗi method có làm sai phép đo Stream pipeline không?

**Đáp án:** Nếu mục tiêu chỉ đo pipeline thì có, vì chi phí tạo dữ liệu bị tính cùng. Dùng `@Setup` để dựng input, và tạo benchmark end-to-end riêng khi muốn đo toàn bộ quá trình.

### Bài 14 — Tính đúng số học

Vì sao đổi `Stream<Integer>` sang `IntStream` không giải quyết tràn số của phép nhân `n*n`?

**Đáp án:** `IntStream.map` vẫn tính trong `int`. Muốn kết quả trong `long`, nâng kiểu trước phép nhân bằng `mapToLong(n -> (long) n*n)` và kiểm tra giới hạn tổng.

### Bài 15 — GC và memory leak

Một pipeline cấp phát nhiều object tạm nhưng chúng bị thu gom nhanh; một callback giữ 100 MB dữ liệu lâu sống. Vấn đề nào là churn, vấn đề nào là retention?

**Đáp án:** Pipeline nhiều object ngắn sống là allocation churn; callback giữ 100 MB là retention. Hai vấn đề cần công cụ và cách xử lý khác nhau.

### Bài 16 — Parallel

Vì sao `parallelStream().forEach(sharedList::add)` trên `ArrayList` không an toàn?

**Đáp án:** Nhiều thread có thể sửa cùng một ArrayList không đồng bộ gây race. Dùng collector/toArray phù hợp hoặc kiến trúc có đồng bộ rõ; tăng luồng không thay thế đúng đắn.

### Bài 17 — Tiền và BigDecimal

Có nên chuyển `BigDecimal` sang `double` chỉ để dùng `DoubleStream.sum()` nhanh hơn không?

**Đáp án:** Không nếu nghiệp vụ cần độ chính xác thập phân. Phải giữ biểu diễn chính xác và đo tối ưu trong giới hạn tính đúng.

### Bài 18 — Chọn tối ưu

Một pipeline dễ đọc tiêu thụ 0.5% CPU của ứng dụng. Viết lại thành mã stateful khó kiểm soát giúp microbenchmark nhanh hơn 10%. Có chắc đáng triển khai không?

**Đáp án:** Không. Lợi ích toàn hệ thống có thể rất nhỏ, trong khi rủi ro bảo trì và race tăng. Ưu tiên hotspot thực và đo end-to-end sau khi thay đổi.

## 36. Tổng kết

**Lambda, boxing, đối tượng tạm và áp lực cấp phát bộ nhớ** là những yếu tố quan trọng khi áp dụng lập trình hàm trong Java, nhưng không thể đánh giá chỉ bằng cách nhìn mã nguồn. Lambda có thể capture hoặc không capture dữ liệu; việc tạo callback khác với việc chạy callback; JVM có thể tái sử dụng, inline hoặc loại bỏ một số allocation bằng tối ưu JIT/escape analysis.

`Stream<Integer>` dùng wrapper, trong khi `IntStream` và các primitive stream giúp tránh nhiều phép boxing/unboxing trung gian. `flatMap` có thể tạo Stream con; `mapMulti` là một phương án phát phần tử trực tiếp. Lazy evaluation giúp pipeline không phải tạo List ở từng bước, nhưng `sorted`, `distinct`, `toList` và các kết quả object vẫn có thể giữ dữ liệu đáng kể. Bất biến có thể cần copy, nhưng đồng thời đem lại lợi ích về suy luận, kiểm thử và ownership.

Quan trọng là **phân biệt lượng cấp phát với lượng bộ nhớ giữ sống**. Một capturing lambda tồn tại lâu có thể giữ cả object graph lớn; ngược lại, nhiều object ngắn sống có thể bị GC thu gom hiệu quả. Muốn biết bottleneck thật, dùng JMH/JFR hoặc profiler với input, JVM, GC và workload đại diện; theo dõi cả CPU, bytes/op, throughput, latency và retained heap.

**Quy tắc thực hành:** giữ các phép biến đổi thuần và dữ liệu có ý nghĩa rõ ràng, tránh boxing hay materialization không cần thiết, không hy sinh độ chính xác hoặc an toàn concurrency vì một benchmark nhỏ, và chỉ tối ưu khi số đo chứng minh lợi ích trong hệ thống thực.


