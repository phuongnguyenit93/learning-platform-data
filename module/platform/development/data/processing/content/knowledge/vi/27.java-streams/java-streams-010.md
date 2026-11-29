# Dùng IntStream, LongStream và DoubleStream

Khi xây dựng pipeline **DATA_PROCESSING**, nhiều phép tính xử lý các giá trị nguyên thủy thay vì các object phức tạp: chỉ số của một batch, số lượng bản ghi, đơn giá tính theo cent, thời lượng xử lý, dữ liệu cảm biến và những thống kê như tổng, trung bình, nhỏ nhất, lớn nhất. Java Stream API có ba họ stream chuyên cho kiểu nguyên thủy: **`IntStream`**, **`LongStream`** và **`DoubleStream`**. Chúng cho phép `map`, `filter`, `reduce`, `sum`, `average` và `summaryStatistics` mà không bắt buộc bọc từng giá trị thành `Integer`, `Long` hoặc `Double`.

Chọn đúng primitive stream giúp mã diễn đạt rõ **loại số đang xử lý**, thường giảm chi phí boxing/unboxing ở các đường đi nhiều phần tử, đồng thời cho phép tính toán bằng các phép terminal chuyên biệt. Nhưng primitive streams **không tự giải quyết** tràn số nguyên, sai số `double`, rỗng dữ liệu, side effect trong lambda, state trong streaming, watermark, backpressure hoặc bảo đảm ghi kết quả. Một `LongStream.sum()` vẫn có thể tràn `long`; một `DoubleStream.average()` vẫn có thể gặp `NaN`; một stream vô hạn không có terminal phù hợp vẫn có thể giữ thread mãi.

Trong chương **Java Stream**, bài này xây dựng nền tảng API, minh họa Java 17 đầy đủ và liên hệ trực tiếp với quy trình **đọc → chuẩn hóa → lọc → biến đổi → gom nhóm → join → tổng hợp**, cả batch, streaming và xử lý phân tán. Các ví dụ phân biệt **tính đúng đắn số học**, **ngữ nghĩa dữ liệu** và **khả năng phục hồi**.

> **Nguyên tắc:** dùng `IntStream` cho số nguyên `int`, chỉ số và dữ liệu đo nhỏ; `LongStream` cho số nguyên `long` như số tiền đơn vị nhỏ nhất, offset, thời lượng hay số lượng lớn; `DoubleStream` cho phép đo/số thực chấp nhận sai số theo hợp đồng. Đừng chọn `DoubleStream` làm cách tránh tràn `long` cho tiền: đổi sang số thực có thể làm mất tính chính xác của phép tổng.

## 1. Primitive stream khác `Stream<Integer>` như thế nào?

`Stream<Integer>` lưu **tham chiếu đến object `Integer`**, còn `IntStream` có các phần tử logic kiểu `int`. Tương tự, `LongStream` dùng `long` và `DoubleStream` dùng `double`. Java cung cấp các phương thức terminal và chuyển đổi khác nhau trên từng họ.

| Khía cạnh | `Stream<Integer>` | `IntStream` | `LongStream` | `DoubleStream` |
|---|---|---|---|---|
| Phần tử logic | `Integer` object | `int` | `long` | `double` |
| Boxing per element | Có thể phát sinh | Không bắt buộc | Không bắt buộc | Không bắt buộc |
| Tổng chuyên biệt | `mapToInt(...).sum()` | `sum()` trả `int` | `sum()` trả `long` | `sum()` trả `double` |
| Trung bình | Chuyển sang primitive | `average(): OptionalDouble` | `average(): OptionalDouble` | `average(): OptionalDouble` |
| Min/max | `Optional<Integer>` qua comparator | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| Thống kê | Qua collector/chuyển đổi | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| Dãy chỉ số | Tạo object hoặc dùng range | `range`, `rangeClosed` | `range`, `rangeClosed` | Không có `range` chuẩn |
| Về object | Đã là object stream | `boxed()`, `mapToObj` | `boxed()`, `mapToObj` | `boxed()`, `mapToObj` |

`Stream<T>` phù hợp khi thao tác chủ yếu là trên **record, entity và khóa nhóm**. Primitive stream phù hợp khi giá trị ở bước đó là **một dãy số** và phép toán không cần giữ đối tượng gốc. Có thể chuyển đổi qua lại tại ranh giới rõ ràng thay vì ép tất cả pipeline chỉ dùng một kiểu.

### Ví dụ cùng một phép cộng

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> boxed = List.of(10, 20, 30);
int a = boxed.stream()
    .mapToInt(Integer::intValue)
    .sum();

int b = IntStream.of(10, 20, 30).sum();

if (a != 60 || b != 60) {
    throw new AssertionError("Incorrect sum");
}
```

Cả hai cách đúng với bộ dữ liệu nhỏ. Lợi ích giảm boxing đáng quan tâm khi có nhiều phép biến đổi số học trên một luồng lớn; **không** suy từ ví dụ rằng primitive stream luôn nhanh hơn vòng `for` hoặc stream object trong mọi ứng dụng. Cần benchmark với đúng dữ liệu, JDK, GC, source và terminal operation.

## 2. Tạo `IntStream`, `LongStream` và `DoubleStream` từ nguồn

Những cách tạo thông dụng:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.LongStream;
import java.util.stream.DoubleStream;

IntStream a = IntStream.of(3, 5, 8);
IntStream b = Arrays.stream(new int[] {3, 5, 8});
IntStream c = IntStream.range(0, 3);

LongStream d = LongStream.of(1_000_000_000L, 2L);
LongStream e = Arrays.stream(new long[] {4L, 7L});
LongStream f = LongStream.range(100L, 103L);

DoubleStream g = DoubleStream.of(20.5, 21.75);
DoubleStream h = Arrays.stream(new double[] {0.5, 1.25});

// Mỗi stream là một pipeline dùng một lần.
long countA = a.count();
long countB = b.count();
long countC = c.count();
long countD = d.count();
long countE = e.count();
long countF = f.count();
long countG = g.count();
long countH = h.count();
```

Ở đoạn trên, `count()` là terminal operation: sau đó không được tái sử dụng các biến stream để chạy một terminal khác. Một số stream có thể được tối ưu dựa trên kích thước nguồn và không đi qua mọi lambda nếu không cần; tránh coi side effect trong các bước trung gian là logic bắt buộc.

### Nguồn từ Collection và record

```java
import java.util.List;

record Payment(String eventId, long amountCents) {}
List<Payment> payments = List.of(
    new Payment("p1", 1200L),
    new Payment("p2", 3400L)
);

long cents = payments.stream()
    .mapToLong(Payment::amountCents)
    .sum(); // 4600, nhưng sum() KHÔNG tự phát hiện overflow.
```

Với `Stream<Payment>`, `mapToLong` là ranh giới biến object stream thành primitive stream. Nếu chỉ cần tính số tiền, không cần tạo `List<Long>` trung gian. Nhưng nếu cần nhóm theo khách hàng hoặc giữ `paymentId`, không được làm mất những trường nghiệp vụ trước khi hoàn thành phép group/join.

### Nguồn từ String và Unicode

```java
String text = "A🙂";
long utf16Units = text.chars().count();       // 3 UTF-16 code units.
long unicodeCodePoints = text.codePoints().count(); // 2 code points.
```

`String.chars()` tạo `IntStream` các **UTF-16 code unit**, không đồng nhất với Unicode code point cho ký tự ngoài BMP. `String.codePoints()` tạo các Unicode code point từ surrogate pairs hợp lệ. Đây là phân biệt quan trọng khi kiểm chữ, lọc ký tự hoặc chuẩn hóa dữ liệu văn bản; **cả hai cũng không mặc nhiên đếm grapheme clusters** như người dùng nhìn thấy.

## 3. `range` và `rangeClosed`: ranh giới bao gồm/loại trừ

`IntStream.range(startInclusive, endExclusive)` và `LongStream.range` dùng khoảng **nửa mở**, thường hợp với chỉ số của `List` và khoảng nguồn `[from,to)`.

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int[] zeroToFour = IntStream.range(0, 5).toArray();
int[] oneToFive = IntStream.rangeClosed(1, 5).toArray();
long[] offsets = LongStream.range(100L, 103L).toArray();

if (zeroToFour.length != 5
        || zeroToFour[0] != 0 || zeroToFour[4] != 4
        || oneToFive[0] != 1 || oneToFive[4] != 5
        || offsets.length != 3 || offsets[2] != 102L) {
    throw new AssertionError("Unexpected range boundaries");
}
```

| Phương thức | Ví dụ | Các giá trị |
|---|---|---|
| `IntStream.range(2,5)` | Nửa mở | 2,3,4 |
| `IntStream.rangeClosed(2,5)` | Đóng cả hai đầu | 2,3,4,5 |
| `LongStream.range(100,103)` | Nửa mở `long` | 100,101,102 |
| `LongStream.rangeClosed(100,103)` | Đóng cả hai đầu | 100,101,102,103 |
| `IntStream.range(5,5)` | Rỗng | Không phần tử |
| `IntStream.range(6,3)` | Rỗng | Không phần tử |

### Lỗi off-by-one khi đánh chỉ số

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> ids = List.of("e0", "e1", "e2");

List<String> prefixed = IntStream.range(0, ids.size())
    .mapToObj(i -> i + ":" + ids.get(i))
    .toList();
// [0:e0, 1:e1, 2:e2]
```

**Không** dùng `rangeClosed(0, ids.size())` để index một list vì sẽ gọi `get(size)` và ném `IndexOutOfBoundsException`. `IntStream.range` dùng `int` nên phù hợp kích thước `List` (API `size()` cũng là `int`); còn offset nguồn/broker có thể là `long` và cần `LongStream`.

### Không materialize dãy quá lớn thành List

`LongStream.range(0L, 10_000_000_000L)` mô tả một dãy logic cực lớn; tạo stream không đồng nghĩa đã chứa hàng tỷ phần tử trong RAM, nhưng gọi `boxed().toList()` có thể tiêu tốn bộ nhớ khổng lồ. Dùng `limit`, xử lý theo chunk, giảm số lượng in-flight và terminal có thể tiêu thụ tuần tự; **stream lazy không thay thế backpressure khi đang gọi I/O bất đồng bộ**.

## 4. Các phép trung gian chuyên biệt của primitive streams

Cả ba họ đều có những phép biến đổi kiểu primitive:

| Phép toán | Ý nghĩa | Ví dụ |
|---|---|---|
| `filter(predicate)` | Giữ số thỏa điều kiện | `IntStream.of(1,2,3).filter(x -> x>1)` |
| `map(operator)` | Biến đổi cùng primitive type | `LongStream.of(10,20).map(x -> x*2)` |
| `flatMap(function)` | Một số thành nhiều số | `IntStream.of(1,3).flatMap(x -> IntStream.range(0,x))` |
| `distinct()` | Loại giá trị bằng nhau theo primitive semantics | `IntStream.of(1,1,2).distinct()` |
| `sorted()` | Sắp tăng tự nhiên | `DoubleStream.of(3,1).sorted()` |
| `peek(consumer)` | Hook quan sát khi pipeline tiêu thụ | `peek(System.out::println)` |
| `limit(n)` | Lấy nhiều nhất n phần tử | Hữu ích với nguồn vô hạn |
| `skip(n)` | Bỏ n phần tử đầu | Cẩn trọng trên luồng có thứ tự |
| `takeWhile` / `dropWhile` | Cắt theo điều kiện (Java 9+) | Phụ thuộc encounter order |

