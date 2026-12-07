# Các biến thể kiểu nguyên thủy và giảm chi phí boxing

Trong Java, các functional interface như `Function<T, R>`, `Predicate<T>` và `Consumer<T>` giúp truyền **hành vi** vào những hàm bậc cao. Nhưng nếu dữ liệu được xử lý là hàng triệu số `int`, `long` hoặc `double`, việc biểu diễn chúng bằng `Integer`, `Long` hay `Double` có thể tạo chi phí chuyển đổi giữa **kiểu nguyên thủy** (*primitive*) và **đối tượng bao** (*wrapper*). Chính vì thế, thư viện chuẩn có các functional interface **chuyên biệt cho kiểu nguyên thủy** (*primitive specializations*).

Ví dụ, thay vì dùng `Function<Integer, Integer>` để nhân đôi một số, ta có thể dùng `IntUnaryOperator`. Thay vì nhận `Predicate<Integer>` để lọc các số nguyên, ta có thể dùng `IntPredicate`. Và thay vì tạo `Stream<Integer>` cho một dãy số, nhiều phép tính có thể đi qua `IntStream`.

Các biến thể này không thay đổi tư tưởng cốt lõi của **Functional Programming**: ta vẫn mô tả việc tính toán bằng hàm, hợp thành các phép biến đổi và kiểm soát tác dụng phụ. Điểm mới là **giao diện và đường đi dữ liệu có thể sử dụng trực tiếp primitive**, giúp giảm chuyển đổi và đôi khi giảm cấp phát bộ nhớ.

Trong bài thuộc chương **Giao diện hàm Java**, bạn sẽ học cách chọn đúng functional interface cho `int`/`long`/`double`, hiểu boxing và unboxing ở từng ranh giới, sử dụng primitive stream, nhận diện các trường hợp vẫn phải dùng generic, và đo hiệu quả thực tế thay vì mặc định rằng mã có primitive luôn nhanh hơn.

Ví dụ sử dụng Java 17 trở lên. Mã có ghi chú “cần thư viện” hoặc “không biên dịch” là ví dụ về điều kiện áp dụng, không phải chương trình độc lập có thể chạy nguyên khối.

## 1. Primitive và wrapper: cùng ý nghĩa số học, khác biểu diễn

Java có các kiểu nguyên thủy như `int`, `long` và `double`. Những kiểu bao tương ứng là `Integer`, `Long` và `Double`.

~~~java
class PrimitiveVsWrapper {
    void demo() {
        int count = 42;
        Integer objectCount = Integer.valueOf(count);

        int again = objectCount.intValue();

        System.out.println(count == again); // true
    }
}
~~~

`count` là một giá trị `int`. `objectCount` là một tham chiếu kiểu `Integer`; đối tượng wrapper có thể mang giá trị số nhưng cũng có **danh tính đối tượng** và khả năng được tham chiếu từ những nơi khác.

### Boxing

**Boxing** là chuyển primitive thành wrapper:

~~~java
int primitive = 7;
Integer boxed = primitive; // Autoboxing: gần tương đương Integer.valueOf(primitive).
~~~

Trình biên dịch thường thực hiện *autoboxing* khi kiểu đích yêu cầu wrapper. Việc chuyển đổi **không đồng nghĩa chắc chắn cấp phát một đối tượng mới** cho mỗi lần: Java có thể dùng đối tượng đã cache hoặc JIT có thể tối ưu một số trường hợp.

### Unboxing

**Unboxing** chuyển wrapper thành primitive:

~~~java
Integer boxed = Integer.valueOf(7);
int primitive = boxed; // Auto-unboxing: gần tương đương boxed.intValue().
~~~

Nếu wrapper là `null`, unboxing sẽ ném `NullPointerException`:

~~~java
Integer missing = null;

// Không chạy dòng dưới nếu chưa xử lý null:
// int value = missing; // Ném NullPointerException ở runtime.
~~~

Trong một đường xử lý số dài, nếu mỗi lần gọi callback lại phải chuyển `int → Integer → int`, các chuyển đổi có thể làm tăng chi phí CPU, áp lực bộ nhớ hoặc hoạt động GC. **Chi phí thực tế phụ thuộc workload, cách JIT tối ưu và nơi dữ liệu được lưu**, nên cần đo chứ không suy từ cú pháp đơn lẻ.

## 2. Vì sao Function<Integer, Integer> không giống IntUnaryOperator?

Một `Function<T, R>` nhận và trả **kiểu tham chiếu**:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class MappingNumbers {
    void demo() {
        Function<Integer, Integer> general = x -> x * 2;
        IntUnaryOperator primitive = x -> x * 2;

        Integer a = general.apply(21);
        int b = primitive.applyAsInt(21);

        System.out.println(a); // 42
        System.out.println(b); // 42
    }
}
~~~

Trong biểu thức `general.apply(21)`, vì giao diện yêu cầu `Integer`, có bước chuyển từ `int` đầu vào sang wrapper và kết quả của phép nhân được đưa về `Integer`. Trong callback, `x * 2` còn có thể unbox `x` để tính toán.

Với `IntUnaryOperator.applyAsInt(21)`, chữ ký phương thức là:

~~~java
int applyAsInt(int operand);
~~~

Tham số và kết quả đều là `int`. Ta có thể diễn đạt một phép biến đổi primitive **mà không buộc phải tạo wrapper tại ranh giới của phương thức chức năng**.

So sánh chữ ký:

\[
\begin{aligned}
\operatorname{Function<Integer,Integer>}
 &: \operatorname{Integer}\rightarrow\operatorname{Integer}\\
\operatorname{IntUnaryOperator}
 &: \operatorname{int}\rightarrow\operatorname{int}
\end{aligned}
\]

Điểm đáng chú ý là **cả hai vẫn là functional interface**, được dùng với lambda hoặc method reference. Không có sự đối lập “generic thì hướng đối tượng, primitive thì hướng hàm”; chúng chỉ mô tả **hợp đồng kiểu dữ liệu khác nhau**.

### Tránh kết luận tuyệt đối về cấp phát

JVM có thể cache wrapper, inline lời gọi và dùng phân tích escape để loại bỏ một số đối tượng trung gian. Vì vậy, không nên tuyên bố mỗi `Function<Integer, Integer>` tạo chính xác hai đối tượng mỗi lần gọi. Ngược lại, dùng `IntUnaryOperator` cũng không làm biến mất mọi đối tượng trong chương trình: **đối tượng lambda**, container hoặc kết quả lưu trữ vẫn có thể tồn tại.

Ta nên nói chính xác hơn: giao diện chuyên biệt **loại bỏ nhu cầu boxing tại biên API của thao tác số nguyên**, mở ra cơ hội cho JVM và thư viện xử lý primitive hiệu quả.

## 3. Bản đồ các functional interface nguyên thủy thường dùng

Trong `java.util.function`, ba họ primitive chính là **`int`, `long` và `double`**. Những tên bắt đầu bằng `Int`, `Long` và `Double` thường diễn đạt rõ kiểu đầu vào hoặc kết quả.

