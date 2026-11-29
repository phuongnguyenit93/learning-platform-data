# Load, store và phép toán với IntVector, FloatVector hoặc DoubleVector

> **Chương:** Vector API — thuộc module **JAVA_VERSION_JAVA24**. Bài học hướng dẫn nạp dữ liệu từ mảng (*load*), thực hiện phép toán trên nhiều lane và ghi kết quả về mảng (*store*) với `IntVector`, `FloatVector`, `DoubleVector`. Đây là một mảng kiến thức về tối ưu tính toán khi đánh giá JDK mới, bên cạnh Stream Gatherers, Class-File API, virtual threads, AOT và các API mật mã. Trọng tâm là **tính đúng đắn, xử lý phần dư, giới hạn hiệu năng và khả năng nâng cấp theo phiên bản**.

**Trạng thái hiện hành — tháng 11/2026:** Vector API nằm trong module **`jdk.incubator.vector`** và **vẫn là API incubator**, không phải API Java SE đã chuẩn hóa. JDK 24 mang **JEP 489 (Ninth Incubator)**; JDK 25 là JEP 508 (Tenth), JDK 26 là JEP 529 (Eleventh), JDK 27 là JEP 537 (Twelfth). Các khái niệm load/store, species, lane-wise operation và mask tiếp tục hữu ích; tuy nhiên cần **`--add-modules jdk.incubator.vector`**, và API incubator có thể thay đổi hoặc bị loại bỏ ở các phiên bản sau. **Không dùng `--enable-preview` chỉ để chạy Vector API**.

## 1. Mục tiêu bài học

Sau khi học, bạn sẽ có thể:

1. Giải thích vector, lane, SIMD và `VectorSpecies<T>`; biết vì sao không nên cố định số lane trên mọi CPU.
2. Nạp từ `int[]`/`float[]`/`double[]` bằng `fromArray(...)` và ghi kết quả bằng `intoArray(...)`.
3. Dùng `IntVector.add(...)`, `FloatVector.mul(...)`, `DoubleVector.mul(...).add(...)` và phân biệt phép toán vector với phép toán scalar.
4. Xử lý mảng có độ dài **không chia hết** số lane bằng **`loopBound` + scalar tail** hoặc **`VectorMask`**.
5. Biết cơ chế của masked load, masked store và masked arithmetic, không nhầm tác dụng của chúng.
6. Biên dịch/chạy ví dụ trên JDK 24–27 với đúng tùy chọn module và đối chiếu kết quả bằng phiên bản scalar.
7. Nhận diện giới hạn tính toán số nguyên, độ chính xác floating-point, chi phí tải/ghi bộ nhớ và việc tăng tốc không được đảm bảo.

**Kiến thức cần có:** Mảng nguyên thủy Java, vòng lặp `for`, phép toán `+`, `*` và lệnh `javac`/`java`.

## 2. Từ phép toán scalar tới SIMD

**Scalar:** Một lệnh trong Java biểu diễn một phép toán trên một cặp giá trị:

~~~java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
~~~

**Vector:** Một đối tượng vector biểu diễn **nhiều giá trị cùng kiểu nguyên thủy** ở các vị trí gọi là *lane*. Câu lệnh `va.add(vb)` biểu diễn phép cộng độc lập trên từng cặp lane.

~~~text
a:       [  1 |  2 |  3 |  4 ]
          +    +    +    +
b:       [ 10 | 20 | 30 | 40 ]
          ↓    ↓    ↓    ↓
result:  [ 11 | 22 | 33 | 44 ]
~~~

Sơ đồ chỉ dùng **4 lane để minh họa**, không khẳng định CPU nào cũng dùng 4 lane. Nếu JVM và phần cứng hỗ trợ, JIT compiler có thể ánh xạ các thao tác dạng này thành **SIMD instructions** (Single Instruction, Multiple Data). Khi không hỗ trợ một phép toán/hình dạng vector cụ thể, API vẫn có thể dùng cách thực hiện scalar, do đó **có API Vector không đồng nghĩa luôn nhanh hơn vòng lặp thông thường**.

~~~mermaid
flowchart LR
    A["Mảng nguyên thủy"] --> B["fromArray<br/>LOAD"]
    B --> C["IntVector / FloatVector / DoubleVector"]
    C --> D["add, mul, div,<br/>lanewise, compare"]
    D --> E["Vector kết quả"]
    E --> F["intoArray<br/>STORE"]
    F --> G["Mảng kết quả"]
~~~

### Ba kiểu vector trong bài

| Kiểu vector | Kiểu lane | Nguồn thường dùng | Ví dụ thao tác |
|---|---|---|---|
| `IntVector` | `int` (32-bit có dấu) | `int[]` | Cộng số lượng, trừ, nhân, toán tử bit |
| `FloatVector` | `float` (32-bit IEEE 754) | `float[]` | Nhân hệ số, cộng, chia, xử lý dữ liệu đo lường |
| `DoubleVector` | `double` (64-bit IEEE 754) | `double[]` | Biến đổi tuyến tính, phép tính cần độ chính xác double |

