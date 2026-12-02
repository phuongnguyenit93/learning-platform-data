# Đối chiếu mã scalar với mã vector và kiểm tra lợi ích thực tế

> **Chương: Vector API — Java 24.** `jdk.incubator.vector` cho phép viết các phép tính SIMD (*Single Instruction, Multiple Data*) trực tiếp trong Java. Ở **JDK 24, JEP 489 là lần incubator thứ 9**, **không phải API chuẩn đã final**. Tính đến **29/11/2026**, Vector API vẫn **incubator lần thứ 12 trong JDK 27 (JEP 537)**. Khi học hoặc thử nghiệm, phải kích hoạt module bằng `--add-modules jdk.incubator.vector`; **không dùng `--enable-preview` chỉ cho Vector API**. Bài tập trung đối chiếu cùng một phép tính với vòng lặp scalar và Vector API, kiểm tra tính đúng trên các độ dài dữ liệu, đo hiệu năng bằng phương pháp có kiểm soát và quyết định khi nào nên sử dụng. Đối với hệ thống mới, chọn bản phân phối JDK **đang được cập nhật** và giữ phương án fallback không phụ thuộc incubator.

## 1. Scalar và vector khác nhau như thế nào?

**Scalar** xử lý các phần tử bằng các phép toán đơn lẻ. Với ba mảng `int[] a`, `b`, `out`, ta muốn tính:

```java
out[i] = a[i] * 3 + b[i];
```

Vòng lặp scalar:

```java
for (int i = 0; i < a.length; i++) {
    out[i] = a[i] * 3 + b[i];
}
```

**SIMD** cho phép một lệnh phần cứng áp dụng cùng phép toán lên nhiều phần tử (**lanes**) của vector. Nếu CPU và JIT cung cấp vector có **8 lanes kiểu `int`**, một phép `mul` vector mô tả 8 phép nhân của 8 phần tử tương ứng; một phép `add` mô tả 8 phép cộng.

```mermaid
flowchart LR
    subgraph S["Scalar — lần lượt theo phần tử"]
      A0["a[0]*3+b[0]"] --> A1["a[1]*3+b[1]"] --> A2["a[2]*3+b[2]"]
    end
    subgraph V["Vector — một bước xử lý nhiều lanes"]
      B["a[i..i+VL-1]"] --> M["mul(3)"] --> C["add(b vector)"] --> D["out[i..i+VL-1]"]
    end
```

Sơ đồ chỉ mô tả **ý tưởng**. JIT có thể **tự vector hóa** vòng lặp scalar trên một số CPU, và việc viết `IntVector` **không tự đảm bảo** có lệnh SIMD tối ưu hoặc tăng tốc.

### Từ vựng cần nhớ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `IntVector` | Vector các phần tử nguyên thủy `int` | `IntVector.fromArray(...)` |
| **Lane** | Một vị trí chứa giá trị `int` trong vector | 256 bit / 32 bit = 8 lanes |
| `VectorSpecies<Integer>` | Mô tả kiểu phần tử và shape/số lanes | `IntVector.SPECIES_PREFERRED` |
| `SPECIES.length()` | Số phần tử mỗi vector xử lý | Tùy CPU/JVM, không hardcode 8 |
| `SPECIES.loopBound(n)` | Mốc cuối của các block đủ lanes | Với 8 lanes, `n=19` ⇒ `16` |
| **Tail** | Các phần tử lẻ cuối mảng, chưa đủ một vector | Với `n=19`, xử lý `16..18` |
| `VectorMask<Integer>` | Cho phép chỉ tác động lên lanes hợp lệ | `SPECIES.indexInRange(i,n)` |
| **JIT auto-vectorization** | JVM tự chuyển một số vòng lặp scalar thành SIMD | Phải đo và/hoặc kiểm tra mã máy |
| **SIMD vs parallel streams** | SIMD xử lý nhiều lanes trong một tác vụ; parallel threads phân chia công việc giữa threads | Hai tầng tối ưu khác nhau |

## 2. Trạng thái API và cách kích hoạt đúng

Vector API là **incubating module**, khác với **preview language feature** và khác API **final**:

| Phiên bản Java | JEP | Trạng thái Vector API |
| --- | --- | --- |
| Java 24 | **JEP 489** | **Ninth Incubator** |
| Java 25 LTS | **JEP 508** | **Tenth Incubator** |
| Java 26 | **JEP 529** | **Eleventh Incubator** |
| Java 27 | **JEP 537** | **Twelfth Incubator**, **chưa final** |

