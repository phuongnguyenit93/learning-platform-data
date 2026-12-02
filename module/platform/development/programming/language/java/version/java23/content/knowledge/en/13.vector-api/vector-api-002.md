# Phần thực hành dùng API incubator Java 27 với module `jdk.incubator.vector`

Vector API cho phép biểu đạt phép tính trên nhiều giá trị cùng kiểu trong một vector. JVM có thể biên dịch các phép toán theo lane thành lệnh SIMD (Single Instruction, Multiple Data) phù hợp với phần cứng được hỗ trợ. API hữu ích cho xử lý mảng số, ảnh, tín hiệu, mô phỏng, phân tích dữ liệu và một số bước tính toán trong AI inference.

**Trạng thái cần hiểu trước khi dùng:** trong JDK 27, Vector API tiếp tục ở vòng incubator thứ 12 theo JEP 537 và được cung cấp qua module `jdk.incubator.vector`. Đây là API thử nghiệm, chưa phải API Java SE ổn định; chữ ký hoặc hành vi có thể thay đổi, module có thể bị thay thế hoặc loại bỏ ở release sau. Chỉ dùng ví dụ trong bài cho thử nghiệm, đánh giá hiệu năng hoặc dự án chấp nhận chủ động phụ thuộc incubator. Không đưa kiểu `jdk.incubator.vector` vào API công khai của thư viện hoặc hợp đồng lâu dài của ứng dụng sản xuất.

## 1. Phân biệt Vector API với xử lý song song bằng thread

Vector API khai thác SIMD: một phép toán được áp dụng đồng thời lên nhiều lane trong cùng một vector. Đây là dạng song song ở cấp dữ liệu, thường do CPU thực hiện bằng các thanh ghi và lệnh vector. Nó khác với việc tạo nhiều thread để chạy các phần việc trên nhiều lõi.

| Khái niệm | Ý nghĩa |
| --- | --- |
| Vector | Một nhóm giá trị cùng kiểu nguyên thủy được xử lý như một đơn vị |
| Lane | Một vị trí chứa một giá trị trong vector |
| Species | Kết hợp kiểu lane và hình dạng/kích thước vector, xác định số lane |
| Shape | Số bit của vector, ví dụ 128, 256 hoặc 512 bit nếu nền tảng hỗ trợ |
| Mask | Chọn những lane được tham gia vào một phép toán hoặc truy cập bộ nhớ |
| Shuffle | Điều khiển việc sắp xếp/chuyển dữ liệu giữa các lane |
| Reduction | Gộp các lane thành một giá trị scalar, ví dụ tổng hoặc giá trị lớn nhất |

Ví dụ, một vector `float` 256 bit có tám lane vì mỗi lane chứa 32 bit. Nhưng không nên giả định máy nào cũng có cùng số lane; hãy truy vấn species được nền tảng ưu tiên.

## 2. Chuẩn bị JDK 27 và bật module incubator

Vector API không phải preview feature của ngôn ngữ. Vì vậy, không dùng `--enable-preview`. Cần thêm module incubator khi biên dịch và khi chạy chương trình.

Kiểm tra JDK:

```bash
java -version
javac -version
```

Biên dịch một chương trình classpath:

```bash
javac --add-modules jdk.incubator.vector \
      -d out src/VectorScaleAdd.java
```

Chạy:

```bash
java --add-modules jdk.incubator.vector \
     -cp out VectorScaleAdd
```

Khi khởi động, JDK có thể in cảnh báo rằng đang dùng một module incubator. Đây là thông báo trạng thái API, không phải lỗi biên dịch.

Nếu dự án dùng named module, khai báo phụ thuộc trong `module-info.java`:

```java
module vector.demo {
    requires jdk.incubator.vector;
}
```

Module incubator vẫn phải có mặt trong runtime image và module graph. Khi cấu hình build tool hoặc IDE, bảo đảm module được đưa vào cả cấu hình compile lẫn run/test. Cờ `--add-modules jdk.incubator.vector` không thay thế khai báo `requires` của named module.

## 3. Những kiểu chính trong API

Package `jdk.incubator.vector` cung cấp các lớp vector theo kiểu dữ liệu nguyên thủy:

| Lớp | Kiểu lane |
| --- | --- |
| `ByteVector` | `byte` |
| `ShortVector` | `short` |
| `IntVector` | `int` |
| `LongVector` | `long` |
| `FloatVector` | `float` |
| `DoubleVector` | `double` |

Một số kiểu hỗ trợ chung:

- `VectorSpecies<E>` mô tả element type và shape; từ đó biết số lane trong vector.
- `VectorShape` mô tả kích thước vector theo bit.
- `VectorMask<E>` biểu diễn lane được chọn hoặc bị bỏ qua.
- `VectorShuffle<E>` biểu diễn cách sắp xếp lại các lane.
- `VectorOperators` chứa token cho phép toán như `ADD`, `MUL`, `MIN`, `MAX` và các phép so sánh.

Các vector là immutable: phép `add`, `mul` hoặc `max` tạo vector kết quả mới, không sửa vector đầu vào. Không dùng `==` để so sánh giá trị vector; nếu cần so sánh nội dung, dùng `equals` hoặc chuyển về mảng trong test.

## 4. Chọn species phù hợp nền tảng

Mỗi vector có số lane cố định theo species. Thay vì hard-code `SPECIES_128`, `SPECIES_256` hoặc `SPECIES_512`, hãy bắt đầu bằng species được runtime ưu tiên:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` chọn shape phù hợp với nền tảng hiện tại cho kiểu lane tương ứng. `SPECIES.length()` trả số lane; `SPECIES.vectorBitSize()` trả tổng kích thước vector theo bit. Tài liệu API khuyến nghị giữ species trong field `static final` để runtime compiler tối ưu việc tạo và sử dụng vector.

Không giả định hai species khác nhau có thể dùng chung trong một phép toán lane-wise. Thông thường, các vector đầu vào phải có cùng species, tức cùng kiểu lane và shape.

## 5. Ví dụ hoàn chỉnh: tính `out[i] = alpha * a[i] + b[i]`

Ví dụ sau xử lý hai mảng `float` bằng vector loop, sau đó xử lý phần tử còn dư bằng scalar loop. Đây là mẫu thường dùng khi độ dài mảng không chia hết cho số lane.

Tạo file `src/VectorScaleAdd.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorScaleAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void scaleAdd(
            float[] a, float[] b, float alpha, float[] out) {

        if (a.length != b.length || out.length != a.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        // Chỉ xử lý các phần tử thuộc những vector đầy đủ.
        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

            FloatVector result = va.mul(alpha).add(vb);
            result.intoArray(out, i);
        }

        // Xử lý phần đuôi không đủ một vector.
        for (; i < a.length; i++) {
            out[i] = alpha * a[i] + b[i];
        }
    }

    static void scaleAddScalar(
            float[] a, float[] b, float alpha, float[] out) {
        for (int i = 0; i < a.length; i++) {
            out[i] = alpha * a[i] + b[i];
        }
    }

    public static void main(String[] args) {
        int length = SPECIES.length() * 3 + 5;
        float[] a = new float[length];
        float[] b = new float[length];
        float[] vectorResult = new float[length];
        float[] scalarResult = new float[length];

        for (int i = 0; i < length; i++) {
            a[i] = i * 0.25f - 3.0f;
            b[i] = (i % 11) - 5.0f;
        }

        float alpha = 1.75f;
        scaleAdd(a, b, alpha, vectorResult);
        scaleAddScalar(a, b, alpha, scalarResult);

        float maxAbsoluteError = 0.0f;
        for (int i = 0; i < length; i++) {
            float error = Math.abs(vectorResult[i] - scalarResult[i]);
            maxAbsoluteError = Math.max(maxAbsoluteError, error);

            float tolerance = 1.0e-5f
                    * Math.max(1.0f, Math.abs(scalarResult[i]));
            if (error > tolerance) {
                throw new AssertionError(
                        "Mismatch at index " + i
                                + ": vector=" + vectorResult[i]
                                + ", scalar=" + scalarResult[i]);
            }
        }

        int vectorElements = SPECIES.loopBound(length);
        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes per vector: " + SPECIES.length());
        System.out.println("Vectorized elements: " + vectorElements);
        System.out.println("Scalar tail elements: "
                + (length - vectorElements));
        System.out.println("Max absolute error: " + maxAbsoluteError);
        System.out.println("Vector result matches scalar reference.");
    }
}
```

Biên dịch và chạy bằng hai lệnh ở phần chuẩn bị. Độ dài mảng được tạo dựa trên `SPECIES.length()` để ví dụ luôn có một số vector đầy đủ cùng năm phần tử scalar ở cuối, bất kể species ưu tiên của máy có bao nhiêu lane.

### Đọc luồng xử lý

1. `FloatVector.SPECIES_PREFERRED` chọn species cho kiểu `float` trên nền tảng đang chạy.
2. `SPECIES.loopBound(length)` trả vị trí lớn nhất sao cho đoạn đầu có độ dài là bội số của số lane.
3. `FloatVector.fromArray(SPECIES, a, i)` nạp một vector từ mảng bắt đầu tại `i`.
4. `mul(alpha)` nhân từng lane với scalar `alpha`; scalar được broadcast về mặt ngữ nghĩa cho các lane.
5. `add(vb)` cộng các lane tương ứng của hai vector.
6. `intoArray(out, i)` ghi kết quả về mảng.
7. Vòng scalar cuối xử lý các phần tử chưa đủ một vector, không đọc vượt biên mảng.

## 6. Xử lý phần tử cuối bằng mask

Ngoài cách dùng `loopBound` rồi xử lý đuôi bằng scalar, Vector API có thể dùng `VectorMask` để xử lý cả vector cuối chưa đầy. Mask chỉ bật lane có chỉ số hợp lệ:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

static void scaleAddMasked(
        float[] a, float[] b, float alpha, float[] out) {
    if (a.length != b.length || out.length != a.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int step = SPECIES.length();
    for (long offset = 0; offset < a.length; offset += step) {
        int i = (int) offset;
        VectorMask<Float> mask = SPECIES.indexInRange(offset, (long) a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(alpha).add(vb).intoArray(out, i, mask);
    }
}
```

