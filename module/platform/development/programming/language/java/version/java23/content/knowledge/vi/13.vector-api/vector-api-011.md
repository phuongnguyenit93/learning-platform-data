# Vector API

## So sánh kết quả số thực và đánh giá chi phí bộ nhớ

Vector API cho phép áp dụng một phép toán lên nhiều lane trong cùng một vector. Với dữ liệu số thực, tối ưu SIMD cần được đánh giá trên hai mặt: **kết quả có đáp ứng yêu cầu chính xác của ứng dụng hay không**, và **chi phí dữ liệu/bộ nhớ có đủ thấp để bù phần xử lý bổ sung hay không**.

Trong JDK 27, Vector API vẫn là **incubator lần thứ 12** theo [JEP 537](https://openjdk.org/jeps/537). Đây là API thử nghiệm trong module `jdk.incubator.vector`, chưa phải API Java SE ổn định. JDK 27 không yêu cầu preview flag cho Vector API, nhưng chương trình phải thêm module khi biên dịch và chạy. Vì API vẫn đang incubate, chữ ký và hành vi có thể tiếp tục thay đổi trước khi được hoàn tất.

### 1. Vì sao kết quả số thực có thể khác?

`float` và `double` biểu diễn số thực bằng một số hữu hạn bit. Nhiều giá trị thập phân không thể biểu diễn chính xác, vì vậy mỗi phép toán có thể làm tròn kết quả về giá trị gần nhất có thể biểu diễn. Sai số của phép toán trước trở thành đầu vào của phép toán sau.

Ví dụ:

```java
double a = 0.1;
double b = 0.2;
double c = a + b;

System.out.println(c); // 0.30000000000000004
System.out.println(c == 0.3); // false
```

Kết quả của `0.1` và `0.2` là các giá trị nhị phân gần với số thập phân tương ứng. Tổng của chúng được làm tròn một lần nữa. Vì vậy, khi so sánh kết quả số thực, cần phân biệt:

- **Bằng nhau theo bit:** hai giá trị có cùng biểu diễn bit. Cách này cần thiết khi định dạng dữ liệu, giao thức hoặc thuật toán yêu cầu kết quả chính xác tuyệt đối.
- **Bằng nhau theo giá trị:** hai giá trị giống nhau theo toán tử `==`; `+0.0` và `-0.0` được xem là bằng nhau, còn `NaN` không bằng chính nó.
- **Gần bằng theo sai số cho phép:** sai khác nằm trong ngưỡng nghiệp vụ chấp nhận được. Đây thường là cách phù hợp khi so sánh hai cách tính số thực có thứ tự phép toán khác nhau.

### 2. Lane-wise operation và reduction có ngữ nghĩa khác nhau

Đây là điểm quan trọng nhất khi đối chiếu scalar với Vector API:

| Kiểu thao tác | Cách tính | Kỳ vọng kết quả |
|---|---|---|
| Lane-wise operation | Mỗi lane thực hiện cùng một phép toán scalar trên các giá trị tương ứng | Nếu cùng kiểu, cùng phép toán và cùng thứ tự, kết quả từng lane tuân theo quy tắc số thực của Java. |
| Cross-lane reduction | Kết hợp nhiều lane thành một giá trị scalar | Với `ADD` và `MUL` trên `float`/`double`, thứ tự kết hợp không được quy định; kết quả có thể khác giữa runtime, CPU hoặc lần chạy. |
| Fused multiply-add (FMA) | Tính `a * b + c` với độ chính xác trung gian mở rộng và chỉ làm tròn một lần | Có thể khác phép nhân rồi cộng thông thường vì phép tính thông thường làm tròn sau cả hai bước. |

Các phép lane-wise trên vector số thực tuân theo đặc tả độ chính xác và tính đơn điệu của phép toán Java tương ứng, trừ khi tài liệu API nêu khác. Tuy nhiên, `FloatVector.reduceLanes(ADD)` và `DoubleVector.reduceLanes(ADD)` là phép reduction đặc biệt: thứ tự các phép cộng được cố ý để ngỏ để JVM chọn lệnh vector phù hợp với CPU. Phép nhân reduction `MUL` cũng có quy tắc tương tự.

### 3. So sánh scalar và vector với phép biến đổi từng phần tử

Với phép biến đổi độc lập từng phần tử như `out[i] = x[i] * alpha + y[i]`, có thể viết hai phiên bản cùng thứ tự phép toán:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class FloatVectorCompare {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void scalarAffine(
            float[] x, float[] y, float alpha, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < x.length; i++) {
            out[i] = x[i] * alpha + y[i];
        }
    }

    static void vectorAffine(
            float[] x, float[] y, float alpha, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int bound = SPECIES.loopBound(x.length);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vy = FloatVector.fromArray(SPECIES, y, i);

            // Hai bước riêng: nhân trước, cộng sau.
            vx.mul(alpha).add(vy).intoArray(out, i);
        }

        // Xử lý phần tử còn lại không đủ một vector.
        for (; i < x.length; i++) {
            out[i] = x[i] * alpha + y[i];
        }
    }

    public static void main(String[] args) {
        float[] x = { 0.1f, 0.2f, 0.3f, 0.4f, 0.5f, 0.6f, 0.7f };
        float[] y = { 1, 2, 3, 4, 5, 6, 7 };
        float[] scalar = new float[x.length];
        float[] vector = new float[x.length];

        scalarAffine(x, y, 2.0f, scalar);
        vectorAffine(x, y, 2.0f, vector);

        System.out.println(java.util.Arrays.toString(scalar));
        System.out.println(java.util.Arrays.toString(vector));
    }
}
```

Hai phiên bản dùng cùng kiểu `float` và cùng thứ tự nhân rồi cộng. Vì vậy, từng phần tử được tính theo cùng ngữ nghĩa số thực Java. Đây là trường hợp phù hợp để kiểm tra bit-level equality giữa scalar và vector trên cùng JDK, miễn là không thay một phiên bản bằng FMA hoặc một thuật toán khác.

`SPECIES_PREFERRED` chọn vector species phù hợp với nền tảng hiện tại. Không nên giả định vector luôn có 256 hoặc 512 bit. `loopBound()` trả về giới hạn vòng lặp có thể xử lý bằng vector đầy đủ; vòng lặp scalar phía sau xử lý phần đuôi. Cách này tránh tạo mask ở mọi vòng lặp khi chỉ cần mask cho phần đuôi.

### 4. Reduction số thực: thứ tự cộng có thể làm đổi kết quả

Phép cộng số thực không có tính kết hợp tuyệt đối. Ví dụ, với các giá trị `1.0e20f`, `-1.0e20f` và `3.0f`:

```java
float leftToRight = (1.0e20f + -1.0e20f) + 3.0f;
float groupedOtherWay = 1.0e20f + (-1.0e20f + 3.0f);