Ví dụ biến đổi `IntStream`:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] result = IntStream.of(5, 3, -1, 3, 10, 2)
    .filter(x -> x >= 0)
    .map(x -> Math.multiplyExact(x, 2))
    .distinct()
    .sorted()
    .toArray();

if (!Arrays.equals(result, new int[] {4, 6, 10, 20})) {
    throw new AssertionError("Incorrect primitive pipeline");
}
```

Ở đây `Math.multiplyExact` giúp phát hiện overflow trong phép nhân, thay vì `x*2` cho ra một giá trị `int` bị wrap. Nhưng nếu dữ liệu sau filter có nhiều hơn nhu cầu, chọn `limit` *sau* sort sẽ có ý nghĩa “Top nhỏ nhất”; chọn `limit` *trước* sort chỉ lấy một đoạn đầu nguồn rồi sort đoạn ấy. **Thứ tự các phép toán quyết định kết quả**.

### `flatMap` tạo một dãy con cho mỗi phần tử

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] expanded = IntStream.of(1, 3, 2)
    .flatMap(n -> IntStream.rangeClosed(1, n))
    .toArray();

if (!Arrays.equals(expanded, new int[] {1,1,2,3,1,2})) {
    throw new AssertionError("Wrong flatMap expansion");
}
```

Trong DATA_PROCESSING, `flatMap` có thể tạo nhiều giá trị/candidate từ một bản ghi. Cẩn thận **fan-out**: một event tạo hàng nghìn kết quả có thể làm tăng bộ nhớ và output traffic dù source ít record. Không tự dùng `distinct` để “chữa” duplicate nếu multiplicity là một phần hợp đồng dữ liệu.

### `peek` không phải nơi ghi side effect nghiệp vụ

```java
// KHÔNG dùng peek để update counter hay ghi DB:
// someStream.peek(x -> database.insert(x)).count();
```

API Stream cho phép tối ưu: khi terminal không cần thực sự duyệt pipeline, một số bước trung gian có thể không được thực hiện như lập trình viên tưởng. Trong parallel stream, `peek` có thể chạy ở thread khác và thứ tự không bảo đảm. Dùng `peek` chủ yếu để debug có kiểm soát, không để lưu dedup marker, phát message, tăng doanh thu hoặc xác nhận checkpoint.

## 5. Chuyển giữa ba kiểu nguyên thủy và `Stream<T>`

Các phương thức chuyển đổi thường dùng:

```java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.LongStream;
import java.util.stream.DoubleStream;

// IntStream -> LongStream, DoubleStream, Stream<Integer>.
long wideSum = IntStream.of(1, 2, 3)
    .asLongStream().sum();
double realSum = IntStream.of(1, 2, 3)
    .asDoubleStream().sum();
List<Integer> wrapped = IntStream.of(1, 2, 3)
    .boxed().toList();

// IntStream -> Stream<String>: một phần tử object cho mỗi int.
List<String> labels = IntStream.range(0, 3)
    .mapToObj(i -> "item-" + i).toList();

// LongStream -> Stream<OffsetRange>.
record OffsetRange(long from, long to) {}
List<OffsetRange> chunks = LongStream.range(0, 3)
    .mapToObj(i -> new OffsetRange(i * 10, (i + 1) * 10))
    .toList();

// Stream<String> -> IntStream (đếm độ dài).
int charUnits = List.of("ABC", "DE").stream()
    .mapToInt(String::length)
    .sum();

// LongStream -> DoubleStream; lưu ý precision có thể mất.
DoubleStream doubles = LongStream.of(1L, 2L).asDoubleStream();
double average = doubles.average().orElseThrow();
```

`asLongStream()` của `IntStream` mở rộng `int` sang `long` một cách chính xác. `asDoubleStream()` của `LongStream` chuyển `long` sang `double` có thể **mất độ chính xác** với giá trị lớn hơn vùng số nguyên được biểu diễn chính xác; đừng biến điều này thành một bước tính tiền mặc định.

### Dùng `mapToObj` khi cần giữ ngữ nghĩa bản ghi

```java
record IndexedEvent(int index, String eventId) {}
List<String> eventIds = List.of("e1", "e2", "e3");
List<IndexedEvent> indexed =
    IntStream.range(0, eventIds.size())
        .mapToObj(i -> new IndexedEvent(i, eventIds.get(i)))
        .toList();
```

Một `IntStream` chỉ mang `int`. Khi cần gắn lại **identity, tenant, timestamp, snapshot ID** hay output key, dùng `mapToObj` tạo record bất biến thay vì giữ song song hai list chỉ số và dữ liệu dễ lệch.

### Boxing chỉ ở ranh giới cần thiết

```java
// Cần map kết quả theo một key object -> chuyển sang object Stream:
var indexToSquare = IntStream.range(0, 4)
    .boxed()
    .collect(java.util.stream.Collectors.toUnmodifiableMap(
        i -> i,
        i -> Math.multiplyExact(i, i)
    ));
```

Primitive stream không có `collect(Collectors.toMap(...))` trực tiếp vì signature `collect` của nó dùng primitive consumer/combiner riêng. Khi thực sự cần một map hay group, chuyển sang object stream là hợp lý. **Tránh boxing mọi phần tử chỉ để gọi `sum()` rồi lại unboxing**.

## 6. Terminal operations: tổng, trung bình, min/max và thống kê

| Phép toán | `IntStream` | `LongStream` | `DoubleStream` | Tập rỗng |
|---|---|---|---|---|
| `count()` | `long` | `long` | `long` | 0 |
| `sum()` | `int` | `long` | `double` | 0 theo primitive |
| `average()` | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` | Empty |
| `min()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` | Empty |
| `max()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` | Empty |
| `summaryStatistics()` | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` | Count 0; các chỉ số biên theo API |
| `reduce(identity,operator)` | Cùng primitive | Cùng primitive | Cùng primitive | Identity |
| `toArray()` | `int[]` | `long[]` | `double[]` | Mảng độ dài 0 |

### Kiểm tập rỗng trước khi tính trung bình

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble average = IntStream.empty().average();
if (average.isPresent()) {
    throw new AssertionError("Empty average is not a number");
}

// Khi thiếu dữ liệu là lỗi nghiệp vụ:
// double mustExist = IntStream.empty().average().orElseThrow();

// Khi thiếu dữ liệu là trạng thái hợp lệ:
double displayDefault = IntStream.empty()
    .average().orElse(0.0);
```

Chọn `orElse(0)` chỉ khi nghiệp vụ thực sự muốn **hiển thị 0 cho không có dữ liệu**. Với bảng phân tích, nên phân biệt `count=0, average=missing` với `count>0, average=0`. Nếu dùng 0 tùy tiện sẽ làm lệch thống kê hoặc che mất dữ liệu chưa đến.

### `summaryStatistics` cho nhiều chỉ số trong một lượt duyệt

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics s = IntStream.of(4, 7, 9)
    .summaryStatistics();

if (s.getCount() != 3
        || s.getSum() != 20
        || s.getMin() != 4
        || s.getMax() != 9
        || s.getAverage() != 20.0 / 3) {
    throw new AssertionError("Unexpected statistics");
}
```

Khi cần count, sum, min, max, average trên một stream **không thể replay**, `summaryStatistics` tiện hơn mở nhiều stream. Tuy nhiên `IntSummaryStatistics` và `LongSummaryStatistics` không hứa **bắt overflow** của tổng. Nếu dữ liệu ngoài giới hạn hoặc yêu cầu chính xác tuyệt đối, cần reducer có kiểm tra hoặc kiểu số khác.

### Optional min/max và dữ liệu cảm biến

```java
import java.util.OptionalDouble;
import java.util.stream.DoubleStream;

OptionalDouble minimum = DoubleStream.of(4.5, 2.1, 7.0).min();
if (minimum.isEmpty() || minimum.orElseThrow() != 2.1) {
    throw new AssertionError("Unexpected minimum");
}
```

Với `DoubleStream`, `NaN` và dấu của zero có ngữ nghĩa riêng; không đồng nhất “có OptionalDouble” với “kết quả đo hợp lệ”. Phải kiểm **`Double.isFinite`** nếu contract không cho phép `NaN`/Infinity.

## 7. Tràn số nguyên: `sum()` không tự bảo vệ dữ liệu

`IntStream.sum()` trả `int`, còn `LongStream.sum()` trả `long`. Chúng không có hợp đồng báo lỗi khi tổng vượt phạm vi kiểu dữ liệu, nên có thể cho ra một giá trị **wrap-around** mà không có exception.

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int wrongInt = IntStream.of(Integer.MAX_VALUE, 1).sum();
long wrongLong = LongStream.of(Long.MAX_VALUE, 1L).sum();

if (wrongInt != Integer.MIN_VALUE
        || wrongLong != Long.MIN_VALUE) {
    throw new AssertionError("Unexpected overflow behavior");
}
```

Nếu tính tổng số giao dịch, lượng hàng hoặc tiền bằng cent, một kết quả âm sau overflow có thể làm pipeline xuất báo cáo sai mà vẫn “COMPLETED”. Cần xác định trước **miền dữ liệu, giới hạn tổng và chính sách khi vượt ngưỡng**.

### Mở rộng `int` sang `long` trước khi tính

```java
import java.util.stream.IntStream;

long correct = IntStream.of(Integer.MAX_VALUE, 1)
    .asLongStream().sum();

if (correct != 2_147_483_648L) {
    throw new AssertionError("Unexpected widened sum");
}
```

Điều này giải quyết overflow của `int` khi **tổng vẫn vừa `long`**. Nhưng nếu source đã là `long` hoặc có thể vượt phạm vi `long`, `asLongStream` không giải quyết được; cần kiểm tra tràn hoặc dùng kiểu số chính xác lớn hơn.

### `reduce` với `Math.addExact`

```java
import java.util.stream.LongStream;

long cents = LongStream.of(1000L, 2000L, 3000L)
    .reduce(0L, Math::addExact);

if (cents != 6000L) {
    throw new AssertionError("Wrong total");
}

try {
    LongStream.of(Long.MAX_VALUE, 1L)
        .reduce(0L, Math::addExact);
    throw new AssertionError("Expected arithmetic overflow");
} catch (ArithmeticException expected) {
    // Ghi nhận lỗi numeric overflow; không publish tổng bị wrap.
}
```

**Giới hạn quan trọng:** với reduce song song hoặc với phép tổng chứa giá trị âm và dương cực lớn, `Math.addExact` kiểm **từng phép cộng trung gian**. Có thể phát sinh overflow trên một thứ tự nhóm cộng dù tổng toán học cuối cùng vẫn nằm trong `long`. Nếu cần **đúng bất kể thứ tự xử lý**, dùng `BigInteger`/`BigDecimal` cho accumulation hoặc chứng minh bounds của mọi partial sum, không chỉ “final sum chắc vừa long”.

### Nhân số lượng với đơn giá

```java
long units = 3_000_000L;
long unitPriceCents = 10_000L;
long amountCents = Math.multiplyExact(units, unitPriceCents);

