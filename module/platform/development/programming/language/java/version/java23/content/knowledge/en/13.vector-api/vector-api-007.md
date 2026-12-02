# Phép toán trên lane, so sánh và `VectorMask`

> Cập nhật ngày 29-11-2026. Vector API vẫn là incubating API, chưa phải API Java SE ổn định. JDK 27 là bản GA mới nhất và mang Vector API ở lần incubator thứ 12 theo JEP 537. JDK 28 Early Access hiện vẫn đánh dấu module `jdk.incubator.vector` là incubating. Các ví dụ trong bài dùng API JDK 27; không cần `--enable-preview`, nhưng phải thêm module `jdk.incubator.vector` khi biên dịch và chạy.

Vector API cho phép biểu diễn nhiều phép tính trên các phần tử cùng kiểu bằng một lệnh ở mức Java. Một vector gồm nhiều *lane*; mỗi lane chứa một giá trị primitive như `int`, `long`, `float` hoặc `double`. Với phần cứng và JIT phù hợp, một phép toán trên vector có thể được biên dịch thành lệnh SIMD (Single Instruction, Multiple Data), xử lý nhiều lane trong cùng một phép toán.

Chủ đề này tập trung vào ba thao tác thường đi cùng nhau: thực hiện phép toán theo từng lane, so sánh các lane để tạo điều kiện lựa chọn, và dùng `VectorMask` để kết hợp điều kiện hoặc giới hạn những lane được xử lý.

## 1. Vector, lane và species

`Vector<E>` là kiểu cơ sở của API. Các lớp cụ thể như `IntVector`, `LongVector`, `FloatVector` và `DoubleVector` biểu diễn vector có lane thuộc kiểu primitive tương ứng. Tham số generic `E` là kiểu wrapper tương ứng; ví dụ `IntVector` có thể được xem là `Vector<Integer>`, nhưng giá trị bên trong lane vẫn là `int`, không phải các đối tượng `Integer` được boxing.

Một vector có số lane cố định. Số lane phụ thuộc vào kiểu phần tử và kích thước vector. Cùng một kiểu phần tử có thể có nhiều kích thước vector khác nhau tùy phần cứng. Cặp kiểu phần tử và kích thước được biểu diễn bởi `VectorSpecies<E>`.

Với mã có khả năng chạy trên nhiều CPU, nên chọn species được runtime đề xuất:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class VectorSetup {
    static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void printShape() {
        System.out.println("Số lane: " + SPECIES.length());
        System.out.println("Số bit: " + SPECIES.vectorBitSize());
    }
}
```

Không nên mặc định một vector luôn có 4, 8 hoặc 16 lane. `SPECIES_PREFERRED` cho phép mã thích nghi với kích thước phù hợp trên nền tảng đang chạy. Các vector tham gia cùng một phép toán theo lane phải có species tương thích; cách đơn giản nhất là tạo chúng từ cùng một species.

## 2. Phép toán trên từng lane

Phần lớn phép toán cơ bản của Vector API là *lane-wise*: toán tử primitive được áp dụng độc lập cho từng cặp lane có cùng chỉ số. Kết quả là một vector mới cùng species.

```java
import jdk.incubator.vector.IntVector;

class LaneArithmetic {
    static IntVector calculate(IntVector left, IntVector right) {
        // Với mỗi lane i: result[i] = (left[i] + right[i]) * 2
        return left.add(right).mul(2);
    }
}
```

Nếu hai vector có các lane `[1, 2, 3, 4]` và `[10, 20, 30, 40]`, phép `add` tạo kết quả `[11, 22, 33, 44]`. Tiếp theo `mul(2)` tạo `[22, 44, 66, 88]`. Đây là phép toán theo lane; lane thứ `i` chỉ kết hợp với lane thứ `i` của vector còn lại.

Các phương thức có tên như `add`, `sub`, `mul`, `min` và `max` là cách viết dễ đọc cho những phép toán phổ biến. API cũng cung cấp phương thức tổng quát `lanewise(...)` cùng các toán tử trong `VectorOperators`, ví dụ:

```java
import jdk.incubator.vector.VectorOperators;