System.out.println(leftToRight);      // 3.0
System.out.println(groupedOtherWay);  // có thể là 0.0
```

Ở cách thứ hai, `-1.0e20f + 3.0f` được làm tròn về `-1.0e20f`; khi cộng với `1.0e20f`, kết quả là `0.0f`. Ở cách thứ nhất, hai số lớn triệt tiêu trước, còn lại `3.0f`.

`reduceLanes(VectorOperators.ADD)` cho phép JVM chọn thứ tự gộp lane. Đây là chủ ý của API để có thể dùng lệnh reduction vector hiệu quả trên từng CPU. Vì thế, không được giả định kết quả reduction sẽ bit-identical với vòng lặp scalar hoặc giữ nguyên giữa các kiến trúc.

Ví dụ dot product:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class FloatDotProduct {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static float scalarDot(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        float sum = 0.0f;
        for (int i = 0; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    static float vectorDot(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        FloatVector partials = FloatVector.zero(SPECIES);
        int i = 0;
        int bound = SPECIES.loopBound(a.length);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            partials = partials.add(va.mul(vb));
        }

        // Thứ tự gộp các lane của ADD không được quy định.
        float sum = partials.reduceLanes(VectorOperators.ADD);

        // Cộng phần đuôi scalar.
        for (; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }
}
```