// SAI: (intUnits * intUnitPrice) có thể overflow TRƯỚC khi gán long.
int intUnits = 1_000_000;
int intUnitPrice = 10_000;
long wrong = intUnits * intUnitPrice;

// ĐÚNG khi giá trị cần tính vẫn vừa long:
long correct = Math.multiplyExact(
    (long) intUnits, (long) intUnitPrice
);
```

Ép sang `long` **trước khi nhân**; nếu hai vế vốn là `long`, dùng `Math.multiplyExact` hoặc một kiểu số có phạm vi phù hợp. `wrong` đã bị overflow khi cả hai toán hạng còn là `int`.

## 8. `DoubleStream`: `NaN`, Infinity, sai số và signed zero

`double` theo IEEE 754 là kiểu số thực dấu phẩy động, không thể biểu diễn chính xác mọi phân số thập phân. Đối với đo nhiệt độ, điểm đánh giá hay tín hiệu số, sai số hữu hạn có thể được chấp nhận theo hợp đồng; đối với **giá trị tiền cần đối soát chính xác**, dùng số nguyên theo đơn vị nhỏ nhất hoặc `BigDecimal`.

### Sai số biểu diễn

```java
double x = 0.1;
double y = 0.2;
double z = x + y;

// Không so số thực đo bằng == khi hợp đồng cho phép sai số:
boolean withinTolerance = Math.abs(z - 0.3) < 1.0e-12;
if (!withinTolerance) {
    throw new AssertionError("Unexpected floating-point error");
}
```

Số tiền `0.1` đơn vị cộng `0.2` đơn vị không nên đi qua `DoubleStream` nếu cần chính xác từng đơn vị nhỏ nhất. Có thể dùng `long cents` hoặc `new BigDecimal("0.1")` và `new BigDecimal("0.2")`. **Đừng** đổi `long cents` sang `double` rồi mong giải quyết overflow mà vẫn giữ nguyên giá trị cho mọi số lớn.

### Giá trị không hữu hạn

```java
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.stream.IntStream;

double[] observations = {
    20.0, Double.NaN, 21.5, Double.POSITIVE_INFINITY, 19.5
};

long invalid = IntStream.range(0, observations.length)
    .filter(i -> !Double.isFinite(observations[i]))
    .count();

DoubleSummaryStatistics validStats = Arrays.stream(observations)
    .filter(Double::isFinite)
    .summaryStatistics();

if (invalid != 2
        || validStats.getCount() != 3
        || Math.abs(validStats.getSum() - 61.0) > 1.0e-12
        || Math.abs(validStats.getAverage() - 61.0 / 3.0) > 1.0e-12) {
    throw new AssertionError("Invalid sensor aggregation");
}
```

Trong ví dụ, hai giá trị invalid được **đếm riêng** và chỉ ba giá trị hữu hạn đi vào thống kê. Đây là **chính sách minh họa** chứ không phải quyền tự xóa sensor reading. Một pipeline thật cần quyết định:

- `NaN` biểu diễn lỗi thiết bị, thiếu phép đo hay kết quả phép toán không hợp lệ?
- Infinity do thiết bị tạo, overflow của mô hình hay một giá trị sentinel?
- Có cần lưu **rejected/quarantine** và báo metric cho từng loại không?
- Có được thay missing bằng 0 không, hay phải giữ `countValid` và trạng thái missing?
- Khi đọc giá trị từ nguồn text, `Double.parseDouble` có thể nhận những biểu diễn không hữu hạn; cần validation nghiệp vụ sau parse.

**Chỉ checkpoint/ACK** khi cả dữ liệu hợp lệ và nhánh dữ liệu không hợp lệ bắt buộc được giải quyết theo hợp đồng.

### Tổng `DoubleStream` không bảo đảm cùng bit dưới mọi thứ tự

Phép cộng số thực nói chung **không kết hợp** theo nghĩa số học máy:

\[
(a+b)+c \ne a+(b+c)
\]

với một số bộ `double`. Ví dụ giá trị rất lớn và rất nhỏ có thể khiến thứ tự cộng ảnh hưởng rounding. `DoubleStream.sum()` có thể sử dụng kỹ thuật bù sai số nhưng **không phải một hợp đồng cho kết quả chính xác vô hạn hoặc bit-identical qua mọi kiểu xử lý song song**. Nếu báo cáo cần tái lập từng bit, phải xác định thứ tự reduction, thuật toán số học, số worker và canonical serialization hoặc chọn biểu diễn số khác.

### `NaN`, `min` và số âm 0

```java
import java.util.stream.DoubleStream;

double nanMin = DoubleStream.of(1.0, Double.NaN).min()
    .orElseThrow();
double signedZeroMin = DoubleStream.of(+0.0, -0.0).min()
    .orElseThrow();

if (!Double.isNaN(nanMin)
        || Double.doubleToLongBits(signedZeroMin)
            != Double.doubleToLongBits(-0.0)) {
    throw new AssertionError("Unexpected floating-point ordering");
}
```

API `DoubleStream.min` dùng ngữ nghĩa tương ứng với `Math.min`: `NaN` có thể lan vào kết quả, và `-0.0` được phân biệt với `+0.0` trong so sánh min. Nếu dữ liệu nghiệp vụ không muốn những giá trị này, hãy **normalize/validate** trước, không chỉ gọi `min()` rồi giả định luôn là một phép đo thông thường.

## 9. Số tiền, phần trăm và `BigDecimal` trong pipeline

Ba biểu diễn thường gặp:

| Dữ liệu | Biểu diễn gợi ý | Lý do |
|---|---|---|
| Số sự kiện nhỏ, chỉ số list | `int` | API index và phạm vi đủ |
| Offset/count/số tiền cent trong giới hạn rõ | `long` | Chính xác cho số nguyên; cần guard overflow |
| Số tiền thập phân/currency precision phức tạp | `BigDecimal` | Kiểm rounding/scale theo hợp đồng |
| Nhiệt độ, tín hiệu số, độ lệch thống kê | `double` | Tính toán nhanh, chấp nhận error bounds |
| Số nguyên cực lớn không được tràn | `BigInteger` | Miền số nguyên chính xác mở rộng |

Ví dụ dùng `BigDecimal` để cộng giá trị tiền từ **chuỗi decimal chuẩn**:

```java
import java.math.BigDecimal;
import java.util.List;

List<String> amounts = List.of("0.10", "0.20", "1.35");
BigDecimal total = amounts.stream()
    .map(BigDecimal::new)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

