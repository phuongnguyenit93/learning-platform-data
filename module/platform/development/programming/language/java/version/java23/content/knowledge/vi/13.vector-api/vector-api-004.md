# Lane, kiểu phần tử, VectorSpecies và VectorShape

Trong Vector API, một vector là một dãy có số lượng phần tử cố định. Mỗi phần tử nằm ở một vị trí gọi là *lane*. Tất cả lane trong cùng vector có cùng kiểu primitive. Số lane không được chọn độc lập: nó được quyết định bởi kiểu phần tử và kích thước vector.

Hai khái niệm mô tả định dạng vector là `VectorShape` và `VectorSpecies`:

- `VectorShape` mô tả kích thước tổng thể của vector theo bit, ví dụ 128 hoặc 256 bit.
- `VectorSpecies<E>` kết hợp kiểu phần tử (`ETYPE`) với shape, từ đó xác định số lane và kiểu vector cụ thể.

Quan hệ cốt lõi:

\[
\text{lane count} = \frac{\text{vector bit size}}{\text{element bit size}}
\]

Vì vậy, một vector 128 bit có 4 lane `int` nhưng có 16 lane `byte`. Chọn đúng species là bước đầu để các phép toán vector có cùng hình dạng và chạy portable trên các nền tảng khác nhau.

## Trạng thái Vector API hiện hành

Vector API được phát triển dưới dạng incubator qua nhiều phiên bản:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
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

Tại ngày 29-11-2026, JDK 27 là bản GA mới nhất. Vector API vẫn là incubator module `jdk.incubator.vector`, chưa phải API Java SE ổn định. API có thể thay đổi hoặc bị loại bỏ trong các bản JDK tương lai. JEP 537 tiếp tục incubate API trong Java 27 mà không có thay đổi lớn so với vòng trước.

Vector API là incubator API, không phải preview feature. Khi biên dịch và chạy cần thêm module `jdk.incubator.vector`; không cần `--enable-preview` chỉ vì dùng Vector API.

Trong JDK 27, các kiểu lane được hỗ trợ là `byte`, `short`, `int`, `long`, `float` và `double`. `boolean` và `char` không phải ETYPE của Vector API. JEP 548 đề xuất vòng incubator thứ mười ba cho JDK 28, trong đó có hướng bổ sung vector `Float16`; không xem kiểu này là khả năng của baseline JDK 27.

## Lane và kiểu phần tử (ETYPE)

Một *lane* là một vị trí dữ liệu trong vector. Lane được đánh số từ `0` đến `length() - 1`. Mỗi lane chứa một giá trị primitive, không phải một object wrapper được boxing.

Vector API có sáu kiểu vector chuyên biệt tương ứng với sáu ETYPE:

| ETYPE | Lớp vector | Kích thước một lane |
|---|---|---:|
| `byte` | `ByteVector` | 8 bit |
| `short` | `ShortVector` | 16 bit |
| `int` | `IntVector` | 32 bit |
| `long` | `LongVector` | 64 bit |
| `float` | `FloatVector` | 32 bit |
| `double` | `DoubleVector` | 64 bit |

Ví dụ, `Vector<Integer>` có ETYPE là `int`: tham số generic `Integer` là kiểu boxed dùng trong chữ ký Java, còn dữ liệu trong lane là giá trị primitive `int`. Tương tự, `Vector<Double>` chứa lane `double`.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