IntVector sum1 = left.add(right);
IntVector sum2 = left.lanewise(VectorOperators.ADD, right);
```

Hai biểu thức trên mô tả cùng một phép cộng theo lane. Dùng phương thức có tên khi có sẵn để mã rõ ràng; dùng `lanewise` khi cần một operator token tổng quát hoặc khi thao tác không có phương thức tiện ích tương ứng.

## 3. So sánh lane tạo ra `VectorMask`

So sánh hai vector không tạo ra `Vector<Boolean>`. Thay vào đó, nó trả về một `VectorMask<E>`, trong đó mỗi lane là một bit điều kiện tương ứng với phép so sánh ở lane đó.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

class LaneComparison {
    static VectorMask<Integer> findGreaterThan(IntVector values, int limit) {
        return values.compare(VectorOperators.GT, limit);
    }
}
```

`VectorOperators.GT` là toán tử lớn hơn (`>`). Với vector `[4, 12, 7, 20]` và `limit = 10`, mask kết quả tương ứng là `[false, true, false, true]`. Các toán tử so sánh thường dùng khác gồm `LT`, `LE`, `EQ`, `NE` và `GE`.

Một số phép so sánh phổ biến còn có phương thức tiện ích như `lt(...)` và `eq(...)`. Phương thức `compare(...)` hữu ích khi muốn chọn toán tử thông qua `VectorOperators.Comparison` hoặc khi cần overload có mask.

```java
VectorMask<Integer> greater = values.compare(VectorOperators.GT, 10);
VectorMask<Integer> equal = values.compare(VectorOperators.EQ, 10);
VectorMask<Integer> less = values.lt(10);
```

Các biến `greater`, `equal` và `less` là những mask riêng. Chúng có cùng số lane với vector nguồn và mỗi vị trí thể hiện kết quả kiểm tra của lane tương ứng.

## 4. `VectorMask` là gì?

`VectorMask<E>` là một chuỗi bất biến các giá trị boolean, tương thích với vector có cùng element type và shape. Một lane được gọi là *set* khi giá trị là `true`; lane *unset* có giá trị `false`.

Mask có thể được tạo từ phép so sánh, từ mảng boolean, từ các giá trị boolean tường minh hoặc từ một bit mask dạng `long`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

class MaskCreation {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static VectorMask<Integer> fromArray(boolean[] flags) {
        return VectorMask.fromArray(SPECIES, flags, 0);
    }

