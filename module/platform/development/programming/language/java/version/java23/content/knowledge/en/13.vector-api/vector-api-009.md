# Phép giảm và chuyển đổi kiểu dữ liệu

Vector API biểu diễn nhiều giá trị cùng kiểu trong một vector gồm các *lane*. Các phép toán theo lane (*lane-wise*) xử lý các vị trí tương ứng của vector, còn phép giảm (*reduction*) kết hợp nhiều lane thành một giá trị scalar. Khi dữ liệu cần chuyển từ kiểu lane này sang kiểu khác, API cung cấp các phép chuyển đổi có quy tắc rõ ràng về kiểu đầu vào, kiểu đầu ra và cách chọn phần kết quả.

Hai nhóm thao tác này thường xuất hiện cùng nhau trong xử lý số liệu: đọc một khối `int`, chuyển các lane sang `long` để tránh tràn số, sau đó giảm các lane thành tổng; hoặc chuyển `int` sang `double` trước khi thực hiện phép tính dấu phẩy động. Hiểu đúng sự khác nhau giữa chuyển đổi giá trị và diễn giải lại bit giúp tránh mất dữ liệu hoặc lấy nhầm một phần lane.

**Trạng thái hiện tại:** Vector API vẫn là API *incubator* trong JDK 27 theo JEP 537 (lần incubator thứ mười hai). API nằm trong module `jdk.incubator.vector`, phải được thêm bằng `--add-modules jdk.incubator.vector` khi biên dịch và chạy. Đây không phải Preview feature nên không cần `--enable-preview`. API chưa final và có thể thay đổi trong các JDK tương lai.

## 1. Lane-wise operation và cross-lane reduction

Một vector chứa số lượng lane cố định. Kiểu lane được quyết định bởi vector subtype:

| Vector | Kiểu dữ liệu của lane |
| --- | --- |
| `ByteVector` | `byte` |
| `ShortVector` | `short` |
| `IntVector` | `int` |
| `LongVector` | `long` |
| `FloatVector` | `float` |
| `DoubleVector` | `double` |

Phép toán lane-wise như `add()`, `mul()` hoặc `compare()` xử lý từng lane tương ứng và thường trả về một vector hoặc mask có cùng species. Ví dụ, `a.add(b)` cộng lane 0 với lane 0, lane 1 với lane 1, v.v.

Phép giảm là phép toán *cross-lane*: nó kết hợp nhiều lane trong cùng một vector thành một giá trị scalar. API cung cấp `reduceLanes()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector values = IntVector.fromArray(IntVector.SPECIES_128,
        new int[] { 4, 7, 2, 9 }, 0);

int total = values.reduceLanes(VectorOperators.ADD);
int largest = values.reduceLanes(VectorOperators.MAX);

System.out.println(total);   // 22
System.out.println(largest); // 9
```

`reduceLanes(ADD)` cộng các lane của một vector; `reduceLanes(MAX)` tìm giá trị lớn nhất. Các toán tử giảm được truyền dưới dạng `VectorOperators.Associative`, ví dụ `ADD`, `MUL`, `MIN`, `MAX`, `AND`, `OR`, `XOR` và `FIRST_NONZERO`, tùy kiểu vector hỗ trợ.

`FIRST_NONZERO` là trường hợp đặc biệt: kết quả là lane khác zero có chỉ số thấp nhất. Không nên suy luận rằng mọi toán tử thuộc nhóm `Associative` đều cho phép đổi thứ tự lane tùy ý; hãy đọc hợp đồng của toán tử cụ thể.

`reduceLanes()` chỉ giảm các lane trong một vector. Nếu dữ liệu nằm trong một mảng dài hơn số lane, chương trình phải lặp qua từng khối vector, cộng các kết quả từng khối vào accumulator, rồi xử lý phần tử còn dư ở cuối mảng.

## 2. Phép giảm có mask

Có thể giảm chỉ những lane được chọn bằng `VectorMask`. Điều này hữu ích khi một điều kiện chỉ đúng với một số phần tử, chẳng hạn chỉ cộng số dương hoặc chỉ tìm giá trị lớn nhất trong các lane hợp lệ.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