System.out.println(species.elementType()); // int
System.out.println(species.elementSize()); // 32
```

`elementSize()` trả kích thước của một lane theo bit. Nó không phải kích thước toàn vector.

## VectorShape: kích thước tổng thể của vector

`VectorShape` là enum mô tả định dạng/kích thước vector theo bit. Trong JDK 27 có các shape:

| Shape | Kích thước |
|---|---:|
| `S_64_BIT` | 64 bit |
| `S_128_BIT` | 128 bit |
| `S_256_BIT` | 256 bit |
| `S_512_BIT` | 512 bit |
| `S_Max_BIT` | Shape lớn nhất được hỗ trợ trên nền tảng hiện tại |

`vectorBitSize()` trả số bit của shape. `S_Max_BIT` không đại diện cho một con số cố định trên mọi máy; kích thước thực tế phụ thuộc nền tảng đang chạy.

Không phải nền tảng nào cũng hỗ trợ mọi shape. Một máy có thể hỗ trợ 128 bit nhưng không hỗ trợ 512 bit; nền tảng khác có thể hỗ trợ nhiều shape hơn. Vì thế, mã chọn cứng `S_512_BIT` có thể không chạy được hoặc có hiệu năng kém trên một số hệ thống.

Shape cũng không phải tên của một tập lệnh CPU. Ví dụ shape 256 bit không bảo đảm mọi phép toán đều được ánh xạ thành một instruction 256-bit duy nhất; JVM và runtime quyết định cách triển khai trên phần cứng có hỗ trợ.

## Tính số lane từ element size và shape

Số lane được xác định bằng cách chia tổng số bit của shape cho số bit của một phần tử:

\[
VLENGTH = \frac{VSHAPE\_BITS}{ETYPE\_BITS}
\]

Ví dụ với shape 128 bit:

| Kiểu phần tử | Bit mỗi lane | Số lane trong 128 bit |
|---|---:|---:|
| `byte` | 8 | 16 |
| `short` | 16 | 8 |
| `int` | 32 | 4 |
| `long` | 64 | 2 |
| `float` | 32 | 4 |
| `double` | 64 | 2 |

Bảng dưới đây cho thấy số lane theo các shape có kích thước cố định. Đây là phép tính cho tổ hợp shape/ETYPE tương ứng; không có nghĩa mọi nền tảng đều hỗ trợ mọi tổ hợp.

| Shape | `byte` | `short` | `int` | `long` | `float` | `double` |
|---:|---:|---:|---:|---:|---:|---:|
| 64 bit | 8 | 4 | 2 | 1 | 2 | 1 |
| 128 bit | 16 | 8 | 4 | 2 | 4 | 2 |
| 256 bit | 32 | 16 | 8 | 4 | 8 | 4 |
| 512 bit | 64 | 32 | 16 | 8 | 16 | 8 |

Khi shape giữ nguyên, lane type càng nhỏ thì vector chứa càng nhiều lane. Ví dụ, `ByteVector` 256 bit có 32 lane, trong khi `LongVector` 256 bit có 4 lane.

## VectorSpecies: kết hợp ETYPE và shape

`VectorSpecies<E>` đại diện cho một tổ hợp duy nhất của kiểu phần tử và shape. Mọi vector có cùng ETYPE và shape đều thuộc cùng species. Species xác định:

- Primitive element type (`elementType()`).
- Kích thước mỗi lane (`elementSize()`).
- Shape (`vectorShape()`).
- Số lane (`length()`).
- Tổng kích thước vector (`vectorBitSize()` và `vectorByteSize()`).
- Lớp vector cụ thể (`vectorType()`) và kiểu mask tương ứng (`maskType()`).

Một cách nhớ:

```text
ETYPE + VectorShape
       |
       v
 VectorSpecies<E>
       |
       +-- elementSize()
       +-- vectorShape()
       +-- length()
       +-- vectorBitSize()
       +-- vectorByteSize()
       +-- vectorType()
```

Ví dụ, `IntVector` với shape 128 bit và `FloatVector` với shape 128 bit có số lane bằng nhau (4), nhưng chúng là hai species khác nhau vì ETYPE khác nhau.

### Các API truy vấn species

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;

System.out.println("element type = " + ints.elementType());
System.out.println("element bits = " + ints.elementSize());
System.out.println("shape        = " + ints.vectorShape());
System.out.println("vector bits  = " + ints.vectorBitSize());
System.out.println("vector bytes = " + ints.vectorByteSize());
System.out.println("lanes        = " + ints.length());
System.out.println("vector class = " + ints.vectorType().getSimpleName());
```

`toString()` của species có dạng `Species[ETYPE, VLENGTH, SHAPE]`, hữu ích khi log để chẩn đoán:

```java
System.out.println(ints);
// Ví dụ minh họa: Species[int, 8, S_256_BIT]
```

Giá trị cụ thể phụ thuộc nền tảng; không dựa vào ví dụ log để giả định máy khác có cùng số lane.

### Tạo species theo kiểu phần tử và shape cụ thể

Khi thuật toán thật sự yêu cầu một shape cụ thể, có thể dùng `VectorSpecies.of()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorShape;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> int128 =
        VectorSpecies.of(int.class, VectorShape.S_128_BIT);

System.out.println(int128.length()); // 4 lane nếu species này được hỗ trợ
```