    static VectorMask<Integer> fromValues() {
        boolean[] flags = new boolean[SPECIES.length()];
        flags[0] = true;
        return VectorMask.fromValues(SPECIES, flags);
    }
}
```

Với `fromValues`, số boolean truyền vào phải bằng `SPECIES.length()`. Do số lane của `SPECIES_PREFERRED` phụ thuộc CPU, không nên viết cứng danh sách bốn hoặc tám boolean trong mã cần chạy đa nền tảng. Trong ứng dụng thực tế, thường nên tạo mask từ kết quả so sánh hoặc từ `SPECIES.indexInRange(...)`.

### Kết hợp điều kiện mask

`VectorMask` hỗ trợ các phép logic theo từng lane:

| Phương thức | Ý nghĩa |
| --- | --- |
| `and(mask)` | Cả hai mask cùng set tại lane đó |
| `or(mask)` | Ít nhất một mask set tại lane đó |
| `xor(mask)` | Hai mask khác trạng thái tại lane đó |
| `not()` | Đảo set thành unset và ngược lại |
| `andNot(mask)` | `a & ~b` theo từng lane |
| `eq(mask)` | Kiểm tra hai mask có cùng trạng thái ở từng lane |

Ví dụ chọn các giá trị nằm trong khoảng từ 10 đến 100:

```java
VectorMask<Integer> atLeastTen = values.compare(VectorOperators.GE, 10);
VectorMask<Integer> atMostHundred = values.compare(VectorOperators.LE, 100);
VectorMask<Integer> inRange = atLeastTen.and(atMostHundred);
```

Nếu `values` chứa `[4, 12, 70, 120]`, `inRange` có các lane `[false, true, true, false]`. Phép `and` kết hợp hai điều kiện tại cùng chỉ số lane, không ghép các lane khác vị trí.

### Đọc trạng thái của mask

Sau khi có mask, có thể kiểm tra nhanh điều kiện mà không cần chuyển toàn bộ mask thành mảng:

```java
boolean hasMatch = inRange.anyTrue();
boolean everyLaneMatches = inRange.allTrue();
int matchedLanes = inRange.trueCount();
int firstMatch = inRange.firstTrue();
int lastMatch = inRange.lastTrue();
```

- `anyTrue()` trả về `true` nếu có ít nhất một lane được set.
- `allTrue()` trả về `true` nếu mọi lane đều được set.
- `trueCount()` đếm số lane được set.
- `firstTrue()` trả về chỉ số lane đầu tiên được set; nếu không có lane nào, trả về `mask.length()`.
- `lastTrue()` trả về chỉ số lane cuối cùng được set; nếu không có lane nào, trả về `-1`.
- `laneIsSet(i)` kiểm tra riêng một lane.

Không nên so sánh mask bằng `==`. `VectorMask` là value-based class; nếu cần so sánh giá trị, dùng `equals(...)` hoặc các phép logic mask phù hợp.

## 5. Dùng mask để chọn và thay thế lane bằng `blend`

`blend` chọn giá trị từ vector thứ hai hoặc một scalar tại các lane được set trong mask. Những lane unset giữ nguyên giá trị của vector nhận lời gọi.

```java
IntVector values = ...;
VectorMask<Integer> negative = values.compare(VectorOperators.LT, 0);

// Lane âm được thay bằng 0; lane còn lại giữ nguyên.
IntVector nonNegative = values.blend(0, negative);
```

Với vector `[-5, 8, -2, 10]`, mask `negative` là `[true, false, true, false]` và kết quả `nonNegative` là `[0, 8, 0, 10]`.

Có thể chọn giữa hai vector theo cùng một mask:

```java
IntVector selected = first.blend(second, condition);
```

Tại lane set, kết quả lấy giá trị từ `second`; tại lane unset, kết quả giữ giá trị từ `first`. Đây là cách biểu diễn lựa chọn theo điều kiện mà không cần lặp từng lane trong Java.

## 6. Masked operations và ý nghĩa của lane không được chọn

Nhiều phép toán vector có overload nhận `VectorMask` ở tham số cuối. Phép toán chỉ thực hiện tại các lane được set. Lane unset bị bỏ qua, giúp biểu diễn điều kiện mà vẫn giữ cách xử lý SIMD.

Hành vi của lane unset phụ thuộc loại thao tác:

- Với phép toán số học hoặc logic masked như `add(other, mask)`, lane unset giữ giá trị ban đầu từ vector nhận lời gọi.
- Với phép so sánh masked, lane tương ứng trong mask kết quả sẽ unset.
- Với masked load từ mảng, lane unset không đọc bộ nhớ và được điền giá trị mặc định bằng 0.
- Với masked store vào mảng, lane unset không ghi dữ liệu; vị trí đích được giữ nguyên.

Ví dụ chỉ cộng ở các lane được chọn:

```java
IntVector result = left.add(right, condition);
```

Tại lane được set, `result[i] = left[i] + right[i]`. Tại lane unset, `result[i]` giữ `left[i]`. Đây là khác biệt quan trọng khi so sánh masked arithmetic với `blend`: cả hai đều điều khiển lane, nhưng quy tắc kết quả ở lane không hoạt động được mô tả theo từng phương thức.

## 7. Xử lý phần tử cuối mảng bằng `VectorMask`

Một mảng thường không có độ dài là bội số của số lane. Nếu vòng lặp luôn đọc đủ một vector ở mỗi bước, lần cuối có thể truy cập vượt giới hạn mảng. Có hai cách phổ biến để xử lý phần dư:

1. Dùng `SPECIES.loopBound(length)` để chạy các vector đầy đủ, sau đó xử lý phần đuôi bằng vòng lặp scalar.
2. Dùng `SPECIES.indexInRange(offset, length)` để tạo mask cho lần lặp cuối, rồi masked load/store chỉ ở những lane có chỉ số hợp lệ.

Ví dụ sau dùng cách thứ hai để thay mọi số âm bằng 0 và giới hạn số lớn hơn 100 về 100:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorMaskDemo {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void clamp(int[] source, int[] target) {
        if (source.length != target.length) {
            throw new IllegalArgumentException("Hai mảng phải có cùng độ dài");
        }

        for (int i = 0; i < source.length; i += SPECIES.length()) {
            VectorMask<Integer> inRange = SPECIES.indexInRange(i, source.length);

            IntVector values = IntVector.fromArray(SPECIES, source, i, inRange);
            VectorMask<Integer> belowZero =
                    values.compare(VectorOperators.LT, 0, inRange);
            VectorMask<Integer> aboveHundred =
                    values.compare(VectorOperators.GT, 100, inRange);

            IntVector result = values
                    .blend(0, belowZero)
                    .blend(100, aboveHundred);

            result.intoArray(target, i, inRange);
        }
    }

    public static void main(String[] args) {
        int[] source = {-5, 10, 150, 20, -1, 80, 120};
        int[] target = new int[source.length];

        clamp(source, target);
        System.out.println(java.util.Arrays.toString(target));
    }
}
```