IntVector values = IntVector.fromArray(IntVector.SPECIES_128,
        new int[] { -3, 5, 0, 8 }, 0);

VectorMask<Integer> positive = values.compare(VectorOperators.GT, 0);
int positiveTotal = values.reduceLanes(VectorOperators.ADD, positive);

System.out.println(positiveTotal); // 13
```

Mask không thay đổi vector gốc. Nó chỉ xác định lane nào tham gia phép giảm. Với lane bị mask tắt, giá trị không được đưa vào phép giảm.

Nếu không có lane nào được chọn, API trả về giá trị đồng nhất (*identity value*) của toán tử đang dùng:

| Toán tử | Identity với `int` |
| --- | ---: |
| `ADD`, `XOR`, `OR`, `FIRST_NONZERO` | `0` |
| `MUL` | `1` |
| `AND` | `-1` (tất cả bit bằng 1) |
| `MAX` | `Integer.MIN_VALUE` |
| `MIN` | `Integer.MAX_VALUE` |

Với `double`, identity tương ứng của `MAX` là `Double.NEGATIVE_INFINITY`, còn `MIN` là `Double.POSITIVE_INFINITY`. Nếu dùng mask, cần hiểu identity này vì kết quả không nhất thiết là một phần tử thực sự có trong dữ liệu.

## 3. Phép giảm và tính kết hợp của số dấu phẩy động

`reduceLanes()` nhận một toán tử có tính kết hợp để runtime có thể gom các lane theo thứ tự phù hợp. Với số nguyên và các toán tử như `ADD`, `MIN`, `MAX`, kết quả giảm thường không phụ thuộc thứ tự kết hợp, miễn là không xảy ra tràn số làm thay đổi ý nghĩa nghiệp vụ.

Với `float` và `double`, phép cộng và phép nhân dấu phẩy động không có tính kết hợp tuyệt đối do làm tròn. Vì vậy, `reduceLanes(ADD)` hoặc `reduceLanes(MUL)` có thể cộng các lane theo thứ tự khác nhau; kết quả có thể thay đổi đôi chút giữa các lần chạy hoặc kiến trúc.

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.VectorOperators;

DoubleVector samples = DoubleVector.fromArray(DoubleVector.SPECIES_256,
        new double[] { 1.0e16, 1.0, -1.0e16, 3.0 }, 0);

double sum = samples.reduceLanes(VectorOperators.ADD);
System.out.println(sum);
```

Không nên yêu cầu kết quả `double` của phép giảm SIMD phải giống từng bit với một vòng lặp scalar cộng tuần tự. Nếu nghiệp vụ yêu cầu khả năng tái lập tuyệt đối, cần chọn thuật toán cộng có kiểm soát thứ tự hoặc kỹ thuật số học phù hợp, sau đó kiểm thử trên dữ liệu và nền tảng mục tiêu.

Các phép giảm có mask cũng tuân theo quy tắc này. Với `double`, `ADD` trả `+0.0` khi không có lane được chọn; `MUL` trả `1.0`; `MAX` trả `NEGATIVE_INFINITY`; `MIN` trả `POSITIVE_INFINITY`.

## 4. Tránh tràn số khi giảm dữ liệu `int`

Một lỗi dễ gặp là giảm trực tiếp các lane `int` rồi gán kết quả vào `long`:

```java
IntVector values = ...;
long total = values.reduceLanes(VectorOperators.ADD);
```

Phép cộng vẫn được thực hiện theo kiểu `int`; nếu tổng các lane vượt giới hạn `int`, kết quả đã tràn trước khi được mở rộng sang `long`.

`reduceLanesToLong()` cũng không giải quyết được vấn đề này. Theo hợp đồng API, kết quả của nó tương đương với việc gọi `reduceLanes(op)` trước rồi cast kết quả scalar sang `long`. Muốn giảm với miền giá trị rộng hơn, cần chuyển các lane sang `long` trước khi thực hiện phép giảm.