Các loại vector khác như `ByteVector`, `ShortVector` và `LongVector` cũng có trong module, nhưng ba kiểu trên giúp làm rõ nguyên tắc load/store dùng chung cho các kiểu nguyên thủy.

## 3. Cấu hình JDK và module incubator

Kiểm tra compiler và runtime đang sử dụng:

~~~shell
java --version
javac --version
java --list-modules
~~~

Trong danh sách module của JDK hỗ trợ Vector API, bạn sẽ thấy mục có tên `jdk.incubator.vector` (có kèm số phiên bản).

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 24 | **489** | Ninth Incubator |
| Java 25 | **508** | Tenth Incubator |
| Java 26 | **529** | Eleventh Incubator |
| Java 27 | **537** | Twelfth Incubator |

Trên JDK 24 trở lên, khi viết mã có import `jdk.incubator.vector.*` trong **unnamed module**, hãy thêm module này lúc biên dịch **và** chạy:

~~~shell
javac --add-modules jdk.incubator.vector VectorArrayOps.java
java --add-modules jdk.incubator.vector VectorArrayOps
~~~

Nếu chạy mã nguồn trực tiếp:

~~~shell
java --add-modules jdk.incubator.vector VectorArrayOps.java
~~~

Thông báo `warning: using incubating module(s): jdk.incubator.vector` khi compile/run là **bình thường**: nhắc rằng API chưa phải hợp đồng ổn định. Không được khắc phục bằng cách xóa import hoặc dùng `--enable-preview`. Nếu `module not found`, cần kiểm tra **bản JDK, distribution và Java runtime image** đã cài.

Với ứng dụng **named module**, `module-info.java` cần phụ thuộc:

~~~java
module example.vector {
    requires jdk.incubator.vector;
}
~~~

Điều này là cấu hình **khác** với ví dụ một tệp không có `module-info.java`. Các ứng dụng dùng `jlink` cần kiểm tra module incubator có được bao gồm trong runtime image hay không.

**Quyết định nâng cấp:** Java 25 LTS không biến Vector API thành chuẩn. Incubating API có thể bị thay đổi ở các bản phát hành sau, vì vậy chỉ nên phụ thuộc trực tiếp khi môi trường chạy được kiểm soát và có chính sách kiểm thử/migration rõ ràng.

## 4. VectorSpecies: chọn hình dạng thay vì hard-code số lane

Tạo một species cho mỗi kiểu:

~~~java
import jdk.incubator.vector.*;

VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;
VectorSpecies<Float> floats = FloatVector.SPECIES_PREFERRED;
VectorSpecies<Double> doubles = DoubleVector.SPECIES_PREFERRED;

System.out.println("Int lanes: " + ints.length());
System.out.println("Float lanes: " + floats.length());
System.out.println("Double lanes: " + doubles.length());
~~~

Đây là **đoạn mã minh họa đặt bên trong một phương thức Java**, không phải một tệp `.java` độc lập.

`VectorSpecies<T>` mô tả sự kết hợp giữa:

- **Kiểu phần tử** (`int`, `float`, `double`...).
- **Hình dạng vector** (số bit/lane được JVM lựa chọn).
- **Số lane**, qua `species.length()`.

`SPECIES_PREFERRED` là lựa chọn gợi ý của JVM dựa vào nền tảng thực thi, giúp code thích ứng tốt hơn giữa các CPU. Ví dụ cùng một chương trình có thể dùng số lane khác nhau trên phần cứng khác nhau. Không nên đoán rằng `SPECIES_PREFERRED` là 128 hoặc 256 bit trong mọi môi trường.

| API | Mục đích |
|---|---|
| `IntVector.SPECIES_PREFERRED` | Species được ưu tiên cho `int`. |
| `FloatVector.SPECIES_PREFERRED` | Species được ưu tiên cho `float`. |
| `DoubleVector.SPECIES_PREFERRED` | Species được ưu tiên cho `double`. |
| `species.length()` | Số phần tử nguyên thủy của một vector. |
| `species.loopBound(n)` | Điểm kết thúc của phần mảng xử lý trọn vector. |
| `species.indexInRange(i, n)` | Mask xác định lane nào tương ứng chỉ số hợp lệ trong mảng. |
| `species.vectorBitSize()` | Kích thước hình dạng vector tính bằng bit. |

**Chú ý về `loopBound`:** Với `n` không âm, kết quả là **bội lớn nhất của số lane không vượt quá `n`**. Phần còn lại có thể xử lý bằng vòng lặp scalar. Cách này an toàn hơn việc tự viết công thức bit-mask và giả định mọi vector có số lane là lũy thừa của 2.