Kết quả:

```text
[0, 10, 100, 20, 0, 80, 100]
```

`inRange` có các lane set khi `i + laneIndex` nhỏ hơn `source.length`. Ở lần lặp cuối, những lane vượt quá độ dài mảng là unset. Mask được truyền cho cả `fromArray` và `intoArray`, nên các vị trí ngoài mảng không bị đọc hoặc ghi. Hai phép so sánh cũng nhận `inRange` để các lane phần dư không tham gia điều kiện.

Nếu không muốn dùng masked load/store trong mọi vòng lặp, có thể dùng `loopBound` để chỉ chạy vector trên phần dữ liệu đầy đủ rồi xử lý phần đuôi bằng scalar:

```java
int i = 0;
int upperBound = SPECIES.loopBound(source.length);

for (; i < upperBound; i += SPECIES.length()) {
    IntVector values = IntVector.fromArray(SPECIES, source, i);
    // Thực hiện phép toán trên một vector đầy đủ.
}

for (; i < source.length; i++) {
    // Xử lý các phần tử còn lại bằng Java scalar.
}
```

Không nên tự tính `upperBound` bằng phép bit mask dựa trên giả định số lane luôn là lũy thừa của hai. `loopBound` đã xử lý phép tính theo `VLENGTH` của species.

## 8. Kết hợp phép so sánh, mask và thống kê

Một mask không chỉ dùng để điều khiển phép toán. Có thể dùng `trueCount()` để đếm số phần tử thỏa điều kiện trong từng vector, sau đó cộng dồn kết quả:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

class CountAboveThreshold {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static long count(int[] values, int threshold) {
        long count = 0;
        int i = 0;

        for (; i < SPECIES.loopBound(values.length); i += SPECIES.length()) {
            IntVector vector = IntVector.fromArray(SPECIES, values, i);
            VectorMask<Integer> matches = vector.compare(VectorOperators.GT, threshold);
            count += matches.trueCount();
        }

        for (; i < values.length; i++) {
            if (values[i] > threshold) {
                count++;
            }
        }