if (total.compareTo(new BigDecimal("1.65")) != 0) {
    throw new AssertionError("Unexpected decimal total");
}
```

`BigDecimal` là object stream chứ không phải primitive stream. Đây là **chủ đích đúng** khi phải ưu tiên decimal precision. Cần định nghĩa currency, scale và `RoundingMode` (ví dụ khi chia/tính tỷ lệ), kiểm việc nhân đơn giá với số lượng và không tự làm tròn riêng từng partial aggregate rồi gộp vì kết quả có thể khác làm tròn cuối.

### Trung bình của các trung bình thường sai

Giả sử:

```text
Group A: 1 record, value=100  -> average=100
Group B: 9 records, value=0    -> average=0
```

Trung bình đúng của 10 record là `10`; trung bình cộng của hai số `100` và `0` là `50` nên sai. Với batch phân tán, truyền **(sum,count)** theo grain và merge sum/count rồi mới chia:

\[
\bar{x}=\frac{\sum_i \mathrm{sum}_i}{\sum_i \mathrm{count}_i}.
\]

Không chỉ truyền `DoubleStream.average()` của từng partition rồi lấy `DoubleStream.of(partitionMeans).average()` trừ khi các partition có **cùng số phần tử** hoặc hợp đồng yêu cầu “mỗi partition một trọng số”.

## 10. Java 17 hoàn chỉnh: primitive streams trong pipeline bán hàng

Ví dụ sau có thể lưu thành **`PrimitiveStreamsPipelineDemo.java`** và chạy với JDK 17. Nó kết hợp:

1. `IntStream.range` đánh chỉ số/chuẩn hóa **5** bản ghi.
2. `Stream<CanonicalSale>` làm giàu theo catalog N:1 có khóa `(tenantId,sku)`.
3. `LongStream` qua `mapToLong` để cộng số tiền cent/số lượng có kiểm overflow.
4. `HashMap` cục bộ để nhóm theo `tenant/category/hour` rồi chụp `Map.copyOf`.
5. `DoubleStream` để tính thống kê nhiệt độ hữu hạn, ghi nhận số giá trị bị loại.
6. `LongStream.range` tạo các chunk `[from,to)` theo offset không chồng lấn.

Đây là **batch demo trong một JVM**, không có network, source offsets bền, checkpoint, late-event correction hay exactly-once sink. Nó minh họa ranh giới dùng primitive stream trong pipeline, **không** tự nhận là distributed engine.

### 10.1. Mã hoàn chỉnh

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public final class PrimitiveStreamsPipelineDemo {
    private PrimitiveStreamsPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {}

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record CanonicalSale(
        String eventId, ProductKey product,
        long units, long amountCents, Instant eventTime
    ) {}

    record EnrichedSale(CanonicalSale sale, String category) {}

    record GroupKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record Totals(long eventCount, long totalCents) {}

    record OffsetChunk(long fromInclusive, long toExclusive) {
        OffsetChunk {
            if (fromInclusive < 0 || toExclusive <= fromInclusive) {
                throw new IllegalArgumentException("Invalid chunk range");
            }
        }
    }

    static CanonicalSale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.eventId() == null || raw.eventId().isBlank()
                || raw.tenantId() == null || raw.sku() == null
                || raw.eventTime() == null
                || raw.units() <= 0 || raw.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Invalid raw sale");
        }
        ProductKey key = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        return new CanonicalSale(
            raw.eventId(), key, raw.units(),
            Math.multiplyExact(raw.units(), raw.unitPriceCents()),
            raw.eventTime()
        );
    }

    static List<CanonicalSale> canonicalize(List<RawSale> rows) {
        List<CanonicalSale> result = IntStream.range(0, rows.size())
            .mapToObj(i -> normalize(rows.get(i)))
            .toList();

        Set<String> ids = new HashSet<>();
        for (CanonicalSale row : result) {
            // Đây là lựa chọn fail-fast khi một batch chứa eventId trùng.
            if (!ids.add(row.eventId())) {
                throw new IllegalStateException(
                    "Duplicate eventId: " + row.eventId()
                );
            }
        }
        return result;
    }

    static List<EnrichedSale> enrich(
            List<CanonicalSale> facts,
            Map<ProductKey, String> catalog) {
        return facts.stream().map(sale -> {
            String category = catalog.get(sale.product());
            if (category == null) {
                throw new IllegalStateException(
                    "Missing reference " + sale.product()
                );
            }
            return new EnrichedSale(sale, category);
        }).toList();
    }

    static Map<GroupKey, Totals> aggregate(
            List<EnrichedSale> enriched) {
        Map<GroupKey, Totals> working = new HashMap<>();
        for (EnrichedSale item : enriched) {
            CanonicalSale sale = item.sale();
            GroupKey key = new GroupKey(
                sale.product().tenantId(), item.category(),
                sale.eventTime().truncatedTo(ChronoUnit.HOURS)
            );
            working.merge(
                key, new Totals(1L, sale.amountCents()),
                (a, b) -> new Totals(
                    Math.addExact(a.eventCount(), b.eventCount()),
                    Math.addExact(a.totalCents(), b.totalCents())
                )
            );
        }
        return Map.copyOf(working);
    }

    static List<OffsetChunk> chunks(long size, long chunkSize) {
        if (size < 0 || chunkSize <= 0) {
            throw new IllegalArgumentException("Invalid size");
        }
        long numberOfChunks = size / chunkSize
            + (size % chunkSize == 0 ? 0 : 1);
        return LongStream.range(0L, numberOfChunks)
            .mapToObj(i -> {
                long from = Math.multiplyExact(i, chunkSize);
                // size-from luôn >= 0; tránh from+chunkSize overflow.
                long to = from + Math.min(chunkSize, size - from);
                return new OffsetChunk(from, to);
            })
            .toList();
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse("2026-11-28T10:10:00Z");
        Instant eleven = Instant.parse("2026-11-28T11:10:00Z");
        List<RawSale> raw = List.of(
            new RawSale("e1", "T1", " sku-a ", 2, 500, ten),
            new RawSale("e2", "T1", "SKU-B", 1, 2500,
                        ten.plus(10, ChronoUnit.MINUTES)),
            new RawSale("e3", "T2", "sku-a", 3, 300,
                        ten.plus(20, ChronoUnit.MINUTES)),
            new RawSale("e4", "T1", "SKU-A", 1, 500, eleven),
            new RawSale("e5", "T1", "SKU-B", 4, 100,
                        ten.plus(40, ChronoUnit.MINUTES))
        );

        Map<ProductKey, String> catalog = Map.of(
            new ProductKey("T1", "SKU-A"), "BOOK",
            new ProductKey("T1", "SKU-B"), "OFFICE",
            new ProductKey("T2", "SKU-A"), "DEVICE"
        );

        List<CanonicalSale> canonical = canonicalize(raw);
        List<EnrichedSale> enriched = enrich(canonical, catalog);
        Map<GroupKey, Totals> results = aggregate(enriched);

        // LongStream: chuyển từ Stream<Record> sang phép cộng số học.
        long revenue = enriched.stream()
            .mapToLong(e -> e.sale().amountCents())
            .reduce(0L, Math::addExact);
        long units = enriched.stream()
            .mapToLong(e -> e.sale().units())
            .reduce(0L, Math::addExact);

        // IntStream: chỉ số của List và thống kê các bản T1.
        long t1Count = IntStream.range(0, canonical.size())
            .filter(i -> canonical.get(i).product()
                .tenantId().equals("T1"))
            .count();

        // DoubleStream: chính sách minh họa bỏ measurement không hữu hạn.
        double[] temperatures = {
            20.0, Double.NaN, 21.5,
            Double.POSITIVE_INFINITY, 19.5
        };
        long invalidReadings = IntStream.range(
            0, temperatures.length
        ).filter(i -> !Double.isFinite(temperatures[i])).count();
        DoubleSummaryStatistics valid = Arrays.stream(temperatures)
            .filter(Double::isFinite)
            .summaryStatistics();

        // LongStream: chia nguồn [0,23) thành các chunk [from,to).
        List<OffsetChunk> ranges = chunks(23L, 10L);

        if (canonical.size() != 5
                || t1Count != 4L
                || revenue != 5300L
                || units != 11L
                || results.size() != 4
                || invalidReadings != 2L
                || valid.getCount() != 3L
                || Math.abs(valid.getAverage() - 61.0 / 3.0)
                       > 1.0e-12
                || !ranges.equals(List.of(
                    new OffsetChunk(0, 10),
                    new OffsetChunk(10, 20),
                    new OffsetChunk(20, 23)
                ))) {
            throw new AssertionError("Incorrect primitive pipeline");
        }

        Instant tenStart = ten.truncatedTo(ChronoUnit.HOURS);
        Instant elevenStart =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (!new Totals(1L, 1000L).equals(results.get(
                new GroupKey("T1", "BOOK", tenStart)))
                || !new Totals(1L, 500L).equals(results.get(
                    new GroupKey("T1", "BOOK", elevenStart)))
                || !new Totals(2L, 2900L).equals(results.get(
                    new GroupKey("T1", "OFFICE", tenStart)))
                || !new Totals(1L, 900L).equals(results.get(
                    new GroupKey("T2", "DEVICE", tenStart)))) {
            throw new AssertionError("Wrong grouped totals");
        }

        System.out.println(
            "5 events, 4 groups, 11 units, 5300 cents"
        );
    }
}
```

### 10.2. Giải thích những ranh giới được lựa chọn

| Bước | Kiểu stream/dữ liệu | Lý do |
|---|---|---|
| Lấy 5 raw rows theo chỉ số | `IntStream.range(...).mapToObj(...)` | Gắn chỉ số vào dữ liệu List; không cần `Stream<Integer>` |
| Chuẩn hóa tên SKU | `String.strip` + `toUpperCase(Locale.ROOT)` | Key canonical cho join, không phải phép số học |
| Dedup trong batch | `HashSet<String>` | Kiểm event identity, không khử theo amount |
| Làm giàu catalog | `Stream<CanonicalSale>` | Cần giữ join key, tenant và timestamp |
| Tổng tiền và lượng | `mapToLong` + `reduce(Math::addExact)` | Tránh boxing, phát hiện overflow |
| Group by hour | `HashMap<GroupKey,Totals>` nội bộ | Giữ grain theo tenant/category/window |
| Phát group result | `Map.copyOf` | Snapshot cấu trúc và immutable value records |
| Tính temperature stats | `Arrays.stream(double[])` | `DoubleStream` phù hợp số thực hữu hạn |
| Đánh dấu invalid sensors | `IntStream.range` + `Double.isFinite` | Không âm thầm mất dấu dữ liệu bị loại |
| Sinh chunks offset | `LongStream.range` + `mapToObj` | Dùng `long` cho vị trí dữ liệu nguồn |

Số tiền `5300 cent` và số lượng `11` có thể đối soát riêng. Map kết quả có bốn key: T1/BOOK/10h = 1000, T1/BOOK/11h = 500, T1/OFFICE/10h = 2900 và T2/DEVICE/10h = 900. Các phép nhóm **phải giữ tenant** trong khóa; chỉ dùng `sku` sẽ có nguy cơ ghép sản phẩm T1 với T2 rồi sai category.

### 10.3. Điều ví dụ chưa thực hiện

- Một số event ID ở batch khác có thể trùng; `HashSet` cục bộ không chống replay liên batch.
- Catalog là snapshot cố định không có version string; production cần `referenceSnapshotId`, activation boundary và temporal/as-of policy khi thay đổi.
- Không có lỗi ngoại vi/sink; muốn ghi kết quả an toàn cần output key/window version, idempotent sink, checkpoint sau commit và xử lý UNKNOWN_COMMIT.
- `Map.copyOf` ở cuối aggregate chỉ freeze structure và `Totals` immutable; không có transaction trên các worker.
- Số liệu nhiệt độ không hữu hạn mới được đếm; production còn phải xử lý nhánh reject/quarantine bền trước khi ack input.
- Không có backpressure, nhiều worker, state/window timer hay late-event correction.
- List raw không quá lớn; trong nguồn thật cần giới hạn chunk size, memory, số futures in-flight và cơ chế replay.

## 11. Dùng `IntStream` cho chỉ số, cờ hợp lệ và cửa sổ dữ liệu

`IntStream.range` có thể thay vòng `for` khi cần **chuyển chỉ số thành output**:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> rows = List.of("good", "bad", "good");
List<Integer> invalidIndexes = IntStream.range(0, rows.size())
    .filter(i -> rows.get(i).equals("bad"))
    .boxed().toList();

if (!invalidIndexes.equals(List.of(1))) {
    throw new AssertionError("Invalid row index");
}
```

Nhưng nếu cần **vị trí gốc từ source** như file line number hoặc Kafka partition offset, chỉ số trong `List` không phải source offset; phải giữ `sourceId,partition,baseOffset` và dùng cộng có kiểm tra:

```java
long baseOffset = 50_000L;
List<Long> sourceOffsets = IntStream.range(0, rows.size())
    .mapToLong(i -> Math.addExact(baseOffset, (long) i))
    .boxed().toList();
```

Ở đây có boxing trong `toList()` vì đầu ra là `List<Long>`; nếu chỉ cần cộng/sàng lọc offset, giữ `LongStream` để tránh boxing.

### Dùng `IntStream` cho kiểm tra cột số nguyên

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

int[] responseCodes = {200, 200, 503, 429, 200};
long failures = IntStream.of(responseCodes)
    .filter(code -> code >= 400)
    .count();
IntSummaryStatistics stats = IntStream.of(responseCodes)
    .summaryStatistics();

if (failures != 2L
        || stats.getCount() != 5L || stats.getMax() != 503) {
    throw new AssertionError("Wrong response code statistics");
}
```

Không dùng trung bình response code làm metric nghiệp vụ nếu số HTTP status chỉ là **mã phân loại**, không phải biến định lượng có phép trung bình hợp lệ. Primitive stream khiến việc tính đơn giản, nhưng **không biến phép toán vô nghĩa thành KPI có nghĩa**.

### Sliding windows theo chỉ số

Một phép tính trung bình trượt độ rộng 3 với dữ liệu nhỏ:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] observations = {2, 4, 6, 8, 10};
int width = 3;
if (width <= 0 || width > observations.length) {
    throw new IllegalArgumentException("Invalid width");
}
double[] rollingAverage =
    IntStream.rangeClosed(0, observations.length - width)
        .mapToDouble(start ->
            Arrays.stream(
                observations, start, start + width
            ).average().orElseThrow()
        )
        .toArray();

if (!Arrays.equals(rollingAverage, new double[] {4.0, 6.0, 8.0})) {
    throw new AssertionError("Wrong rolling averages");
}
```

Đây là **sliding window theo vị trí trong một mảng hữu hạn**, không phải **event-time streaming window**: không có watermark, late events, key partition hoặc pending state. Với dữ liệu lớn, tính lại `width` phần tử cho mọi cửa sổ tốn O(n×width); có thể dùng prefix sums/running sum có kiểm overflow/precision và quản lý cửa sổ theo contract thay vì giả định cứ viết stream ngắn là thuật toán tối ưu.

## 12. `LongStream` cho offset, count và số tiền có giới hạn

Trong xử lý batch/incremental, **offset, số byte và số lượng event lớn** thường vượt phạm vi `int`. `LongStream.range` tạo dãy chỉ số `long` mà không cần `List<Long>`.

### Chia nguồn thành các khoảng `[from,to)`

```java
import java.util.List;
import java.util.stream.LongStream;