## 5. Load và store: từ mảng vào vector rồi quay lại

Một vòng xử lý vector thường có ba bước:

~~~java
IntVector va = IntVector.fromArray(species, a, i); // load
IntVector vb = IntVector.fromArray(species, b, i); // load
IntVector sum = va.add(vb);                         // compute
sum.intoArray(result, i);                           // store
~~~

Ý nghĩa chính xác:

- `fromArray(species, array, offset)` đọc **`species.length()` phần tử liên tiếp** từ mảng, bắt đầu tại `offset`, theo thứ tự lane.
- `va.add(vb)` cộng từng lane; không thay trực tiếp mảng nguồn.
- `intoArray(result, offset)` ghi **từng lane kết quả** vào mảng đích từ `offset`.
- Các vector là **value-based/immutable** theo hợp đồng sử dụng; phép `add` trả về một vector kết quả mới, không sửa các lane của `va` hay `vb`.

**Điều kiện bắt buộc:** Với biến thể **không mask**, cả `offset` và toàn bộ `offset + lane` phải là chỉ số hợp lệ của mảng. Nếu thiếu phần tử cuối, Java ném `IndexOutOfBoundsException`; API không tự giảm số lane ở lượt cuối.

## 6. IntVector: cộng hai mảng, scalar tail xử lý phần dư

Đây là cách phổ biến và dễ tối ưu: dùng vector đầy đủ cho phần thân, sau đó vòng lặp scalar xử lý ít phần tử còn lại.

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class IntVectorAddition {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] add(int[] a, int[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Hai mảng khác độ dài");
        }

        int[] result = new int[a.length];
        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            IntVector left = IntVector.fromArray(SPECIES, a, i);
            IntVector right = IntVector.fromArray(SPECIES, b, i);
            left.add(right).intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }
}
~~~

Đoạn trên minh họa **phương thức trong một lớp**, không cần một tệp chạy riêng. Ở mục 9 sẽ có chương trình hoàn chỉnh chứa cả ba kiểu vector.

### Tại sao không bỏ vòng lặp thứ hai?

Giả sử một CPU/JVM dùng `SPECIES.length() = 4` (chỉ để minh họa), còn mảng có 10 phần tử:

| Lượt | Bắt đầu `i` | Xử lý |
|---|---:|---|
| Vector 1 | `0` | Chỉ số `0..3` |
| Vector 2 | `4` | Chỉ số `4..7` |
| Scalar tail | `8` và `9` | Hai phần tử còn lại |

`SPECIES.loopBound(10)` là `8` khi length bằng `4`. Phần `[8, 9]` không được `fromArray` ở dạng unmasked truy cập, vì số phần tử còn lại không đủ một vector.

### Semantics số nguyên

`IntVector.add` thực hiện phép cộng lane-wise của Java `int`. Tràn 32-bit **quấn vòng** giống `a[i] + b[i]`; không tự ném lỗi như `Math.addExact`.

~~~java
int a = Integer.MAX_VALUE;
int b = 1;
System.out.println(a + b);  // -2147483648
~~~

Nếu xử lý doanh thu, số lượng hoặc dữ liệu không cho phép overflow, cần thiết kế chiến lược kiểu dữ liệu/range checks, hoặc dùng `long`/`BigInteger` tùy bài toán. Không coi Vector API là giải pháp tự động phát hiện lỗi số học.

## 7. FloatVector: load/store có mask cho mảng không tròn lane

Thay vì xử lý phần dư bằng scalar, ta có thể **tạo mask** cho mọi lượt, trong đó lượt cuối chỉ bật những lane tương ứng chỉ số mảng còn hợp lệ.

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class FloatVectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static float[] multiply(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Hai mảng khác độ dài");
        }

        float[] result = new float[a.length];

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector left = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector right = FloatVector.fromArray(SPECIES, b, i, mask);
            FloatVector product = left.mul(right);
            product.intoArray(result, i, mask);
        }
        return result;
    }
}
~~~

Ở phần cuối mảng, các lane có mask là `false` sẽ được xử lý đặc biệt:

- **Masked load** `fromArray(..., mask)`: lane không bật nhận giá trị mặc định `0.0f`; không truy cập ô mảng ngoài phạm vi.
- **`left.mul(right)`** ở ví dụ trên vẫn thực hiện phép toán trên các lane của vector, kể cả các lane được nạp bằng `0.0f`. Điều này an toàn ở đây vì kết quả lane không hợp lệ **không được store**.
- **Masked store** `intoArray(..., mask)`: chỉ ghi lane được bật; lane tắt **không sửa** phần tử của mảng đích và không cần chỉ số mảng hợp lệ.

Ví dụ giả sử vector có 4 lane và chỉ còn 2 phần tử cần xử lý:

~~~text
Dữ liệu còn lại: [ 5.0 | 6.0 ]
Mask:           [  T  |  T  |  F  |  F  ]
Masked load:    [ 5.0 | 6.0 | 0.0 | 0.0 ]
Store có mask:    ghi    ghi   bỏ    bỏ
~~~

**Đừng bỏ mask khi store cuối vòng**, dù đã mask khi load. Nếu dùng `intoArray(result, i)` không mask mà còn thiếu phần tử, bạn vẫn có thể gặp `IndexOutOfBoundsException`.

## 8. DoubleVector: biến đổi tuyến tính với nhân và cộng

Giả sử mỗi số đo `x` cần chuyển thành `y = 2*x + 1`. Với `DoubleVector`:

~~~java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class DoubleVectorAffine {
    private static final VectorSpecies<Double> SPECIES =
            DoubleVector.SPECIES_PREFERRED;

    static double[] transform(double[] values, double scale, double offset) {
        double[] result = new double[values.length];

        for (int i = 0; i < values.length; i += SPECIES.length()) {
            VectorMask<Double> mask = SPECIES.indexInRange(i, values.length);

            DoubleVector data =
                    DoubleVector.fromArray(SPECIES, values, i, mask);

            DoubleVector updated = data.mul(scale).add(offset);
            updated.intoArray(result, i, mask);
        }
        return result;
    }
}
~~~

Phép `mul(scale)` và `add(offset)` sử dụng **scalar broadcast**: hệ số `scale`/`offset` được áp dụng cho mọi lane. Không cần tự tạo `double[]` lặp lại cùng hệ số để nhân vector.

Phép toán cũng có thể viết bằng operator tokens:

~~~java
import jdk.incubator.vector.VectorOperators;

// Trong một hàm đã có biến DoubleVector data:
DoubleVector result = data.lanewise(VectorOperators.MUL, 2.0)
                          .lanewise(VectorOperators.ADD, 1.0);
~~~

Đây là **đoạn mã minh họa**, không phải file Java độc lập. Các token `VectorOperators.ADD`, `MUL`, `DIV` và nhiều operator khác cho phép chọn phép tính lane-wise bằng API thống nhất.

### Floating-point cần được kiểm chứng riêng

`FloatVector` và `DoubleVector` hoạt động trên số floating-point IEEE 754 của Java:

- `+0.0` và `-0.0` khác dấu ở biểu diễn bit; cần thận trọng khi xử lý zero.
- `NaN` và ±Infinity có thể xuất hiện trong phép chia hoặc khi dữ liệu đầu vào có giá trị đặc biệt.
- `DoubleVector.div(...)` tuân theo phép chia floating-point: phép chia cho 0.0 thường sinh vô cực hoặc NaN, **không ném ArithmeticException** như chia nguyên cho 0.
- `fma(...)` là fused multiply-add, **có thể cho kết quả khác một chút** so với tách `mul(...).add(...)` vì cách làm tròn. Không tự đổi biểu thức nếu hệ thống yêu cầu so khớp bitwise.
- Việc sắp xếp lại thứ tự tính tổng nhiều số floating-point có thể gây khác biệt do làm tròn; vector hóa một phép giảm `sum` cần kiểm tra dung sai và tính tái lập.

Các ví dụ chính dùng số đơn giản để dễ kiểm tra. Với dữ liệu khoa học hoặc phân tích tài chính, cần **định nghĩa tiêu chuẩn sai số** trước khi chấp nhận một tối ưu hiệu năng.

## 9. Chương trình hoàn chỉnh: IntVector, FloatVector, DoubleVector

Tạo đúng một tệp **`VectorArrayOps.java`**. Ví dụ dưới đây có thể biên dịch với API incubator của **JDK 24–27** khi thêm `jdk.incubator.vector`:

~~~java
import java.util.Arrays;