Phương thức `reduceLanesToLong()` hữu ích khi kiểu lane đã phù hợp với phép giảm nhưng cần kết quả scalar kiểu `long`. Tuy nhiên, nếu vector có lane `float` hoặc `double`, việc cast kết quả sang `long` có thể mất độ chính xác hoặc phạm vi như một phép cast thông thường.

Ví dụ dưới đây tính tổng một mảng `int` thành `long`. Mỗi vector `int` được mở rộng thành hai vector `long`; cả hai phần đều được giảm riêng để không bỏ sót lane:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorLongSum {
    static long sum(int[] values) {
        VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
        int bound = species.loopBound(values.length);
        long total = 0L;

        int i = 0;
        for (; i < bound; i += species.length()) {
            IntVector ints = IntVector.fromArray(species, values, i);

            LongVector lower = (LongVector) ints.convert(VectorOperators.I2L, 0);
            LongVector upper = (LongVector) ints.convert(VectorOperators.I2L, 1);

            total += lower.reduceLanes(VectorOperators.ADD);
            total += upper.reduceLanes(VectorOperators.ADD);
        }

        // Xử lý phần đuôi không đủ một vector.
        for (; i < values.length; i++) {
            total += values[i];
        }

        return total;
    }

    public static void main(String[] args) {
        int[] sample = {
                Integer.MAX_VALUE, Integer.MAX_VALUE, -3, 7,
                1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
        };
        System.out.println(sum(sample));
    }
}
```

`IntVector.SPECIES_PREFERRED` chọn species phù hợp với nền tảng hiện tại. `loopBound()` trả về độ dài lớn nhất có thể xử lý bằng các khối đầy đủ; vòng lặp scalar cuối cùng xử lý phần tử còn lại. Cách này không giả định CPU luôn có vector 128, 256 hoặc 512 bit.

Vì `int` có 32 bit còn `long` có 64 bit, phép `I2L` mở rộng số lane logic thành kiểu có kích thước gấp đôi. Một vector `int` có 16 lane sẽ tạo ra 16 giá trị `long` về mặt logic, nhưng mỗi vector `long` cùng shape chỉ chứa 8 lane. Do đó cần `part = 0` để lấy 8 giá trị đầu và `part = 1` để lấy 8 giá trị tiếp theo. Cộng cả hai kết quả mới bao phủ toàn bộ vector đầu vào.

## 5. Chuyển đổi giá trị theo từng lane

`Vector.convert()` thực hiện chuyển đổi giá trị theo từng lane bằng một `VectorOperators.Conversion<E,F>`. `E` là kiểu lane đầu vào (*domain*), `F` là kiểu lane đầu ra (*range*). Conversion operator phải có domain trùng với kiểu lane của vector đầu vào.

Một số conversion operator thường dùng:

| Operator | Chuyển đổi |
| --- | --- |
| `I2L` | `int` sang `long` |
| `I2F` | `int` sang `float` |
| `I2D` | `int` sang `double` |
| `L2D` | `long` sang `double` |
| `F2I` | `float` sang `int` |
| `D2F` | `double` sang `float` |
| `D2L` | `double` sang `long` |

Ví dụ chuyển `int` sang `double`:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector integers = IntVector.fromArray(IntVector.SPECIES_256,
        new int[] { 10, 20, 30, 40, 50, 60, 70, 80 }, 0);

DoubleVector firstPart =
        (DoubleVector) integers.convert(VectorOperators.I2D, 0);
DoubleVector secondPart =
        (DoubleVector) integers.convert(VectorOperators.I2D, 1);

System.out.println(firstPart);  // [10.0, 20.0, 30.0, 40.0]
System.out.println(secondPart); // [50.0, 60.0, 70.0, 80.0]
```