record Chunk(long from, long toExclusive) {}

long total = 25L;
long chunkSize = 10L;
long count = total / chunkSize
    + (total % chunkSize == 0 ? 0 : 1);

List<Chunk> chunks = LongStream.range(0L, count)
    .mapToObj(i -> {
        long from = Math.multiplyExact(i, chunkSize);
        long to = from + Math.min(chunkSize, total - from);
        return new Chunk(from, to);
    })
    .toList();

if (!chunks.equals(List.of(
        new Chunk(0, 10),
        new Chunk(10, 20),
        new Chunk(20, 25)))) {
    throw new AssertionError("Incorrect chunks");
}
```

**Tính đúng đắn của khoảng:** tất cả khoảng nửa mở, không có lỗ hổng và không chồng lấn trong ví dụ. Nhưng **tạo danh sách chunk chưa đồng nghĩa xử lý và commit chunk**. Nếu các worker chạy song song, chunk `[20,25)` có thể hoàn tất trước `[10,20)`; checkpoint theo frontier liên tục **không được nhảy qua chunk chưa xác nhận**.

### Reduce partial totals đúng kiểu

```java
import java.util.List;
import java.util.stream.LongStream;

List<Long> partialCents = List.of(1200L, 3400L, 700L);
long totalCents = partialCents.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (totalCents != 5300L) {
    throw new AssertionError("Incorrect cents");
}
```

Với **partial sums** từ nhiều partition, phải bảo đảm mỗi partition/chunk được merge **đúng một lần**. Nếu worker xử lý lại chunk sau sink timeout, cùng partial value có thể xuất hiện hai lần; `LongStream.reduce` không có idempotency key để nhận biết. Cần `(runId,chunkId,groupKey,version)` hoặc other stable effect ID và commit marker trong tầng lưu kết quả.

### Count có thể là `long` nhưng không thay thế uniqueness

`IntStream.count()` trả `long` kể cả khi phần tử là `int`. Nếu dữ liệu có duplicate delivery, `count()` đếm **phần tử stream hiện tại**, không phải unique event ID. Muốn `distinctCount` theo `eventId` thì giữ identity và thiết kế dedup đúng; không dùng `LongStream.distinct()` của số tiền, vì hai giao dịch khác nhau có thể cùng `amountCents`.

### Ranh giới timestamp

Unix timestamp theo epoch millis có thể là `long`; nhưng không nên làm mọi phép tính cửa sổ bằng `offset = millis / 3_600_000` rồi áp mặc định cho múi giờ nghiệp vụ. Hãy xác định **event-time vs processing-time**, UTC vs timezone/locale, daylight saving và window inclusivity. `LongStream` cung cấp miền số, **không tự xác định chính sách thời gian**.

## 13. `DoubleStream` cho thống kê đo lường, không phải mọi loại số

`DoubleStream` phù hợp các phép:

- Thống kê nhiệt độ, độ trễ đo bằng số thực, tín hiệu cảm biến và mô hình số.
- Tính chỉ số có precision/tolerance đã xác định.
- Lọc finite values, min/max/average và các thống kê trên dữ liệu đo.

Nhưng cần phân biệt:

| Câu hỏi | Quy tắc |
|---|---|
| `NaN` có thể có không? | Validation hoặc missing-data policy, không tự gán 0 |
| Infinity có ý nghĩa hợp lệ không? | Nếu không, tách rejected metric/quarantine |
| Có cần kết quả bit-identical khi parallel? | Kiểm soát reduction order/algorithm hoặc chọn representation khác |
| Có cần tính tiền/decimal chính xác? | Dùng `long cents` hoặc `BigDecimal` |
| Dữ liệu rỗng có nghĩa gì? | `average()` trả OptionalDouble empty; không suy ra 0 |
| Có nhiều partition? | Gộp sum/count có tính precision, không lấy trung bình của các trung bình |

### Tính tỷ lệ dựa trên count

```java
import java.util.stream.IntStream;

int[] outcomes = {1, 0, 1, 1, 0}; // 1=success, 0=failure.
long total = outcomes.length;
long successful = IntStream.of(outcomes)
    .filter(value -> value == 1)
    .count();

double rate = total == 0
    ? Double.NaN
    : (double) successful / total;

if (Math.abs(rate - 0.6) > 1.0e-12) {
    throw new AssertionError("Wrong success rate");
}
```

Ở đây `Double.NaN` được dùng trong ví dụ để **biểu diễn rate không xác định khi mẫu rỗng**. Trong dữ liệu đầu ra thực, tốt hơn dùng một kiểu rõ như `OptionalDouble` hoặc result status `NO_DATA`, tùy schema. Nếu rate được đưa vào JSON/database, nhiều định dạng không cho phép `NaN`/Infinity như số thông thường; cần chính sách serialization và validation.

### Không nhân đôi metric do đọc lại

Giả sử cùng một sensor reading được giao lại. `DoubleStream.average()` sẽ tính nó **hai lần** nếu input chứa hai bản sao; hàm average không biết đó là replay. Khi cần “một mẫu đo duy nhất mỗi eventId”, xử lý event identity/version trước, rồi mới tạo `DoubleStream` từ giá trị đã được chấp nhận.

## 14. Stream là một lượt tiêu thụ, không phải Collection

`IntStream`/`LongStream`/`DoubleStream` cũng tuân nguyên tắc **single use**: một terminal operation tiêu thụ stream, không được chạy terminal thứ hai trên cùng pipeline.

```java
import java.util.stream.IntStream;

IntStream numbers = IntStream.of(2, 4, 6);
int sum = numbers.sum();

// SAI: đã tiêu thụ numbers.
// long count = numbers.count(); // Có thể ném IllegalStateException.

// ĐÚNG: tạo pipeline mới hoặc dùng summaryStatistics 1 lần.
var stats = IntStream.of(2, 4, 6).summaryStatistics();
long count = stats.getCount();
```

Một số implementation có thể ném `IllegalStateException` khi cố tái sử dụng; không viết code phụ thuộc chính xác thời điểm ném vì đặc tả stream chỉ cam kết single-use. Nếu nguồn là collection đã snapshot, có thể gọi `source.stream()` mỗi lần; nếu nguồn là reader/network one-shot, phải thiết kế **một terminal** tính đủ chỉ số hoặc materialize/tee dữ liệu theo giới hạn bộ nhớ.

### Stream lazy và lambda chỉ thực sự chạy khi cần

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger seen = new AtomicInteger();
IntStream pipeline = IntStream.range(0, 5)
    .map(x -> {
        seen.incrementAndGet();
        return x * 2;
    });

if (seen.get() != 0) {
    throw new AssertionError("Intermediate op should be lazy");
}

int first = pipeline.findFirst().orElseThrow();
// findFirst() có thể không cần đi qua cả 5 phần tử.
```

**Không** dùng số lần thực thi lambda để ghi event receipt, đếm số input đã xử lý hoặc nâng checkpoint. Terminal `findFirst`/`anyMatch` có thể **short-circuit**; thậm chí `count` trên source biết kích thước có thể tối ưu mà không chạy từng `map`. Chỉ dùng side effect ở những nơi có hợp đồng rõ ràng ngoài stream, hoặc thiết kế terminal collector/reduction đúng.

## 15. Stream vô hạn và thao tác short-circuit

Primitive streams có các nguồn **vô hạn** như `generate`/`iterate`:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int[] firstSquares = IntStream.iterate(
        0, i -> i + 1
    )
    .limit(5)
    .map(i -> Math.multiplyExact(i, i))
    .toArray();

long[] powersOfTwo = LongStream.iterate(
        1L, x -> x <= 16L, x -> x * 2L
    ).toArray();

if (!Arrays.equals(firstSquares, new int[]{0,1,4,9,16})
        || !Arrays.equals(powersOfTwo,
            new long[]{1,2,4,8,16})) {
    throw new AssertionError("Wrong bounded sequences");
}
```

`IntStream.iterate(seed,predicate,next)` với predicate là API Java 9+; trong ví dụ, sequence dừng trước khi `next` vượt 16. Nhưng nếu nguồn không có điều kiện dừng hoặc `limit`, một terminal `toArray()`/`sum()` có thể không kết thúc hoặc tốn tài nguyên quá mức.

### `limit` phải đặt ở đúng vị trí

```java
// Có giới hạn số phần tử từ nguồn:
int[] firstTen = IntStream.iterate(0, i -> i + 1)
    .limit(10)
    .toArray();
```

Với nguồn vô hạn và `distinct()` trên dãy không đổi, `limit` có thể không đạt đủ n phần tử duy nhất; với `sorted()`, phải quan sát đủ nguồn để biết thứ tự, nên `sorted` trước `limit` trên nguồn vô hạn có thể **không hoàn tất**. Thiết kế dừng/giới hạn thực tế không dựa duy nhất vào terminal name.

### `takeWhile` và `dropWhile`

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] prefix = IntStream.of(2, 4, 7, 1, 8)
    .takeWhile(x -> x < 7)
    .toArray(); // [2,4], dừng ở 7.

int[] tail = IntStream.of(2, 4, 7, 1, 8)
    .dropWhile(x -> x < 7)
    .toArray(); // [7,1,8], giữ cả 1 sau ranh giới.

if (!Arrays.equals(prefix, new int[]{2,4})
        || !Arrays.equals(tail, new int[]{7,1,8})) {
    throw new AssertionError("Wrong take/drop while semantics");
}
```

**Không nhầm `takeWhile(predicate)` với `filter(predicate)`.** `takeWhile` lấy **prefix liên tục** của stream có encounter order tới phần tử đầu tiên không thỏa; `filter` duyệt và giữ mọi phần tử thỏa sau đó. Trên stream **unordered/parallel**, các bảo đảm về prefix và hiệu năng cần đọc theo contract cụ thể, không suy rằng sẽ giống một for-loop tuần tự.

## 16. `parallel()` không biến stream thành pipeline phân tán

`IntStream.parallel()`, `LongStream.parallel()` và `DoubleStream.parallel()` cho phép thực thi **song song trong một JVM**. Stream API có thể chia nguồn, chạy các thao tác trên nhiều thread rồi hợp nhất kết quả. Nó **không** tạo hệ thống cluster: không có partition owner giữa máy, không tự có broker offsets, network shuffle, checkpoint state, watermark hoặc exactly-once sink.

```java
import java.util.stream.LongStream;

long sum = LongStream.rangeClosed(1L, 100_000L)
    .parallel()
    .reduce(0L, Math::addExact);

if (sum != 5_000_050_000L) {
    throw new AssertionError("Wrong parallel reduction");
}
```