| Nhu cầu | `int` | `long` | `double` |
| --- | --- | --- | --- |
| Kiểm tra điều kiện | `IntPredicate` | `LongPredicate` | `DoublePredicate` |
| Nhận giá trị, không trả kết quả | `IntConsumer` | `LongConsumer` | `DoubleConsumer` |
| Tạo giá trị, không có đối số | `IntSupplier` | `LongSupplier` | `DoubleSupplier` |
| Biến đổi cùng kiểu primitive | `IntUnaryOperator` | `LongUnaryOperator` | `DoubleUnaryOperator` |
| Kết hợp hai primitive cùng kiểu | `IntBinaryOperator` | `LongBinaryOperator` | `DoubleBinaryOperator` |
| Từ primitive sang đối tượng `R` | `IntFunction<R>` | `LongFunction<R>` | `DoubleFunction<R>` |
| Từ đối tượng `T` sang primitive | `ToIntFunction<T>` | `ToLongFunction<T>` | `ToDoubleFunction<T>` |
| Nhận `T` cùng primitive | `ObjIntConsumer<T>` | `ObjLongConsumer<T>` | `ObjDoubleConsumer<T>` |

Ngoài bảng này còn có các interface kết hợp hai tham số đối tượng rồi trả primitive, chẳng hạn `ToIntBiFunction<T, U>`, cũng như các phép đổi trực tiếp giữa kiểu primitive như `IntToLongFunction` và `DoubleToIntFunction`.

**Không phải mỗi primitive của Java đều có một họ đối xứng đầy đủ.** Java không cung cấp `ByteUnaryOperator`, `ShortPredicate` hay `CharConsumer` chuẩn trong `java.util.function`. Một ngoại lệ đáng nhớ là `BooleanSupplier` dùng để tạo giá trị `boolean`, nhưng không có một họ đầy đủ như `BooleanUnaryOperator` và `BooleanPredicate` trong thư viện chuẩn.

Khi xử lý `byte`, `short` hoặc `char`, Java có thể **mở rộng** chúng thành `int` ở các phép toán/phương thức phù hợp. Tuy nhiên, cần kiểm tra phạm vi và phép chuyển về kiểu ban đầu để tránh mất dữ liệu.

## 4. IntPredicate: điều kiện trực tiếp trên int

`IntPredicate` nhận một `int` và trả `boolean` qua `test(int)`:

~~~java
import java.util.function.IntPredicate;

class PrimitivePredicates {
    void demo() {
        IntPredicate positive = n -> n > 0;
        IntPredicate even = n -> n % 2 == 0;

        IntPredicate positiveEven = positive.and(even);
        IntPredicate other = positive.or(even);
        IntPredicate notPositive = positive.negate();

        System.out.println(positiveEven.test(6)); // true
        System.out.println(positiveEven.test(-2)); // false
        System.out.println(other.test(-2));        // true
        System.out.println(notPositive.test(0));   // true
    }
}
~~~

Các phương thức `and`, `or` và `negate` giúp hợp thành điều kiện mà không cần boxing đối số.

### Short-circuit vẫn tồn tại

`IntPredicate.and` và `IntPredicate.or` có ngữ nghĩa **dừng sớm** tương tự `&&` và `||`. Ví dụ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;

class PredicateShortCircuit {
    void demo() {
        AtomicInteger calls = new AtomicInteger();

        IntPredicate first = n -> n > 10;
        IntPredicate second = n -> {
            calls.incrementAndGet();
            return n % 2 == 0;
        };

        boolean accepted = first.and(second).test(3);

        System.out.println(accepted);    // false
        System.out.println(calls.get());  // 0
    }
}
~~~

Predicate thứ hai không chạy vì predicate thứ nhất đã trả `false`. Ví dụ dùng bộ đếm để minh họa **số lần callback thực thi**, không phải phong cách được khuyến nghị cho logic thuần.

Khi các predicate thuần, ta có thể suy luận theo logic boolean và hợp thành chúng. Khi callback ghi log, thay trạng thái hay ném exception, **thứ tự và điều kiện gọi** trở thành một phần của hành vi quan sát được.

## 5. IntConsumer, IntSupplier và IntUnaryOperator: ba vai trò khác nhau

Không phải callback nào cũng trả giá trị. Kiểu interface nên phản ánh **vai trò**:

~~~java
import java.util.function.IntConsumer;
import java.util.function.IntSupplier;
import java.util.function.IntUnaryOperator;

class PrimitiveRoles {
    void demo() {
        IntSupplier fixed = () -> 12;
        IntUnaryOperator doubleIt = x -> x * 2;
        IntConsumer show = x -> System.out.println("Value: " + x);

        int value = fixed.getAsInt();
        int result = doubleIt.applyAsInt(value);
        show.accept(result); // Value: 24
    }
}
~~~

- `IntSupplier.getAsInt()`: **không nhận tham số**, trả một `int`.
- `IntUnaryOperator.applyAsInt(int)`: **nhận và trả `int`**, phù hợp phép biến đổi.
- `IntConsumer.accept(int)`: **nhận `int`, trả `void`**, phù hợp hành động ở ranh giới như ghi log hoặc cập nhật một đối tượng đích.

`IntConsumer` còn có `andThen` để chạy hai consumer theo thứ tự:

~~~java
IntConsumer print = n -> System.out.println(n);
IntConsumer printSquare = n -> System.out.println(n * n);

IntConsumer both = print.andThen(printSquare);
both.accept(3); // In 3 rồi 9.
~~~

Nếu consumer thứ nhất ném ngoại lệ, consumer thứ hai không được thực thi trong chuỗi trên. **`andThen` không tạo transaction hoặc rollback**; đây là hợp thành hành động có thứ tự.

### Operator có phép hợp thành riêng

~~~java
import java.util.function.IntUnaryOperator;

class ComposedOperators {
    void demo() {
        IntUnaryOperator addTwo = n -> n + 2;
        IntUnaryOperator triple = n -> n * 3;

        IntUnaryOperator firstAdd = addTwo.andThen(triple);
        IntUnaryOperator firstTriple = addTwo.compose(triple);

        System.out.println(firstAdd.applyAsInt(4));    // 18
        System.out.println(firstTriple.applyAsInt(4)); // 14

        IntUnaryOperator identity = IntUnaryOperator.identity();
        System.out.println(identity.applyAsInt(4));    // 4
    }
}
~~~

`addTwo.andThen(triple)` thực hiện `triple(addTwo(x))`, còn `addTwo.compose(triple)` thực hiện `addTwo(triple(x))`. Thứ tự không thể đổi tùy ý nếu hai phép toán **không giao hoán** hoặc có hiệu ứng.

## 6. IntBinaryOperator và reduce: kết hợp hai giá trị

`IntBinaryOperator` có chữ ký:

~~~java
int applyAsInt(int left, int right);
~~~

Nó phù hợp cho một phép **gộp hai số nguyên**, ví dụ lấy lớn hơn hoặc cộng:

~~~java
import java.util.function.IntBinaryOperator;
import java.util.stream.IntStream;

class IntegerReduction {
    void demo() {
        IntBinaryOperator max = Math::max;
        IntBinaryOperator add = Integer::sum;

        System.out.println(max.applyAsInt(3, 8)); // 8

        int total = IntStream.of(2, 4, 6)
            .reduce(0, add);

        System.out.println(total); // 12
    }
}
~~~

Nếu muốn dùng `reduce(identity, operator)` theo cách cho phép thay đổi cách nhóm hoặc chạy song song, phép toán phải thỏa **tính kết hợp** và giá trị khởi tạo phải là **phần tử đơn vị**:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

\[
e\oplus a=a\oplus e=a
\]

Với phép cộng `int` theo ngữ nghĩa Java, việc tràn số có quy tắc số học 32-bit; phép cộng vẫn kết hợp theo modulo, nhưng kết quả có thể **không còn là tổng toán học mà nghiệp vụ mong muốn**. Với phép trừ, tính kết hợp không đúng:

~~~java
IntBinaryOperator subtract = (a, b) -> a - b;

System.out.println(subtract.applyAsInt(
    subtract.applyAsInt(20, 7), 3
)); // 10

System.out.println(subtract.applyAsInt(
    20, subtract.applyAsInt(7, 3)
)); // 16
~~~

Do đó, một lambda có chữ ký phù hợp với `IntBinaryOperator` **không tự chứng minh nó là toán tử gộp hợp lệ** cho mọi bài toán `reduce`. Kiểu đảm bảo hình dạng phép gọi, còn quy luật đại số phải được xác nhận riêng.

## 7. IntFunction<R> và ToIntFunction<T>: chú ý hướng chuyển kiểu

Hai interface có tên gần giống nhưng **ngược hướng**:

\[
\operatorname{IntFunction<R>}: int\rightarrow R
\]

\[
\operatorname{ToIntFunction<T>}: T\rightarrow int
\]

### Từ int sang một đối tượng

~~~java
import java.util.function.IntFunction;

class PrimitiveToObject {
    record Label(String text, int priority) {}

    void demo() {
        IntFunction<Label> makeLabel =
            number -> new Label("Task-" + number, number);

        Label result = makeLabel.apply(7);

        System.out.println(result.text());     // Task-7
        System.out.println(result.priority()); // 7
    }
}
~~~

`IntFunction<Label>` nhận `int` không cần wrapper, nhưng **trả đối tượng `Label` theo chủ đích**. Primitive specialization không có nghĩa “tất cả mọi thứ trong pipeline phải là primitive”.

### Từ một đối tượng sang int

~~~java
import java.util.List;
import java.util.function.ToIntFunction;

class ObjectToPrimitive {
    record Article(String title, int readingMinutes) {}

    void demo() {
        List<Article> articles = List.of(
            new Article("Intro", 5),
            new Article("Patterns", 8),
            new Article("Laws", 4)
        );

        ToIntFunction<Article> extractMinutes =
            Article::readingMinutes;

        int total = articles.stream()
            .mapToInt(extractMinutes)
            .sum();

        System.out.println(total); // 17
    }
}
~~~

Điểm hay là nguồn dữ liệu vẫn là `Stream<Article>` vì mỗi phần tử mang nhiều trường, nhưng **sau khi trích một đại lượng primitive** bằng `mapToInt`, chuỗi tính toán dùng `IntStream`.

### Bảng chọn theo đầu vào và đầu ra

| Bài toán | Interface gợi ý | Chữ ký logic |
| --- | --- | --- |
| `String` thành độ dài | `ToIntFunction<String>` | `String → int` |
| `int` thành `String` | `IntFunction<String>` | `int → String` |
| Tăng một số `int` | `IntUnaryOperator` | `int → int` |
| Kiểm tra `int` có chẵn | `IntPredicate` | `int → boolean` |
| Ghi một số `int` vào thiết bị | `IntConsumer` | `int → void` |
| Cấp một `int` theo yêu cầu | `IntSupplier` | `() → int` |

Nếu chỉ nhìn thấy từ “Int” trong tên interface mà không đọc chữ ký phương thức, rất dễ chọn nhầm hướng.

## 8. Primitive-to-primitive: tránh wrapper khi đổi loại số

Java cung cấp những interface chuyên biệt cho chuyển đổi giữa các primitive:

~~~java
import java.util.function.IntToLongFunction;
import java.util.function.IntToDoubleFunction;
import java.util.function.DoubleToIntFunction;

class CrossPrimitive {
    void demo() {
        IntToLongFunction widen = value -> (long) value;
        IntToDoubleFunction toDouble = value -> value / 2.0;
        DoubleToIntFunction truncate = value -> (int) value;

        System.out.println(widen.applyAsLong(30));     // 30
        System.out.println(toDouble.applyAsDouble(5)); // 2.5
        System.out.println(truncate.applyAsInt(2.9));  // 2
    }
}
~~~

Các interface này có thể giúp tránh đi qua `Integer`, `Long`, `Double` như đối tượng trung gian chỉ để chuyển loại số.

**Nhưng tránh boxing không xóa bỏ quy tắc chuyển số:** `double → int` bằng ép kiểu có thể bỏ phần thập phân, bão hòa ở giới hạn biểu diễn hoặc biến `NaN` thành `0` theo quy tắc Java. `long → int` có thể mất các bit cao. Muốn dữ liệu đúng, hãy **kiểm tra phạm vi hoặc quy định cách làm tròn**, thay vì xem phép chuyển primitive là an toàn tuyệt đối.

Ví dụ chuyển có kiểm tra với số nguyên `long`:

~~~java
import java.util.function.LongToIntFunction;

class CheckedNarrowing {
    LongToIntFunction safeInt = Math::toIntExact;

    void demo() {
        System.out.println(safeInt.applyAsInt(123L)); // 123

        // safeInt.applyAsInt(Long.MAX_VALUE);
        // Ném ArithmeticException khi ngoài miền int.
    }
}
~~~

`Math.toIntExact(long)` ném ngoại lệ khi không thể biểu diễn bằng `int`. Nếu ứng dụng cần biểu diễn lỗi như một giá trị `Result`, có thể bọc phép kiểm tra ở tầng thích hợp thay vì để ngoại lệ đi xuyên pipeline.

## 9. ToIntBiFunction và ObjIntConsumer: kiểu pha trộn

Không phải mọi phép tính đều nhận chỉ các primitive. Một số thao tác nhận **hai đối tượng rồi tính một số**:

~~~java
import java.util.function.ToIntBiFunction;

class CombiningObjects {
    record Document(String title, int pages) {}

    void demo() {
        ToIntBiFunction<Document, Document> pageDifference =
            (left, right) -> left.pages() - right.pages();

        int difference = pageDifference.applyAsInt(
            new Document("A", 12),
            new Document("B", 7)
        );

        System.out.println(difference); // 5
    }
}
~~~

Ở đây hai tham số có kiểu tham chiếu `Document`, còn kết quả có kiểu `int` — không cần trả `Integer`.

`ObjIntConsumer<T>` phù hợp thao tác nhận một đối tượng đích cùng một `int`:

~~~java
import java.util.IntSummaryStatistics;
import java.util.function.ObjIntConsumer;

class MixedConsumer {
    void demo() {
        ObjIntConsumer<IntSummaryStatistics> appendValue =
            IntSummaryStatistics::accept;

        IntSummaryStatistics stats = new IntSummaryStatistics();
        appendValue.accept(stats, 4);
        appendValue.accept(stats, 9);

        System.out.println(stats.getSum());   // 13
        System.out.println(stats.getCount()); // 2
    }
}
~~~

Giao diện ở ví dụ có chữ ký ý tưởng `(T, int) → void`. Nó dùng một đối tượng thống kê mutable ở phạm vi được kiểm soát. **Dùng primitive interface không buộc callback phải thuần**: `appendValue` cố tình thay đổi trạng thái của `stats`.

Các API như `IntStream.collect` sử dụng `ObjIntConsumer<R>` khi tích lũy dữ liệu primitive vào một đối tượng kết quả có kiểm soát.

## 10. IntStream, LongStream và DoubleStream

Ngoài functional interface, Java cung cấp **primitive stream**:

- `IntStream` cho các phần tử `int`.
- `LongStream` cho các phần tử `long`.
- `DoubleStream` cho các phần tử `double`.

Chúng hỗ trợ `filter`, `map`, `sum`, `average`, `min`, `max` và những phép tổng hợp khác mà không cần biểu diễn **mỗi phần tử trong pipeline** bằng wrapper generic.