Chuyển từ `int` sang `double` là chính xác vì mọi giá trị `int` đều có thể biểu diễn chính xác trong `double`. Nhưng không phải conversion nào cũng không mất dữ liệu. Ví dụ `long` sang `double` có thể mất độ chính xác vì `double` không biểu diễn chính xác mọi số nguyên 64 bit; `double` sang `float` có thể mất độ chính xác và phạm vi; `float` sang `int` tuân theo quy tắc cast của Java.

## 6. Ý nghĩa của `part` khi lane thay đổi kích thước

Vector có shape cố định, vì vậy việc chuyển lane từ kiểu nhỏ sang kiểu lớn hoặc ngược lại cần quy tắc chọn hoặc chèn một phần kết quả. Tham số `part` điều khiển việc này trong các phép conversion giữ nguyên shape.

### Mở rộng lane: chọn một phần kết quả

Ví dụ `I2L` chuyển lane 32 bit thành 64 bit. Số lane đầu ra trong một vector cùng shape giảm một nửa. `part` chọn phần nào của kết quả logic được giữ lại:

- `part = 0`: chọn nhóm lane đầu.
- `part = 1`: chọn nhóm lane tiếp theo.

Nếu conversion mở rộng theo tỷ lệ lớn hơn, có thể có nhiều giá trị `part` hợp lệ. Các phần còn lại không nằm trong vector đầu ra hiện tại; muốn giữ toàn bộ dữ liệu phải thực hiện đủ các phần và kết hợp chúng theo logic ứng dụng.

### Thu hẹp lane: chèn kết quả vào một phần vector

Khi chuyển `long` sang `int`, số lane đầu ra có thể gấp đôi số lane logic đã chuyển đổi. `part` chọn vị trí chèn các lane kết quả trong vector đầu ra; các lane còn lại được đệm bằng zero theo hợp đồng conversion.

Với phép thu hẹp theo tỷ lệ 2, các phần thường là `part = 0` hoặc `part = -1`. Quy tắc dùng giá trị âm để xác định phần chèn, khác với lựa chọn phần khi mở rộng.

Không nên đoán `part` từ số lane của một CPU cụ thể. Có thể dùng `VectorSpecies.partLimit()` để xác định giới hạn phần hợp lệ cho một cặp species và loại thao tác.

## 7. Phân biệt `convert()`, `convertShape()`, `castShape()` và `reinterpretShape()`

Các phương thức này đều có thể tạo vector với kiểu lane hoặc shape khác, nhưng ý nghĩa không giống nhau:

| Phương thức | Ý nghĩa | Khi nên dùng |
| --- | --- | --- |
| `convert(conversion, part)` | Chuyển đổi giá trị từng lane, giữ nguyên shape của vector | Chuyển kiểu lane và chọn/chèn phần kết quả trong cùng shape |
| `convertShape(conversion, species, part)` | Chuyển đổi giá trị từng lane sang species đích, có thể đổi shape | Khi cần chủ động chọn kiểu lane và shape đầu ra |
| `castShape(species, part)` | Tiện ích dùng quy tắc cast của Java kết hợp thay đổi shape cần thiết | Khi muốn chuyển kiểu theo Java cast semantics và chọn species đích |
| `reinterpretShape(species, part)` | Diễn giải lại các bit theo species đích, không chuyển đổi giá trị số | Khi xử lý biểu diễn bit, định dạng dữ liệu hoặc đóng gói byte |

Nếu đầu vào và đầu ra cùng shape, tài liệu API khuyến nghị dùng `convert()` vì dễ suy luận hơn `convertShape()`. `convertShape()` hữu ích khi shape đích phải được chỉ định rõ, nhưng thay đổi shape có thể phát sinh chi phí di chuyển dữ liệu tùy nền tảng.

### Chuyển đổi giá trị khác với diễn giải lại bit

Giả sử một lane `int` có giá trị số `1065353216`. Chuyển đổi `I2F` tạo ra giá trị `float` tương ứng theo quy tắc cast của Java; diễn giải lại cùng 32 bit đó thành `float` lại tạo ra một giá trị dấu phẩy động khác, vì bit được hiểu như biểu diễn IEEE 754.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