Các lần incubator tiếp tục cho phép thử nghiệm trước khi thiết kế được chuẩn hóa; **API hoặc cơ chế hỗ trợ có thể thay đổi hoặc bị loại bỏ ở bản tương lai**. Không gắn nhãn nó là tính năng ổn định của Java SE chỉ vì đã tồn tại nhiều phiên bản.

### Với chương trình đặt trên classpath (không có `module-info.java`)

```sh
# Dùng javac và java thuộc cùng bản JDK có module incubator.
java --version
javac --version

# Biên dịch:
javac --add-modules jdk.incubator.vector VectorScalarComparison.java

# Chạy:
java --add-modules jdk.incubator.vector VectorScalarComparison
```

Nếu dùng source-file mode, có thể:

```sh
java --add-modules jdk.incubator.vector VectorScalarComparison.java
```

Có thể xuất hiện cảnh báo **`WARNING: Using incubator modules: jdk.incubator.vector`**; đây là thông báo có chủ đích của JDK. **Không thêm `--enable-preview` chỉ để tắt/sửa cảnh báo đó** — cờ preview có mục đích khác.

Nếu viết **named module**:

```java
module my.vector.experiment {
    requires jdk.incubator.vector;
}
```

Tùy cách đóng gói, thiết lập module path và runtime, module descriptor này giải quyết phần phụ thuộc incubator. Với **classpath** như ví dụ, cần đưa incubator vào module graph bằng `--add-modules` ở **cả compile và run**.

## 3. Một ví dụ trọn vẹn: scalar và `IntVector` có cùng đặc tả

Ta dùng kiểu **`int`**, không dùng `float`, để kết quả của hai biến thể có thể so sánh **chính xác từng phần tử**, kể cả khi số học `int` bị overflow (cả hai dùng số học `int` của Java). Điều này giúp tách kiểm tra **tính đúng** khỏi vấn đề số thực, FMA hay thứ tự reduction.

Lưu thành **`VectorScalarComparison.java`**:

```java
import java.util.Arrays;
import java.util.Random;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorScalarComparison {
    // JVM/CPU chọn species thích hợp; không giả định số lanes cố định.
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    private static void checkSizes(int[] a, int[] b, int[] out) {
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Ba mảng phải cùng độ dài");
        }
    }

    // Baseline: một phần tử mỗi vòng lặp.
    public static void scalarKernel(int[] a, int[] b, int[] out) {
        checkSizes(a, b, out);
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] * 3 + b[i];
        }
    }

    // Vector: mỗi vòng lặp xử lý SPECIES.length() phần tử.
    public static void vectorKernel(int[] a, int[] b, int[] out) {
        checkSizes(a, b, out);
        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);

            // Cùng công thức scalar: a[i] * 3 + b[i].
            IntVector result = va.mul(3).add(vb);
            result.intoArray(out, i);
        }

        // Xử lý tail chưa đủ một vector.
        for (; i < a.length; i++) {
            out[i] = a[i] * 3 + b[i];
        }
    }

    private static void checkCase(int n, Random random) {
        int[] a = new int[n];
        int[] b = new int[n];

        for (int i = 0; i < n; i++) {
            a[i] = random.nextInt();
            b[i] = random.nextInt();
        }

        int[] scalar = new int[n];
        int[] vector = new int[n];
        scalarKernel(a, b, scalar);
        vectorKernel(a, b, vector);

        if (!Arrays.equals(scalar, vector)) {
            throw new AssertionError("Sai kết quả ở độ dài " + n);
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] b = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        int[] scalar = new int[a.length];
        int[] vector = new int[a.length];

        scalarKernel(a, b, scalar);
        vectorKernel(a, b, vector);

        System.out.println("lanes = " + SPECIES.length());
        System.out.println("scalar = " + Arrays.toString(scalar));
        System.out.println("vector = " + Arrays.toString(vector));
        System.out.println("equal = " + Arrays.equals(scalar, vector));

        Random random = new Random(20261129);
        int lanes = SPECIES.length();
        for (int n : new int[] {
                0, 1, lanes - 1, lanes, lanes + 1, 17, 31, 1025
        }) {
            checkCase(n, random);
        }
        System.out.println("Các ca kiểm tra đều khớp.");
    }
}
```

**Lệnh JDK 24+ (đúng bản JDK và có module):**

```sh
javac --add-modules jdk.incubator.vector VectorScalarComparison.java
java --add-modules jdk.incubator.vector VectorScalarComparison
```