`int.class` là class token của ETYPE `int`. `VectorSpecies.of()` ném `IllegalArgumentException` nếu nền tảng không hỗ trợ tổ hợp element type và shape đó. Không nên dùng shape cố định nếu chương trình cần chạy trên nhiều CPU khác nhau mà không có kiểm tra hỗ trợ.

## Chọn species portable: preferred và largest

Vector API cung cấp hai cách chọn shape theo khả năng nền tảng:

| API | Ý nghĩa | Khi nên dùng |
|---|---|---|
| `VectorShape.preferredShape()` | Shape ưu tiên chung cho tất cả lane type | Khi cần một shape dùng nhất quán giữa các ETYPE |
| `VectorSpecies.ofPreferred(etype)` | Species ưu tiên cho ETYPE, dùng preferred shape chung | Lựa chọn portable mặc định cho hầu hết thuật toán |
| `VectorShape.largestShapeFor(etype)` | Shape lớn nhất nền tảng hỗ trợ cho ETYPE cụ thể | Khi tối ưu riêng một lane type và không cần đổi/reinterpret sang loại khác |
| `VectorSpecies.ofLargestShape(etype)` | Species lớn nhất cho ETYPE cụ thể | Tương tự `largestShapeFor`, theo kiểu species |
| `VectorSpecies.of(etype, shape)` | Species theo shape được chỉ định | Khi thuật toán có yêu cầu shape cụ thể và đã kiểm tra khả năng hỗ trợ |

`VectorSpecies.ofPreferred(int.class)` tương đương `VectorSpecies.of(int.class, VectorShape.preferredShape())`. Preferred shape được chọn với ràng buộc hỗ trợ tất cả lane size từ `byte` đến `double`; do đó preferred species của các kiểu phần tử khác nhau có chung vector bit size.

Ngược lại, `ofLargestShape(int.class)` có thể chọn shape lớn hơn preferred shape chung nếu nền tảng hỗ trợ shape lớn đó cho `int`. Shape này có thể không hỗ trợ các lane type khác, nên các thuật toán cần reinterpretation giữa nhiều ETYPE sẽ portable hơn khi dùng preferred species.

### Dùng các hằng số `SPECIES_PREFERRED`

Mỗi lớp vector chuyên biệt cung cấp hằng số species:

```java
ByteVector.SPECIES_PREFERRED
ShortVector.SPECIES_PREFERRED
IntVector.SPECIES_PREFERRED
LongVector.SPECIES_PREFERRED
FloatVector.SPECIES_PREFERRED
DoubleVector.SPECIES_PREFERRED
```

Đây thường là cách ngắn gọn nhất khi đã biết ETYPE. Các lớp vector cũng có `SPECIES_64`, `SPECIES_128`, `SPECIES_256`, `SPECIES_512` và `SPECIES_MAX` tương ứng; các species cố định chỉ nên dùng sau khi đã cân nhắc khả năng hỗ trợ của nền tảng.

Javadoc khuyến nghị giữ species trong biến local, tham số hoặc trường `static final`. Lưu species trong các field thông thường khác hoặc trong array có thể gây chi phí hiệu năng.

## Đổi ETYPE hoặc shape của species

Có thể tạo species khác từ một species hiện tại:

```java
VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;

VectorSpecies<Float> floats = ints.withLanes(float.class);
VectorSpecies<Integer> anotherShape = ints.withShape(VectorShape.S_128_BIT);
```

- `withLanes(float.class)` giữ nguyên shape và đổi lane type sang `float`.
- `withShape(S_128_BIT)` giữ nguyên lane type và đổi shape sang 128 bit.

Hai phương thức đều có thể ném `IllegalArgumentException` nếu tổ hợp mới không được hỗ trợ trên nền tảng. Việc tạo species mới không tự chuyển đổi một vector hiện có; để chuyển dữ liệu vector cần dùng các operation được thiết kế cho conversion hoặc reinterpretation.

## Các phép toán vector cần cùng species

Các phép toán lane-wise như `add()`, `mul()` hoặc `compare()` ghép các lane cùng vị trí. Theo mặc định, các vector đầu vào phải có cùng `VSHAPE` và `VLENGTH`, tức cùng species. Nếu shape hoặc lane count khác nhau, không thể mặc định thực hiện phép toán tương ứng từng lane.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