IntVector bits = IntVector.broadcast(IntVector.SPECIES_128, 1065353216);

FloatVector numericConversion =
        (FloatVector) bits.convert(VectorOperators.I2F, 0);
FloatVector bitReinterpretation = bits.viewAsFloatingLanes();

System.out.println(numericConversion);
System.out.println(bitReinterpretation);
```

`convert(I2F, 0)` chuyển giá trị nguyên thành số thực. `viewAsFloatingLanes()` giữ nguyên bit và chỉ đổi cách diễn giải lane. Trong ví dụ này, 1065353216 được diễn giải lại thành `1.0f` theo biểu diễn IEEE 754.

Khi dùng `reinterpretShape()`, cần chú ý quy tắc ghép byte theo little-endian được API quy định và kích thước lane. Phương thức này xử lý nội dung bit, không tương đương với ép kiểu số trong Java. Dùng nhầm reinterpretation thay cho conversion có thể tạo ra giá trị hoàn toàn khác dù kích thước bit giống nhau.

## 8. Chuyển đổi với shape đích cụ thể

Khi cần đổi cả lane type và shape, tạo species đầu ra bằng `VectorSpecies.withLanes()` hoặc chọn species phù hợp:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

IntVector source = IntVector.fromArray(IntVector.SPECIES_512,
        new int[] {
                1, 2, 3, 4, 5, 6, 7, 8,
                9, 10, 11, 12, 13, 14, 15, 16
        }, 0);

VectorSpecies<Double> targetSpecies =
        IntVector.SPECIES_512.withLanes(double.class);

DoubleVector first = (DoubleVector) source.convertShape(
        VectorOperators.I2D, targetSpecies, 0);
DoubleVector second = (DoubleVector) source.convertShape(
        VectorOperators.I2D, targetSpecies, 1);
```

Trong ví dụ, shape đầu ra vẫn là 512 bit nhưng lane có kiểu `double`, vì vậy mỗi vector đích chứa một nửa số lane so với vector `int` nguồn. Nếu chọn species có shape khác, `part` còn phụ thuộc tỷ lệ số byte của species nguồn và đích. Hãy kiểm tra `partLimit()` hoặc tài liệu của phương thức thay vì giả định chỉ có hai phần.

## 9. Kết hợp chuyển đổi và giảm trong pipeline

Một pipeline SIMD thường gồm các bước:

1. Chọn species phù hợp với nền tảng.
2. Nạp một khối dữ liệu vào vector.
3. Chuyển đổi lane nếu cần mở rộng miền giá trị hoặc thay đổi độ chính xác.
4. Thực hiện phép toán lane-wise.
5. Giảm các lane thành một hoặc nhiều giá trị scalar.
6. Cộng kết quả của từng vector vào accumulator và xử lý phần đuôi.