Một phần kết quả **không phụ thuộc số lanes**:

```text
scalar = [13, 26, 39, 52, 65, 78, 91, 104, 117]
vector = [13, 26, 39, 52, 65, 78, 91, 104, 117]
equal = true
Các ca kiểm tra đều khớp.
```

Dòng `lanes = ...` **thay đổi theo CPU, JVM và lựa chọn species**; không đặt một số lanes cố định làm kỳ vọng kiểm thử đa nền tảng.

### Đối chiếu từng phần

| Việc cần làm | Scalar | Vector |
| --- | --- | --- |
| Đọc đầu vào | `a[i]`, `b[i]` | `IntVector.fromArray(SPECIES, ..., i)` |
| Nhân với 3 | `a[i] * 3` | `va.mul(3)` |
| Cộng kết quả | `+ b[i]` | `.add(vb)` |
| Ghi đầu ra | `out[i] = ...` | `result.intoArray(out, i)` |
| Lặp | `i++` | `i += SPECIES.length()` |
| Phần dư | Có sẵn trong vòng lặp | **Phải** xử lý tail |
| Khả năng SIMD | JIT **có thể tự vector hóa** | Code biểu diễn phép toán vector tường minh |
| Cần module incubator | **Không** | **Có** |

`IntVector` là **immutable/value-based** theo mô hình API: `va.mul(3)` tạo biểu diễn vector kết quả thay vì sửa `va` tại chỗ. Trên đường thực thi nóng, JIT có thể tối ưu object trung gian; **không giả định luôn không cấp phát**, đặc biệt ở interpreter hoặc trên CPU/JVM không được tối ưu tương ứng.

## 4. Vì sao cần `SPECIES_PREFERRED` và `loopBound`?

```java
private static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
```

**Species** xác định **kiểu phần tử** và **shape** của vector. Ví dụ có các species `IntVector.SPECIES_128`, `SPECIES_256`, `SPECIES_512`, nhưng **width tối ưu** có thể khác giữa x86 và AArch64, thậm chí khác trong cùng họ CPU.

Vì thế khi viết code **portable**:

- Dùng `SPECIES_PREFERRED` để JVM chọn species ưu tiên trên nền tảng đang chạy.
- Dùng `SPECIES.length()` thay vì hardcode 4/8/16 lanes.
- Dùng `SPECIES.loopBound(array.length)` để chỉ đi tới những **block đủ lanes**.

Giả sử máy có 8 lanes và `n=19`:

```text
Indices:  0 1 2 3 4 5 6 7 | 8 9 10 11 12 13 14 15 | 16 17 18
Block:    [------ vector 1 ----] [------- vector 2 -----] [tail]
loopBound(19) = 16
```

Nếu gọi `IntVector.fromArray(SPECIES, a, 16)` **không có mask** trong trường hợp này, JVM có thể ném `IndexOutOfBoundsException` vì cần đọc đủ 8 lanes. Phải dùng **scalar tail** như ví dụ hoặc **masked load/store**.

### Vì sao không tự tính `loopBound` bằng bitwise?

Một công thức kiểu `n & ~(lanes - 1)` chỉ đúng khi số lanes phù hợp điều kiện nhất định, điển hình là lũy thừa của 2. API **không yêu cầu code người dùng** dựa vào giả định đó. `SPECIES.loopBound(n)` đã thể hiện đúng ý đồ và dễ đọc hơn.

## 5. Cách khác xử lý tail: `VectorMask`

Có thể xử lý toàn bộ mảng với các vòng lặp vector **có mask**, kể cả block cuối chưa đầy. Đây là mã thay thế cho `vectorKernel`; đổi tên thành `vectorKernelMasked`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