~~~java
import java.util.stream.IntStream;

class PrimitiveStreamBasics {
    void demo() {
        int result = IntStream.of(1, 2, 3, 4, 5, 6)
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .sum();

        System.out.println(result); // 4 + 16 + 36 = 56

        long count = IntStream.range(0, 10)
            .filter(n -> n % 3 == 0)
            .count();

        System.out.println(count); // 4: 0, 3, 6, 9
    }
}
~~~

`filter` của `IntStream` nhận `IntPredicate`; `map` nhận `IntUnaryOperator`; `sum` trả `int`. Trong phần xử lý số, không cần dùng `Stream<Integer>` chỉ để truy cập `map`.

### range và rangeClosed

~~~java
import java.util.stream.IntStream;

class Ranges {
    void demo() {
        int exclusive = IntStream.range(1, 4).sum();
        int inclusive = IntStream.rangeClosed(1, 4).sum();

        System.out.println(exclusive); // 1 + 2 + 3 = 6
        System.out.println(inclusive); // 1 + 2 + 3 + 4 = 10
    }
}
~~~

`range(startInclusive, endExclusive)` không bao gồm cận cuối; `rangeClosed` có bao gồm. Với dữ liệu lớn hoặc cận gần giới hạn `int`, hãy kiểm tra miền số và kiểu tổng cho phù hợp.

### Primitive stream không phải cấu trúc dữ liệu lưu trữ lâu dài

Một stream là **pipeline để tiêu thụ dữ liệu**, không phải một mảng có thể duyệt lại tùy ý. Sau một terminal operation như `sum()`, một stream không thể được dùng lại:

~~~java
import java.util.stream.IntStream;

class SingleUseStream {
    void demo() {
        IntStream values = IntStream.of(2, 3, 5);
        int total = values.sum(); // 10

        // values.count();
        // Không được dùng lại stream đã tiêu thụ;
        // có thể ném IllegalStateException.
    }
}
~~~

Nếu cần thực hiện nhiều phép tổng hợp, hãy tạo stream mới từ nguồn, hoặc sử dụng `summaryStatistics` để tính nhiều đại lượng trong một lượt duyệt.

## 11. Ranh giới generic ↔ primitive trong Stream API

Chương trình thường có **đối tượng nghiệp vụ** xen lẫn những đại lượng primitive. Java cung cấp các phép chuyển hướng rõ ràng:

| Chuyển từ | Phép chuyển | Nhận được |
| --- | --- | --- |
| `Stream<T>` | `mapToInt(ToIntFunction<T>)` | `IntStream` |
| `Stream<T>` | `mapToLong(ToLongFunction<T>)` | `LongStream` |
| `Stream<T>` | `mapToDouble(ToDoubleFunction<T>)` | `DoubleStream` |
| `IntStream` | `mapToObj(IntFunction<R>)` | `Stream<R>` |
| `IntStream` | `mapToLong(IntToLongFunction)` | `LongStream` |
| `IntStream` | `mapToDouble(IntToDoubleFunction)` | `DoubleStream` |
| `IntStream` | `boxed()` | `Stream<Integer>` |

### Chuyển sang primitive sớm khi phép tính tiếp theo chỉ cần số

~~~java
import java.util.List;

class LengthAggregation {
    long totalCharacters(List<String> texts) {
        return texts.stream()
            .mapToInt(String::length)
            .asLongStream()
            .sum();
    }

    void demo() {
        System.out.println(
            totalCharacters(List.of("Java", "FP", "API"))
        ); // 9
    }
}
~~~

`String::length` nhận `String`, trả `int`, nên tương thích `ToIntFunction<String>` của `mapToInt`. Sau khi lấy độ dài, pipeline không cần tạo một `Stream<Integer>` trung gian. Ta chuyển tiếp sang `LongStream` để tổng có miền rộng hơn khi số ký tự lớn.

### Chuyển từ primitive sang đối tượng khi thật sự cần

~~~java
import java.util.List;
import java.util.stream.IntStream;

class BuildLabels {
    List<String> labels() {
        return IntStream.rangeClosed(1, 3)
            .mapToObj(n -> "item-" + n)
            .toList();
    }
}
~~~

Ở đây mục tiêu cuối là **chuỗi**, nên `mapToObj` đúng ý nghĩa. Không cần bọc `int` vào `Integer` trước khi tạo `String`.

### boxed() là ranh giới có chủ đích

~~~java
import java.util.List;
import java.util.stream.IntStream;

class BoxedCollection {
    List<Integer> firstFive() {
        return IntStream.rangeClosed(1, 5)
            .boxed()
            .toList();
    }
}
~~~

`boxed()` chuyển mỗi giá trị `int` thành kiểu tham chiếu `Integer` trong `Stream<Integer>`. Điều này có thể **cần thiết** khi API nhận `List<Integer>` hoặc một generic collector. Nhưng nếu mục tiêu chỉ là tính tổng, trung bình hoặc cực trị, chuyển sang wrapper sớm rồi chuyển lại primitive thường tạo công việc không cần thiết.

Lưu ý `Stream.toList()` ở Java hiện đại tạo một danh sách **không cho phép sửa qua API List**; không nên kỳ vọng gọi `add` thành công trên kết quả đó.

## 12. OptionalInt, OptionalLong và OptionalDouble: không có giá trị thì sao?

Không phải mọi phép tổng hợp có đầu vào rỗng đều có một kết quả số hợp lý. `IntStream.min()` hoặc `IntStream.average()` có thể **không có giá trị** nếu stream rỗng.

Java dùng các biến thể tùy chọn nguyên thủy:

~~~java
import java.util.OptionalInt;
import java.util.OptionalDouble;
import java.util.stream.IntStream;

class PrimitiveOptionals {
    void demo() {
        OptionalInt smallest = IntStream.of(5, 2, 9).min();
        OptionalInt missing = IntStream.empty().min();
        OptionalDouble average = IntStream.of(2, 4, 6).average();

        System.out.println(smallest.orElse(-1)); // 2
        System.out.println(missing.isPresent()); // false
        System.out.println(average.orElseThrow()); // 4.0
    }
}
~~~

`OptionalInt` tránh phải dùng `Optional<Integer>` chỉ để biểu diễn có hoặc không một `int`. Tương tự có `OptionalLong` và `OptionalDouble`.

### Đừng dùng sentinel nếu nó có thể là giá trị hợp lệ

~~~java
OptionalInt result = IntStream.of(-1, 3).min();
// result chứa -1; không thể hiểu -1 là "không có kết quả".
~~~

Nếu chọn `orElse(-1)`, hãy chắc chắn `-1` là giá trị dự phòng có ý nghĩa theo hợp đồng; nếu không, nên **giữ OptionalInt** tới nơi có đủ thông tin xử lý trường hợp rỗng.

### Không giả định OptionalInt có cùng toàn bộ API với Optional<T>

`OptionalInt`, `OptionalLong` và `OptionalDouble` không có mọi phép biến đổi tiện ích giống `Optional<T>`; chẳng hạn Java 17 không cung cấp trực tiếp `OptionalInt.map(IntUnaryOperator)`. Nếu cần biến đổi giá trị tùy chọn, hãy sử dụng các thao tác thật sự có trên kiểu đó hoặc viết helper nhỏ với `isPresent`/`getAsInt`, hay chuyển qua `Optional<Integer>` khi cần hệ API generic.