Phép cộng số nguyên không tràn là phép kết hợp theo toán học và có identity `0`, nên có thể hợp nhất partial sums. `Math.addExact` kiểm overflow, nhưng nếu dữ liệu có số âm/dương cực lớn, **partial sum** có thể tràn tùy cách chia dù tổng cuối nằm trong `long`; muốn bảo đảm độc lập với lịch thực thi, dùng kiểu số rộng hơn hoặc chứng minh bounds.

### Điều kiện cho reduction song song

Reducer song song cần:

1. **Identity đúng**: `0` cho tổng, `1` cho tích (nhưng xét overflow).
2. **Associativity** của combine theo representation được lựa chọn; số thực và overflow có lưu ý riêng.
3. **Không có side effect chia sẻ** hoặc dependency vào thứ tự giữa các element.
4. **Đúng semantics** của các phép filter/map khi chia partition.
5. **Phân biệt partial result và committed result** khi xuất ra ngoài.

### Tránh shared mutable accumulator

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> unsafe = new ArrayList<>();

// KHÔNG làm: nhiều worker cùng add vào ArrayList không đồng bộ:
// IntStream.range(0, 1_000_000)
//     .parallel().forEach(unsafe::add);

// Một cách đúng để tạo kết quả:
List<Integer> safe = IntStream.range(0, 1_000)
    .parallel()
    .boxed()
    .toList();

if (safe.size() != 1_000 || safe.get(0) != 0
        || safe.get(999) != 999) {
    throw new AssertionError("Unexpected encounter order");
}
```

`IntStream.range` có encounter order nên `boxed().toList()` trên ordered stream bảo toàn thứ tự logic. `parallel().forEach(...)` **không bảo đảm thứ tự** và side effect trên `ArrayList` không thread-safe. `forEachOrdered` có thể giữ encounter order khi nguồn có thứ tự, nhưng **không tự làm thao tác I/O bên trong trở nên idempotent hoặc tạo transaction**.

### Tránh suy luận "parallel luôn nhanh hơn"

Parallel stream có overhead tách và ghép tác vụ, scheduler và phối hợp thread. Với dữ liệu ít, hàm rất rẻ hoặc backend I/O chậm, song song có thể **chậm hơn** hoặc tạo áp lực lớn lên DB, downstream API và GC. Không dùng `parallel()` như tham số thay thế cho:

- Số request remote in-flight được giới hạn.
- Hàng đợi bounded và backpressure.
- Partitioning theo key/window và state ownership.
- Output idempotency, checkpoint và retry sau lỗi.

Benchmark cần đo throughput **đã commit bền**, heap, CPU, p95/p99 latency, queue và overload chứ không chỉ thời gian một `sum()` trong RAM.

## 17. `reduce` và `collect` cho thống kê tùy chỉnh

Nếu muốn đồng thời thu được count và sum của một `LongStream` nhưng không cần object per element, có thể dùng **primitive collect**:

```java
import java.util.stream.LongStream;

final class LongTotals {
    long count;
    long sum;

    void add(long value) {
        count = Math.addExact(count, 1L);
        sum = Math.addExact(sum, value);
    }

    void combine(LongTotals other) {
        count = Math.addExact(count, other.count);
        sum = Math.addExact(sum, other.sum);
    }
}

LongTotals totals = LongStream.of(100L, 250L, 150L)
    .collect(LongTotals::new, LongTotals::add, LongTotals::combine);

if (totals.count != 3L || totals.sum != 500L) {
    throw new AssertionError("Incorrect primitive collect");
}
```

`LongStream.collect(supplier, objLongConsumer, biConsumer)` cho mỗi task một **result container riêng** theo contract, sau đó kết hợp bằng combiner. Đây là mutable reduction theo khuôn mẫu chuẩn; **không** dùng một `LongTotals` singleton được chia sẻ cho tất cả worker.

### Khi nào không cần custom collector?

`LongStream.summaryStatistics()` đã có count, sum, min, max, average trong một lượt, nhưng **không hỗ trợ overflow detection tùy chọn**. Nếu chỉ cần số thống kê cơ bản và dữ liệu trong bounds, dùng API có sẵn. Nếu muốn business metrics nhiều chiều hoặc kiểm overflow theo policy, custom accumulator/collector có thể phù hợp hơn.

### `reduce` không thay cho group-by

Primitive stream `LongStream` chỉ mang giá trị `long`. Nếu cần tổng theo `(tenant,category,window)`, hãy giữ record/key cho đến khi group:

```java
import java.util.Map;
import java.util.stream.Collectors;

record Reading(String tenant, long durationMillis) {}
var readings = java.util.List.of(
    new Reading("T1", 100L),
    new Reading("T2", 200L),
    new Reading("T1", 300L)
);

Map<String, Long> perTenant = readings.stream()
    .collect(Collectors.groupingBy(
        Reading::tenant,
        Collectors.summingLong(Reading::durationMillis)
    ));
```

`Collectors.summingLong` là collector tiện dụng nhưng **cũng có nguy cơ tràn `long`**. Nếu cần kiểm chặt, dùng merge có `Math.addExact` hoặc một accumulator chính xác hơn. Và nếu input chứa duplicate delivery, một collector không biết `eventId` có thể cộng cùng event hai lần; kiểm identity trước.

## 18. Boxing/unboxing, chi phí bộ nhớ và lựa chọn tối ưu

Primitive streams tránh tạo wrapper object per element trong các phép toán primitive, tuy nhiên **chi phí thực tế phụ thuộc** JIT, escape analysis, nguồn, collector và kích thước dữ liệu. Chẳng hạn:

```java
import java.util.stream.IntStream;

long efficient = IntStream.range(0, 1_000_000)
    .asLongStream()
    .reduce(0L, Math::addExact);

long potentiallyMoreBoxing = IntStream.range(0, 1_000_000)
    .boxed()
    .mapToLong(Integer::longValue)
    .reduce(0L, Math::addExact);
```

Cả hai tính cùng tổng. Pipeline thứ hai chuyển sang `Integer` rồi quay lại primitive, có thể tăng overhead; không có nghĩa luôn chậm hơn ở mọi JVM. **JIT có thể tối ưu một phần**, nhưng kiểu code không cần boxing thường rõ ràng hơn khi logic là thuần số học.

### Khi nào cần boxing?

Nên chấp nhận boxing khi:

- Cần `Map<Key,Long>` / `List<Integer>` để trả kết quả API.
- Cần grouping theo object key.
- Cần giữ giá trị `null` theo mô hình nullable object (nhưng tốt hơn có result type rõ).
- Cần generic API không có specialization cho primitive.

Không nên giảm số wrapper bằng cách **làm mất identity** của event hoặc chuyển mọi giá trị lớn sang `double`. Tính đúng của business data ưu tiên hơn micro-optimization.

### Thường đo sai điều gì?

| Chỉ đo | Chưa nói được |
|---|---|
| Nanoseconds của `sum()` trên mảng trong heap | Network, disk, parse, validation và sink latency |
| CPU trung bình của worker | Hot key, tail latency, backpressure |
| Số lượng rows đã `map` | Số rows đã commit bền |
| Peak GC trong một benchmark nóng | Khả năng phục hồi, checkpoint/backfill |
| Tốc độ `parallel()` trên máy đơn | Throughput cluster sau shuffle/state/retry |

Nếu một pipeline đọc database rồi tính `mapToLong`, phần đắt có thể là I/O hoặc join/skew, không phải boxing. Hãy đo **allocation rate, GC, throughput, end-to-end confirmed sink, pending bytes** trước khi tối ưu.

## 19. Stream từ I/O: đóng nguồn và xử lý lỗi đọc

Các primitive streams từ mảng và collection thường không cần đóng tài nguyên ngoài. Nhưng một `Stream<String>` từ `Files.lines` giữ **file handle**, và sau `mapToLong` vẫn cần đóng stream gốc. Terminal operation **không mặc nhiên close** mọi nguồn I/O.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long totalCharacterUnits(Path path) throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
            .mapToLong(String::length)
            .reduce(0L, Math::addExact);
    }
}
```

Ví dụ trả tổng **UTF-16 code units** của các dòng, không phải số code point hay số byte của file. Nếu cần Unicode code points, dùng `line.codePoints().count()` theo từng dòng; nếu cần file byte size, dùng API file phù hợp và quyết định có tính newline/encoding hay không.

### Lỗi giữa lúc đang đọc

Trong quá trình terminal operation, lỗi I/O có thể phát sinh **sau khi đã đọc một phần**. Nếu code đã tạo side effect từ những dòng đầu mà lại replay cả file, sink phải idempotent. Nếu chỉ dùng stream để tính aggregate trong RAM rồi ghi **một kết quả sau khi đọc thành công**, có thể tránh partial external effects nhưng vẫn phải kiểm nguồn nhất quán khi file đang thay đổi.

**Không** kết luận nguồn file ổn định chỉ vì stream đã được mở. Nếu file còn thay đổi trong lúc đọc, cần snapshot/copy/lock/manifest hoặc hợp đồng nguồn bảo đảm nhất quán. Với batch có nhiều file, phải chốt một tập file nguồn và version, không trộn lần sửa khác.

### Không đóng stream quá sớm

```java
// Không trả một stream từ Files.lines() sau khi try đã đóng:
// try (Stream<String> lines = Files.lines(path)) {
//     return lines.mapToLong(String::length); // Stream unusable ngoài try.
// }
```

Nên **tiêu thụ trong scope giữ tài nguyên**, hoặc thiết kế abstraction truyền quyền sở hữu resource rõ ràng. Đối với source rất lớn, xử lý theo chunk bounded và giữ error/retry semantics cụ thể thay vì materialize toàn file thành `List`.

## 20. Từ primitive streams tới event-time và window processing

`LongStream` có thể biểu diễn epoch millis, window start và source offsets, nhưng **giá trị là `long` không đủ diễn tả thời gian**. DATA_PROCESSING cần phân biệt:

- **Event-time:** khi sự kiện thực sự xảy ra theo timestamp được chấp nhận.
- **Processing-time:** khi operator xử lý sự kiện.
- **Ingestion-time:** khi hệ nhận dữ liệu.
- **Watermark:** mốc tiến độ event-time cho phép operator quyết định trigger/cleanup theo policy.
- **Allowed lateness:** thời gian cho phép late update hoặc cơ chế correction.

```text
Event e1: eventTime 10:01, arrives 10:02
Event e2: eventTime 10:04, arrives 10:04
Watermark: 10:05 -> emit window [10:00,10:05)
Event e3: eventTime 10:03, arrives 10:06

e3 vẫn thuộc [10:00,10:05), dù đến sau kết quả đầu.
```

Không lấy `LongStream` được sort theo epoch millis rồi coi pipeline streaming đã có window correctness. Dữ liệu có thể đến sai thứ tự, nguồn có thể replay, watermark theo từng partition có thể tiến khác nhau, và output window có thể được cập nhật sau khi phát INITIAL.

### Bucket theo giờ UTC bằng số nguyên

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.stream.LongStream;