IntVector left = IntVector.broadcast(species, 10);
IntVector right = IntVector.broadcast(species, 20);
IntVector sum = left.add(right);
```

`left`, `right` và `sum` đều có cùng species. Mỗi lane của `sum` bằng `30`. Khi dùng nhiều vector làm input cho một phép toán, hãy tạo chúng từ cùng species hoặc kiểm tra bằng `check()` khi cần xác nhận rõ ràng.

Một số operation được tài liệu mô tả rõ là shape-changing, ví dụ conversion hoặc reinterpretation. Những operation này yêu cầu chọn species đích và có thể yêu cầu chọn phần dữ liệu (`part`) nếu số lane thay đổi. Không tự giả định mọi phép đổi kiểu đều giữ nguyên lane count.

## Ví dụ: quan sát species của các kiểu phần tử

```java
import jdk.incubator.vector.ByteVector;
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.ShortVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesOverview {
    static void print(String label, VectorSpecies<?> species) {
        System.out.printf(
                "%-7s elementBits=%2d vectorBits=%3d lanes=%2d shape=%s%n",
                label,
                species.elementSize(),
                species.vectorBitSize(),
                species.length(),
                species.vectorShape()
        );
    }

    public static void main(String[] args) {
        print("byte", ByteVector.SPECIES_PREFERRED);
        print("short", ShortVector.SPECIES_PREFERRED);
        print("int", IntVector.SPECIES_PREFERRED);
        print("long", LongVector.SPECIES_PREFERRED);
        print("float", FloatVector.SPECIES_PREFERRED);
        print("double", DoubleVector.SPECIES_PREFERRED);
    }
}
```

Trên cùng một nền tảng, sáu preferred species có cùng `vectorBitSize()` và `vectorShape()`, nhưng `length()` khác nhau theo `elementSize()`. Output cụ thể phụ thuộc JDK, CPU và runtime đang chạy.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách ghi nhớ |
|---|---|---|
| Lane là một thread hoặc CPU core | Lane là một vị trí dữ liệu trong vector | Một vector có nhiều lane, không đồng nghĩa tạo nhiều thread |
| Shape quyết định kiểu dữ liệu | Shape chỉ mô tả kích thước tổng thể | Cần cả ETYPE và shape để xác định species |
| Cùng shape nghĩa là cùng species | ETYPE cũng phải giống nhau | `IntVector` và `FloatVector` 128 bit là hai species khác nhau |
| Vector 256 bit luôn chạy trên mọi CPU | Không phải platform nào cũng hỗ trợ mọi shape | Dùng preferred species để portable |
| `SPECIES_MAX` luôn là lựa chọn tốt nhất | Shape lớn nhất theo ETYPE có thể không phù hợp conversion/reinterpretation sang lane type khác | Ưu tiên `SPECIES_PREFERRED` cho thuật toán đa kiểu |
| Số lane cố định theo kiểu dữ liệu | Số lane còn phụ thuộc shape | Tính bằng `vectorBitSize() / elementSize()` |
| `Vector<Integer>` chứa object Integer | Lane chứa primitive `int` | Generic E là boxed type, ETYPE mới là lane type |
| Có thể cộng hai vector bất kỳ | Lane-wise operation thường yêu cầu cùng species | Dùng chung species cho các toán hạng |
| Vector API là API Java SE ổn định | Trong JDK 27 vẫn là incubator | Theo dõi JEP và dùng module flag đúng |

## Biên dịch và chạy trên JDK 27

Vector API nằm trong incubator module `jdk.incubator.vector`. Ví dụ trên có thể biên dịch và chạy bằng JDK 27 như sau:

```bash
javac --add-modules jdk.incubator.vector SpeciesOverview.java
java --add-modules jdk.incubator.vector SpeciesOverview
```

Nếu dùng `module-info.java`, khai báo module:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Compiler/runtime có thể cảnh báo đang dùng incubator module; đây là trạng thái dự kiến. Không cần `--enable-preview` cho Vector API.

## Tài liệu tham khảo

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — trạng thái incubator của Vector API trong Java 27.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — định nghĩa lane, ETYPE, shape, species và các subtype vector.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `length()`, `elementSize()`, `vectorBitSize()`, `ofPreferred()`, `ofLargestShape()` và `withLanes()`.
- [VectorShape — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) — các shape, `preferredShape()` và `largestShapeFor()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — các species dành cho lane `int`.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — đề xuất vòng incubator tiếp theo cho JDK 28, gồm hỗ trợ `Float16`.
