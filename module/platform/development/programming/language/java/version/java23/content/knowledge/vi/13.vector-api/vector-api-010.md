# Giới hạn phần cứng, JIT và đường thực thi vô hướng

Vector API cho phép viết phép tính theo từng lane để JVM có thể biên dịch thành lệnh SIMD trên CPU hỗ trợ. Tuy nhiên, **việc dùng Vector API không đồng nghĩa mọi phép toán chắc chắn chạy bằng SIMD**. Kích thước vector phải phù hợp với nền tảng, JIT phải có khả năng hạ phép toán thành lệnh máy tương ứng, và workload phải đủ phù hợp để lợi ích vượt chi phí xử lý.

Trạng thái hiện hành trong JDK 27: Vector API vẫn là **incubator lần thứ mười hai** theo JEP 537, nằm trong module `jdk.incubator.vector`. Đây là incubator API, không phải preview feature. Vì vậy cần bật module bằng `--add-modules jdk.incubator.vector`; không dùng `--enable-preview`. Incubator API vẫn có thể thay đổi đáng kể hoặc bị loại bỏ trong bản JDK sau, nên chỉ đưa vào dự án khi chấp nhận được rủi ro thay đổi API.

## 1. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 16 | JEP 338 | Vector API – incubator lần đầu. |
| Java 17 | JEP 414 | Incubator lần hai. |
| Java 18 | JEP 417 | Incubator lần ba. |
| Java 19 | JEP 426 | Incubator lần bốn. |
| Java 20 | JEP 438 | Incubator lần năm. |
| Java 21 | JEP 448 | Incubator lần sáu. |
| Java 22 | JEP 460 | Incubator lần bảy. |
| Java 23 | JEP 469 | Incubator lần tám. |
| Java 24 | JEP 489 | Incubator lần chín. |
| Java 25 | JEP 508 | Incubator lần mười. |
| Java 26 | JEP 529 | Incubator lần mười một. |
| Java 27 | JEP 537 | Incubator lần mười hai. |

JEP 537 tiếp tục duy trì Vector API trong JDK 27. Tài liệu Java SE 27 vẫn đánh dấu package `jdk.incubator.vector` là **Incubating Feature** và ghi rõ có thể bị loại bỏ trong một bản phát hành tương lai. JEP 548 cho JDK 28 hiện là đề xuất cho lần incubator thứ mười ba, chưa phải API final hay preview đã phát hành. Vì vậy, khi triển khai theo JDK 27, hãy lấy Javadoc JDK 27 làm hợp đồng API.

### Incubator khác preview như thế nào?

| Tiêu chí | Incubator API | Preview feature |
| --- | --- | --- |
| Mục đích | Thử nghiệm và phát triển một API/module mới. | Thu thập phản hồi về tính năng ngôn ngữ hoặc API trước khi ổn định. |
| Cách bật | Thường cần thêm module, ví dụ `--add-modules jdk.incubator.vector`. | Bật preview ở cả compile và run bằng `--enable-preview`; compile thường cần `--release` của đúng JDK. |
| Phạm vi | API được đóng gói trong module incubator riêng. | Tính năng preview được cung cấp theo phiên bản JDK cụ thể. |
| Độ ổn định | Có thể đổi lớn hoặc bị loại bỏ giữa các phiên bản. | Có thể thay đổi trước khi final; chỉ dùng với đúng phiên bản preview tương ứng. |

Với Vector API trên JDK 27, lệnh đúng là `--add-modules jdk.incubator.vector`. Không thêm `--enable-preview` vì Vector API không phải preview feature.

## 2. Vector shape và species quyết định số lane

Một vector chứa nhiều giá trị primitive độc lập gọi là các *lane*. `VectorShape` xác định dung lượng vector theo bit; `VectorSpecies<E>` kết hợp kiểu phần tử và shape để xác định vector cụ thể, bao gồm số lane.

Ví dụ, vector `float` có shape 256 bit chứa 8 lane vì mỗi `float` có 32 bit. Cùng shape đó, vector `int` cũng có 8 lane. Nếu shape là 512 bit thì mỗi vector có thể chứa 16 lane `float` hoặc 16 lane `int`.