// Đặt trong cùng lớp có SPECIES và checkSizes của ví dụ chính.
public static void vectorKernelMasked(int[] a, int[] b, int[] out) {
    checkSizes(a, b, out);

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Integer> mask = SPECIES.indexInRange(i, a.length);

        IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
        IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);
        IntVector result = va.mul(3).add(vb);
        result.intoArray(out, i, mask);
    }
}
```

Ý nghĩa:

- `SPECIES.indexInRange(i, a.length)` đánh dấu lanes có chỉ số thực `i + lane` thuộc `[0, a.length)`.
- Masked load **không đọc những phần tử ngoài mảng**; lanes tắt nhận giá trị mặc định.
- Masked store **không ghi những lanes tắt**.
- `IntVector` vẫn có số lanes cố định, **không rút ngắn vector** cho block cuối.

**Hai hướng đều đúng về semantics, không chắc hướng nào nhanh hơn.** CPU và JVM có thể phải thực hiện masked operations bằng cách kết hợp nhiều lệnh thay vì một lệnh mask native; tác động phụ thuộc CPU và dữ liệu.

| Chiến lược tail | Ưu điểm | Nhược điểm cần đo |
| --- | --- | --- |
| Full vectors + scalar tail | Không cần mask cho vòng lặp chính; dễ tối ưu | Có nhánh scalar riêng |
| Masked vector mỗi block | Một cấu trúc vòng lặp; không có scalar tail | Tạo/tính mask cho từng block, có thể tốn overhead |
| Full vectors không mask và **không tail** | **Sai** cho mảng có phần dư | Bỏ dữ liệu hoặc truy cập ngoài mảng |

**Kiểm thử quan trọng:** `length=0`, `1`, `lanes-1`, `lanes`, `lanes+1`, kích thước lớn và các dữ liệu biên. Không chỉ chạy với `length` chia hết cho species.

## 6. Tính đúng trước hiệu năng: `int`, `float` và overflow

### Với `int`

Phép toán:

```java
out[i] = a[i] * 3 + b[i];
```

có cùng phép nhân/cộng số nguyên trên từng lane trong vector. Khi `int` vượt miền biểu diễn, Java dùng phép toán 32-bit theo semantics của `int`; kết quả bị wrap theo quy tắc arithmetic, **không tự ném exception**. Scalar và `IntVector.mul(...).add(...)` dùng cùng phép toán nên có thể so sánh bằng `Arrays.equals`.

Nếu dữ liệu tài chính hoặc định danh không chấp nhận overflow, cả hai cách đều **cần kiểm tra miền giá trị trước**; Vector API không thay thế `Math.multiplyExact`/`Math.addExact` hoặc kiểu số thích hợp.

### Với `float` và `double`

Không tự giả định hai phiên bản phải trả **bit pattern giống nhau** nếu thuật toán thay đổi thứ tự hoặc kiểu phép toán:

- **Thứ tự cộng trong reduction** có thể khác, làm thay đổi rounding của floating-point.
- **FMA** (`FloatVector.fma` hoặc `DoubleVector.fma`) thực hiện fused multiply-add, có quy tắc làm tròn khác phép nhân rồi cộng tách riêng.
- **NaN**, vô cực, `+0.0`/`-0.0` và subnormal phải được đưa vào test nếu có ý nghĩa.
- **`FloatVector.SPECIES_PREFERRED`** và masked operations có thể chọn đường máy khác theo kiến trúc.

Nếu bắt buộc đối chiếu floating-point, hãy định nghĩa **chuẩn so sánh trước**: yêu cầu tương đương bitwise, ngưỡng sai số tuyệt đối/tương đối, hoặc điều kiện miền nghiệp vụ. **Không dùng duy nhất `Math.abs(a-b) < epsilon`** vì nó không giải quyết đầy đủ `NaN`, vô cực hay zero có dấu.

### Aliasing và dữ liệu chia sẻ

Ví dụ chính dùng **ba mảng độc lập**. Với phép toán lane-wise đọc cùng chỉ số và ghi tại chính chỉ số đó, một số trường hợp aliasing vẫn có thể đúng, nhưng khi chuyển sang `rearrange`, `slice`, stencil, convolution hoặc phép tính phụ thuộc hàng xóm, `out` trùng mảng nguồn có thể phá tính đúng. Kiểm thử riêng hoặc yêu cầu **input/output không chồng lấn**.

Không để nhiều thread ghi chồng các vùng `out` mà không có giao thức đồng bộ. **SIMD không đồng nghĩa thread-safe**.

## 7. Đo lợi ích thực tế: một câu hỏi định lượng

**Không thể kết luận vector nhanh hơn scalar chỉ từ số lanes.** JVM C2 có thể tự vector hóa vòng lặp scalar; một phép toán đơn giản có thể đã gần mức trần của **băng thông bộ nhớ**. Ngược lại, với dữ liệu lớn hoặc phép toán phức tạp mà JIT không tự tối ưu, Vector API có thể đem lại cải thiện.

Các nguyên nhân chính ảnh hưởng hiệu năng:

| Yếu tố | Tác động đến kết quả |
| --- | --- |
| **Auto-vectorization** | Baseline scalar có thể đã dùng SIMD, nên lợi thế vector tường minh nhỏ |
| **JIT warm-up / tiered compilation** | Các lần chạy đầu thường chưa phản ánh steady-state |
| **Array size** | Mảng rất nhỏ bị overhead call, bounds checking, vector setup chi phối |
| **Memory bandwidth/cache** | Với thao tác ít phép tính trên lượng dữ liệu lớn, bộ nhớ có thể là nút thắt |
| **CPU instruction set** | AVX2, AVX-512, NEON hoặc nền tảng khác có hiệu quả khác nhau |
| **Species width** | Vector rộng chưa chắc nhanh hơn khi xung nhịp hoặc đường mask bị ảnh hưởng |
| **Tail/mask overhead** | Kích thước không chia hết cho lanes có chi phí khác nhau |
| **GC/heap** | Cấp phát, locality, pause và kích thước working set có thể ảnh hưởng |
| **JVM vendor/patch/flags** | Compiler backend và cách chọn instruction có thể khác |
| **Độ phức tạp phép toán** | Nhiều thao tác cross-lane, gather/scatter hoặc rẽ nhánh có thể đắt |

**Kết luận cần đo theo workload**, không có một hệ số tăng tốc mặc định như “vector = nhanh gấp số lanes”.

## 8. Benchmark bằng JMH: tránh sai lầm của `System.nanoTime()` đơn giản

**JMH (Java Microbenchmark Harness)** là công cụ chuyên dụng để đo code trên JVM. JMH **không thuộc JDK**, cần thêm dependency/plugin benchmark phù hợp với môi trường build.

Ví dụ một lớp benchmark **bổ sung** (không phải tệp của bài cần chạy để chứng minh tính đúng) là **`VectorKernelBenchmark.java`**:

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(value = 2,
      jvmArgsAppend = {"--add-modules", "jdk.incubator.vector"})
public class VectorKernelBenchmark {
    @Param({"64", "1024", "65536", "1048576"})
    public int length;

    private int[] a;
    private int[] b;
    private int[] out;

    @Setup(Level.Trial)
    public void setup() {
        a = new int[length];
        b = new int[length];
        out = new int[length];

        Random random = new Random(20261129);
        for (int i = 0; i < length; i++) {
            a[i] = random.nextInt();
            b[i] = random.nextInt();
        }
    }

    @Benchmark
    public int[] scalar() {
        VectorScalarComparison.scalarKernel(a, b, out);
        return out; // JMH tiêu thụ giá trị trả về.
    }

    @Benchmark
    public int[] vector() {
        VectorScalarComparison.vectorKernel(a, b, out);
        return out;
    }
}
```