import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorArrayOps {
    private static final VectorSpecies<Integer> INTS =
            IntVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Float> FLOATS =
            FloatVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Double> DOUBLES =
            DoubleVector.SPECIES_PREFERRED;

    // Chiến lược 1: vector đầy đủ, sau đó scalar tail.
    static int[] addInts(int[] a, int[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("int arrays differ in length");
        }

        int[] result = new int[a.length];
        int i = 0;
        int limit = INTS.loopBound(a.length);

        for (; i < limit; i += INTS.length()) {
            IntVector left = IntVector.fromArray(INTS, a, i);
            IntVector right = IntVector.fromArray(INTS, b, i);
            left.add(right).intoArray(result, i);
        }
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    // Chiến lược 2: dùng mask cho phần tử cuối mảng.
    static float[] multiplyFloats(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("float arrays differ in length");
        }

        float[] result = new float[a.length];

        for (int i = 0; i < a.length; i += FLOATS.length()) {
            VectorMask<Float> mask = FLOATS.indexInRange(i, a.length);
            FloatVector left = FloatVector.fromArray(FLOATS, a, i, mask);
            FloatVector right = FloatVector.fromArray(FLOATS, b, i, mask);
            left.mul(right).intoArray(result, i, mask);
        }
        return result;
    }

    // Chiến lược 3: DoubleVector với scalar broadcast và mask.
    static double[] scaleAndShift(double[] a, double scale, double bias) {
        double[] result = new double[a.length];

        for (int i = 0; i < a.length; i += DOUBLES.length()) {
            VectorMask<Double> mask = DOUBLES.indexInRange(i, a.length);
            DoubleVector values =
                    DoubleVector.fromArray(DOUBLES, a, i, mask);
            DoubleVector transformed = values.mul(scale).add(bias);
            transformed.intoArray(result, i, mask);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] intsA = {-3, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] intsB = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        float[] floatsA = {1f, -2f, 0.5f, 4f, 5f, 6f, 7f, 8f, 9f};
        float[] floatsB = {2f, 3f, 4f, 1f, 0.5f, -1f, 2f, 2f, 3f};
        double[] doubles = {1.0, 2.0, -3.0, 0.5, 4.0};

        System.out.println("IntVector    : "
                + Arrays.toString(addInts(intsA, intsB)));
        System.out.println("FloatVector  : "
                + Arrays.toString(multiplyFloats(floatsA, floatsB)));
        System.out.println("DoubleVector : "
                + Arrays.toString(scaleAndShift(doubles, 2.0, 1.0)));
    }
}
~~~

Chạy:

~~~shell
javac --add-modules jdk.incubator.vector VectorArrayOps.java
java --add-modules jdk.incubator.vector VectorArrayOps
~~~

Sau các thông báo incubator (nếu JDK in ra), phần kết quả chương trình sẽ là:

~~~text
IntVector    : [7, 22, 33, 44, 55, 66, 77, 88, 99]
FloatVector  : [2.0, -6.0, 2.0, 4.0, 2.5, -6.0, 14.0, 16.0, 27.0]
DoubleVector : [3.0, 5.0, -5.0, 2.0, 9.0]
~~~

Độ dài mảng trong ví dụ được chọn **không phụ thuộc vào số lane** trên máy người học. Nếu `SPECIES.length()` lớn hơn hoặc bằng độ dài mảng, phần `IntVector` có thể dùng **toàn scalar tail**, còn các phần dùng mask sẽ chạy một vector có số lane bật đúng bằng độ dài mảng. Trên các CPU khác, chương trình có thể đi qua nhiều lượt vector; **kết quả vẫn phải đúng**.

## 10. Phân biệt ba loại mask

Đây là chỗ dễ nhầm khi viết thao tác cuối mảng. Một mask là tập bit logic xác định lane bật/tắt:

| Thao tác | Lane có mask = `true` | Lane có mask = `false` |
|---|---|---|
| `FloatVector.fromArray(species, a, i, mask)` | Đọc phần tử mảng ở lane tương ứng. | Không đọc mảng; lane mới lấy giá trị mặc định `+0.0f`. |
| `DoubleVector.fromArray(species, a, i, mask)` | Đọc phần tử mảng hợp lệ. | Không đọc mảng; lane mới lấy giá trị mặc định `+0.0d`. |
| `vector.intoArray(a, i, mask)` | Ghi giá trị lane vào mảng. | **Không ghi**, giữ nguyên ô mảng nếu có. |
| `left.add(right, mask)` | Thực hiện phép cộng trên lane. | Phép toán bị bỏ qua; kết quả giữ lane tương ứng của **left**. |
| `left.mul(right, mask)` | Thực hiện phép nhân trên lane. | Kết quả giữ lane tương ứng của **left**. |

Ví dụ biểu diễn theo lane:

~~~text
left:       [2,  4,  6,  8]
right:      [1,  1,  1,  1]
mask:       [T,  F,  T,  F]

left.add(right, mask)
       =>   [3,  4,  7,  8]
             +   giữ +   giữ
~~~

**Phân biệt hai mục tiêu:** Mask của load/store thường để **bảo vệ phần dư và chỉ số hợp lệ**. Mask của phép toán dùng để **chọn lane nào thực hiện phép toán**, có thể phục vụ xử lý điều kiện nghiệp vụ. Không thể dùng mask của một toán tử số học để tự động bảo vệ thao tác load/store trước đó.

## 11. Khi nào dùng masked tail, khi nào dùng scalar tail?

Hai chiến lược đều đúng và đều được Javadoc chính thức của `jdk.incubator.vector` mô tả.