List<Instant> times = List.of(
    Instant.parse("2026-11-28T10:01:00Z"),
    Instant.parse("2026-11-28T10:59:59Z"),
    Instant.parse("2026-11-28T11:00:00Z")
);

long[] windowStarts = times.stream()
    .mapToLong(t ->
        t.truncatedTo(ChronoUnit.HOURS).toEpochMilli()
    )
    .toArray();

if (windowStarts.length != 3
        || windowStarts[0] != windowStarts[1]
        || windowStarts[1] == windowStarts[2]) {
    throw new AssertionError("Wrong UTC hour windows");
}
```

Ở đây `LongStream` là cách biểu diễn **số epoch millis sau khi đã xác định bucket**, không phải bộ xử lý window theo event-time. Với timezone nghiệp vụ, daylight saving và các mốc trước epoch, cần policy và API thời gian phù hợp; `Instant.truncatedTo(HOURS)` trong ví dụ đang chốt cửa sổ **UTC giờ cố định**.

### Khi công bố cửa sổ v1, v2 và v3

```text
resultKey=(tenant=T1,group=BOOK,windowStart=10:00,windowEnd=10:05)
v1 INITIAL: count=2, sumCents=3000
v2 UPDATE : count=3, sumCents=4000
v3 FINAL  : count=3, sumCents=4000
```

Nếu downstream đọc ba giá trị `3000,4000,4000` rồi gọi `LongStream.sum()`, tổng `11000` **không phải tổng doanh thu của cửa sổ**. Đây là ba **phiên bản state**, không phải ba giao dịch độc lập. Sink cần versioned UPSERT/changelog, hoặc consumer phải áp retraction/update đúng, chỉ lấy phiên bản đang có hiệu lực.

## 21. Batch, streaming và xử lý phân tán dùng primitive stream đến đâu?

### Batch hữu hạn

Batch có **tập nguồn được chốt** nên thuận lợi cho `IntStream.range` đánh index, `LongStream.range` tạo chunk, và `DoubleStream` thống kê một cột. Nhưng còn cần:

1. Source snapshot/cutoff cố định, không đọc file/bảng đang bị sửa tùy tiện.
2. Validation và rejected branch để không âm thầm lọc mất record.
3. Stable event ID và chunk ID để retry an toàn.
4. Group/join grain đúng, không làm mất tenant, timestamp, reference version.
5. Output snapshot/manifest đã commit trước khi nâng progress/checkpoint.
6. Đối soát count/sum trên cùng snapshot và cùng precision.

```text
Batch input snapshot S1
  -> parse+validate records
  -> record Stream / primitive maps
  -> grouping/join / LongStream reduction
  -> immutable output by group
  -> idempotent sink or transaction
  -> confirmed chunk frontier
```

**Primitive stream thường là một phần tính toán trong batch, không phải ranh giới giao dịch.**

### Streaming liên tục

Java `IntStream`/`LongStream`/`DoubleStream` **không phải message streaming engine**. Stream API chuẩn chủ yếu cung cấp pull-based traversal của một nguồn; nó không tự cung cấp consumer group, distributed offsets, watermark, state backend, retractions hoặc backpressure xuyên broker. Có thể dùng primitive stream **bên trong một micro-batch, timer callback hoặc keyed processing function**, nhưng vòng đời event/state vẫn do ứng dụng/runtime quản lý.

Ví dụ:

```text
Partition consumer receives bounded batch
  -> select values with mapToLong
  -> calculate partial aggregates
  -> merge keyed state with eventId/revision guard
  -> create versioned output
  -> commit sink/checkpoint by runtime protocol
```

Không dùng `LongStream.generate(...).parallel()` làm thay thế hoàn chỉnh cho streaming framework. Nếu source có thời gian chờ, crash/rebalance hoặc cần xử lý muộn, phải có các hợp đồng ngoài Stream API.

### Phân tán nhiều worker

Trên cluster, các worker có thể:

```text
Worker A: LongStream amounts for partition 0 -> partialSumA
Worker B: LongStream amounts for partition 1 -> partialSumB
Worker C: LongStream amounts for partition 2 -> partialSumC
                        |
                        v
      validate partition identity, version and commit receipts
                        |
                        v
           merge exactly one partial per partition
```

Trong một lần chạy, tổng toán học có thể là `partialSumA + partialSumB + partialSumC`. Nhưng:

- Worker A restart và phát lại `partialSumA` thì reducer phải phân biệt **replay** với **một partition hợp lệ mới**.
- Nếu reference snapshot của B khác A/C, partial summaries có thể **không so sánh được**.
- Nếu dùng `double`, thứ tự combine có thể ảnh hưởng rounding; cần precision policy.
- Nếu phép join tạo N:M fan-out, số lượng output tăng theo hợp đồng; không dùng `distinct(amount)` để che duplicate.
- Nếu một partition chưa commit, không chốt result toàn batch theo `maxOffset` của partition khác.

**`parallel()` trên từng worker không tạo nguyên tắc "exactly-once per partition"**. Cần stable partition/chunk key, ownership epoch, idempotent sink, checkpoint và fencing khi rescale.

## 22. Backpressure và lỗi khi kết hợp primitive streams với async I/O

Một pipeline primitive có thể vô tình tạo hàng triệu task:

```java
import java.util.concurrent.CompletableFuture;
import java.util.stream.IntStream;

// Về mặt compile có thể hợp lệ nhưng KHÔNG phù hợp với hàng triệu events:
var futures = IntStream.range(0, 1_000_000)
    .mapToObj(i -> CompletableFuture.supplyAsync(
        () -> Math.multiplyExact(i, 2)
    ))
    .toList();

// .toList() đã tạo rất nhiều future trước khi chờ completion.
// CompletableFuture.allOf(...).join() sau đó KHÔNG giới hạn in-flight.
```

`IntStream.range` lazy nhưng terminal `toList` đã **submit một triệu task**; không có backpressure từ downstream. Nếu các task gọi DB/HTTP, có thể cạn thread/queue/memory hoặc làm downstream overload.

### Thiết kế giới hạn số tác vụ thật sự đang chạy

Các lựa chọn:

- Chia nguồn thành **chunk hữu hạn** và xử lý theo **bounded outstanding chunks**.
- Dùng `ThreadPoolExecutor` có **bounded queue** và rejection policy phù hợp.
- Dùng `Semaphore` để giới hạn **request đang chờ kết quả**, giữ permit đến khi async operation hoàn tất theo contract.
- Nếu nguồn hỗ trợ pause/demand, truyền backpressure ngược tới nguồn.
- Đặt timeout, retry budget/backoff/jitter và xử lý `UNKNOWN_COMMIT` riêng.
- Không ACK/checkpoint dữ liệu chưa được ghi hoặc chuyển giao bền.

**Giới hạn số thread ≠ giới hạn số request remote in-flight** khi lời gọi `writeAsync` trả future rất nhanh. Nếu remote tiếp tục chạy sau khi client timeout, việc thả permit ngay lúc timeout cũng chưa bảo đảm hard cap tại remote; cần giao thức hủy/xác nhận hoặc theo dõi unknown operations.

### Tạo bao nhiêu chunk là đủ?

`LongStream.range(0,chunkCount).mapToObj(...)` có thể sinh dãy chunk, nhưng **không nhất thiết phải thu tất cả vào List** nếu có hàng tỷ chunk. Dùng một scheduler/iterator bounded phát chunk theo demand, lưu tiến độ và metadata commit riêng. Với chunk 1000 rows, luôn có trade-off giữa:

- Quá nhỏ: overhead scheduling/metadata lớn.
- Quá lớn: một retry phải tính lại nhiều và heap/staging tăng.
- Quá nhiều cùng lúc: queue/remote in-flight gây overload.

Benchmark trên **throughput đã commit bền, recovery time, queue bytes và memory**, không chỉ số `mapToLong`/giây.

## 23. Những lỗi thường gặp khi dùng primitive streams

| Mã hoặc giả định | Vì sao nguy hiểm | Hướng xử lý |
|---|---|---|
| `IntStream.sum()` cho tổng có thể rất lớn | Tràn `int` | `asLongStream` khi đủ, `addExact` hoặc `BigInteger` |
| `LongStream.sum()` cho tổng tiền không kiểm bounds | Tràn `long` âm thầm | `reduce(Math::addExact)`, kiểm bounds/decimal |
| `amountDouble = (double) longCents` | Có thể mất số nguyên chính xác | Giữ `long cents` hoặc `BigDecimal` |
| `DoubleStream.average().orElse(0)` | Không dữ liệu bị hiểu là trung bình 0 | Giữ Optional/status/count |
| Lọc `NaN` không báo lỗi | Mất dấu phép đo hỏng | Đếm reject, quarantine theo policy |
| `takeWhile` thay `filter` | Chỉ lấy prefix, bỏ phần hợp lệ ở sau | Chọn phép theo semantics |
| `rangeClosed(0,list.size())` | Index out of bounds | `range(0,list.size())` |
| Dùng `count()` rồi `sum()` trên cùng stream | Stream single-use | Recreate stream hoặc `summaryStatistics` |
| Dùng `peek` để gọi DB | Lazy/short-circuit/parallel không bảo đảm effect | Side effect có transaction/idempotency ngoài stream |
| `parallel().forEach(sharedList::add)` | Data race trên mutable list | Stateless map + collector / owner synchronization |
| `parallel()` mặc định nhanh hơn | Overhead và downstream overload | Benchmark, bounded concurrency |
| `boxed().distinct()` trên số tiền để dedup | Hai event thật có thể cùng amount | Dedup theo event identity |
| Merge partial average bằng average-of-averages | Sai nếu partition sizes khác | Merge sum/count theo trọng số |
| `DoubleStream.sorted()` cho dữ liệu chứa `NaN` | Sort không biến invalid thành valid | Validate finite + missing policy |
| `Stream.toList()` xem là list mutable | Java 17 trả unmodifiable list | Tạo `new ArrayList<>(...)` nếu owner cần sửa |
| `Collectors.toList()` xem là list immutable | Contract không bảo đảm | `Stream.toList()`/`toUnmodifiableList()` |
| `Files.lines` không đóng | Resource leak file handle | `try (Stream<String> lines=...)` |
| `range(...).boxed().toList()` cho tỷ phần dữ liệu cực lớn | Materialization OOM | Lazy bounded processing, chunks |
| `LongStream.range` coi là committed offsets | Chỉ tạo số, không ghi checkpoint | Durable progress/receipts/contiguous frontier |
| `DoubleStream` cho doanh thu window updates v1/v2 | Cộng các phiên bản snapshot | Versioned UPSERT/changelog/retraction |

### Không nhầm lỗi số học với lỗi xử lý phân tán

Nếu kết quả tổng âm do overflow, thêm idempotency sink **không sửa** được giá trị số. Nếu tổng bị nhân do cùng chunk replay, đổi `LongStream.sum` thành `Math.addExact` cũng **không khử duplicate**. Nếu reference join theo thiếu tenant, dùng `parallel()` hay immutable list **không sửa** sai join key. Phân loại và kiểm từng loại lỗi: numeric, identity, grain, state/time, transaction và resource management.

## 24. Ma trận kiểm thử primitive streams trong DATA_PROCESSING

Không chỉ test ví dụ ba phần tử. Một bộ kiểm thử đủ tốt phải xét **tập rỗng, giới hạn kiểu số, null, NaN/Infinity, khóa nhóm, nguồn một lần, parallelism, retry và dữ liệu đến sai thứ tự**.

| Kiểm thử | Input hoặc tình huống | Kỳ vọng |
|---|---|---|
| `IntStream.range` bình thường | `range(0,5)` | 0,1,2,3,4 |
| `rangeClosed` biên | `rangeClosed(0,2)` | 0,1,2 |
| Range rỗng | `range(5,5)`, `range(7,3)` | Không phần tử |
| List indexing | `range(0,list.size())` | Không vượt chỉ số |
| `IntStream.sum` tràn | MAX_VALUE + 1 | Giá trị wrap; code phải chọn xử lý an toàn |
| Widening trước tổng | `asLongStream` của int lớn | Giá trị đúng nếu tổng vừa `long` |
| `LongStream.sum` tràn | MAX_VALUE + 1 | Phát hiện bằng test/không tin sum() như checked sum |
| `Math.addExact` | Tổng vượt `long` | `ArithmeticException`; không publish output sai |
| Nhân giá trị `int` | 1.000.000 × 10.000 | Cast trước nhân hoặc `multiplyExact` |
| `BigDecimal` decimal | 0.10 + 0.20 + 1.35 | Chính xác 1.65 theo scale/rounding policy |
| Average rỗng | `IntStream.empty().average()` | OptionalDouble empty |
| Min rỗng | `LongStream.empty().min()` | OptionalLong empty |
| `DoubleStream` finite | 20,21.5,19.5 | Tổng 61, count 3 theo tolerance |
| Sensor `NaN` | 20,NaN,21 | Không âm thầm coi NaN là 0 |
| Infinity | Giá trị sensor vô hạn | Validation/quarantine hoặc policy riêng |
| `-0.0` | Min của +0.0 và -0.0 | Theo ngữ nghĩa `Math.min` |
| Small floating error | 0.1+0.2 | Không so bằng `==` nếu cần tolerance |
| Parallel `double` | Cùng dữ liệu, số worker khác | Không mặc định bit-identical |
| Primitive-to-object | `mapToObj` | Giữ index/identity và output record |
| Boxing | `boxed()` | Giá trị giữ nguyên, có overhead cần đo |
| Nested group/join | Cùng SKU ở hai tenant | Không trộn tenant |
| Duplicate event ID | Hai event có cùng ID | Phân loại replay/conflict đúng |
| Duplicate N:1 dimension | Hai tham chiếu cùng key | Báo lỗi cardinality, không chọn ngẫu nhiên |
| N:M join | Một fact match nhiều rows | Giữ đúng multiplicity của output |
| Stream single-use | Gọi hai terminal trên cùng stream | Thiết kế không reuse |
| Lazy `map` | Pipeline chưa có terminal | Không thực hiện side effect bắt buộc |
| Short circuit | `findFirst/anyMatch` | Có thể không duyệt mọi phần tử |
| `takeWhile` khác `filter` | Có phần tử thỏa sau phần tử không thỏa | Kết quả khác nhau theo contract |
| Infinite stream | `iterate(...).limit(n)` | Dừng/không materialize vô hạn |
| Parallel shared mutable | `forEach(sharedList::add)` | Không dùng cách không đồng bộ |
| Ordered parallel output | Ordered `range().boxed().toList()` | Giữ encounter order |
| File source | `Files.lines` | Đóng stream đúng scope |
| Chunk range | `LongStream.range` tạo [0,10),... | Không overlap/gap trong definition |
| Chunk completion out of order | Chunk 0,2,3 xong; 1 chưa | Checkpoint frontier không vượt 1 |
| Window late event | INITIAL rồi UPDATE | Không cộng hai tổng snapshot |
| CDC stale version | Revision mới rồi revision cũ | State/output không ghi lùi |
| Stream source replay | Cùng event ID giao lại | Sink/state không double-effect |
| Downstream overload | Một triệu futures/remote calls | Giới hạn in-flight, backpressure |

### Các assert biên bổ sung cho Java 17

Ví dụ độc lập:

```java
import java.util.OptionalDouble;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

