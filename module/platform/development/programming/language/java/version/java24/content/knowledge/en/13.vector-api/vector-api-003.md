# VectorSpecies, số lane và lựa chọn species phù hợp

## 1. Mục tiêu và trạng thái Vector API

Sau bài học, bạn có thể giải thích sự khác nhau giữa **species**, **shape** và **số lane**; chọn `SPECIES_PREFERRED`, `SPECIES_MAX` hay species cố định; tính toán kích thước vector; viết vòng lặp SIMD có xử lý phần đuôi; và đánh giá hiệu năng đúng theo CPU/JDK đang sử dụng.

> **Tình trạng đến tháng 11/2026:** Trong JDK 24, Vector API là **JEP 489 — Vector API (Ninth Incubator)**, nằm trong module `jdk.incubator.vector`. JDK 25 tiếp tục với JEP 508 (Tenth Incubator), JDK 26 với JEP 529 (Eleventh Incubator), JDK 27 với **JEP 537 (Twelfth Incubator)**. Như vậy, tính năng **vẫn chưa trở thành API Java SE chuẩn**. Để dùng phải truyền `--add-modules jdk.incubator.vector` ở **cả biên dịch và chạy**, không phải `--enable-preview`. Vì incubator có thể thay đổi hoặc bị gỡ bỏ trong phiên bản tương lai, hãy kiểm tra phiên bản JDK và giữ một phương án scalar khi cần duy trì tương thích lâu dài.

JDK 24 đã qua chu kỳ cập nhật thông thường của bản non-LTS; với dự án mới nên sử dụng JDK còn được nhà cung cấp hỗ trợ. Kiến thức về species và số lane vẫn áp dụng trong các bản Vector API hiện hành, dù trạng thái incubator còn kéo dài.

Trong module `JAVA_VERSION_JAVA24`, SIMD hỗ trợ tính toán trên dữ liệu số độc lập, khác với Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử. Kết hợp SIMD với các công nghệ đó cần kiến trúc cụ thể; bản thân Vector API không tự mang lại concurrency đa luồng hoặc kích hoạt AOT.

## 2. SIMD, lane, shape và element type

SIMD (*Single Instruction, Multiple Data*) áp dụng một phép toán lên nhiều phần tử trong một vector. Mỗi phần tử mang một giá trị nguyên thủy và được gọi là một **lane**.

```text
Mảng A:        [1] [2] [3] [4]    [5] [6] [7] [8]
Mảng B:        [8] [7] [6] [5]    [4] [3] [2] [1]
               |   |   |   |      |   |   |   |
               v   v   v   v      v   v   v   v
Kết quả:       [9] [9] [9] [9]    [9] [9] [9] [9]
               < 4 lane int >      < 4 lane int >
```

**`VectorSpecies<E>`** biểu diễn đúng một tổ hợp giữa:

- **Element type (`ETYPE`):** loại giá trị nguyên thủy trong một lane, ví dụ `int` hoặc `double`.
- **Vector shape (`VSHAPE`):** kích thước toàn vector tính theo bit, chẳng hạn 128/256/512 bit.
- **Vector length (`VLENGTH`):** số lane trong vector, xác định từ shape và kích thước phần tử.

Công thức:

```text
species.length() = species.vectorBitSize() / species.elementSize()

Ví dụ:
256 bit / 32 bit mỗi int    = 8 lane
256 bit / 64 bit mỗi double = 4 lane
128 bit /  8 bit mỗi byte   = 16 lane
```

Bảng số lane tính theo shape danh nghĩa:

| Element type | Kích thước lane | Shape 128 bit | Shape 256 bit | Shape 512 bit |
|---|---:|---:|---:|---:|
| `byte` | 8 bit | 16 | 32 | 64 |
| `short` | 16 bit | 8 | 16 | 32 |
| `int` / `float` | 32 bit | 4 | 8 | 16 |
| `long` / `double` | 64 bit | 2 | 4 | 8 |

Các kiểu vector tương ứng là `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector` và `DoubleVector`. Tham số generic như `VectorSpecies<Integer>` mô tả lane **int nguyên thủy**, không có nghĩa mỗi lane đang chứa một đối tượng `Integer` được boxing.