Ví dụ tính tổng bình phương của các giá trị `int` nhưng dùng `long` để giảm nguy cơ tràn trong phép nhân và phép cộng:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static long sumSquares(int[] values) {
    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
    int bound = species.loopBound(values.length);
    long total = 0L;

    int i = 0;
    for (; i < bound; i += species.length()) {
        IntVector input = IntVector.fromArray(species, values, i);

        LongVector low = (LongVector) input.convert(VectorOperators.I2L, 0);
        LongVector high = (LongVector) input.convert(VectorOperators.I2L, 1);

        LongVector lowSquares = low.mul(low);
        LongVector highSquares = high.mul(high);

        total += lowSquares.reduceLanes(VectorOperators.ADD);
        total += highSquares.reduceLanes(VectorOperators.ADD);
    }

    for (; i < values.length; i++) {
        long value = values[i];
        total += value * value;
    }

    return total;
}
```

Mở rộng sang `long` trước khi nhân giúp tránh tràn `int` trong từng lane. Tuy nhiên, `long` vẫn có giới hạn; nếu tổng bình phương có thể vượt `Long.MAX_VALUE`, cần một chiến lược số học khác. Vector API không tự phát hiện hoặc ngăn tràn số nguyên.

## 10. Chọn phép giảm và chuyển đổi phù hợp

| Nhu cầu | Cách làm |
| --- | --- |
| Cộng các lane trong một vector | `reduceLanes(VectorOperators.ADD)` |
| Chỉ giảm lane thỏa điều kiện | `reduceLanes(op, mask)` |
| Tìm min/max của một vector | `reduceLanes(MIN)` / `reduceLanes(MAX)` |
| Giảm mảng dài hơn một vector | Lặp theo `SPECIES_PREFERRED`, giảm từng khối, xử lý phần đuôi |
| Tránh tràn `int` trước phép giảm | Chuyển lane sang `long` trước rồi giảm các phần |
| Chuyển `int` sang `double` | `convert(VectorOperators.I2D, part)` |
| Chuyển lane và giữ shape đích tùy chọn | `convertShape(conversion, species, part)` |
| Cast theo quy tắc Java và đổi shape | `castShape(species, part)` |
| Giữ nguyên bit nhưng đổi kiểu diễn giải | `reinterpretShape()` hoặc `viewAsFloatingLanes()` / `viewAsIntegralLanes()` |

Trước khi chọn phép toán, hãy xác định kiểu scalar cuối cùng mà nghiệp vụ cần, phạm vi giá trị có thể xuất hiện, số lane hợp lệ và mức độ chính xác cần giữ. Với số nguyên, kiểm tra nguy cơ tràn trước khi giảm. Với số dấu phẩy động, chấp nhận rằng thứ tự giảm có thể làm thay đổi kết quả làm tròn. Với chuyển đổi, phân biệt rõ value conversion và bit reinterpretation.

## 11. Trạng thái theo phiên bản Java

Vector API được phát triển qua nhiều lần incubator:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 16 | JEP 338 | Incubator lần đầu |
| Java 17 | JEP 414 | Incubator lần thứ hai |
| Java 18 | JEP 417 | Incubator lần thứ ba |
| Java 19 | JEP 426 | Incubator lần thứ tư |
| Java 20 | JEP 438 | Incubator lần thứ năm |
| Java 21 | JEP 448 | Incubator lần thứ sáu |
| Java 22 | JEP 460 | Incubator lần thứ bảy |
| Java 23 | JEP 469 | Incubator lần thứ tám |
| Java 24 | JEP 489 | Incubator lần thứ chín |
| Java 25 | JEP 508 | Incubator lần thứ mười |
| Java 26 | JEP 529 | Incubator lần thứ mười một |
| Java 27 | JEP 537 | Incubator lần thứ mười hai |

JDK 27 tiếp tục incubate Vector API theo JEP 537. API vẫn ở module `jdk.incubator.vector`, chưa phải API Java SE final. Khi dùng, cần thêm module lúc biên dịch và chạy:

```shell
javac --add-modules jdk.incubator.vector VectorLongSum.java
java --add-modules jdk.incubator.vector VectorLongSum
```

Nếu dự án dùng module system, khai báo dependency module:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Không cần `--enable-preview` cho Vector API vì đây là incubator module, không phải Preview language feature. Do API chưa final, cần kiểm tra lại tài liệu của JDK đích khi nâng cấp và tránh để API incubator trở thành hợp đồng công khai khó thay đổi của thư viện dùng rộng rãi.

## Tài liệu tham khảo

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — trạng thái incubator của Vector API trong Java 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — xác nhận Vector API tiếp tục là incubator module.
- [Package `jdk.incubator.vector` (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — tổng quan Vector API, species và các vector subtype.
- [Vector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — reduction, conversion, shape, lane và reinterpretation.
- [IntVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) và [LongVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html) — các phép giảm và thao tác theo kiểu lane.
- [DoubleVector (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html) — hành vi giảm dấu phẩy động và các giá trị identity.
- [VectorOperators.Conversion (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.Conversion.html) — domain/range type, cast conversion và bit reinterpretation.
- [VectorSpecies (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, `SPECIES_PREFERRED`, `loopBound()`, `partLimit()` và `withLanes()`.