Trong `vectorDot`, mỗi lane giữ một tổng riêng cho các phần tử ở những vị trí cách nhau `SPECIES.length()`. Sau đó `reduceLanes(ADD)` kết hợp các tổng lane. Cách nhóm phép cộng này khác vòng lặp scalar cộng từng phần tử từ trái sang phải, nên sai khác số thực là bình thường.

Nếu cần kết quả có tính lặp lại cao hơn, hãy xác định rõ yêu cầu:

- Nếu chỉ cần sai số trong giới hạn nghiệp vụ, dùng kiểm tra tolerance và kiểm thử trên nhiều CPU/JDK.
- Nếu cần cùng một kết quả cho cùng thứ tự dữ liệu trên mọi máy, dùng một thuật toán reduction có thứ tự và cấu trúc gộp được cố định; không dựa vào thứ tự tùy chọn của `reduceLanes(ADD)`.
- Nếu cần độ chính xác cao hơn, cân nhắc tích lũy bằng `double`, pairwise summation hoặc compensated summation như Kahan/Neumaier. Những cách này có chi phí riêng và không tự động tương đương với reduction vector thông thường.
- Nếu cần kết quả bit-for-bit, hãy định nghĩa cả kiểu trung gian, thứ tự phép toán, cách xử lý NaN, infinity và signed zero; chỉ tăng tolerance không đáp ứng yêu cầu này.

### 5. FMA và sai khác do làm tròn một lần

FMA tính `a * b + c` bằng độ chính xác trung gian mở rộng và làm tròn kết quả một lần. Phép nhân rồi cộng thông thường làm tròn sau phép nhân, rồi tiếp tục làm tròn sau phép cộng. Vì vậy, hai cách có thể cho kết quả khác.

Ví dụ sau minh họa sai khác có thể quan sát được với `float`:

```java
float a = Math.nextUp(1.0f);          // 1 + 2^-23
float b = 1.0f - 0x1.0p-23f;         // 1 - 2^-23
float c = -1.0f;

float separate = a * b + c;
float fused = Math.fma(a, b, c);

System.out.println(separate); // 0.0
System.out.println(fused);    // -0x1.0p-46 (xấp xỉ -1.4210855E-14)
```

Tích chính xác của `a` và `b` là `1 - 2^-46`. Khi lưu kết quả nhân vào `float`, nó được làm tròn thành `1.0f`; cộng `-1.0f` cho ra `0.0f`. `Math.fma` giữ độ chính xác trung gian đến khi cộng `c`, nên trả về `-2^-46`.