JDK 27 định nghĩa các shape như `S_64_BIT`, `S_128_BIT`, `S_256_BIT`, `S_512_BIT` và `S_Max_BIT`. Không phải CPU nào cũng hỗ trợ tất cả shape. Một số nền tảng chỉ hỗ trợ một shape, nền tảng khác hỗ trợ nhiều shape; số lane và khả năng dùng lệnh SIMD vì thế phụ thuộc phần cứng cùng runtime.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorShape;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Float> preferredFloat = FloatVector.SPECIES_PREFERRED;
VectorSpecies<Integer> preferredInt = IntVector.SPECIES_PREFERRED;

System.out.println("Preferred shape: " + VectorShape.preferredShape());
System.out.println("Float species: " + preferredFloat);
System.out.println("Float lanes: " + preferredFloat.length());
System.out.println("Float vector bits: " + preferredFloat.vectorBitSize());
System.out.println("Largest float shape: " + VectorShape.largestShapeFor(float.class));
System.out.println("Int species: " + preferredInt);
```

`VectorSpecies` là đối tượng mô tả một tổ hợp element type và shape. Các vector tham gia cùng một phép toán lane-wise thường phải có cùng species để các lane tương ứng được ghép đúng với nhau.

## 3. Vì sao nên dùng preferred species?

Với phần lớn thuật toán, hãy bắt đầu từ species được nền tảng ưu tiên:

```java
private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
```

Hoặc dùng factory tổng quát:

```java
VectorSpecies<Float> species = VectorSpecies.ofPreferred(float.class);
```

Preferred species được chọn theo nền tảng hiện tại. `VectorShape.preferredShape()` chọn shape có dung lượng lớn nhất trong phạm vi hỗ trợ các lane type từ `byte` đến `double`, nhờ đó các preferred species của các kiểu phần tử có chung shape. Đây là lựa chọn thuận tiện cho mã portable, đặc biệt khi thuật toán cần chuyển đổi hoặc reinterpret giữa các kiểu lane.

`VectorSpecies.ofLargestShape(float.class)` có thể tìm shape lớn nhất cho riêng `float`, nhưng shape lớn nhất của một kiểu không nhất thiết hỗ trợ mọi lane type khác trên mọi nền tảng. Nếu thuật toán cần đổi lane type hoặc reinterpret vector, preferred species thường portable hơn.

Không nên hard-code `SPECIES_512` hoặc tự giả định số lane luôn là 8, 16 hay 32. Một shape có thể chạy tốt trên máy chủ hỗ trợ AVX-512 nhưng không tạo được lệnh SIMD tương ứng trên CPU chỉ hỗ trợ vector 256 bit.

Javadoc JDK 27 không cung cấp một phương thức chung tên `isSupported()` trên `VectorSpecies` để hỏi trực tiếp mọi khả năng phần cứng. Hãy dùng preferred/largest shape để khám phá cấu hình phù hợp, và viết thuật toán không phụ thuộc một shape cố định.

## 4. JIT có thể dùng đường thực thi vô hướng

Vector API mô tả phép toán ở mức Java. Khi mã đủ nóng và được biên dịch, JIT có thể hạ các thao tác lane-wise thành lệnh vector của CPU, ví dụ AVX trên x86 hoặc NEON/SVE trên ARM khi runtime và phần cứng hỗ trợ.

Tài liệu package JDK 27 nêu rõ: mỗi phép toán có một **default scalar implementation**. Nếu phép toán không thể được biên dịch thành lệnh vector phần cứng, runtime sử dụng implementation vô hướng mặc định.

Ví dụ: một chương trình tạo `IntVector` với shape 512 bit trên nền tảng chỉ hỗ trợ vector 256 bit. JIT không tạo lệnh SIMD 512 bit cho phép toán đó; implementation vô hướng mặc định vẫn thực hiện các lane theo ngữ nghĩa của phép toán. Vì vậy, kết quả vẫn đúng theo API, nhưng chương trình không nhận được tốc độ tăng do một lệnh SIMD 512 bit.

Điều này tạo ra hai lớp xử lý cần phân biệt:

1. **Scalar fallback bên trong Vector API:** runtime xử lý phép toán vector bằng implementation vô hướng khi không thể hạ phép toán thành lệnh vector phần cứng.
2. **Scalar tail trong thuật toán:** mã ứng dụng xử lý những phần tử cuối không đủ một vector đầy đủ, sau vòng lặp vector chính.

Scalar fallback không yêu cầu ứng dụng tự kiểm tra CPU rồi viết hai phiên bản thuật toán. Scalar tail là phần mã ứng dụng thường cần viết để không bỏ sót phần tử cuối của mảng.

## 5. Ví dụ thực tế: nhân hai mảng với preferred species và scalar tail

Ví dụ sau nhân từng phần tử của hai mảng `float`. Vòng lặp vector xử lý số phần tử là bội số của số lane; vòng lặp scalar xử lý phần còn lại.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;
import java.util.Arrays;

public final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        // Vòng lặp vector: mọi lần load/store đều có đủ SPECIES.length() lane.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        // Scalar tail: xử lý các phần tử còn lại.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = new float[33];
        float[] b = new float[33];
        float[] result = new float[33];

        for (int i = 0; i < a.length; i++) {
            a[i] = i;
            b[i] = 2.0f;
        }

        multiply(a, b, result);
        System.out.println("Species: " + SPECIES);
        System.out.println(Arrays.toString(result));
    }
}
```