Ở lần lặp cuối, lane ngoài phạm vi bị tắt trong mask. `fromArray(..., mask)` chỉ đọc các lane được bật và điền zero vào lane không được chọn; `intoArray(..., mask)` chỉ ghi các lane được bật. Nhờ đó không cần vòng scalar riêng.

Hai chiến lược đều hợp lệ. Hãy benchmark trên workload thật để chọn cách phù hợp; mask không mặc nhiên nhanh hơn scalar tail trên mọi CPU.

## 7. So sánh lane và dùng mask cho điều kiện

Mask cho phép biểu diễn điều kiện theo từng lane. Ví dụ, tạo vector mới trong đó giá trị âm được thay bằng zero:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

// Giả sử SPECIES, input, output và offset đã được khai báo.
FloatVector values = FloatVector.fromArray(SPECIES, input, offset);
VectorMask<Float> negative =
        values.compare(VectorOperators.LT, 0.0f);

FloatVector nonNegative = values.blend(0.0f, negative);
nonNegative.intoArray(output, offset);
```

`compare` tạo mask cho từng lane. `blend` thay lane được chọn bằng giá trị scalar `0.0f`; các lane không được chọn giữ nguyên giá trị từ vector ban đầu. Khi xử lý mảng có phần tử cuối không đầy, phải kết hợp mask điều kiện với mask phạm vi để không đọc hoặc ghi ngoài biên.

Mask cũng có thể điều khiển các overload của `add`, `mul`, `div`, `fromArray` và `intoArray`. Lane bị tắt không thực hiện phép toán tương ứng; đây là cách thể hiện nhánh điều kiện theo lane mà vẫn giữ mô hình SIMD.

## 8. Reduction: gộp các lane thành một giá trị

Một số phép toán cần kết quả scalar, chẳng hạn tính tổng hoặc tìm giá trị lớn nhất. `reduceLanes` gộp các lane bằng một toán tử kết hợp:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

FloatVector values = FloatVector.fromArray(SPECIES, input, offset);
float partialSum = values.reduceLanes(VectorOperators.ADD);
```

Đối với mảng dài, cộng kết quả reduction của từng vector vào accumulator scalar, sau đó cộng phần đuôi:

```java
static float sum(float[] values) {
    int upperBound = SPECIES.loopBound(values.length);
    FloatVector vectorSum = FloatVector.zero(SPECIES);

    int i = 0;
    for (; i < upperBound; i += SPECIES.length()) {
        FloatVector v = FloatVector.fromArray(SPECIES, values, i);
        vectorSum = vectorSum.add(v);
    }

    float result = vectorSum.reduceLanes(VectorOperators.ADD);
    for (; i < values.length; i++) {
        result += values[i];
    }
    return result;
}
```

Với `float` và `double`, thứ tự cộng trong reduction có thể khác thứ tự cộng tuần tự của scalar loop. Do tính chất dấu phẩy động, kết quả có thể chênh lệch vài ULP hoặc nhiều hơn tùy dữ liệu. Nếu bài toán yêu cầu kết quả bit-for-bit ổn định, hãy xác định rõ quy tắc cộng và kiểm thử theo hợp đồng đó; không mặc định reduction vector cho kết quả giống hệt scalar.

Với `int` và `long`, phép cộng vector tuân theo ngữ nghĩa tràn của kiểu nguyên thủy tương ứng. Nếu ứng dụng cần phát hiện tràn thay vì wrap-around, phải thiết kế kiểm tra riêng; không coi phép cộng lane-wise là `Math.addExact`.

## 9. FMA và các phép toán thường dùng

Vector API cung cấp các phép toán lane-wise quen thuộc như `add`, `sub`, `mul`, `div`, `min`, `max`, `abs`, `neg`, `compare` và các toán tử tổng quát qua `lanewise`. Một số phép toán có overload nhận mask.

Với công thức nhân rồi cộng, `fma` thực hiện phép fused multiply-add theo từng lane:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;