Vector API cung cấp `FloatVector.fma(...)` và token `VectorOperators.FMA`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class FmaCompare {
    public static void main(String[] args) {
        VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
        float a = Math.nextUp(1.0f);
        float b = 1.0f - 0x1.0p-23f;
        float c = -1.0f;

        FloatVector va = FloatVector.broadcast(species, a);
        FloatVector vb = FloatVector.broadcast(species, b);
        FloatVector vc = FloatVector.broadcast(species, c);

        float vectorSeparate = va.mul(vb).add(vc).lane(0);
        float vectorFused = va.fma(vb, vc).lane(0);
        System.out.println(vectorSeparate);
        System.out.println(vectorFused);
    }
}
```

`vectorSeparate` tương ứng với phép nhân rồi cộng; `vectorFused` tương ứng với `Math.fma` trên từng lane. Nếu muốn scalar và vector có cùng ngữ nghĩa FMA, hãy dùng `Math.fma` ở scalar và `FloatVector.fma` ở vector. Không so sánh một bên dùng FMA với bên còn lại dùng hai phép toán riêng rồi kết luận Vector API tính sai.

### 6. So sánh kết quả bằng sai số cho phép

Với bài toán cho phép sai số, có thể kết hợp sai số tuyệt đối và sai số tương đối. Sai số tuyệt đối hữu ích gần zero; sai số tương đối hữu ích khi độ lớn của kết quả thay đổi nhiều bậc.

```java
static boolean nearlyEqual(
        double actual,
        double expected,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return Double.isNaN(actual) && Double.isNaN(expected);
    }

    // Bao gồm hai infinity cùng dấu và +0.0/-0.0.
    if (actual == expected) {
        return true;
    }

    if (!Double.isFinite(actual) || !Double.isFinite(expected)) {
        return false;
    }

    double difference = Math.abs(actual - expected);
    double scale = Math.max(Math.abs(actual), Math.abs(expected));
    double tolerance = Math.max(
        absoluteTolerance,
        relativeTolerance * scale
    );

    return difference <= tolerance;
}
```

Không có một tolerance dùng chung cho mọi bài toán. Hãy suy ra ngưỡng từ đơn vị đo, miền giá trị đầu vào, số bước tích lũy và mức sai số nghiệp vụ cho phép. Khi so sánh kết quả gần zero, đừng chỉ dùng relative tolerance vì mẫu số/độ lớn tham chiếu có thể rất nhỏ. Nếu `+0.0` và `-0.0` phải được phân biệt, kiểm tra thêm `Float.floatToRawIntBits` hoặc `Double.doubleToRawLongBits`; phép so sánh `==` xem chúng là bằng nhau.

### 7. `strictfp` không giải quyết sai khác reduction

Từ Java 17, Java luôn yêu cầu strict floating-point evaluation. `strictfp` không còn thay đổi cách đánh giá biểu thức và compiler được khuyến nghị cảnh báo về trạng thái obsolete của modifier này.

Điều đó không có nghĩa mọi thuật toán cộng số thực đều cho cùng kết quả: phép toán scalar giữ thứ tự theo ngôn ngữ, còn Vector API cho phép `ADD`/`MUL` cross-lane reduction chọn thứ tự gộp. Đây là khác biệt do hợp đồng của reduction, không phải do thiếu `strictfp`.

Vì vậy:

- Không thêm `strictfp` để cố ép `reduceLanes(ADD)` theo thứ tự scalar.
- Không dùng `==` để kiểm tra gần bằng các kết quả `float`/`double`.
- Không giả định `Math.fma(a,b,c)` bằng `a*b+c` ở mọi đầu vào.
- Luôn xác định rõ ứng dụng cần bitwise equality, sai số tuyệt đối, sai số tương đối hay ULP tolerance.

### 8. Chi phí bộ nhớ: vector không làm nhỏ dữ liệu nguồn

Vector là một giá trị logic gồm nhiều lane, không phải định dạng nén của mảng nguồn. `FloatVector.fromArray(...)` tải các phần tử `float` liên tiếp vào vector; `intoArray(...)` ghi lane trở lại mảng. Mảng nguồn vẫn giữ nguyên kích thước.

Với `N` phần tử, kích thước payload cơ bản:

| Dữ liệu | Kích thước một phần tử | Kích thước mảng dữ liệu |
|---|---:|---:|
| `float[N]` | 4 byte | xấp xỉ `4 × N` byte |
| `double[N]` | 8 byte | xấp xỉ `8 × N` byte |
| Vector `float` 128-bit | 4 byte/lane | 4 lane, payload logic 16 byte |
| Vector `float` 256-bit | 4 byte/lane | 8 lane, payload logic 32 byte |
| Vector `float` 512-bit | 4 byte/lane | 16 lane, payload logic 64 byte |

Kích thước vector trong bảng là payload logic theo shape, không phải cam kết về kích thước object trên Java heap hay một thanh ghi vật lý cụ thể. `Vector.byteSize()` và `Vector.bitSize()` mô tả kích thước vector theo API; chúng không phải công cụ đo heap object size.

Một ví dụ đơn giản `out[i] = x[i] * alpha + y[i]` đọc một phần tử từ `x`, một phần tử từ `y` và ghi một phần tử vào `out`. Bỏ qua cache line, write-allocate và metadata của mảng, lượng dữ liệu logic tối thiểu là:

| Kiểu | Đọc hai mảng | Ghi một mảng | Tổng dữ liệu logic mỗi phần tử |
|---|---:|---:|---:|
| `float` | 8 byte | 4 byte | 12 byte |
| `double` | 16 byte | 8 byte | 24 byte |

Mỗi phần tử thực hiện một phép nhân và một phép cộng, tức khoảng 2 FLOP. Với `float`, arithmetic intensity xấp xỉ `2 / 12 = 0.167 FLOP/byte`. Với kernel đơn giản như vậy, chương trình có thể bị giới hạn bởi băng thông bộ nhớ thay vì số phép toán. SIMD tăng lượng phép tính trên mỗi lệnh, nhưng không tự giảm số byte phải đọc/ghi.

Nếu dữ liệu đã nằm trong cache, số byte đi tới RAM có thể thấp hơn; nếu dữ liệu vượt cache, lưu lượng bộ nhớ và băng thông trở thành yếu tố chi phối. Hãy benchmark nhiều kích thước dữ liệu thay vì suy ra hiệu năng chỉ từ số lane.

### 9. Vector object, boxing và allocation

`Vector`, các subtype như `FloatVector`, `VectorMask` và `VectorShuffle` là value-based immutable classes. Mỗi phép toán trả về một vector mới theo mô hình giá trị; chương trình không được dựa vào object identity của vector.

Các quy tắc thực hành:

- Giữ vector trung gian trong local variable và tham số phương thức trong vùng tính toán nóng.
- Giữ `VectorSpecies` trong `static final` field để runtime compiler tối ưu việc tạo và sử dụng vector.
- Tránh lưu vector vào object field hoặc phần tử array trong vòng lặp nóng nếu không cần; tài liệu API cảnh báo việc này có thể gây rủi ro hiệu năng.
- Không dùng `==` để so sánh identity của vector; dùng `equals` nếu cần so sánh giá trị.
- Không gọi `toArray()` trong mỗi vòng lặp chỉ để lấy lane; phương thức này tạo một mảng mới chứa các lane. Dùng `intoArray()` khi cần ghi kết quả vào mảng đích.
- Dù kiểu Java là `Vector<Float>` hoặc `Vector<Integer>`, lane vẫn lưu primitive `float` hoặc `int`; Vector API tránh boxing từng lane.

Không nên kết luận rằng mọi phép toán vector đều không cấp phát heap. API định nghĩa ngữ nghĩa giá trị; việc biểu diễn thành thanh ghi, scalar replacement hay allocation cụ thể phụ thuộc JIT, code shape và runtime. Hãy đo allocation thực tế thay vì suy đoán từ số lần gọi `add`, `mul` hoặc `fma`.

### 10. Tối ưu truy cập mảng và phần đuôi

Đối với mảng lớn, truy cập tuần tự và liên tiếp thường thân thiện với cache và vector load/store. Dùng `SPECIES_PREFERRED` cùng `loopBound()` để phần chính xử lý các vector đầy đủ, rồi xử lý phần đuôi bằng scalar loop như ví dụ `vectorAffine`.

Một cách khác là dùng mask với `SPECIES.indexInRange(...)` để xử lý cả phần đuôi bằng vector. Tuy nhiên, nếu tạo và dùng mask ở mọi vòng lặp, hiệu năng có thể thấp hơn trên mảng lớn so với vòng lặp không mask cộng scalar tail. Tài liệu package JDK 27 đưa ra cả hai cách và lưu ý mask mỗi vòng có thể không tối ưu.

Các điểm ảnh hưởng đến lưu lượng bộ nhớ:

- Ưu tiên primitive arrays hoặc `MemorySegment` liên tục khi phù hợp với layout dữ liệu.
- Tránh sao chép toàn bộ dữ liệu sang các mảng trung gian chỉ để đưa vào vector.
- Hợp nhất các lượt đọc/ghi nếu có thể thực hiện nhiều phép toán trên cùng dữ liệu trước khi ghi ra.
- Đảm bảo đầu ra không tạo thêm một mảng tạm cho mỗi bước trung gian.
- Đo cả trường hợp dữ liệu vừa cache và dữ liệu lớn hơn LLC để thấy giới hạn thực tế.

### 11. Chọn species và kiểm tra phần cứng

Vector API có thể chạy đúng ngay cả khi nền tảng không có phần cứng SIMD chuyên dụng, nhưng khi không thể biên dịch thành lệnh vector thì implementation có đường scalar mặc định và có thể không mang lại lợi ích hiệu năng.

Tài liệu JDK 27 mô tả implementation được tối ưu cho Intel x64 có AVX2 đến AVX-512 và ARM AArch64 có NEON. Dù API được thiết kế để có thể hỗ trợ ARM SVE, tài liệu hiện tại ghi nhận chưa có implementation SVE. Shape không được phần cứng hỗ trợ có thể chạy bằng scalar implementation thay vì lệnh vector.

Tài liệu package cũng lưu ý rằng các phép toán transcendental trên số thực như `SIN` và `LOG` hiện chưa có implementation vector instruction tối ưu. Nếu kernel chủ yếu dùng các phép toán này, hãy benchmark trên CPU đích; không suy ra lợi ích SIMD từ những phép cộng/nhân lane-wise đơn giản.

Vì vậy:

- Dùng `FloatVector.SPECIES_PREFERRED` hoặc species preferred tương ứng cho lane type.
- Không ép `SPECIES_512` chỉ vì nghĩ vector rộng hơn luôn nhanh hơn.
- Kiểm tra `SPECIES.vectorBitSize()`, `SPECIES.length()` và môi trường CPU khi phân tích benchmark.
- Không suy ra hiệu năng chỉ từ số lane; cần đo trên CPU và JDK triển khai thực tế.

### 12. Đánh giá chi phí bằng JMH

Không đo hiệu năng bằng một lần gọi `System.nanoTime()` quanh một vòng lặp. JIT cần warmup, và benchmark cần tránh dead-code elimination, constant folding, dữ liệu quá nhỏ hoặc setup nằm nhầm trong vùng đo. [JMH](https://github.com/openjdk/jmh) là harness của OpenJDK dành cho benchmark JVM; nên tạo benchmark project riêng theo hướng dẫn và samples của JMH.

Một quy trình so sánh scalar/vector hữu ích:

1. **Cùng ngữ nghĩa:** so sánh scalar `x * alpha + y` với vector `mul(alpha).add(y)`; nếu đánh giá FMA, tạo benchmark riêng so `Math.fma` với `FloatVector.fma`.
2. **Cùng dữ liệu:** dùng cùng kích thước mảng, cùng phân phối dữ liệu và cùng trạng thái cache khi so sánh.
3. **Nhiều kích thước:** thử mảng nhỏ hơn L1, vừa L2/L3, và lớn hơn LLC để thấy chi phí cố định, cache và memory bandwidth.
4. **Warmup và forks:** cấu hình warmup iterations, measurement iterations và nhiều fork; không lấy kết quả duy nhất làm kết luận.
5. **Ngăn loại bỏ kết quả:** trả về checksum hoặc dùng `Blackhole` cho kết quả; không benchmark một phép toán mà kết quả không được quan sát.
6. **Đo allocation:** chạy JMH với `-prof gc` để quan sát allocation rate và bytes/op; so sánh cả throughput lẫn allocation.
7. **Đo môi trường:** ghi lại CPU, kiến trúc, JDK build, vector species, cờ JVM và GC. Giảm nhiễu do các tiến trình khác.
8. **Kiểm tra tính đúng:** benchmark phải xác nhận kết quả theo bit hoặc tolerance đã chọn, không chỉ báo thời gian chạy.

Ví dụ lệnh chạy một JMH benchmark jar đã được build:

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar FloatKernelBenchmark -prof gc
```