**Điều kiện sử dụng:** dự án benchmark phải có **JMH Core + annotation processor hoặc JMH build plugin**, phải biên dịch cả `VectorScalarComparison` và benchmark với `--add-modules jdk.incubator.vector`, và **mỗi JVM fork** của JMH phải nhận tùy chọn module (đã chỉ rõ qua `@Fork.jvmArgsAppend`).

Đây là **khung so sánh**, không phải số đo đã thực hiện. Trong một nghiên cứu hiệu năng nghiêm túc, bổ sung kiểm tra kết quả của cả hai kernel **trước khi** benchmark, nhiều input distributions, test độc lập qua các lần khởi động và profiling khi cần.

### Vì sao mẫu này có ý nghĩa hơn một vòng `nanoTime`?

- `@Warmup`: cho JIT thời gian biên dịch/ổn định hành vi.
- `@Measurement`: thực hiện đo ở các vòng lặp tách biệt.
- `@Fork`: tách trạng thái JVM, tránh ảnh hưởng của quá trình benchmark trước.
- `@Param`: kiểm tra nhiều kích thước từ nhỏ tới lớn.
- `@State(Scope.Thread)`: mỗi benchmark thread có vùng dữ liệu riêng.
- Trả mảng đầu ra: kết quả đi qua cơ chế tiêu thụ của JMH, giảm nguy cơ JIT loại bỏ toàn bộ phép tính như dead code.

JMH đo **mỗi invocation**, nhưng **không chứng minh đã phát sinh lệnh SIMD**. Muốn tìm nguyên nhân tốc độ khác nhau, có thể dùng profiling/JIT assembly phù hợp môi trường; riêng việc thấy warning incubator hoặc species có 8 lanes **không phải chứng cứ native SIMD đã được phát sinh**.

### Đọc kết quả benchmark

Nếu JMH dùng `Mode.AverageTime` và đơn vị `us/op`, **số càng nhỏ càng tốt**. Chỉ tính speedup trên **cùng một độ dài đầu vào**:

```text
speedup = thời gian_scalar / thời gian_vector
```

Ví dụ tính toán **thuần minh họa**, **không phải kết quả đo Java 24/27**: nếu scalar là 100 μs/op và vector là 80 μs/op thì speedup = 1,25 lần. Nếu vector 130 μs/op thì nó **chậm hơn**, không phải một “tối ưu thành công”.

Ngoài điểm ước lượng, cần xem **độ lệch/CI**, độ ổn định qua lần fork, mức CPU/GHz, memory pressure, các workload cạnh tranh và khả năng tái lập trên production hardware.

## 9. Quy trình benchmark nên dùng trong dự án

1. **Định nghĩa phép tính và contract:** cùng kiểu dữ liệu, cùng kết quả, cùng quy tắc overflow/rounding, không lẫn thay đổi thuật toán.
2. **Dùng một scalar baseline đơn giản**: viết để JIT có cơ hội auto-vectorize; tránh cố tình làm baseline chậm (boxing, stream overhead không cần thiết).
3. **Kiểm thử đúng trước:** arrays rỗng, length nhỏ/lớn, tail, dữ liệu âm, cực trị, random có seed cố định.
4. **Chọn workload đại diện:** kích thước mảng đúng profile ứng dụng, tỉ lệ đọc/ghi tương ứng, mẫu dữ liệu phổ biến và edge cases.
5. **Dùng JMH hoặc harness benchmark tương đương:** warmup, measurement, nhiều forks, chống dead-code elimination.
6. **Đo cả CPU và memory:** throughput/latency, allocation, heap, cache misses khi có profiler.
7. **Đo trên nhiều môi trường nếu cần:** CPU có ISA khác, OS, bản JDK/vendor/patch, giới hạn container.
8. **So sánh cả hai phương án tail:** scalar tail và masked tail; không mặc định mask nhanh.
9. **Kiểm tra JIT:** nếu kết quả kỳ lạ, xem compiler logs, profiling hoặc assembly để biết code có auto-vectorize không.
10. **Đưa ra quyết định theo lợi ích ròng:** tăng throughput bao nhiêu, maintenance cost của incubator ra sao, kế hoạch fallback thế nào?

### Các điểm đo tối thiểu

| Loại đo | Mục tiêu |
| --- | --- |
| Thời gian mỗi lần chạy cùng input | So sánh scalar và vector trong điều kiện giống nhau |
| Số phần tử/giây | Đánh giá throughput thực thay vì chỉ thời gian kernel |
| Độ ổn định giữa các JVM fork | Tránh kết luận từ một lần chạy ngẫu nhiên |
| Tỷ lệ vector nhanh hơn hoặc chậm hơn theo `n` | Xác định ngưỡng kích thước có lợi |
| GC allocation/pressure | Phát hiện overhead thay vì chỉ nhìn CPU time |
| CPU và memory bandwidth | Biết giới hạn thực khi tối ưu |
| Kiến trúc CPU/vm options | Xác định kết quả có thể áp dụng sang production không |

**Đừng bỏ qua dữ liệu đo trái kỳ vọng.** Nếu scalar nhanh ngang vector, có thể C2 đã vector hóa scalar tốt; nếu vector chậm hơn với mảng nhỏ, phí setup/mask có thể nhiều hơn phần tiết kiệm; nếu cả hai giống nhau với mảng rất lớn, có thể bị giới hạn bởi memory bandwidth. Đây đều là kết quả hữu ích.

## 10. Lưu ý khi dùng Vector API với Maven/Gradle và CI

**JDK cung cấp module incubator**, không phải một JAR `jdk.incubator.vector` để tải riêng từ Maven Central.

Ví dụ Gradle Kotlin DSL (phần cấu hình, không phải script yêu cầu chạy trong bài học):

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("--add-modules", "jdk.incubator.vector")
    )
}

tasks.withType<Test>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--add-modules", "jdk.incubator.vector")
}
```

Ví dụ cấu hình Maven Compiler Plugin cần truyền hai phần option:

```xml
<configuration>
    <compilerArgs>
        <arg>--add-modules</arg>
        <arg>jdk.incubator.vector</arg>
    </compilerArgs>
