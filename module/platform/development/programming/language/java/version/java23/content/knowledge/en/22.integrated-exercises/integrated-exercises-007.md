# Thực hành tổng hợp

## Thử Vector trên API incubator JDK 27 và so với bản vô hướng

Trong bài thực hành này, xây dựng cùng một numeric kernel theo hai cách: vòng lặp scalar và Vector API. Kernel được chọn là SAXPY:

\[
out_i = \alpha \times x_i + y_i
\]

Mỗi phần tử đầu ra độc lập, nên có thể xử lý nhiều phần tử trong một vector. Bài tập sẽ giúp bạn cấu hình incubator module, chọn `VectorSpecies` phù hợp, xử lý phần đuôi không đủ một vector, kiểm tra tính đúng đắn, nhận biết đường scalar fallback và benchmark sau warmup.

**Trạng thái API:** Trong JDK 27, Vector API vẫn là incubator lần thứ 12 theo [JEP 537](https://openjdk.org/jeps/537), nằm trong module `jdk.incubator.vector`. API này chưa phải Java SE ổn định và có thể thay đổi hoặc bị loại bỏ trong release tương lai. Cần thêm module ở cả compile và runtime; đây không phải preview feature nên không dùng `--enable-preview`.

### 1. Mục tiêu và điều kiện hoàn thành

Sau bài thực hành, bạn cần:

1. Biên dịch và chạy một chương trình dùng `jdk.incubator.vector` trên JDK 27.
2. Viết hai hàm tính cùng công thức SAXPY: một hàm scalar, một hàm vector.
3. Dùng `FloatVector.SPECIES_PREFERRED` thay vì giả định CPU luôn hỗ trợ một độ rộng vector cố định.
4. Dùng `loopBound()` để xử lý phần vector đầy đủ và vòng lặp scalar cho tail lanes.
5. So sánh kết quả bằng sai số tuyệt đối/tương đối.
6. In species, số lane, số phần tử xử lý bằng vector và số phần tử tail.
7. Chạy warmup trước khi đo thời gian; hiểu rằng kết quả `System.nanoTime()` trong bài là phép đo thăm dò, không phải benchmark công bố.
8. Giải thích khi nào runtime có thể dùng scalar fallback và cách kiểm tra mã máy nếu cần.

### 2. Cấu hình module incubator

Vector API thuộc module `jdk.incubator.vector`. Với chương trình classpath thông thường, thêm module khi biên dịch và chạy:

```bash
javac --add-modules jdk.incubator.vector -d out VectorKernelExercise.java
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise
```

Chạy lệnh bằng `javac` và `java` thuộc JDK 27. Không cần `--enable-preview`. Có thể thấy cảnh báo cho biết đang sử dụng incubator module; đây là trạng thái mong đợi.

Nếu bỏ `--add-modules jdk.incubator.vector` ở bước biên dịch, compiler không resolve được package `jdk.incubator.vector`. Nếu compile có module nhưng runtime không thêm module, JVM không resolve module cần thiết khi khởi chạy ứng dụng.

Với dự án modular, khai báo dependency trong `module-info.java`:

```java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
```

Sau đó biên dịch/chạy module theo module path và bảo đảm module incubator được resolve. Ví dụ trong bài dùng classpath để tập trung vào phép tính và không yêu cầu tạo `module-info.java`.

### 3. Chọn species và xử lý tail lanes

Một vector gồm nhiều lane cùng kiểu phần tử. Với `FloatVector`, mỗi lane chứa một giá trị `float`. Số lane phụ thuộc species:

```java
private static final VectorSpecies<Float> SPECIES =
    FloatVector.SPECIES_PREFERRED;

int lanes = SPECIES.length();
int vectorBits = SPECIES.vectorBitSize();
int vectorBound = SPECIES.loopBound(arrayLength);
int tailElements = arrayLength - vectorBound;
```

`SPECIES_PREFERRED` chọn shape được ưu tiên trên nền tảng hiện tại. Không hardcode `SPECIES_256` hoặc `SPECIES_512` khi muốn chương trình thích ứng với nhiều CPU. `loopBound(n)` trả về bội số lớn nhất của số lane không vượt quá `n`; vòng lặp vector xử lý `[0, vectorBound)`, phần còn lại xử lý scalar.

Ví dụ nếu species có 8 lane và mảng có 19 phần tử, vector loop xử lý 16 phần tử qua hai lượt; 3 phần tử cuối được xử lý bởi scalar tail. Nếu mảng có độ dài chia hết cho số lane, tail bằng 0. Cách dùng `loopBound()` an toàn hơn tự tạo bit mask từ giả định số lane luôn là lũy thừa của hai.

### 4. Viết chương trình scalar và vector hoàn chỉnh

Tạo file `VectorKernelExercise.java` với nội dung sau:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

import java.util.Locale;
import java.util.SplittableRandom;

public final class VectorKernelExercise {

    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    private static final float ABS_TOLERANCE = 1.0e-5f;
    private static final float REL_TOLERANCE = 1.0e-5f;

    private static final int WARMUP_ROUNDS = 5;
    private static final int MEASURE_ROUNDS = 6;
    private static final int REPETITIONS = 8;

    private VectorKernelExercise() { }

    private static void checkLengths(float[] x, float[] y, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    // Phiên bản vô hướng: xử lý từng phần tử theo thứ tự.
    static void saxpyScalar(float[] x, float[] y, float alpha, float[] out) {
        checkLengths(x, y, out);

        for (int i = 0; i < x.length; i++) {
            out[i] = alpha * x[i] + y[i];
        }
    }

    // Phiên bản vector: xử lý các lane đầy đủ, sau đó xử lý tail bằng scalar.
    static void saxpyVector(float[] x, float[] y, float alpha, float[] out) {
        checkLengths(x, y, out);

        int i = 0;
        int vectorBound = SPECIES.loopBound(x.length);

        for (; i < vectorBound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vy = FloatVector.fromArray(SPECIES, y, i);

            // Giữ cùng thứ tự nhân rồi cộng như phiên bản scalar.
            FloatVector result = vx.mul(alpha).add(vy);
            result.intoArray(out, i);
        }

        // Phần tử còn lại không đủ một vector.
        for (; i < x.length; i++) {
            out[i] = alpha * x[i] + y[i];
        }
    }

    private static void fillInputs(float[] x, float[] y) {
        SplittableRandom random = new SplittableRandom(0x5EEDL);
        for (int i = 0; i < x.length; i++) {
            x[i] = (float) random.nextDouble(-100.0, 100.0);
            y[i] = (float) random.nextDouble(-100.0, 100.0);
        }
    }

    private record Comparison(int mismatches, double maxAbsError) { }

    private static Comparison compare(float[] expected, float[] actual) {
        if (expected.length != actual.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int mismatches = 0;
        double maxAbsError = 0.0;

        for (int i = 0; i < expected.length; i++) {
            float e = expected[i];
            float a = actual[i];

            if (Float.isNaN(e) || Float.isNaN(a)) {
                if (!(Float.isNaN(e) && Float.isNaN(a))) {
                    mismatches++;
                }
                continue;
            }

            // Bao gồm infinity cùng dấu và +0.0/-0.0.
            if (e == a) {
                continue;
            }

            if (!Float.isFinite(e) || !Float.isFinite(a)) {
                mismatches++;
                continue;
            }

            double difference = Math.abs((double) e - (double) a);
            double scale = Math.max(Math.abs((double) e), Math.abs((double) a));
            double tolerance = ABS_TOLERANCE + REL_TOLERANCE * scale;

            maxAbsError = Math.max(maxAbsError, difference);
            if (difference > tolerance) {
                mismatches++;
            }
        }

        return new Comparison(mismatches, maxAbsError);
    }

    private static double checksum(float[] values) {
        double sum = 0.0;
        for (float value : values) {
            sum += value;
        }
        return sum;
    }

    private static long timeScalar(
            float[] x, float[] y, float alpha, float[] out, int repetitions) {
        long start = System.nanoTime();
        for (int r = 0; r < repetitions; r++) {
            saxpyScalar(x, y, alpha, out);
        }
        return System.nanoTime() - start;
    }

    private static long timeVector(
            float[] x, float[] y, float alpha, float[] out, int repetitions) {
        long start = System.nanoTime();
        for (int r = 0; r < repetitions; r++) {
            saxpyVector(x, y, alpha, out);
        }
        return System.nanoTime() - start;
    }

    public static void main(String[] args) {
        int length = args.length == 0 ? 1_000_003 : Integer.parseInt(args[0]);
        if (length <= 0) {
            throw new IllegalArgumentException("Length must be positive");
        }

        float[] x = new float[length];
        float[] y = new float[length];
        float[] scalarOut = new float[length];
        float[] vectorOut = new float[length];
        float alpha = 0.875f;

        fillInputs(x, y);

        // Trước tiên xác nhận hai implementation cho kết quả tương đương.
        saxpyScalar(x, y, alpha, scalarOut);
        saxpyVector(x, y, alpha, vectorOut);
        Comparison comparison = compare(scalarOut, vectorOut);

        int vectorBound = SPECIES.loopBound(length);
        int tailElements = length - vectorBound;

        System.out.printf("JDK: %s%n", Runtime.version());
        System.out.printf(
            "species: %d bits, %d float lanes%n",
            SPECIES.vectorBitSize(), SPECIES.length()
        );
        System.out.printf(
            "elements=%d, vectorBound=%d, tail=%d%n",
            length, vectorBound, tailElements
        );
        System.out.printf(
            "correctness: %s, mismatches=%d, maxAbsError=%.9g%n",
            comparison.mismatches() == 0 ? "PASS" : "FAIL",
            comparison.mismatches(),
            comparison.maxAbsError()
        );

        if (comparison.mismatches() != 0) {
            throw new IllegalStateException("Scalar/vector results differ beyond tolerance");
        }

        // Warmup: cho JIT có thời gian biên dịch các hot methods.
        for (int round = 0; round < WARMUP_ROUNDS; round++) {
            saxpyScalar(x, y, alpha, scalarOut);
            saxpyVector(x, y, alpha, vectorOut);
        }

        // Đảo thứ tự giữa các round để giảm thiên lệch do thứ tự đo.
        long scalarNanos = 0L;
        long vectorNanos = 0L;

        for (int round = 0; round < MEASURE_ROUNDS; round++) {
            if ((round & 1) == 0) {
                scalarNanos += timeScalar(x, y, alpha, scalarOut, REPETITIONS);
                vectorNanos += timeVector(x, y, alpha, vectorOut, REPETITIONS);
            } else {
                vectorNanos += timeVector(x, y, alpha, vectorOut, REPETITIONS);
                scalarNanos += timeScalar(x, y, alpha, scalarOut, REPETITIONS);
            }
        }

        // Đọc kết quả sau vùng đo để kết quả tính toán vẫn được quan sát.
        double scalarChecksum = checksum(scalarOut);
        double vectorChecksum = checksum(vectorOut);
        double measuredElements = (double) MEASURE_ROUNDS * REPETITIONS * length;
        double scalarNsPerElement = scalarNanos / measuredElements;
        double vectorNsPerElement = vectorNanos / measuredElements;

        System.out.printf(Locale.ROOT, "scalar: %.3f ns/element%n", scalarNsPerElement);
        System.out.printf(Locale.ROOT, "vector: %.3f ns/element%n", vectorNsPerElement);
        System.out.printf(
            Locale.ROOT,
            "checksum scalar=%.6f vector=%.6f%n",
            scalarChecksum,
            vectorChecksum
        );
    }
}
```

### 5. Biên dịch và chạy

Tại thư mục chứa `VectorKernelExercise.java`, chạy:

```bash
javac --add-modules jdk.incubator.vector -d out VectorKernelExercise.java
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise
```

Có thể truyền kích thước mảng khác để kiểm tra tail:

```bash
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 1000003
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 16
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 1
```

Kết quả mong đợi có dạng:

```text
JDK: 27...
species: 512 bits, 16 float lanes
elements=1000003, vectorBound=1000000, tail=3
correctness: PASS, mismatches=0, maxAbsError=0.00000000
scalar: <thời gian phụ thuộc máy> ns/element
vector: <thời gian phụ thuộc máy> ns/element
checksum scalar=<giá trị> vector=<giá trị>
```

Số bit và lane phụ thuộc nền tảng; ví dụ `512 bits, 16 float lanes` chỉ là một trường hợp có hỗ trợ shape 512-bit. `vectorBound` và `tail` được tính theo species thực tế. Nếu dùng cùng thứ tự phép nhân rồi cộng, kết quả thường khớp từng phần tử; bài vẫn dùng tolerance để kiểm tra có chủ đích. Hai checksum cần khớp trong sai số nhỏ.

Khi chạy với `length=1`, vòng vector đầy đủ không chạy và toàn bộ phần tử được xử lý bằng scalar tail. Đây là trường hợp hợp lệ, không phải lỗi Vector API. Khi độ dài chia hết cho số lane, tail bằng 0.

### 6. Đọc kết quả correctness

Phiên bản scalar và vector đều tính `alpha * x[i] + y[i]`. Trong vector loop, `vx.mul(alpha).add(vy)` thực hiện nhân theo lane rồi cộng theo lane; scalar tail dùng cùng biểu thức. Bài không dùng FMA để tránh cố ý thay đổi quy tắc làm tròn giữa hai implementation.

Hàm `compare(...)` dùng:

\[
|actual - expected| \leq \varepsilon_{abs} + \varepsilon_{rel} \times \max(|actual|, |expected|)
\]

Sai số tuyệt đối giúp kiểm tra gần zero; sai số tương đối co giãn theo độ lớn kết quả. Tolerance trong ví dụ là giá trị phục vụ bài thực hành, không phải ngưỡng phổ quát cho mọi ứng dụng. Với bài toán tài chính, mô phỏng khoa học hoặc xử lý yêu cầu bit-for-bit, cần xác định thuật toán và quy tắc số học phù hợp thay vì nới tolerance tùy ý.

Khi kết quả không đạt:

1. Kiểm tra ba mảng có cùng length không.
2. Kiểm tra `vectorBound`, bước tăng `SPECIES.length()` và scalar tail có bỏ sót hoặc ghi trùng phần tử không.
3. Đảm bảo vector load/store dùng cùng offset `i` và không đọc vượt cuối mảng.
4. Kiểm tra hai phiên bản dùng cùng kiểu `float`, cùng thứ tự nhân rồi cộng và cùng dữ liệu đầu vào.
5. Kiểm tra NaN, infinity, signed zero và giá trị rất lớn/nhỏ nếu dữ liệu ứng dụng có thể chứa chúng.

### 7. Thử cách xử lý tail bằng mask

Ngoài scalar tail, Vector API có thể xử lý lượt cuối bằng `VectorMask`. Ví dụ:

```java
static void saxpyVectorMasked(
        float[] x, float[] y, float alpha, float[] out) {

    if (x.length != y.length || x.length != out.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < x.length; i += SPECIES.length()) {
        var mask = SPECIES.indexInRange(i, x.length);
        FloatVector vx = FloatVector.fromArray(SPECIES, x, i, mask);
        FloatVector vy = FloatVector.fromArray(SPECIES, y, i, mask);
        vx.mul(alpha).add(vy).intoArray(out, i, mask);
    }
}
```

`indexInRange(i, length)` tạo mask chỉ bật các lane nằm trong giới hạn mảng. Cách này gọn và tránh scalar tail, nhưng mask được tạo ở mọi vòng lặp; với mảng lớn, `loopBound()` cộng scalar tail có thể hiệu quả hơn. Hãy benchmark trên CPU đích thay vì mặc định cách nào luôn nhanh hơn.

### 8. Nhận biết scalar fallback và kiểm tra SIMD

Vector API diễn đạt phép tính theo lane; runtime quyết định có thể biên dịch thành vector instruction phù hợp hay không. Theo JDK 27 package documentation:

- Có default scalar implementation cho mỗi operation khi operation không thể được biên dịch thành vector instruction.
- Nếu code chọn shape không được phần cứng hỗ trợ, ví dụ yêu cầu vector 512-bit trên nền tảng chỉ hỗ trợ 256-bit, runtime dùng scalar implementation.
- `SPECIES_PREFERRED` giúp chọn shape được nền tảng ưu tiên, nhưng không phải bằng chứng rằng mọi operation đã được phát thành SIMD instruction.
- Chương trình vẫn phải cho kết quả đúng khi dùng scalar fallback; chỉ hiệu năng thay đổi.

Chương trình in `SPECIES.vectorBitSize()` và `SPECIES.length()` để quan sát shape được chọn. API không cung cấp một cờ portable kiểu `isHardwareVectorized()` để xác nhận mã máy thực tế. Để điều tra sâu:

1. Xác định CPU architecture và instruction-set features của máy chạy.
2. Chạy nhiều kích thước mảng, bao gồm dữ liệu lớn hơn cache, và so sánh scalar/vector sau warmup.
3. Kiểm tra JIT compilation log nếu cần biết method đã được biên dịch.
4. Trên HotSpot, có thể yêu cầu in mã máy của method bằng diagnostic option; việc này cần disassembler `hsdis` phù hợp và là kỹ thuật phụ thuộc JVM/platform.

Ví dụ lệnh HotSpot tùy chọn:

```bash
java --add-modules jdk.incubator.vector \
     -XX:+UnlockDiagnosticVMOptions \
     -XX:CompileCommand=print,VectorKernelExercise::saxpyVector \
     -cp out VectorKernelExercise
```

Nếu `hsdis` không được cài hoặc JVM không hỗ trợ lệnh diagnostic tương ứng, bạn có thể không thấy assembly. `-XX:+PrintCompilation` chỉ cho biết method được biên dịch, không chứng minh nó chứa SIMD instruction. Không dùng các HotSpot diagnostic flags này như cấu hình production.

Nếu vector benchmark chậm hơn scalar, chưa thể kết luận API không dùng SIMD. Kiểm tra thêm JIT warmup, kích thước dữ liệu, memory bandwidth, CPU throttling, vector shape, tail/mask overhead và việc benchmark có đo cả cấp phát/khởi tạo dữ liệu hay không.

### 9. Đánh giá benchmark và warmup

Chương trình có 5 warmup rounds trước khi đo và 6 measurement rounds, mỗi round gọi kernel 8 lần. Thứ tự scalar/vector được đảo qua các round để giảm thiên lệch do đo một implementation luôn trước implementation kia. Thời gian được chuẩn hóa thành nanosecond trên mỗi phần tử.

Đây là benchmark học tập để thấy tác động của JIT và so sánh sơ bộ. `System.nanoTime()` không thay thế một benchmark harness chuyên dụng. Kết quả có thể bị ảnh hưởng bởi:

- Tiered compilation và thời điểm JIT tối ưu method.
- CPU frequency scaling, thermal throttling và tiến trình khác trên máy.
- Cache state, memory bandwidth và kích thước mảng.
- Garbage collection, hệ điều hành và kiến trúc CPU.
- Thứ tự chạy và số lần lặp chưa đủ lớn.

Để đưa ra kết luận hiệu năng đáng tin cậy, tạo benchmark riêng bằng [JMH](https://github.com/openjdk/jmh):

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar VectorKernelBenchmark \
     -wi 5 -i 8 -f 3 -prof gc
```

`-wi 5` yêu cầu 5 warmup iterations, `-i 8` yêu cầu 8 measurement iterations và `-f 3` chạy 3 forks JVM độc lập. `-prof gc` giúp quan sát allocation/GC. Benchmark JMH cần có benchmark method riêng cho scalar và vector, cùng state, cùng input size, tránh tạo input trong vùng đo và tiêu thụ kết quả bằng `Blackhole` hoặc giá trị trả về.

Không kết luận Vector API nhanh hơn chỉ từ một lần chạy hoặc một CPU. So sánh throughput/latency qua nhiều fork và kích thước dữ liệu, xác nhận correctness trước, rồi mới xem xét triển khai.

### 10. Bài tập mở rộng

1. Chạy với độ dài `1`, `SPECIES.length() - 1`, `SPECIES.length()`, `SPECIES.length() + 1` và `1_000_003`; ghi lại `vectorBound` và `tail`.
2. Thêm một implementation masked và so sánh với implementation dùng `loopBound()` + scalar tail.
3. Thử `FloatVector.SPECIES_128`, `SPECIES_256`, `SPECIES_512` nếu máy hỗ trợ; so sánh với `SPECIES_PREFERRED`. Không ép shape không được hỗ trợ làm cấu hình production.
4. Thay kernel SAXPY bằng `out[i] = x[i] * x[i] + y[i]`; giữ thứ tự phép toán scalar/vector giống nhau rồi kiểm tra tolerance.
5. Tăng mảng từ vài nghìn lên vài triệu phần tử để quan sát ảnh hưởng cache và memory bandwidth.
6. Dùng JMH để so sánh nhiều forks và warmup; ghi CPU, JDK build, species, GC và OS cùng kết quả.
7. Nếu có `hsdis`, kiểm tra mã máy của `saxpyVector`; xác định các load, multiply, add và store có được hạ thành SIMD instruction không.

### 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `package jdk.incubator.vector does not exist` | Compile chưa resolve module incubator | Thêm `--add-modules jdk.incubator.vector` khi biên dịch. |
| Runtime báo module chưa được resolve | Compile có module nhưng runtime thiếu module option | Thêm `--add-modules jdk.incubator.vector` khi chạy. |
| `ArrayIndexOutOfBoundsException` ở lượt cuối | Vòng vector đọc/ghi đủ lane khi mảng còn ít phần tử | Dùng `loopBound()` + scalar tail hoặc masked load/store. |
| Scalar/vector lệch kết quả | Khác kiểu dữ liệu, thứ tự phép toán hoặc xử lý tail | Giữ cùng công thức, kiểu và thứ tự; kiểm tra toàn bộ phần tử. |
| Vector chậm hơn scalar | Chưa warmup, dữ liệu nhỏ, fallback, memory-bound hoặc mask overhead | Đo sau warmup, kiểm tra species/CPU, thử dữ liệu lớn và JMH. |
| Kết quả khác giữa máy | Species/ISA, JIT và memory hierarchy khác nhau | Ghi nhận môi trường và so sánh correctness độc lập với timing. |

### 12. Trạng thái incubator và cách dùng trong dự án

Vector API trong JDK 27 được phân loại là incubating feature theo JEP 537. Module package documentation cảnh báo API có thể bị loại bỏ trong release tương lai. Điều này khác với API Java SE đã ổn định và cũng khác với preview feature:

| Cơ chế | Vector API JDK 27 |
|---|---|
| Trạng thái | Incubator lần thứ 12, JEP 537. |
| Module | `jdk.incubator.vector`. |
| Compile | `--add-modules jdk.incubator.vector`. |
| Runtime | `--add-modules jdk.incubator.vector`. |
| `--enable-preview` | Không cần cho Vector API. |
| Tính ổn định | API có thể đổi hoặc bị loại bỏ; cần kiểm tra lại khi nâng JDK. |

Phù hợp dùng trong prototype, benchmark và thử nghiệm tối ưu hóa có kiểm soát. Nếu đưa vào ứng dụng, hãy cô lập phần sử dụng Vector API trong module/package nhỏ, giữ implementation scalar làm đường thay thế và chuẩn bị cập nhật theo JEP ở JDK kế tiếp. Tránh để kiểu incubator xuất hiện trong public API của thư viện cần tương thích dài hạn.

### Tài liệu tham khảo chính thức

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://github.com/openjdk/jmh)