| Tiêu chí | `loopBound` + scalar tail | `indexInRange` + masked load/store |
|---|---|---|
| Vòng xử lý chính | Không mask; mỗi lần là một vector đủ lane. | Thường dùng mask ở mỗi lượt (hoặc riêng lượt cuối). |
| Phần dư cuối mảng | Vòng `for` scalar. | Mask chỉ bật số lane có dữ liệu. |
| Mã nguồn | Nhiều đoạn loop nhưng dễ hiểu. | Một loop thống nhất cho cả mảng. |
| Kiểm tra chỉ số | `loopBound` bảo đảm phần vector đủ dữ liệu. | Mask chặn lane không hợp lệ ở load/store. |
| Hiệu năng | Có thể giảm overhead mask ở vòng chính. | Có thể gọn hơn; overhead/optimization tùy CPU/JIT. |
| Dùng khi nào | Xử lý mảng lớn, phép toán đơn giản. | Muốn code thống nhất, nhiều điều kiện/mask hoặc phần dư linh hoạt. |

Có thể tối ưu kiểu kết hợp:

~~~java
int i = 0;
int bound = species.loopBound(n);

for (; i < bound; i += species.length()) {
    // load, compute, store KHÔNG mask
}

if (i < n) {
    // Dùng species.indexInRange(i, n) cho DUY NHẤT lượt cuối.
}
~~~

Đây là **mẫu cấu trúc**, không phải code biên dịch độc lập. Phải dùng `species` đúng kiểu vector đang xử lý và truyền mask tương ứng tới cả masked load/store.

**Trường hợp mảng rỗng:** `n = 0`, cả loop vector và tail sẽ không chạy, kết quả là mảng rỗng. Không tự tạo một lượt vector ở vị trí `i=0` rồi gọi unmasked `fromArray` đối với mảng rỗng.

## 12. Kiểm tra tính đúng bằng phiên bản scalar

Vectorization chỉ có ích khi **kết quả đúng**. Đầu tiên cần viết hoặc giữ một đường scalar làm cơ sở kiểm thử:

~~~java
static int[] scalarAddInts(int[] a, int[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("different lengths");
    }
    int[] r = new int[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] + b[i];
    }
    return r;
}

static float[] scalarMultiplyFloats(float[] a, float[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("different lengths");
    }
    float[] r = new float[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] * b[i];
    }
    return r;
}

static double[] scalarScaleAndShift(double[] a, double scale, double bias) {
    double[] r = new double[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] * scale + bias;
    }
    return r;
}
~~~

Đây là các **phương thức** có thể thêm vào class `VectorArrayOps`. Với bộ dữ liệu đơn giản trong ví dụ chính, có thể dùng `Arrays.equals` để đối chiếu mảng. Với bộ dữ liệu dấu phẩy động phức tạp, đặt tiêu chuẩn rõ ràng cho sai số, NaN, ±Infinity, signed zero và kết quả bitwise; không chỉ kiểm tra tổng quát kiểu “gần đúng” nếu nghiệp vụ cần chính xác tuyệt đối.

### Bộ ca kiểm thử bắt buộc

| Trường hợp | Mục tiêu |
|---|---|
| `n = 0` | Không truy cập mảng và trả kết quả rỗng. |
| `n = 1` | Phần dư nhỏ nhất. |
| `n = species.length() - 1` | Mask/tail có gần như một vector nhưng vẫn thiếu lane. |
| `n = species.length()` | Đúng một vector trọn vẹn. |
| `n = species.length() + 1` | Một vector đầy đủ + một phần dư. |
| `n = 3*species.length() + 2` | Nhiều vòng và phần dư. |
| Hai mảng khác độ dài | Ném lỗi kiểm tra đầu vào; không đọc quá giới hạn. |
| `Integer.MAX_VALUE` cộng `1` | Xác nhận chính sách overflow kiểu `int`. |
| `Float.NaN`, ±Infinity, `-0.0f` | Kiểm tra quy tắc floating-point. |
| Dữ liệu lớn ngẫu nhiên và nhiều hạt giống | So sánh với bản scalar trên các cấu hình CPU/JVM khác nhau. |

Các test dùng `species.length()` khi chạy, thay vì hard-code `8` hay `16`. Điều này quan trọng vì **độ dài vector được JVM lựa chọn**.

### Kiểm tra bằng một đoạn mã nhanh

~~~java
import java.util.Arrays;

int[] a = {1, 2, 3};
int[] b = {10, 20, 30};

// Đoạn nằm trong main/test; VectorArrayOps đã biên dịch:
int[] expected = {11, 22, 33};
int[] actual = VectorArrayOps.addInts(a, b);

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Vector result mismatch");
}
~~~

Đối với `float`/`double`, không nhất thiết có thể so sánh mọi dữ liệu ngẫu nhiên bit-by-bit khi bạn thay đổi thứ tự phép toán hoặc dùng FMA. **Định nghĩa ngữ nghĩa cần giữ trước khi tối ưu**.