**Quan trọng:** Độ rộng shape trong API **không chứng minh CPU có SIMD native độ rộng ấy**. Vector API vẫn có thể chạy đúng khi JVM dùng các phép toán scalar fallback; tăng tốc chỉ xảy ra khi phần cứng, compiler JIT và phép toán hỗ trợ tối ưu thích hợp.

## 3. Đọc thông tin từ VectorSpecies

Ví dụ trên JDK 24:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_256;

System.out.println(species.elementType());     // int
System.out.println(species.elementSize());     // 32
System.out.println(species.vectorShape());     // S_256_BIT
System.out.println(species.vectorBitSize());   // 256
System.out.println(species.vectorByteSize());  // 32
System.out.println(species.length());          // 8
```

Đây là **đoạn minh họa đặt trong một method**; chương trình Java hoàn chỉnh nằm ở phần 5. Ý nghĩa các accessor:

| API | Ý nghĩa | Đơn vị |
|---|---|---|
| `elementType()` | Kiểu primitive của lane, như `int.class` | Class |
| `elementSize()` | Độ rộng **một lane** | bit |
| `vectorShape()` | Độ rộng/shape của toàn vector | `VectorShape` |
| `vectorBitSize()` | Tổng kích thước vector | bit |
| `vectorByteSize()` | Tổng kích thước vector | byte |
| `length()` | Số lane trên **mỗi** vector | phần tử |

Quan hệ luôn đúng:

```java
assert species.length() * species.elementSize()
        == species.vectorBitSize();
```

Đừng nhầm `species.length()` với số byte. Một vector gồm 8 lane `int` chiếm 8 × 4 = 32 byte dữ liệu, không phải 8 byte.

## 4. Chọn preferred, max hay fixed species

### 4.1. SPECIES_PREFERRED: lựa chọn mặc định

```java
VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

// Tương đương cách hỏi trực tiếp platform:
VectorSpecies<Integer> preferred = VectorSpecies.ofPreferred(int.class);
```

Preferred species lấy shape **được platform hiện tại ưu tiên**, thường là lựa chọn phù hợp nhất để JIT tận dụng SIMD trên máy đang chạy. API hướng đến shape tương thích giữa các element type, giúp phép reinterpretation giữa những kiểu lane khác nhau thuận tiện hơn.

**Không hardcode số lane của preferred species.** Máy CI hoặc production có thể trả 4, 8, 16 hoặc một số lượng khác, tùy phần cứng và JVM. Code đúng phải dựa trên `species.length()` khi xác định block size.

Khi dùng nhiều lần, lưu species trong hằng `static final` là cách phổ biến để JIT dễ tối ưu:

```java
static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
```

### 4.2. SPECIES_MAX: độ rộng lớn nhất không đồng nghĩa tốc độ cao nhất

```java
VectorSpecies<Integer> species = IntVector.SPECIES_MAX;
VectorSpecies<Integer> largest =
        VectorSpecies.ofLargestShape(int.class);
```

`SPECIES_MAX` trả shape lớn nhất thích hợp cho **kiểu lane cụ thể**, có thể khác preferred nếu phần cứng hỗ trợ hình dạng lớn hơn với một số element type nhưng không đồng đều cho tất cả. Nhiều nền tảng trả cùng shape ở `SPECIES_MAX` và `SPECIES_PREFERRED`.

Điểm quan trọng: **max không mặc định nhanh hơn preferred**. Các phép shuffle, chuyển kiểu, memory access, JIT lowering, tần số CPU hoặc chi phí xử lý tail có thể làm shape rộng hơn kém hiệu quả. Chỉ chọn max sau benchmark thực tế.

### 4.3. Fixed species: hình dạng xác định

```java
VectorSpecies<Integer> s128 = IntVector.SPECIES_128; // 4 lane
VectorSpecies<Integer> s256 = IntVector.SPECIES_256; // 8 lane
VectorSpecies<Integer> s512 = IntVector.SPECIES_512; // 16 lane
```

Có thể tạo species bằng:

```java
VectorSpecies<Integer> s256 =
        VectorSpecies.of(int.class, VectorShape.S_256_BIT);