// Giả sử a, b và c là các vector cùng species.
FloatVector result = a.fma(b, c);
```

FMA tính `a * b + c` với độ chính xác trung gian mở rộng rồi làm tròn một lần, nên kết quả có thể khác `a.mul(b).add(c)`. Chỉ dùng khi ngữ nghĩa số học của FMA phù hợp với yêu cầu; không thay thế máy móc một chuỗi phép toán nếu chương trình cần giữ đúng quy tắc làm tròn từng bước.

## 10. Khi nào Vector API thực sự có lợi?

Vector API phù hợp với phép tính có nhiều phần tử độc lập, cùng kiểu dữ liệu và ít phụ thuộc giữa các vòng lặp. Ví dụ:

- Cộng, nhân, chuẩn hóa hoặc clamp các mảng số.
- Tính tổng, min/max, dot product và một số phép reduction.
- Xử lý pixel, kênh màu, tín hiệu hoặc dữ liệu dạng cột.
- Một số kernel số học trong mô phỏng, phân tích dữ liệu và inference.

Vector API thường ít phù hợp khi:

- Mỗi phần tử có nhánh rẽ phức tạp và dữ liệu phụ thuộc mạnh giữa các phần tử.
- Công việc chủ yếu chờ I/O hoặc thời gian bị chi phối bởi truy cập bộ nhớ không liên tục.
- Mảng quá nhỏ, chi phí thiết lập/đọc ghi lớn hơn phần tính toán.
- Thuật toán phụ thuộc thứ tự chính xác của phép cộng dấu phẩy động.
- CPU/runtime đích không có hỗ trợ SIMD phù hợp; API vẫn chạy đúng nhưng có thể không tăng tốc.

Tài liệu Java 27 mô tả triển khai được tối ưu tốt nhất trên Intel x64 có AVX2 đến AVX-512 và ARM AArch64 có NEON. API được thiết kế để hoạt động trên nền tảng không có phần cứng SIMD chuyên dụng, nhưng khi đó không nên kỳ vọng lợi ích hiệu năng đặc biệt. Khả năng hỗ trợ instruction set và mask có thể thay đổi theo JDK, CPU và bản cập nhật; kiểm tra tài liệu của đúng runtime đích.

## 11. Đo hiệu năng và xác nhận tính đúng

Không kết luận Vector API nhanh hơn chỉ từ số lane. Hiệu năng thực tế phụ thuộc CPU, JDK, kích thước dữ liệu, cache, băng thông bộ nhớ, cách viết vòng lặp và mức tối ưu của JIT.

Khi đánh giá:

1. Viết một scalar implementation rõ ràng làm baseline.
2. Kiểm tra hai implementation cho kết quả đúng trên dữ liệu thông thường, dữ liệu biên và kích thước không chia hết cho số lane.
3. Dùng JMH hoặc benchmark harness phù hợp, có warmup, nhiều measurement iteration và nhiều fork.
4. Đo trên đúng phần cứng và JDK triển khai; ghi lại CPU, instruction set, phiên bản JDK và species được chọn.
5. Dùng dữ liệu đủ lớn và lặp lại đủ nhiều để tránh đo chủ yếu chi phí khởi động, cấp phát hoặc nhiễu hệ thống.
6. Đo cả throughput lẫn độ trễ; kiểm tra xem kernel bị giới hạn bởi CPU hay băng thông bộ nhớ.
7. Không bỏ qua kiểm tra kết quả chỉ để làm benchmark nhanh hơn.

Vector API là incubator nên benchmark cũng cần được chạy lại khi nâng JDK: implementation hoặc API có thể thay đổi giữa các release.

## 12. Cấu hình module trong Maven, Gradle và IDE

Với Maven hoặc Gradle, truyền `--add-modules jdk.incubator.vector` cho compiler và JVM chạy test/application. Cấu hình chính xác phụ thuộc plugin và phiên bản build tool; cần xác nhận cả hai tiến trình đều dùng JDK 27.

Với IDE, thêm `--add-modules jdk.incubator.vector` vào VM options của cấu hình chạy và cấu hình compiler/module tương ứng. Nếu IDE báo không tìm thấy package `jdk.incubator.vector`, hãy kiểm tra Project SDK, language/runtime JDK và module options trước khi thay đổi source code.

## 13. Giới hạn và khuyến nghị áp dụng

- Vector API trong JDK 27 là incubator thứ 12 theo JEP 537, không phải preview và chưa ổn định. Dùng `--add-modules`, không dùng `--enable-preview`.
- Module summary chính thức ghi rõ đây là incubating feature và có thể bị loại khỏi một release tương lai. Không xuất kiểu `Vector`, `FloatVector` hoặc `VectorSpecies` trong API công khai cần tương thích dài hạn.
- Dùng `SPECIES_PREFERRED` thay vì giả định một độ rộng vector cố định. Xử lý phần tử dư bằng `loopBound`/scalar tail hoặc mask.
- Các vector là immutable và value-based; giữ chúng chủ yếu trong local variables, tránh phụ thuộc vào identity hoặc lưu trữ tràn lan trong field/array.
- Kiểm tra overflow, NaN, infinity, signed zero và độ chính xác reduction theo yêu cầu nghiệp vụ.
- Không giả định mọi phép toán đều có lệnh SIMD tối ưu trên mọi CPU. Đặc biệt, tài liệu JDK 27 nêu các phép toán transcendental dấu phẩy động như `SIN` và `LOG` chưa có instruction vector tối ưu trong implementation hiện tại.
- Với mã sản xuất cần tính ổn định, ưu tiên scalar Java rõ ràng và để JIT tối ưu các vòng lặp phù hợp; chỉ dùng Vector API khi tổ chức chấp nhận incubator và đã đo được lợi ích trên phần cứng đích. Nếu yêu cầu SIMD ổn định qua nhiều JDK, chọn thư viện hoặc native implementation có hợp đồng hỗ trợ rõ ràng.

## Tài liệu tham khảo

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): trạng thái và mục tiêu incubator của Java 27.
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): xác nhận Vector API ở vòng incubator thứ 12 trong JDK 27.
- [Module `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): mô tả module và trạng thái incubating.
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): mô hình vector, species, mask, shuffle và operators.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): SIMD, lane-wise operations, shapes, species và giới hạn phần cứng.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `SPECIES_PREFERRED`, `length`, `loopBound` và `indexInRange`.
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): nạp/ghi mảng, arithmetic, mask, FMA và reduction cho `float`.
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): biểu diễn và kết hợp mask.