## 13. Những sai lầm khi load, store và tính toán

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `package jdk.incubator.vector is not visible` | Chưa thêm module vào quá trình compile. | `javac --add-modules jdk.incubator.vector ...`. |
| `NoClassDefFoundError` hoặc module không được phân giải khi chạy | Thiếu module lúc runtime. | `java --add-modules jdk.incubator.vector ...`, kiểm tra JDK/runtime image. |
| `warning: using incubating module(s)` | API chưa được chuẩn hóa. | Hiểu là cảnh báo có chủ ý; không thay bằng cờ preview. |
| `IndexOutOfBoundsException` ở lượt cuối | Dùng `fromArray/intoArray` không mask khi mảng thiếu phần tử. | Dùng `loopBound` và scalar tail hoặc masked load/store. |
| Kết quả cuối mảng sai/không được ghi | Mask store không bật đủ lane thực. | Sử dụng `species.indexInRange(i, n)`, không tạo mask cố định sai. |
| Mảng đầu vào thay đổi ngoài ý muốn | Store nhầm vào mảng nguồn hoặc dùng chung đầu vào/đầu ra. | Kiểm tra đích `intoArray`; cấp mảng kết quả riêng khi cần. |
| Hai vector không tương thích | Khác loại lane hoặc species/shape. | Dùng cùng `VectorSpecies<T>` cho các toán hạng của cùng phép toán. |
| Mảng `int[]` được đưa vào `FloatVector.fromArray` | API kiểu hóa chặt theo primitive element type. | Chọn `IntVector` hoặc chuyển kiểu dữ liệu có chủ đích, không cast thô. |
| Tràn `int` không phát hiện | `IntVector.add` tuân theo phép cộng `int` với wraparound. | Dùng kiểm tra/range policy hoặc kiểu số phù hợp. |
| Kết quả `float/double` khác bản tối ưu khác | Làm tròn, thứ tự phép toán, FMA, NaN/signed zero. | Kiểm tra yêu cầu chính xác và các phép toán đã dùng. |
| Chạy được nhưng chậm hơn scalar | Dữ liệu nhỏ, JIT chưa warm up, vector không được intrinsic hóa, memory-bound hoặc overhead. | Benchmark trên CPU/JDK mục tiêu, so cả scalar đã được JVM tự vector hóa. |
| Build trên JDK mới lỗi dù source JDK cũ chạy được | Incubator không cam kết API/binary compatibility lâu dài. | Cố định JDK đích, kiểm tra Javadoc JDK đó và test lại khi nâng cấp. |

### Tại sao `Math.addExact` khác cộng vector?

`Math.addExact(a, b)` báo lỗi khi `int` tràn. Trong khi đó, `IntVector.add` thực hiện cộng lane-wise theo ngữ nghĩa `int` mặc định. Nếu yêu cầu phát hiện overflow **trên từng lane**, không thể thay `Math.addExact` bằng `IntVector.add` mà không bổ sung logic kiểm tra. Có thể chọn chạy scalar cho đường cần kiểm soát overflow chặt, hoặc xây dựng kiểm tra vector riêng và xác minh thật kỹ.

### Tại sao phép chia floating-point không báo lỗi như số nguyên?

`FloatVector.div`/`DoubleVector.div` xử lý các giá trị IEEE 754 tương tự `float`/`double` scalar. Với số bị chia không bằng 0 và số chia `0.0`, kết quả thường là ±Infinity; `0.0/0.0` cho NaN. Nếu ứng dụng cần cấm chia 0, kiểm tra dữ liệu **trước** khi chia thay vì trông đợi `ArithmeticException`.

## 14. Hiệu năng thực tế và cách thử nghiệm

Vector API cho phép mô tả ý định SIMD rõ ràng, nhưng **không thể đảm bảo số lần tăng tốc cố định**:

- **CPU/JIT:** Vector width và instruction set như AVX, NEON, SVE; một số phép toán không có intrinsic tương ứng có thể dùng scalar fallback.
- **Độ dài dữ liệu:** Với mảng rất nhỏ, overhead chuẩn bị species/mask và JIT warm-up có thể lớn hơn lợi ích.
- **Băng thông bộ nhớ:** Nếu phần lớn thời gian dành để đọc/ghi mảng, SIMD không thể vượt giới hạn bandwidth.
- **GC/boxing:** Vector API làm việc với mảng nguyên thủy; tránh boxing từng giá trị sang `Integer`/`Float`/`Double` trong hot loop.
- **Tự động vector hóa:** JIT đã có thể vector hóa một số vòng lặp scalar. Benchmark phải so với bản scalar **đã được tối ưu tốt**, không so với vòng lặp cố tình kém.
- **Khác biệt API incubator:** Có thể thay đổi qua các bản JDK; một tối ưu có lợi trên JDK 24/CPU A không bảo đảm như vậy trên JDK 27/CPU B.

Để đo tương đối công bằng, dùng công cụ như **JMH**, có warm-up và nhiều iteration, tham số hóa kích thước mảng, tránh benchmark loại bỏ kết quả do dead-code elimination, và ghi rõ JVM flags/CPU. Kiểm tra correctness **trước** khi benchmark. Các bài test chính xác có thể dùng nhiều tổ hợp `n = species.length() ± 1` để bắt lỗi tail.