```

Đây là cách yêu cầu **hình dạng logic cố định**, hữu ích khi kiểm thử thuật toán, so sánh shape hay triển khai một đoạn xử lý có yêu cầu rõ. Nhưng **không ép CPU phải có thanh ghi SIMD 512 bit**; runtime vẫn có thể thực thi bằng scalar fallback hoặc cách hạ mã khác.

| Lựa chọn | Khi nào cân nhắc | Rủi ro |
|---|---|---|
| `SPECIES_PREFERRED` | **Mặc định** cho code portable trên nhiều phần cứng | Lane count thay đổi theo máy |
| `SPECIES_MAX` | Thử nghiệm tối ưu với kiểu lane cụ thể | Shape lớn nhất chưa chắc nhanh nhất |
| `SPECIES_128/256/512` | Kiểm thử kích thước xác định, đo hiệu năng, thuật toán đặc thù | Trên CPU khác có thể không có SIMD native tương ứng |
| `VectorSpecies.of(...)` | Lấy species theo element type + shape do chương trình chọn | Phải kiểm tra tính đúng của chọn kiểu, shape và các phép chuyển đổi |

**Quy tắc thực dụng:** khởi đầu bằng `SPECIES_PREFERRED`; chỉ chuyển sang max/fixed khi đã có baseline scalar và đo benchmark trên máy đích.

## 5. Chương trình quan sát species trên chính máy chạy

Tạo file `SpeciesInspector.java`:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesInspector {

    static void show(String label, VectorSpecies<?> species) {
        System.out.printf(
                "%-20s type=%-8s shape=%-12s bits=%3d laneBits=%2d lanes=%2d%n",
                label,
                species.elementType().getSimpleName(),
                species.vectorShape(),
                species.vectorBitSize(),
                species.elementSize(),
                species.length());
    }

    public static void main(String[] args) {
        show("int preferred", IntVector.SPECIES_PREFERRED);
        show("int max", IntVector.SPECIES_MAX);
        show("int 128", IntVector.SPECIES_128);
        show("int 256", IntVector.SPECIES_256);
        show("int 512", IntVector.SPECIES_512);
        show("float preferred", FloatVector.SPECIES_PREFERRED);
        show("double preferred", DoubleVector.SPECIES_PREFERRED);
    }
}
```

Xác minh cả `java` và `javac` đều là **JDK 24**, sau đó chạy:

```bash
java --version
javac --version
javac --add-modules jdk.incubator.vector SpeciesInspector.java
java --add-modules jdk.incubator.vector SpeciesInspector
```

Bạn có thể thấy cảnh báo:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

Đây là **cảnh báo bình thường**; nếu không có lỗi khác, chương trình vẫn chạy. Với species cố định 128/256/512, lane count được tính toán trước như bảng. **Không có một đầu ra cố định cho preferred/max trên mọi máy**, do đó bài học cố ý không cung cấp số lane giả định.

Đối với JDK 25, 26 hoặc 27, vẫn dùng module incubator bằng `--add-modules jdk.incubator.vector` ở cả biên dịch và chạy; cần biên dịch lại và chạy test trên phiên bản đích. Không dùng `--enable-preview` như một cách thay thế.

## 6. Dùng loopBound để tránh truy cập quá cuối mảng

Bài toán: cộng hai mảng `int[]` theo từng vị trí, đầu ra có cùng độ dài.

```java
static void addVector(int[] a, int[] b, int[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Unequal array lengths");
    }

    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
    int i = 0;
    int bound = species.loopBound(a.length);

    for (; i < bound; i += species.length()) {
        IntVector va = IntVector.fromArray(species, a, i);
        IntVector vb = IntVector.fromArray(species, b, i);
        va.add(vb).intoArray(out, i);
    }

    // Đuôi chưa đủ một vector: xử lý scalar.
    for (; i < a.length; i++) {
        out[i] = a[i] + b[i];
    }
}
```

`species.loopBound(n)` trả **bội số lớn nhất của số lane không vượt quá n**, giúp giới hạn vòng lặp vector ở các block đủ phần tử.

Ví dụ `species.length() == 8` và `n == 19`:

```text
loopBound(19) = 16

Block vector #1: chỉ số 0..7
Block vector #2: chỉ số 8..15
Phần còn lại:    chỉ số 16..18 (3 phần tử)
```

Nếu mảng ngắn hơn một vector, `loopBound` bằng 0 và **toàn bộ** dữ liệu được xử lý scalar. Nếu mảng rỗng, cả hai vòng lặp bỏ qua. Công thức tổng quát:

```text
bound = species.loopBound(n)
bound <= n < bound + species.length()
```

Không tự tối ưu bằng bit masking như `n & ~(lanes - 1)` chỉ vì trên một CPU quen thuộc số lane bằng lũy thừa 2. API không yêu cầu người viết mã giả định mọi shape tương lai như vậy; `loopBound` là lựa chọn rõ ràng, portable hơn.

## 7. Dùng VectorMask để xử lý phần đuôi

Một lựa chọn khác là dùng **mask** trong mỗi lượt tải/ghi vector, không cần vòng lặp scalar:

```java
static void addMasked(int[] a, int[] b, int[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Unequal array lengths");
    }

    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

    for (int i = 0; i < a.length; i += species.length()) {
        VectorMask<Integer> mask = species.indexInRange(i, a.length);

        IntVector va = IntVector.fromArray(species, a, i, mask);
        IntVector vb = IntVector.fromArray(species, b, i, mask);
        va.add(vb).intoArray(out, i, mask);
    }
}
```

Với 8 lane và 19 phần tử, lượt cuối tại `i = 16` chỉ bật ba lane hợp lệ. Các lane ngoài khoảng `[0, 19)` không được tải/ghi vượt biên. Gọi `species.indexInRange(offset, limit)` tạo một `VectorMask<Integer>` sao cho lane `k` hợp lệ khi `offset + k` nằm trong khoảng.

**Điểm cần nhớ:**

- Nếu `i + species.length() > array.length`, phiên bản `fromArray(...)` **không mask** có thể ném `IndexOutOfBoundsException`.
- Mảng A, B và out phải có chiều dài phù hợp; ví dụ đã kiểm tra trước.
- Masked load chỉ điền các lane hợp lệ, các lane bị mask thường nhận giá trị mặc định; masked store không ghi vào lane vô hiệu.
- Mask mọi lượt lặp có thể chậm hơn vòng đầy đủ + scalar tail. Việc chọn cách nào cần benchmark, không suy diễn từ cú pháp.
- Đối với phép reduction/so sánh, phải xét cách các lane vô hiệu ảnh hưởng phép toán và phần tử trung hòa phù hợp.

## 8. Bài thực hành hoàn chỉnh: đối chiếu scalar và vector

Tạo file `VectorSpeciesDemo.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorSpeciesDemo {
    static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] scalar(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];

        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
        return out;
    }

    static int[] vector(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];
        int i = 0;

        for (; i < SPECIES.loopBound(a.length); i += SPECIES.length()) {
            IntVector x = IntVector.fromArray(SPECIES, a, i);
            IntVector y = IntVector.fromArray(SPECIES, b, i);
            x.add(y).intoArray(out, i);
        }

        for (; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
        return out;
    }

    static int[] masked(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Integer> mask = SPECIES.indexInRange(i, a.length);
            IntVector x = IntVector.fromArray(SPECIES, a, i, mask);
            IntVector y = IntVector.fromArray(SPECIES, b, i, mask);
            x.add(y).intoArray(out, i, mask);
        }
        return out;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        int[] b = {11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1};

        int[] expected = scalar(a, b);
        int[] v = vector(a, b);
        int[] m = masked(a, b);

        if (!Arrays.equals(expected, v) || !Arrays.equals(expected, m)) {
            throw new AssertionError("Different results");
        }

        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes: " + SPECIES.length());
        System.out.println("Values: " + Arrays.toString(v));
        System.out.println("Scalar/vector/masked agree.");
    }
}
```

Chạy trên JDK 24:

```bash
javac --add-modules jdk.incubator.vector VectorSpeciesDemo.java
java --add-modules jdk.incubator.vector VectorSpeciesDemo
```

Hai dòng kết quả không phụ thuộc CPU:

```text
Values: [12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]
Scalar/vector/masked agree.
```