</configuration>
```

**Maven Surefire/Failsafe**, JMH forks và các JVM ứng dụng cần cờ module **ở runtime** nếu có code thực sự dùng Vector API. Không chỉ thêm cờ cho IDE rồi bỏ sót CI, container, benchmark forks hay runtime được tạo bằng `jlink`.

Khi làm named module, thêm `requires jdk.incubator.vector;` trong `module-info.java` và bảo đảm module thực sự có mặt trên runtime image/module graph.

### Kiểm tra môi trường triển khai

```sh
java --version
javac --version
java --list-modules
```

Trong danh sách module, phải có `jdk.incubator.vector` nếu bản JDK/image hỗ trợ. **Custom runtime image** có thể không đóng gói module này; đừng mặc định chạy được chỉ vì máy phát triển có JDK đầy đủ.

**Không dùng `--enable-preview` làm cách thay thế `--add-modules`**. Preview bật các khả năng ngôn ngữ/VM thử nghiệm; incubator đưa API dạng module riêng vào module graph. Nếu dự án dùng cả hai loại tính năng, lúc đó cần cả **hai option phù hợp** vì hai nhu cầu độc lập.

## 11. Ma trận kiểm thử tính đúng bắt buộc

| Ca | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Mảng rỗng | `n=0` | Không ném lỗi, đầu ra rỗng |
| Ít hơn một vector | `n=1`, `lanes-1` | Scalar tail hoặc mask cho ra đủ kết quả |
| Đúng một block | `n=lanes` | Không bỏ hoặc đọc quá phần tử |
| Một block + phần dư | `n=lanes+1` | Phần tử cuối được xử lý |
| Nhiều block + tail | `n=1025` | Tất cả phần tử đúng theo scalar |
| Giá trị lớn/âm | `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, `-1` | Tính đúng theo phép toán `int` |
| Input khác độ dài | `a.length != b.length` | Validation báo `IllegalArgumentException` |
| Output quá ngắn | `out.length < a.length` | Validation báo lỗi, không ghi vượt mảng |
| Species khác CPU | x86/AArch64 hoặc JDK vendor khác | Không phụ thuộc vào số lanes hardcode |
| Masked tail | Cấu hình bật/tắt lanes cuối | Kết quả khớp scalar, không truy cập ngoài mảng |
| JDK thiếu module | Chạy không có `--add-modules` | Thất bại rõ ràng, không coi như đã đo vector |
| Performance | Mảng nhỏ/vừa/lớn | Có số đo lặp và độ biến động, không dự đoán speedup |

Có thể thêm kiểm thử *property-based* với hàng trăm mảng ngẫu nhiên khác độ dài và một seed cố định để tái hiện lỗi. Nếu sau này chuyển kernel sang `FloatVector`, bắt buộc thiết kế bộ test số thực và quy tắc so sánh riêng.

## 12. Khi nào nên chọn vector và khi nào giữ scalar?

### Nên thử Vector API khi

- Có **hot loop** áp dụng cùng phép toán trên nhiều phần tử `byte/short/int/long/float/double`.
- Bài toán dạng xử lý ảnh/tín hiệu, số liệu thống kê, phép toán ma trận, tính khoảng cách vector hoặc batch transformations, nơi phần tính toán thực sự chiếm CPU.
- Baseline scalar đã được tối ưu hợp lý nhưng profiler cho thấy còn cơ hội SIMD.
- Có **CPU/JVM mục tiêu rõ ràng**, bộ đo tin cậy và chấp nhận chi phí bảo trì API incubator.

### Nên ưu tiên scalar hoặc API final khi

- Đa số thời gian là chờ I/O, truy cập DB, networking, serialization nhỏ lẻ.
- Kích thước dữ liệu nhỏ, nhánh phức tạp, phép tính không đồng đều hoặc quá nhiều gather/scatter.
- Scalar code đã được JIT auto-vectorize tốt; vector tường minh không cải thiện có ý nghĩa.
- Ứng dụng cần **API Java SE ổn định** trên nhiều JDK/vendor hoặc runtime images không đóng gói incubator.
- Hệ thống thiếu khả năng CI/benchmark/validation đa nền tảng để duy trì một kernel vector riêng.

**Giải pháp triển khai thực tế:** cô lập Vector API sau một interface hoặc hàm kernel nhỏ, giữ implementation **scalar thuần Java** làm fallback. Có thể chọn implementation theo cấu hình/capability khi khởi động; không để đường code bắt buộc load class phụ thuộc `jdk.incubator.vector` trên runtime không có module. Đóng gói và class loading phải được thiết kế/test thích hợp, không chỉ bao một `ClassNotFoundException` rồi hy vọng mọi tham chiếu incubator đều an toàn.