`loopBound(length)` trả về bội số lớn nhất của `SPECIES.length()` không vượt quá `length`. Ví dụ species có 8 lane và mảng có 19 phần tử, `loopBound(19)` trả về 16. Vòng lặp vector xử lý chỉ số 0–15; scalar tail xử lý 16–18.

Không tự thay `loopBound()` bằng công thức bit-mask như `length & ~(lanes - 1)` trừ khi đã chứng minh lane count là lũy thừa của hai. Javadoc cảnh báo `S_Max_BIT` có thể dẫn tới số lane không phải lũy thừa của hai; dùng helper của API giúp tránh giả định sai.

## 6. Một lựa chọn khác: mask cho vector cuối

Nếu muốn xử lý cả phần cuối bằng một lần vector operation có mask, dùng `indexInRange(...)`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static void multiplyMasked(float[] a, float[] b, float[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(vb).intoArray(result, i, mask);
    }
}
```

Lane bị mask tắt không đọc hoặc ghi ngoài phạm vi mảng. Masked load không truy cập lane bị tắt; masked store giữ nguyên vị trí tương ứng. Cách này gọn và xử lý đúng mảng có độ dài bất kỳ, nhưng dùng mask ở mọi vòng lặp có thể làm giảm hiệu năng khi phần lớn vòng lặp đều có đủ lane. Vì vậy, với mảng lớn, vòng lặp `loopBound()` cộng scalar tail thường là điểm bắt đầu tốt để đo benchmark.

## 7. Điều gì xảy ra khi chọn shape không được CPU hỗ trợ?

Javadoc JDK 27 đưa ra trường hợp cụ thể: nếu chương trình dùng `IntVector` với shape `S_512_BIT` trên nền tảng chỉ hỗ trợ vector 256 bit, phép toán đó không được biên dịch thành lệnh vector phần cứng 512 bit. Runtime dùng default scalar implementation.

Điều này có ba hệ quả:

- **Tính đúng đắn:** phép toán vẫn có kết quả theo ngữ nghĩa lane-wise của Vector API. Không cần viết một thuật toán riêng chỉ để giữ đúng kết quả khi thiếu SIMD.
- **Hiệu năng:** không có bảo đảm speedup. Đường scalar có thể tương đương hoặc chậm hơn vòng lặp scalar trực tiếp do chi phí abstraction, tạo vector, load/store và các kiểm tra liên quan.
- **Tính portable:** hard-code shape khiến hiệu năng thay đổi lớn giữa các CPU; chọn preferred species giúp runtime chọn shape phù hợp hơn.

Việc fallback bảo toàn ngữ nghĩa của từng phép toán không có nghĩa mọi thuật toán vector luôn cho kết quả bit-for-bit giống một vòng lặp scalar tùy ý. Với phép reduction, thứ tự kết hợp lane có thể khác cách cộng tuần tự; số thực dấu phẩy động có thể khác ở các bit cuối do làm tròn. Nếu ứng dụng yêu cầu một thứ tự tích lũy cụ thể hoặc kết quả bitwise ổn định, hãy xác định thuật toán và kiểm thử điều kiện số học đó riêng.

## 8. Có phần cứng SIMD vẫn chưa chắc nhanh hơn

Ngay cả khi preferred species tương ứng với shape phần cứng hỗ trợ, SIMD không đảm bảo chương trình nhanh hơn. Một số yếu tố thường giới hạn tốc độ:

| Yếu tố | Tác động |
| --- | --- |
| Mảng quá ngắn | Chi phí gọi vector operation, kiểm tra và xử lý tail có thể lớn hơn lợi ích song song lane. |
| Memory bandwidth | Phép toán đọc/ghi nhiều dữ liệu có thể bị giới hạn bởi băng thông bộ nhớ thay vì năng lực tính toán. |
| Operation không có instruction tương ứng | JIT có thể phải ghép nhiều instruction hoặc dùng scalar implementation. |
| Cross-lane/shuffle phức tạp | Di chuyển dữ liệu giữa lane có thể tốn chi phí đáng kể. |
| Mask ở mọi vòng lặp | Mask có thể cần thêm instruction hoặc hạn chế tối ưu hóa, tùy CPU và phép toán. |
| Code chưa đủ nóng | JIT chưa biên dịch đoạn code thành mã máy tối ưu. |
| Register pressure | Quá nhiều vector tạm có thể làm tăng spill/reload và giảm hiệu năng. |
| Dữ liệu không phù hợp | Cache miss, nhánh, dependency giữa vòng lặp hoặc truy cập bộ nhớ rời rạc làm giảm lợi ích SIMD. |

Vector API cung cấp cách diễn đạt vector computation rõ ràng để runtime tối ưu. Nó không phải cam kết rằng mỗi method call tương ứng với đúng một instruction SIMD, cũng không phải cam kết về hệ số tăng tốc.

## 9. Khi nào JIT tự vector hóa vòng lặp scalar?

HotSpot có thể tự vector hóa một số vòng lặp scalar mà không cần Vector API, nhưng khả năng này phụ thuộc dạng vòng lặp, dependency, kiểu dữ liệu, target CPU và phiên bản compiler. Một vòng lặp đơn giản có thể được tối ưu; vòng lặp có dependency hoặc cấu trúc phức tạp có thể không được vector hóa.

Vector API hữu ích khi thuật toán cần diễn đạt rõ lane-wise operation, mask, shuffle, reduction hoặc chuyển đổi lane. Nó giúp lập trình viên kiểm soát cấu trúc vector ở mức Java thay vì chỉ hy vọng auto-vectorizer nhận ra mẫu vòng lặp.

Trước khi chuyển một vòng lặp sang Vector API:

1. Đo phiên bản scalar hiện tại bằng workload thực tế.
2. Xác định vòng lặp có thực sự là điểm nóng CPU hay không.
3. Kiểm tra JIT có thể đã auto-vectorize vòng lặp chưa.
4. Thử Vector API với preferred species và cách xử lý tail phù hợp.
5. Đo lại sau warmup, với dữ liệu đủ lớn và môi trường ổn định.
6. Kiểm tra cả kết quả, độ chính xác số học và hiệu năng trên những CPU mục tiêu.

Không kết luận SIMD nhanh hơn chỉ từ số lane. Nhiều lane hơn là khả năng xử lý nhiều phần tử trong một phép toán; tốc độ thực tế còn phụ thuộc instruction, memory và compiler.

## 10. Lưu ý về value-based vector objects

Javadoc JDK 27 khuyến nghị xem `Vector`, các subtype, `VectorMask`, `VectorShuffle` và `VectorSpecies` là các value-based classes. Tránh dùng identity-sensitive operation như `==` để so sánh hai vector; dùng `equals(...)` khi cần so sánh giá trị.

Nên giữ species trong biến `static final` hoặc local/parameter để runtime compiler tối ưu việc tạo và sử dụng vector. Tránh lưu vector tạm vào field hoặc array nếu không có lý do cụ thể; điều đó hợp lệ về mặt ngữ nghĩa nhưng có thể làm giảm cơ hội tối ưu của compiler.

## 11. Biên dịch và chạy trên JDK 27

Vector API là incubator module, nên cần bật module ở cả compile và run:

```bash
javac --add-modules jdk.incubator.vector --release 27 -d out VectorMultiply.java
java --add-modules jdk.incubator.vector -cp out VectorMultiply
```

Không thêm `--enable-preview`. Nếu dùng module descriptor cho ứng dụng modular, khai báo dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Compiler/runtime có thể phát cảnh báo đang sử dụng incubating module. Đây là dấu hiệu trạng thái API, không phải lỗi build. Cần theo dõi thay đổi của JEP và kiểm tra lại mã khi nâng cấp JDK.

## 12. Khi nào nên dùng và khi nào nên tránh?

**Cân nhắc Vector API khi:**

- Phần mềm có workload số học lớn, xử lý nhiều phần tử cùng kiểu.
- Profiling cho thấy vòng lặp scalar là điểm nóng CPU.
- Thuật toán có thể biểu diễn bằng lane-wise operation, mask hoặc shuffle.
- Dự án chấp nhận phụ thuộc incubator module và kiểm tra lại khi nâng cấp JDK.
- Đã benchmark trên các CPU mục tiêu và thấy lợi ích thực tế.

**Ưu tiên vòng lặp scalar/API ổn định khi:**

- Khối lượng dữ liệu nhỏ hoặc công việc không bị giới hạn bởi tính toán.
- Vòng lặp đơn giản đã được JIT tối ưu đủ tốt.
- Dự án cần phụ thuộc Java SE API ổn định và không thể chấp nhận incubator API.
- Hiệu năng chưa được đo chứng minh là bottleneck.

Vector API không thay thế array, collection hay Stream API cho mọi trường hợp. Hãy dùng cấu trúc dữ liệu và thuật toán đơn giản nhất đáp ứng yêu cầu; chỉ thêm vector hóa khi phép đo chứng minh lợi ích.

## 13. Checklist về phần cứng và fallback

- [ ] Xác định rõ Vector API trên JDK 27 là incubator, không phải preview.
- [ ] Dùng `--add-modules jdk.incubator.vector` ở compile/run; không dùng `--enable-preview` cho API này.
- [ ] Ưu tiên `SPECIES_PREFERRED` hoặc `VectorSpecies.ofPreferred(...)` thay vì hard-code shape.
- [ ] Không giả định lane count cố định hoặc luôn là lũy thừa của hai.
- [ ] Dùng `loopBound()` và scalar tail, hoặc mask `indexInRange()` để xử lý phần cuối.
- [ ] Nhớ rằng shape không được phần cứng hỗ trợ có thể đi qua scalar implementation.
- [ ] Không coi scalar fallback là lỗi; đó là đường thực thi giữ ngữ nghĩa khi không có vector instruction phù hợp.
- [ ] Không coi scalar fallback hoặc preferred species là bảo đảm hiệu năng.
- [ ] Benchmark sau warmup trên phần cứng và workload thật.
- [ ] Kiểm thử độ chính xác số học, đặc biệt với reduction số thực.
- [ ] Theo dõi các lần incubator tiếp theo trước khi nâng cấp JDK.

## Tài liệu tham khảo

- [JEP 537 – Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): trạng thái incubator của JDK 27.
- [Java SE 27 API – Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): performance notes, scalar implementation, preferred species, loopBound và scalar tail.
- [Java SE 27 API – `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): vector lanes, shapes, species và ngữ nghĩa các phép toán lane-wise.
- [Java SE 27 API – `VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `ofPreferred`, `ofLargestShape`, `length`, `loopBound` và `indexInRange`.
- [Java SE 27 API – `VectorShape`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html): preferred shape, largest shape và các shape được định nghĩa.
- [Oracle JDK 27 Release Notes – Vector API (Twelfth Incubator)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): xác nhận Vector API là incubating API trong JDK 27.
- [JEP 529 – Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): lịch sử phiên bản trước trong JDK 26.
- [JEP 548 – Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548): đề xuất cho JDK 28; chưa phải API final hay preview đã phát hành tại thời điểm biên soạn.