Tên species và số lane ở các dòng còn lại **phụ thuộc nền tảng**. Với mảng 11 phần tử, hãy kiểm tra kỹ trường hợp số lane 4, 8, 16 và đầu vào rỗng. Ví dụ dùng `int` để so sánh đúng với quy tắc overflow của kiểu nguyên thủy; với `float`/`double` còn phải kiểm tra NaN, Infinity, -0.0 và tính toán có thể thay đổi thứ tự làm tròn.

## 9. Những khác biệt dễ nhầm

| Khái niệm | Không đồng nghĩa với |
|---|---|
| `species.length()` | Kích thước byte của vector; phải dùng `vectorByteSize()`. |
| `SPECIES_PREFERRED` | Một con số lane cố định trên mọi CPU. |
| `SPECIES_MAX` | Loại species luôn nhanh nhất. |
| `SPECIES_512` | Bằng chứng CPU/JVM có lệnh SIMD 512 bit. |
| SIMD | Sử dụng nhiều core CPU hoặc nhiều virtual threads; SIMD làm việc song song trên **lane** của một vector. |
| Cùng kiểu `int` | Cùng species: còn phải xét shape/độ rộng vector. |
| Có `jdk.incubator.vector` | Đã có API ổn định theo Java SE; nó vẫn là **incubator**. |

Phần lớn phép toán vector theo lane yêu cầu **hai vector cùng species**. Ví dụ `IntVector.SPECIES_128` và `IntVector.SPECIES_256` không được trộn trực tiếp trong phép `add` như thể chúng có cùng số lane. Khi thực sự phải đổi kiểu hoặc shape, đọc tài liệu `withShape`, `withLanes`, `convertShape`, `reinterpretShape` và kiểm tra luật nới/thu hẹp, padding và số part. Với phép cộng hai mảng cùng kiểu như trong bài, dùng **một species chung** cho cả load và store là dễ hiểu nhất.

## 10. Chọn species theo hiệu năng và khả năng triển khai

Quy trình gợi ý:

1. **Viết baseline scalar** đúng, bao gồm kiểm tra kích thước, overflow hoặc các giá trị đặc biệt.
2. Dùng `SPECIES_PREFERRED` và viết vòng xử lý dựa trên `species.length()`.
3. Test mảng có độ dài `0`, `1`, `lanes - 1`, `lanes`, `lanes + 1`, nhiều block và dữ liệu lớn. Đối chiếu với kết quả scalar.
4. Đo bằng **JMH** với đủ warm-up, forks, input kích thước thực tế. Tránh đo bằng một lần `System.nanoTime()` hoặc benchmark không tiêu thụ kết quả do JIT có thể loại bỏ tính toán.
5. Sau khi có baseline, thử các fixed species và `SPECIES_MAX`; đo trên **CPU đích** chứ không chỉ trên máy lập trình.
6. Xem xét locality/cache, throughput, chi phí mask, shuffle, conversion, reduction, đặc điểm JIT và tương thích các CPU x86-64/AArch64.
7. Kiểm thử nâng cấp JDK 25–27: incubator không cam kết binary/source stability. Giữ bản mã scalar hoặc baseline tương thích nếu sản phẩm cần hỗ trợ nhiều JDK.