**Tích hợp sản phẩm:** Khi code có vòng đời dài và nhiều JDK được hỗ trợ, nên bọc logic Vector API sau một giao diện đơn giản, ví dụ:

~~~java
interface ArrayMath {
    int[] add(int[] a, int[] b);
}
~~~

Có thể có bản scalar thuần Java làm fallback và bản incubator được build/đóng gói có chủ đích cho runtime đã kiểm thử. **Không** load bản incubator trên một runtime không có module mà vẫn mong nó hoạt động bình thường. Thiết kế packaging/module resolution và bộ kiểm thử phải được xem xét ở bước triển khai.

## 15. Bài tập thực hành

1. **Load/store cơ bản:** Dùng `IntVector.fromArray` đọc một vector từ `int[]` và `intoArray` ghi sang mảng khác. Dự đoán thứ tự lane rồi kiểm tra.
2. **Phần dư:** Viết `addInts` dùng `loopBound`, sau đó biến thể dùng `indexInRange` cho **mọi** lượt. So sánh kết quả cho độ dài `0`, `1`, `species.length()+1`.
3. **Masked load/store:** Tạo mảng đích đã điền `-1f`, chỉ ghi vài lane với `VectorMask<Float>`. Kiểm tra những ô không được chọn vẫn bằng `-1f`.
4. **Nhân mảng float:** Viết bản `FloatVector.mul` với mask và so sánh với bản scalar `a[i] * b[i]` trên dữ liệu âm, bằng 0 và phần dư cuối mảng.
5. **Biến đổi double:** Dùng `DoubleVector.mul(2.0).add(1.0)`, sau đó thay bằng `lanewise(VectorOperators.MUL, 2.0).lanewise(VectorOperators.ADD, 1.0)`. Xác minh đầu ra.
6. **Phép chia:** Dùng `DoubleVector.div` và thử đầu vào có `0.0`, `-0.0`, `NaN`, `Infinity`. Mô tả kết quả theo IEEE 754.
7. **Overflow:** Thử `Integer.MAX_VALUE + 1` trong bản scalar và vector, sau đó giải thích vì sao phải có chính sách overflow nếu đây là dữ liệu nghiệp vụ.
8. **Đa CPU:** In `SPECIES_PREFERRED.length()` của ba kiểu trên hai máy hoặc môi trường JVM khác nhau (nếu có). Không viết test phụ thuộc một số lane cố định.
9. **Kiểm chứng tốc độ:** Benchmark bản scalar và vector trên mảng nhỏ/vừa/lớn; giải thích vì sao đôi khi scalar đã tối ưu có thể nhanh tương đương hoặc hơn.
10. **Nâng cấp:** Viết lệnh compile/run cho JDK 24 và JDK 27; giải thích vì sao **đều dùng `--add-modules`** và chưa thể coi `jdk.incubator.vector` là API chuẩn.

**Tiêu chí hoàn thành:** Bạn tự viết được pipeline **load → phép toán theo lane → store** cho `IntVector`, `FloatVector` và `DoubleVector`, xử lý đúng phần dư không vượt chỉ số mảng, hiểu sai khác giữa mask trên load/store và mask trên arithmetic, đồng thời nêu được trạng thái **incubator** và giới hạn tăng tốc của API.

## 16. Tài liệu tham khảo chính thức

1. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — xác nhận **JEP 489: Vector API (Ninth Incubator)**.
2. OpenJDK, [JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — mục tiêu và lộ trình Vector API ở Java 24.
3. Oracle, [`jdk.incubator.vector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — SIMD, species, masked load/store, `loopBound`, ví dụ vector/scalar tail và lưu ý hiệu năng.
4. Oracle, [`IntVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray`, `intoArray`, `add` và phép toán trên các lane kiểu `int`.
5. Oracle, [`FloatVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) — masked load/store, `mul`, phép toán dấu phẩy động.
6. Oracle, [`DoubleVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html) — phép toán `mul`, `add`, `div`, scalar broadcast.
7. Oracle, [`VectorSpecies` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `length`, `loopBound`, `indexInRange` và shape.
8. Oracle, [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html) — JEP 508 (Tenth Incubator).
9. Oracle, [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — JEP 529 (Eleventh Incubator).
10. Oracle, [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — JEP 537 (Twelfth Incubator), xác nhận Vector API vẫn là incubator.

> **Lưu ý bảo trì:** Trong tài liệu API `jdk.incubator.vector` có nhãn **“Incubating Feature. Will be removed in a future release.”** Đây là cảnh báo chuẩn về tính thử nghiệm của incubator, **không có nghĩa API đã biến mất khỏi Java 27**. Luôn đối chiếu phiên bản JDK thực tế trước khi chọn giải pháp phát hành lâu dài.