        return count;
    }
}
```

Phần vector tạo một mask từ phép so sánh, rồi `trueCount()` đếm số lane đạt điều kiện. Phần đuôi scalar xử lý các phần tử không đủ tạo thành một vector đầy đủ. Cách làm này hữu ích khi cần đếm, phân loại hoặc kiểm tra nhanh dữ liệu theo điều kiện.

## 9. Những điều cần chú ý khi thiết kế phép toán lane-wise

- **Species phải tương thích:** các vector và mask dùng chung trong phép toán cần có element type, shape và số lane tương thích. Tạo chúng từ cùng một `VectorSpecies` giúp tránh sai khác.
- **Mask không phải mảng boolean thông thường:** `VectorMask` được tối ưu cho thao tác theo lane. Chỉ chuyển sang `boolean[]` bằng `toArray()` khi thực sự cần xử lý scalar hoặc trao đổi với API khác.
- **Không đọc/ghi phần đuôi tùy tiện:** dùng masked load/store hoặc `loopBound` cộng scalar tail để bảo vệ giới hạn mảng.
- **Không dựa vào identity:** `Vector`, `VectorMask`, `VectorSpecies` và `VectorShuffle` là value-based. Dùng `equals` khi cần so sánh giá trị, tránh dùng `==` để kiểm tra hai vector có nội dung giống nhau.
- **Không mặc định nhanh hơn scalar:** nếu CPU không có hỗ trợ SIMD phù hợp, runtime vẫn có thể chạy bằng triển khai scalar. Kích thước vector không phù hợp phần cứng cũng có thể làm mất lợi ích vector hóa.
- **Đo trên workload thực tế:** dữ liệu nhỏ, chi phí khởi tạo, truy cập bộ nhớ hoặc thao tác không được JIT vector hóa có thể khiến bản vector chậm hơn vòng lặp scalar. Hãy benchmark sau warm-up và so sánh cả kết quả lẫn hiệu năng.

Vector API hướng tới các phép toán lane-wise số học và logic. Các thao tác di chuyển dữ liệu giữa lane thuộc nhóm cross-lane, thường dùng `VectorShuffle`; chúng là chủ đề khác với so sánh và mask trong bài này.

## 10. Bật module Vector API

Vector API nằm trong module incubator `jdk.incubator.vector`. Đây không phải preview feature, do đó không dùng `--enable-preview`. Với chương trình classpath thông thường, thêm module ở cả bước biên dịch và chạy:

```bash
javac --add-modules jdk.incubator.vector VectorMaskDemo.java
java --add-modules jdk.incubator.vector VectorMaskDemo
```

Với ứng dụng modular, khai báo dependency trong `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Compiler và runtime có thể phát thông báo rằng chương trình đang sử dụng module incubator. Đây là cảnh báo về trạng thái API, không phải lỗi biên dịch. Khi chuyển sang JDK khác, cần đọc lại Javadoc của đúng phiên bản đó vì API incubator có thể thay đổi.

## 11. Trạng thái theo phiên bản Java

| JDK | JEP | Trạng thái Vector API |
| --- | --- | --- |
| 23 | [JEP 469](https://openjdk.org/jeps/469) | Incubator lần 8 |
| 24 | [JEP 489](https://openjdk.org/jeps/489) | Incubator lần 9 |
| 25 | [JEP 508](https://openjdk.org/jeps/508) | Incubator lần 10 |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | Incubator lần 11 |
| 27 | [JEP 537](https://openjdk.org/jeps/537) | Incubator lần 12; bản GA mới nhất tại ngày cập nhật |
| 28 Early Access | — | Javadoc vẫn đánh dấu `jdk.incubator.vector` là incubating; chưa phải API ổn định |

Vector API bắt đầu được đưa vào JDK 16 dưới dạng incubator theo JEP 338. Trong giai đoạn Java 23 đến Java 27, API tiếp tục qua các vòng incubator như bảng trên. JDK 27 vẫn không đưa API lên trạng thái preview hay final; JEP 537 tiếp tục duy trì incubator lần thứ 12. Tài liệu JDK 28 Early Access cũng vẫn đánh dấu package này là incubating. Vì vậy, không nên xem Vector API là một phần ổn định của Java SE hoặc giả định mã biên dịch với một bản JDK sẽ giữ nguyên trên các bản sau.

## Tài liệu tham khảo

- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
- [JEP 529 — Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [JDK 27 Release Notes — Vector API (Twelfth Incubator)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK 28 Early Access — `jdk.incubator.vector` package](https://download.java.net/java/early_access/jdk28/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