Nếu benchmark chạy trên nền tảng Windows, có thể viết lệnh trên một dòng hoặc dùng cú pháp nối dòng của shell tương ứng. JMH GC profiler giúp xem allocation rate; để đánh giá cache miss và memory bandwidth cần profiler/hardware counter phù hợp với hệ điều hành và CPU.

Đừng chỉ nhìn vào thời gian chạy trung bình. Hãy xem độ phân tán giữa các fork, throughput, thời gian trên mỗi phần tử, allocation/op, cache miss và mức băng thông. Với kernel chỉ có vài phép toán trên mỗi phần tử, nếu Vector API không cải thiện đáng kể thì nguyên nhân có thể là giới hạn memory bandwidth, chi phí load/store, tail/mask hoặc phần cứng không có vector instruction phù hợp.

### 13. Trạng thái hiện hành và cách biên dịch

| JDK | Trạng thái Vector API |
|---|---|
| Java 22–26 | Các vòng incubator trước đó; API có thể thay đổi giữa các bản. |
| Java 27 | Incubator lần thứ 12, JEP 537; vẫn thuộc module `jdk.incubator.vector`. |
| JDK tương lai | Chưa được coi là API ổn định cho đến khi có JEP hoàn tất và API Java SE tương ứng. |

Ví dụ biên dịch và chạy trên JDK 27:

```bash
javac --add-modules jdk.incubator.vector \
      -d out FloatVectorCompare.java

java --add-modules jdk.incubator.vector \
     -cp out FloatVectorCompare
```

Không cần `--enable-preview`; đây là incubator module, không phải preview feature. Khi nâng JDK, hãy đọc lại JEP và Javadoc của bản đích vì incubator API có thể đổi hoặc bị loại bỏ trước khi ổn định. Không nên đưa chữ ký Vector API vào public library API nếu thư viện cần tương thích nhị phân dài hạn trên nhiều JDK.

### 14. Checklist trước khi chọn Vector API

- [ ] Scalar và vector thực hiện cùng kiểu số, thứ tự phép toán và chính sách FMA.
- [ ] Reduction `ADD`/`MUL` được kiểm tra bằng tolerance hoặc thuật toán deterministic phù hợp yêu cầu.
- [ ] NaN, infinity, signed zero, overflow và underflow đã được đưa vào bộ dữ liệu kiểm thử.
- [ ] Dữ liệu được đọc/ghi liên tục; không tạo mảng trung gian không cần thiết.
- [ ] Vòng lặp dùng preferred species, `loopBound()` và scalar tail hoặc mask phù hợp.
- [ ] Vector values được giữ trong local variables; không gọi `toArray()` trong hot loop.
- [ ] Đã đo allocation, throughput và memory bandwidth trên phần cứng đích.
- [ ] Đã chấp nhận trạng thái incubator và kế hoạch cập nhật khi JDK thay đổi.

### Tài liệu tham khảo chính thức

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Significant Changes in JDK 27 Release — Vector API (Twelfth Incubator)](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [DoubleVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html)
- [VectorOperators — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html)
- [Java Language Specification, Java SE 27 — §15.4 Floating-Point Expressions and §15.7.3 Evaluation Respects Parentheses and Precedence](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://github.com/openjdk/jmh)