**Primitive optional giúp tránh wrapper trong cách biểu diễn tùy chọn**, không làm mọi chuỗi xử lý lỗi hoặc giá trị thiếu trở nên tự động.

## 13. Mảng nguyên thủy và List<Integer>: dữ liệu lưu ở đâu?

Một nguồn chi phí thường đến từ **định dạng lưu trữ dữ liệu**, không chỉ từ chữ ký callback.

~~~java
import java.util.Arrays;
import java.util.List;

class DataRepresentations {
    void demo() {
        int[] primitiveArray = {1, 2, 3, 4};
        List<Integer> boxedList = List.of(1, 2, 3, 4);

        int sumPrimitive = Arrays.stream(primitiveArray).sum();
        int sumFromList = boxedList.stream()
            .mapToInt(Integer::intValue)
            .sum();

        System.out.println(sumPrimitive); // 10
        System.out.println(sumFromList);   // 10
    }
}
~~~

`int[]` lưu một mảng các giá trị `int`. `List<Integer>` lưu các **tham chiếu kiểu Integer** theo cấu trúc của triển khai danh sách; từng `Integer` có thể được chia sẻ hoặc cache, nhưng các phần tử của `List` vẫn là kiểu tham chiếu.

Nếu một bộ dữ liệu số lớn đã nằm trong `List<Integer>`, việc chuyển `stream().mapToInt(...)` giúp **các phép toán tiếp theo dùng primitive**, nhưng không làm biến mất chi phí và bố cục bộ nhớ của những wrapper **đã có trong nguồn**.

Khi phù hợp với API, có thể dùng:

~~~java
import java.util.stream.IntStream;

class PrimitiveArrayOutput {
    int[] squares(int maxExclusive) {
        return IntStream.range(0, maxExclusive)
            .map(n -> n * n)
            .toArray();
    }
}
~~~

`IntStream.toArray()` trả `int[]`, không phải `Integer[]` hay `List<Integer>`. Đây thường là lựa chọn tự nhiên cho một lô dữ liệu số thuần cần tiếp tục được xử lý bằng thuật toán primitive.

### Generics không nhận primitive làm type argument

Java không cho phép `List<int>` hay `Function<int, int>`:

~~~java
// Không biên dịch:
// List<int> values = ...;
// Function<int, int> mapping = ...;

List<Integer> values = List.of(1, 2, 3);
~~~

Các biến thể `IntStream`, `IntUnaryOperator`, `OptionalInt` xuất hiện một phần vì **Java generics truyền thống chỉ dùng kiểu tham chiếu làm type argument**. Chúng giúp API số nguyên có đường đi primitive rõ ràng, không phải một hệ thống generic thay thế hoàn toàn.

## 14. Chọn IntStream.collect và IntSummaryStatistics thay cho boxing vô ích

Khi cần tính **tổng, số lượng, min, max, average** cùng một lượt, `IntStream.summaryStatistics()` cung cấp kết quả thống kê:

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

class StatisticsExample {
    void demo() {
        IntSummaryStatistics stats = IntStream.of(3, 7, 11)
            .summaryStatistics();

        System.out.println(stats.getCount());   // 3
        System.out.println(stats.getSum());     // 21
        System.out.println(stats.getMin());     // 3
        System.out.println(stats.getMax());     // 11
        System.out.println(stats.getAverage()); // 7.0
    }
}
~~~

Một chi tiết quan trọng: `IntSummaryStatistics.getSum()` trả **`long`**, không phải `int`. Nó phù hợp hơn `IntStream.sum()` khi tổng có thể vượt phạm vi `int`, dù `long` vẫn có giới hạn.

### Primitive collect có accumulator chuyên biệt

`IntStream.collect` có dạng khái niệm:

~~~java
<R> R collect(
    Supplier<R> supplier,
    ObjIntConsumer<R> accumulator,
    BiConsumer<R, R> combiner
);
~~~

Ví dụ tạo thống kê:

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

class PrimitiveCollect {
    IntSummaryStatistics statistics(int[] data) {
        return IntStream.of(data)
            .collect(
                IntSummaryStatistics::new,
                IntSummaryStatistics::accept,
                IntSummaryStatistics::combine
            );
    }
}
~~~

`supplier` tạo bộ tích lũy, `accumulator` nhận bộ tích lũy và từng `int`, `combiner` gộp hai bộ tích lũy. Tính đúng đắn khi stream được chia nhóm hoặc xử lý song song phụ thuộc **quy tắc gộp**, bao gồm tính kết hợp và các điều kiện được nêu trong hợp đồng `collect`.

Ví dụ này cố ý cho phép **đột biến cục bộ trong accumulator** được quản lý bởi API thu thập. Lập trình hàm không đòi hỏi cấm mọi phép cập nhật; điều quan trọng là không để những cập nhật ấy rò thành **trạng thái dùng chung không được kiểm soát**.

### Không gọi generic Collector trực tiếp trên IntStream

~~~java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

class CollectToList {
    void demo() {
        // Không phù hợp:
        // IntStream.range(0, 3).collect(Collectors.toList());

        var boxed = IntStream.range(0, 3)
            .boxed()
            .collect(Collectors.toList());

        System.out.println(boxed); // [0, 1, 2]
    }
}
~~~

`IntStream.collect` dùng ba tham số `Supplier`/`ObjIntConsumer`/`BiConsumer`, khác phương thức `Stream<T>.collect(Collector)`. Khi cần generic collector, ta chuyển có chủ đích qua `boxed()`; khi chỉ cần `int[]` hoặc thống kê primitive, nên ưu tiên API primitive tương ứng.

## 15. Tác dụng phụ và callback nguyên thủy: kiểu nhanh không có nghĩa thuần

Một `IntUnaryOperator` có thể thuần:

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator square = value -> value * value;
~~~

Nhưng cũng có thể đọc hoặc sửa trạng thái ngoài:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

class StatefulOperator {
    private final AtomicInteger calls = new AtomicInteger();

    private final IntUnaryOperator addCallNumber = value ->
        value + calls.incrementAndGet();

    void demo() {
        System.out.println(addCallNumber.applyAsInt(10)); // 11
        System.out.println(addCallNumber.applyAsInt(10)); // 12
    }
}
~~~

Hai lần gọi với cùng `10` có thể cho kết quả khác nhau. `AtomicInteger` giúp bộ đếm cập nhật nguyên tử, **không biến callback thành hàm thuần**.

Điều này đặc biệt quan trọng trong Stream API. Các callback được truyền vào `filter`, `map` hoặc `reduce` nên được thiết kế theo **hợp đồng của phép toán**, nhất là khi chuyển pipeline sang `parallel()`:

~~~java
import java.util.stream.IntStream;

class PureParallelMapping {
    int[] squares() {
        return IntStream.range(1, 6)
            .parallel()
            .map(n -> n * n)
            .toArray();
    }
}
~~~

Ở đây mỗi phép `n → n*n` chỉ phụ thuộc vào `n` và không sửa dữ liệu dùng chung. Với stream có thứ tự, kết quả của `toArray()` phù hợp thứ tự encounter của stream.

Ngược lại, ghi vào một `ArrayList` bên ngoài trong `forEach` song song là một thiết kế nguy hiểm:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

class UnsafeParallelSideEffect {
    List<Integer> unsafe() {
        List<Integer> results = new ArrayList<>();

        // Không nên dùng: ArrayList không an toàn khi nhiều luồng add.
        IntStream.range(0, 1_000)
            .parallel()
            .forEach(results::add);

        return results;
    }
}
~~~