if (IntStream.range(5, 5).count() != 0L
        || LongStream.range(10, 7).count() != 0L) {
    throw new AssertionError("Range should be empty");
}

OptionalDouble none = DoubleStream.empty().average();
if (none.isPresent()) {
    throw new AssertionError("Empty average must be absent");
}

boolean overflowDetected = false;
try {
    LongStream.of(Long.MAX_VALUE, 1L)
        .reduce(0L, Math::addExact);
} catch (ArithmeticException expected) {
    overflowDetected = true;
}
if (!overflowDetected) {
    throw new AssertionError("Checked sum did not detect overflow");
}

double[] noisy = {0.0, Double.NaN, Double.NEGATIVE_INFINITY};
long rejected = DoubleStream.of(noisy)
    .filter(x -> !Double.isFinite(x))
    .count();
if (rejected != 2L) {
    throw new AssertionError("Invalid reading count");
}
```

### Test dữ liệu thực phải kiểm tiến độ và output cùng nhau

Một unit test `LongStream.sum()` không chứng minh:

- Một chunk đã được ghi bền trước checkpoint.
- Stream/event ID được dedup đúng qua nhiều lần giao.
- Nhiều worker merge partial sums **mỗi partition đúng một lần**.
- Reference snapshot đồng nhất trên các join workers.
- Late event được cập nhật đúng window đang có hiệu lực.
- `DoubleStream.average()` được xuất với cùng precision/rounding qua engine khác nhau.

Với production, cần test tích hợp: kill process **sau sink commit nhưng trước offset commit**, replay input, đổi số worker, inject network timeout, tạo skew key, validate output theo source snapshot chuẩn, so metrics `attempted/committed/replayed/rejected` và theo dõi memory/backpressure.

## 25. Checklist chọn `IntStream`, `LongStream` hay `DoubleStream`

1. **Dữ liệu là số hay bản ghi?** Nếu cần giữ `tenant,eventId,sku,eventTime`, giữ `Stream<Record>` đến khi thực sự cần phép số.
2. **Miền giá trị?** `int` đủ cho index/small count, `long` đủ cho offset/tiền cent theo bounds, `double` cho phép đo chấp nhận sai số?
3. **Nguồn?** `IntStream.of/range`, `LongStream.range`, `Arrays.stream(double[])`, `Stream<Record>.mapToLong` có phù hợp không?
4. **Biên range?** Dùng `range` nửa mở hay `rangeClosed` bao gồm điểm cuối; có nguy cơ off-by-one không?
5. **Số lượng phần tử có giới hạn?** Không vô tình materialize billions thành `boxed().toList()`?
6. **Tránh boxing không cần thiết?** Đã dùng `mapToInt/mapToLong/mapToDouble` thay vì tạo wrapper list chỉ để `sum` chưa?
7. **Khi nào cần quay về object stream?** Có cần `mapToObj` để gắn lại ID, key, timestamp hoặc dùng collector nhóm không?
8. **Overflow?** Tổng `int/long`, nhân đơn giá và count có bounds và `Math.addExact/multiplyExact` hoặc kiểu số lớn hơn không?
9. **Decimal precision?** Tiền cần `long cents`/`BigDecimal`, không dựa vào `double`?
10. **Tập rỗng?** `average/min/max` trả Optional; có phân biệt no data với value=0 không?
11. **NaN/Infinity?** Có `Double.isFinite`, rejected branch, serialization policy và metric không?
12. **Sai số kết hợp?** Parallel `double` có cần precision/reproducibility/ordering được chỉ định không?
13. **Stream single-use?** Có đang gọi `count`, sau đó `sum` trên cùng stream không?
14. **Lazy/short-circuit?** Có dùng `peek` hoặc `map` để thực hiện side effect bắt buộc bị tối ưu bỏ qua không?
15. **Associative reduction?** `reduce/collect` có identity/combiner đúng, không chia sẻ mutable accumulator trong parallel không?
16. **Group và join cardinality?** Primitive reduction có được thực hiện **sau** khi kiểm tenant/key và fan-out theo hợp đồng không?
17. **Dedup?** Có kiểm `eventId/sourceId/revision`, không dùng `distinct(amount)` để xóa giao dịch thật không?
18. **Event-time?** Đã phân biệt timestamp số với watermark, allowed lateness, session/interval join và update window chưa?
19. **Chunk/progress?** `LongStream.range` chỉ sinh offsets; có commit marker, confirmed frontier và replay không?
20. **I/O source?** `Files.lines`/resource-backed stream có được đóng đúng scope và có snapshot consistency không?
21. **Async/backpressure?** Có bounded in-flight tasks/bytes, retry budget và source pause; không submit vô hạn futures chứ?
22. **Phân tán?** Có partition ownership, source/reference snapshot, checkpoint, idempotent sink và fencing ngoài `parallel()` không?
23. **Kiểm thử?** Đã thử empty, boundary, overflow, non-finite, duplicate ID, parallel, late event, crash/retry và overload chưa?
24. **Đối soát output?** Có so count/sum theo đúng grain/cutoff/units, không cộng INITIAL/UPDATE/FINAL như các khoản độc lập không?

## 26. Kết luận

**`IntStream`, `LongStream` và `DoubleStream`** giúp Java Stream API xử lý hiệu quả và rõ ràng các dãy số nguyên thủy: `IntStream` cho chỉ số, mã đếm và biến đổi `int`; `LongStream` cho offset, lượng lớn và các tổng số nguyên trong giới hạn; `DoubleStream` cho phép đo/số thực với hợp đồng sai số rõ. Những API như `range`, `mapToLong`, `asLongStream`, `boxed`, `mapToObj`, `sum`, `average`, `summaryStatistics` và `reduce` cho phép chuyển đổi giữa các bước xử lý mà không cần boxing ở nơi chỉ dùng số học.

Trong DATA_PROCESSING, chọn primitive stream phải gắn với **độ chính xác và ngữ nghĩa dữ liệu**. `sum()` không tự kiểm overflow; `double` không thay `BigDecimal` cho tiền; `OptionalDouble.empty` không giống trung bình 0; `NaN`/Infinity phải được xử lý rõ; `distinct(amount)` không phải dedup event; và `parallel()` không phải xử lý phân tán có state/checkpoint. Hãy giữ business identity và join/group key khi cần, chụp snapshot/version có thể tái lập, giới hạn tài nguyên, và chỉ chốt tiến độ khi output/nhánh lỗi đã an toàn. Khi các ranh giới ấy được thiết kế đúng, primitive streams trở thành **công cụ tính toán số học gọn, dễ đối soát và phù hợp** trong pipeline batch, streaming và phân tán, thay vì một cách viết ngắn có thể âm thầm làm sai kết quả.