## 13. Phân biệt Vector API với các khả năng Java 24 khác

| Công nghệ | Khả năng | Trạng thái trong Java 24 |
| --- | --- | --- |
| **Vector API** | SIMD, nhiều giá trị mỗi phép tính | **Incubator, JEP 489**, cần `--add-modules` |
| **Stream Gatherers** | Intermediate operation linh hoạt của Stream API | **Final, JEP 485**, không cần preview |
| **Class-File API** | Đọc/sinh/biến đổi bytecode | **Final, JEP 484** |
| **Cải tiến virtual threads** | Giảm pinning khi `synchronized` | **JEP 491**, thay đổi JVM chính thức |
| **AOT Class Loading & Linking** | Cải thiện khởi động với cache theo môi trường | **JEP 483**, cơ chế/cấu hình runtime |
| **Mật mã hậu lượng tử** | ML-KEM/ML-DSA trong provider Java | **JEP 496/497**, API thuật toán chuẩn |
| **Structured Concurrency** | Quản lý vòng đời nhiều tác vụ con | **Preview JEP 499** trong JDK 24 |

Các tính năng này độc lập: dùng `Stream.gather` không tự vector hóa mọi dữ liệu; virtual threads không làm tính toán CPU nhanh hơn; và tối ưu AOT startup **không phải** bằng chứng kernel Vector API nhanh hơn. Mỗi mục tiêu cần benchmark và xác minh riêng.

## 14. Checklist trước khi chấp nhận một tối ưu SIMD

- [ ] Có **kernel scalar làm chuẩn tính đúng** và chương trình so sánh kết quả trên nhiều input.
- [ ] Không hardcode vector width; dùng `SPECIES_PREFERRED`, `SPECIES.length()` và `loopBound`.
- [ ] Xử lý **tail** bằng scalar hoặc mask; đã test `0`, `lanes±1`, `1025`.
- [ ] Đã xác định semantics của overflow số nguyên hoặc sai số floating-point.
- [ ] Có **JMH** với warmup, measurement, nhiều forks, tham số kích thước và chống dead-code elimination.
- [ ] Đã so sánh với baseline scalar **không cố tình chậm** và xét auto-vectorization của JIT.
- [ ] Đã đo trên CPU/JDK gần production, ghi nhận ISA, vendor, patch, OS/container và kích thước dữ liệu.
- [ ] Có `--add-modules jdk.incubator.vector` ở compile, test, benchmark và runtime thực sự dùng module.
- [ ] Không dùng `--enable-preview` thay thế cờ module; **Vector API vẫn incubator trong Java 27**.
- [ ] Có fallback scalar hoặc phương án nâng cấp nếu incubator API thay đổi/không được đóng gói.
- [ ] Chỉ chọn vector khi **lợi ích đo được đủ lớn và ổn định** để bù chi phí bảo trì.
- [ ] Dùng bản JDK còn được cập nhật; không giữ JDK 24 non-LTS chỉ để dùng Vector API.

**Kết luận:** Vector API cho phép biểu diễn SIMD bằng các loại `*Vector` có species và lanes, nhưng **giá trị thực tế chỉ được xác nhận qua kiểm thử tính đúng và benchmark đáng tin cậy**. Một kernel scalar được JIT tối ưu có thể đã đủ nhanh. Từ Java 24 tới Java 27, Vector API vẫn là **incubator**, nên hãy tách biệt lợi ích hiệu năng đã đo với rủi ro tương thích phiên bản trước khi đưa vào sản phẩm.

## Tài liệu tham khảo chính thức

- [JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — tình trạng và mục tiêu trong Java 24.
- [Java SE 24 API — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — ví dụ vector, scalar tail, mask và species.
- [Java SE 24 API — `IntVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray`, `mul`, `add`, `intoArray`.
- [Java SE 24 API — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `loopBound`, `length`, `indexInRange`.
- [Java SE 24 API — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — điều kiện xử lý lanes.
- [Java SE 24 — Module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html) — mô-đun incubator, không phải Java SE API final.
- [Java SE 24 — `javac` tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — lựa chọn và giải quyết module.
- [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508) — trạng thái trong Java 25.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529) — trạng thái trong Java 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — trạng thái trong Java 27.
- [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — xác nhận JEP 537 vẫn incubator.
- [Java SE 27 API — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — API trên JDK mới để kiểm tra chuyển đổi.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — khung đo microbenchmark JVM, cần cài dependency riêng.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lựa chọn bản JDK còn được bảo trì.