`IntStream` không thể tự bảo vệ một đối tượng mutable do callback capture. Với bài toán tạo một dãy số, `map(...).toArray()` hoặc một phép `collect` đúng hợp đồng thường diễn đạt mục đích tốt hơn.

### Đừng giả định callback sẽ chạy đúng một lần cho mọi phần tử

Một số pipeline có **short-circuit** như `anyMatch` hoặc `findFirst`. Với đặc tính lazy của stream, các giai đoạn trung gian chỉ được đánh giá khi terminal operation yêu cầu. Do đó, ghi sự kiện nghiệp vụ bắt buộc trong `map`/`filter` có thể khiến sự kiện **không xảy ra cho phần tử không được tiêu thụ**.

Hãy dùng primitive interface để biểu diễn phép biến đổi và kiểm tra, đồng thời quản lý I/O ở ranh giới rõ ràng. Lợi ích hiệu năng không phải lý do để bỏ qua hợp đồng về tác dụng phụ.

## 16. Số học primitive vẫn cần bảo đảm tính đúng đắn

Tối ưu boxing không có giá trị nếu kết quả số học bị tràn hoặc làm tròn sai so với nghiệp vụ.

### Cộng int có thể tràn

~~~java
import java.util.stream.IntStream;

class OverflowExamples {
    void demo() {
        int wrapped = IntStream.of(
            Integer.MAX_VALUE, 1
        ).sum();

        long widened = IntStream.of(
            Integer.MAX_VALUE, 1
        ).asLongStream().sum();

        System.out.println(wrapped); // -2147483648
        System.out.println(widened); // 2147483648
    }
}
~~~

`IntStream.sum()` trả `int`, nên kết quả có thể tràn theo số học Java. Nếu nghiệp vụ cần tổng nguyên chính xác trong giới hạn `long`, hãy chuyển sang `LongStream` **trước khi gộp**.

Một `IntBinaryOperator` dùng `Math.addExact` có thể báo tràn:

~~~java
import java.util.function.IntBinaryOperator;

class ExactIntegerAdd {
    IntBinaryOperator safeAdd = Math::addExact;
}
~~~

Nếu kết quả vượt miền `int`, `Math.addExact` ném `ArithmeticException` thay vì âm thầm wrap. Tuy nhiên, khi dùng một phép toán có thể ném lỗi trong `reduce` song song, **thời điểm/phần kết hợp gây lỗi** có thể phụ thuộc cách chia nhóm; cần xem hợp đồng xử lý lỗi và lựa chọn kiểu số phù hợp với bài toán.

### Double không bảo đảm tính kết hợp toán học tuyệt đối

~~~java
class FloatingPointOrder {
    void demo() {
        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        System.out.println((a + b) + c); // 1.0
        System.out.println(a + (b + c)); // 0.0
    }
}
~~~

Do làm tròn số thực nhị phân, phép cộng `double` **không kết hợp tuyệt đối**. Thay đổi cây gộp trong pipeline song song có thể làm kết quả khác nhau ở một số chữ số cuối, dù không có boxing. Một triển khai `DoubleStream.sum()` có thể dùng kỹ thuật cộng bù và không nhất thiết cho kết quả đúng bằng phép gấp số học thủ công theo một thứ tự khác.

Nếu yêu cầu kết quả thập phân chính xác theo quy tắc làm tròn, chọn mô hình số học thích hợp như `BigDecimal` ở lớp tính toán liên quan. Khi đó dữ liệu là đối tượng theo chủ đích; **không nên cố ép mọi phép tính vào `double` để tránh wrapper**.

### Chuyển kiểu và NaN

`DoublePredicate` cần xử lý giá trị đặc biệt nếu miền đầu vào không cho phép:

~~~java
import java.util.function.DoublePredicate;

class ValidMeasurement {
    DoublePredicate finiteAndNonNegative =
        value -> Double.isFinite(value) && value >= 0.0;

    void demo() {
        System.out.println(finiteAndNonNegative.test(2.5)); // true
        System.out.println(finiteAndNonNegative.test(Double.NaN)); // false
        System.out.println(
            finiteAndNonNegative.test(Double.POSITIVE_INFINITY)
        ); // false
    }
}
~~~

Vấn đề chính là **định nghĩa miền giá trị hợp lệ**. Dùng primitive specialization giúp cải thiện hình thức xử lý, không thể thay thế việc xác nhận dữ liệu có đúng yêu cầu không.

## 17. Đo hiệu năng: JIT, warmup, GC và benchmark đáng tin cậy

Boxing là một nguồn chi phí tiềm ẩn, không phải **hằng số bảo đảm** cho mọi chương trình:

- JVM có thể inline lambda và lời gọi interface khi điều kiện phù hợp.
- Wrapper có thể được dùng lại qua cache; JIT có thể loại bỏ một số cấp phát không thoát khỏi phạm vi tính toán.
- Nếu dữ liệu đã là `List<Integer>`, chi phí wrapper của nguồn vẫn còn.
- Nếu thuật toán dành phần lớn thời gian cho I/O, chuyển `Function<Integer,Integer>` sang `IntUnaryOperator` có thể không tạo khác biệt đáng kể.
- Primitive stream cũng có chi phí tạo pipeline, phân nhánh và quản lý traversal; với vài phần tử, một vòng `for` đơn giản có thể dễ đọc và không chậm hơn.

### Vì sao vòng lặp nanoTime đơn giản dễ sai?

Một benchmark tự viết có thể bị nhiễu bởi:

- Chưa **warmup JIT**.
- JVM loại bỏ phép tính nếu kết quả không được sử dụng.
- Biến động do GC, máy đang tải hoặc tốc độ CPU.
- Dữ liệu đầu vào và độ lớn không đại diện workload thật.
- Hai cách viết khác nhau cả **thuật toán**, không chỉ boxing.

Nếu việc tối ưu quan trọng, sử dụng **JMH (Java Microbenchmark Harness)** hoặc một công cụ benchmark phù hợp để kiểm soát warmup, fork, tiêu thụ kết quả và các tham số thí nghiệm.

### Ví dụ khung JMH

Đoạn dưới **cần bổ sung dependency và cấu hình build cho JMH**; nó không phải ví dụ chỉ dùng JDK:

~~~java
import java.util.Arrays;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class PrimitiveBoxingBenchmark {
    @Param({"1000", "100000"})
    public int size;

    private int[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = IntStream.range(0, size).toArray();
    }

    @Benchmark
    public long primitivePipeline() {
        return Arrays.stream(data)
            .mapToLong(n -> n)
            .sum();
    }

    @Benchmark
    public long boxedPipeline() {
        return Arrays.stream(data)
            .boxed()
            .mapToLong(Integer::longValue)
            .sum();
    }
}
~~~

Hai benchmark tạo cùng giá trị tổng, nhưng cách thứ hai có đoạn trung gian `Stream<Integer>`. **Không nên gán sẵn kết quả**: compiler và JVM có thể tối ưu khác nhau theo JDK, dữ liệu và cấu hình. Khi báo cáo, cần ghi phiên bản JDK, thông số máy, kích thước dữ liệu, thời gian, độ biến động và dấu hiệu GC nếu có.

Điểm quyết định vẫn là **end-to-end**. Một tối ưu microbenchmark có thể không hữu ích nếu nó làm API khó đọc hơn, tạo rủi ro số học hoặc không chạm vào phần tốn thời gian nhất của hệ thống.

## 18. Thiết kế API: lúc nào nên chuyên biệt hóa, lúc nào giữ generic?