API có **scalar fallback** khi phần cứng/JIT không sinh được lệnh native tối ưu. Ngay cả trên CPU có AVX/NEON, một phép toán không được vector hóa hiệu quả vẫn có thể chậm hơn vòng scalar đơn giản. **Không suy từ vector width rằng hiệu năng tăng tuyến tính theo số lane**.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân và cách xử lý |
|---|---|
| `package jdk.incubator.vector is not visible` | Thiếu `--add-modules jdk.incubator.vector` tại `javac`. |
| `NoClassDefFoundError` hoặc module không tìm thấy lúc chạy | Cần truyền lại `--add-modules` cho `java`; xác minh module có trong runtime bằng `java --list-modules`. |
| Cảnh báo `Using incubator modules` | Bình thường; API còn ở giai đoạn incubator. |
| Truyền `--enable-preview` mà không biên dịch được | Preview và incubator khác nhau; cần `--add-modules`. |
| `IndexOutOfBoundsException` ở block cuối | Đang load/store đủ số lane khi mảng chỉ còn vài phần tử; dùng `loopBound` + tail hoặc mask. |
| Chương trình chạy trên máy A nhưng chậm trên máy B | Preferred/max species khác, instruction SIMD/JIT/cache khác; benchmark trên cả hai. |
| Cố định `SPECIES_512` để tăng tốc nhưng không hiệu quả | Shape rộng không đồng nghĩa CPU hỗ trợ native lệnh đó; thử preferred và profiling. |
| Kết quả lệch khi thay `float` cho `int` | Sai khác do độ chính xác và thứ tự phép toán; dùng bộ kiểm thử floating point phù hợp. |
| Trộn nhiều vectors có khác shape | Các phép lane-wise thường đòi cùng species; dùng chung species hoặc chuyển shape đúng API. |
| Dùng `length()` thay cho byte size | Lấy `vectorByteSize()` hoặc tính `vectorBitSize()/8`. |
| Code biên dịch trên JDK 24 nhưng lỗi ở JDK khác | Module vẫn incubator, API có thể thay đổi; biên dịch và test theo từng JDK được hỗ trợ. |

## 12. Bài tập và checklist

**Bài tập:**

1. Chạy `SpeciesInspector` trên máy của bạn, so sánh số lane của `SPECIES_PREFERRED` và `SPECIES_MAX`. Có giống nhau không? Điều gì **không** thể suy ra chỉ từ hai số lane ấy?
2. Với shape 256 bit, tính số lane của `byte`, `int`, `double`.
3. Với `species.length() = 8` và mảng 25 phần tử, xác định `loopBound` và phần đuôi. Thử lại với 0, 1, 8, 16 và 17 phần tử.
4. Thay `SPECIES_PREFERRED` thành `SPECIES_128` trong bài demo và kiểm tra kết quả vẫn bằng bản scalar.
5. Dùng vòng lặp masked thay cho scalar tail, thử độ dài nhỏ hơn số lane để xem `indexInRange` hoạt động thế nào.
6. Đối chiếu thời gian của ba cách scalar, preferred + scalar tail và preferred + mask bằng JMH. Chỉ kết luận sau khi kiểm tra JIT warm-up và tính đúng.
7. Biên dịch lại mã trên Java 27, xác minh vẫn cần `--add-modules jdk.incubator.vector`; đối chiếu JEP 489 và JEP 537.

**Checklist hoàn thành:**

- [ ] Biết species là tổ hợp kiểu lane và shape.
- [ ] Tính được `length() = vectorBitSize()/elementSize()`.
- [ ] Phân biệt `SPECIES_PREFERRED`, `SPECIES_MAX` và fixed species.
- [ ] Viết vòng lặp sử dụng `loopBound` và xử lý tail an toàn.
- [ ] Biết cách dùng `VectorMask` với `indexInRange`.
- [ ] Không hardcode số lane trên nhiều máy.
- [ ] Hiểu SIMD khác multithreading và có thể chạy bằng scalar fallback.
- [ ] Nhớ **Java 27 vẫn incubator** và cần `--add-modules` thay vì chỉ `--enable-preview`.
- [ ] Test trên đúng JDK/CPU mục tiêu trước khi khẳng định mức tăng tốc.

## Tài liệu tham khảo chính thức

1. [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — trạng thái JDK 24.
2. [Oracle Java 24 — VectorSpecies](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, length, shape, elementSize, loopBound, indexInRange.
3. [Oracle Java 24 — Vector package](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — SIMD, ví dụ code và lưu ý hiệu năng.
4. [Oracle Java 24 — IntVector](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — preferred/max/fixed species và phép toán lane-wise.
5. [Oracle Java 24 — VectorShape](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) — các shape được định nghĩa.
6. [Oracle Java 24 — VectorMask](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — mask và lane hợp lệ.
7. [Oracle Java 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — xác nhận Vector API Ninth Incubator.
8. [OpenJDK — JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537](https://openjdk.org/jeps/537) — tiếp tục incubator trên Java 25, 26 và 27.
9. [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — JEP 537 Twelfth Incubator.
10. [Oracle Java 27 — Vector package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — API ở JDK mới.