Giả sử đang thiết kế một API thực thi phép biến đổi cho một lô số:

~~~java
import java.util.function.IntUnaryOperator;

class BatchTransforms {
    static int[] mapInts(
        int[] source,
        IntUnaryOperator transform
    ) {
        int[] result = new int[source.length];
        for (int i = 0; i < source.length; i++) {
            result[i] = transform.applyAsInt(source[i]);
        }
        return result;
    }
}
~~~

Giao diện này phù hợp nếu:

- Đầu vào thật là `int[]`.
- Callback chỉ cần `int → int`.
- Khối dữ liệu đủ lớn hoặc đường xử lý đủ nóng để việc giảm chuyển đổi có ý nghĩa.
- API muốn bộc lộ rõ rằng không có `null` trong từng phần tử `int`.

Nhưng nếu một API xử lý đối tượng nghiệp vụ:

~~~java
import java.util.List;
import java.util.function.Function;

class DomainTransforms {
    record User(String name, boolean active) {}

    static <A, B> List<B> transformAll(
        List<A> source,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream().map(transform).toList();
    }
}
~~~

`Function` generic làm rõ rằng API hỗ trợ **nhiều kiểu đối tượng**, và sự linh hoạt ấy có giá trị hơn việc cố định mọi thứ theo primitive.

### Nguyên tắc chọn

| Câu hỏi | Nếu câu trả lời là… | Ưu tiên |
| --- | --- | --- |
| Dữ liệu đầu vào chủ yếu là `int[]`/`long[]`/`double[]`? | Có | Primitive functional interface và primitive stream |
| Kết quả cần là object nghiệp vụ? | Có | `IntFunction<R>` hoặc `mapToObj` ở điểm chuyển |
| Đầu vào là object nhưng muốn trích số? | Có | `ToIntFunction<T>`, `mapToInt` |
| API cần xử lý nhiều kiểu tham chiếu? | Có | `Function<T,R>`, `Predicate<T>` |
| Cần một giá trị có thể vắng mặt? | Có | `OptionalInt`/`OptionalLong`/`OptionalDouble` hoặc kiểu tùy chọn phù hợp |
| Đang gặp vấn đề bộ nhớ/CPU thật? | Có, đã đo | Chuyên biệt hóa đúng đường đi tốn kém |
| Code chỉ xử lý vài phần tử và cần dễ bảo trì? | Có | Ưu tiên biểu diễn rõ nghĩa trước |

### Overload lambda có thể mơ hồ

Nếu hai overload khác nhau chỉ bằng functional interface nhận callback cùng hình dạng, biểu thức lambda có thể **không đủ kiểu đích để trình biên dịch chọn**:

~~~java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

class AmbiguousOverload {
    static void apply(IntUnaryOperator op) {
        System.out.println(op.applyAsInt(3));
    }

    static void apply(Function<Integer, Integer> fn) {
        System.out.println(fn.apply(3));
    }

    static void demo() {
        // Có thể mơ hồ: hai kiểu đích đều nhận lambda một số.
        // apply(x -> x + 1);

        IntUnaryOperator primitive = x -> x + 1;
        apply(primitive); // Chọn overload IntUnaryOperator.
    }
}
~~~

Đừng thiết kế quá nhiều overload trùng ý nghĩa chỉ để “tối ưu mọi primitive” nếu làm khó người gọi. Đôi khi một tên phương thức riêng như `mapInts` biểu đạt đúng mục đích hơn.

## 19. Bẫy thường gặp khi giảm boxing

### Bẫy 1 — Dùng primitive stream rồi boxed lại quá sớm

~~~java
// Chỉ để tính tổng, không cần bọc lại thành Stream<Integer>:
int sum = IntStream.of(2, 3, 5).sum();

// Thêm wrapper trung gian không cần thiết cho mục tiêu trên:
int another = IntStream.of(2, 3, 5)
    .boxed()
    .mapToInt(Integer::intValue)
    .sum();
~~~

Hai cách cùng trả `10`, nhưng cách thứ hai làm việc chuyển đổi kiểu không đem lại ý nghĩa bổ sung.

### Bẫy 2 — Nghĩ primitive interface loại bỏ khả năng null ở mọi nơi

`IntUnaryOperator` không nhận `null` vì tham số là `int`. Nhưng nguồn `List<Integer>` vẫn có thể chứa `null`; lỗi có thể xảy ra **tại ranh giới unboxing trước khi callback nhận primitive**:

~~~java
import java.util.Arrays;
import java.util.List;

class NullBoundary {
    void demo() {
        List<Integer> values = Arrays.asList(1, null, 3);

        // values.stream().mapToInt(Integer::intValue).sum();
        // Ném NullPointerException khi gặp phần tử null.
    }
}
~~~

Nếu `null` mang ý nghĩa “thiếu dữ liệu”, hãy có quy tắc lọc, báo lỗi hoặc dùng kiểu thích hợp **trước khi unbox**.

### Bẫy 3 — Dùng == để so giá trị wrapper

~~~java
Integer a = Integer.valueOf(1000);
Integer b = Integer.valueOf(1000);

System.out.println(a.equals(b)); // true: bằng giá trị.

// a == b so sánh danh tính tham chiếu, không phải hợp đồng
// so bằng số cho mọi wrapper.
~~~

Wrapper có thể được cache, nên `==` đôi lúc cho kết quả khiến ta tưởng nó đang so giá trị. Với hai wrapper, dùng `equals` (đã xử lý null phù hợp) hoặc chuyển sang primitive khi đúng miền dữ liệu.

### Bẫy 4 — Tối ưu boxing nhưng quên tràn số

`IntStream.sum()` có thể trả kết quả không còn là tổng nguyên toán học khi vượt miền `int`. Đối với tổng lớn, hãy chọn `LongStream`/`BigInteger` hoặc cơ chế báo tràn phù hợp **trước khi** tổng hợp.

### Bẫy 5 — Tạo nhiều lời gọi adapter không cần thiết

Đưa một `IntUnaryOperator` vào API generic có thể đòi hỏi lambda thích ứng:

~~~java
import java.util.List;
import java.util.function.IntUnaryOperator;

class Adapters {
    void demo() {
        IntUnaryOperator doubleIt = n -> n * 2;
        List<Integer> input = List.of(2, 3, 4);

        List<Integer> output = input.stream()
            .map(n -> doubleIt.applyAsInt(n))
            .toList();

        System.out.println(output); // [4, 6, 8]
    }
}
~~~

Hệ API `Stream<Integer>` vẫn xử lý wrapper. Muốn **thật sự xử lý phần lớn pipeline như primitive**, có thể dùng `input.stream().mapToInt(Integer::intValue).map(doubleIt).toArray()` nếu kết quả mong muốn là `int[]`.

### Bẫy 6 — Dùng callback ghi log làm “đếm phần tử chắc chắn”

Một stream có thể dừng sớm hoặc thay cách thực thi, và callback có thể chạy ở luồng khác nếu song song. Nếu muốn đếm số phần tử, dùng `count()`; nếu muốn lưu thông tin, thiết kế bước I/O tường minh thay vì trông đợi `peek` hoặc `map` có hiệu ứng.

### Bẫy 7 — Coi mỗi microbenchmark là lời giải cuối

JVM tối ưu phụ thuộc ngữ cảnh. Nên so dữ liệu thực tế, GC, độ trễ và khả năng bảo trì, không chỉ một kết quả đo lặp ngắn. Ưu tiên **tính đúng đắn và một profile rõ ràng** trước khi hy sinh thiết kế API để giảm boxing.

## 20. Bài tập thực hành

Các bài tập dưới đây khuyến khích dự đoán **kiểu input/output**, số lần chuyển đổi primitive-wrapper và hành vi trước khi chạy. Nếu môi trường hỗ trợ, dùng Java 17 trở lên.

### Bài 1 — Chọn interface đúng

Với mỗi chữ ký, hãy chọn tên interface chuẩn trong `java.util.function`:

1. `int → boolean`.
2. `int → int`.
3. `String → int`.
4. `int → String`.
5. `(int, int) → int`.
6. `() → double`.
7. `(User, int) → void`.
8. `long → int`.

Giải thích vì sao `IntFunction<R>` không phải tên phù hợp cho `String → int`, mặc dù cả hai đều có chữ “int” trong mô tả.

### Bài 2 — So sánh Function và IntUnaryOperator

Viết hai phiên bản nhân đôi số: `Function<Integer, Integer>` và `IntUnaryOperator`. Với mỗi phiên bản, xác định kiểu của tham số/kết quả và nơi compiler có thể cần boxing hoặc unboxing. Giải thích vì sao **không thể đếm số cấp phát chính xác chỉ bằng cách nhìn vào mã nguồn**.

### Bài 3 — Hợp thành predicate và operator

Viết `IntPredicate` kiểm tra số dương, số chẵn và số nhỏ hơn `100`. Hợp thành thành một predicate duy nhất. Sau đó viết hai `IntUnaryOperator` tăng `3` và nhân `4`; so sánh `a.andThen(b)` với `a.compose(b)` cho đầu vào `5`.

### Bài 4 — Trích số từ đối tượng

Tạo record `Book(String title, int pages)` và `List<Book>` mẫu. Dùng `ToIntFunction<Book>` cùng `mapToInt` để tính tổng số trang; chuyển sang `LongStream` nếu muốn tổng kiểu `long`. So sánh với cách dùng `map(Book::pages)` và một `Stream<Integer>`.

### Bài 5 — Xử lý dữ liệu rỗng

Với `IntStream.empty()`, gọi `min()` và `average()`. Xác định kiểu kết quả, trạng thái có giá trị hay không và cách xử lý trường hợp vắng mặt mà **không dùng `-1` làm tín hiệu lỗi** nếu `-1` có thể là dữ liệu hợp lệ.

### Bài 6 — Boxing có chủ đích

Tạo từ các số `1..100`:

- Một `int[]` bình phương bằng `IntStream.map(...).toArray()`.
- Một `List<Integer>` bình phương bằng `IntStream.boxed().toList()` sau khi biến đổi.
- Một `List<String>` có dạng `"n=..."` bằng `IntStream.mapToObj(...)`.

Phân tích ranh giới nào cần wrapper `Integer` và ranh giới nào chỉ cần đối tượng `String`.

### Bài 7 — Tổng số lớn và tràn kiểu

Tính tổng của `Integer.MAX_VALUE` và `1` bằng `IntStream.sum()`, rồi bằng `asLongStream().sum()`. Giải thích vì sao hai kết quả khác nhau. Thử dùng `Math.addExact` và mô tả cách API báo lỗi khi tổng vượt miền.

### Bài 8 — collect primitive và tính kết hợp

Dùng `IntStream.collect` với `IntSummaryStatistics::new`, `IntSummaryStatistics::accept` và `IntSummaryStatistics::combine`. So sánh với `summaryStatistics()`. Giải thích vai trò `ObjIntConsumer` và vì sao một combiner dùng phép trừ không phù hợp với việc gộp thống kê song song.

### Bài 9 — Tác dụng phụ trong parallel stream

Cho một `IntStream.range(0, 10_000).parallel()`. So sánh cách ghi kết quả vào `ArrayList` bên ngoài với cách dùng `map(...).toArray()`. Giải thích về thread safety, thứ tự encounter và lý do primitive specialization **không tự làm callback thuần**.

### Bài 10 — Đề xuất phép đo

Thiết kế một benchmark để so việc tính tổng của `int[]` bằng primitive pipeline và một pipeline đi qua `Stream<Integer>`. Nêu cách chuẩn bị dữ liệu, warmup, số lần đo, tiêu thụ kết quả, độ biến động, GC và JDK version. Giải thích vì sao kết luận chỉ nên áp dụng cho workload và môi trường đã đo.

## 21. Checklist khi thiết kế đường xử lý primitive

Trước khi chọn primitive specialization cho một API hoặc pipeline:

1. **Xác định kiểu dữ liệu thật:** nguồn là `int[]`, `List<Integer>` hay object có trường số?
2. **Đọc hướng biến đổi:** `int → int`, `T → int`, `int → R` hay `(T, int) → void`?
3. **Chọn functional interface đúng:** tránh dùng `Function<Integer,Integer>` theo thói quen nếu giao diện chỉ xử lý primitive.
4. **Đặt ranh giới boxing rõ ràng:** `boxed()` khi thực sự cần generic object, `mapToInt`/`mapToLong` khi quay về đường số.
5. **Xử lý đầu vào thiếu:** dữ liệu nguồn có thể `null` không? Khi unboxing, lỗi sẽ xảy ra ở đâu?
6. **Kiểm tra miền số:** có tràn `int`/`long`, NaN, vô hạn hay sai số `double` không?
7. **Xác minh luật của phép gộp:** `reduce` song song có đúng phép kết hợp và phần tử đơn vị không?
8. **Giữ callback rõ về tác dụng phụ:** không sửa trạng thái chung trong `map`/`filter` chỉ vì API cho phép.
9. **Chọn dạng kết quả thích hợp:** `int[]`, `OptionalInt`, `IntSummaryStatistics`, `List<Integer>` hay object nghiệp vụ?
10. **Đo trước khi khẳng định nhanh hơn:** kiểm tra end-to-end, không chỉ phí một lời gọi lambda.

Không phải mọi ứng dụng cần chuyển sang primitive stream. Nếu phần lớn giá trị là object hoặc dữ liệu có kích thước nhỏ, API generic có thể rõ ràng và đủ nhanh. Nếu xử lý số lượng lớn dữ liệu primitive hoặc đang bị GC/boxing chi phối, các biến thể chuyên biệt là công cụ rất đáng cân nhắc.

## Ghi nhớ

**Các functional interface nguyên thủy trong Java giữ mô hình hàm bậc cao nhưng tránh việc phải truyền `int`, `long` và `double` qua wrapper tại mọi ranh giới.** Hãy chọn `IntPredicate` cho điều kiện, `IntUnaryOperator` cho `int → int`, `IntBinaryOperator` cho phép gộp, `IntFunction<R>` cho `int → R` và `ToIntFunction<T>` cho `T → int`. Những họ `Long...` và `Double...` có ý nghĩa tương ứng.

`IntStream`, `LongStream`, `DoubleStream`, `OptionalInt` và các phép `mapToInt`/`mapToObj`/`boxed` giúp **kiểm soát nơi phải chuyển giữa primitive và object**. Nhưng **giảm boxing không phải bảo đảm tăng tốc vô điều kiện**, cũng không thay thế luật về tính thuần, tính kết hợp, trạng thái dùng chung, phạm vi số hoặc chính sách xử lý lỗi. Trong thiết kế phần mềm, hãy ưu tiên **đúng kiểu, đúng ngữ nghĩa, ranh giới rõ ràng và đo lường có căn cứ**, rồi mới tối ưu các đường xử lý thực sự tốn kém.
