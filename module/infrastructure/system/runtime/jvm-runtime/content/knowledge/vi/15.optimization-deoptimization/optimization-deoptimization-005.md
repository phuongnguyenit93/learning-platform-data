# Intrinsics, vector hóa và phụ thuộc vào CPU, JVM

## 1. Ba cách JVM biến phép toán Java thành công việc phần cứng hiệu quả

Một đoạn Java có thể nhìn rất đơn giản:

```java
for (int i = 0; i < input.length; i++) {
    output[i] = input[i] * 2 + bias;
}
```

Nhưng mã máy chạy thực tế có thể khác đáng kể so với cách viết trong source. JVM có thể thay một lời gọi thư viện bằng một đường thực thi chuyên biệt, gom nhiều phép toán độc lập thành một lệnh vector, hoặc giữ nguyên phép toán scalar nếu phần cứng hay cấu trúc dữ liệu không phù hợp.

Ba khái niệm cần phân biệt:

- **JVM intrinsic:** một method quen thuộc được compiler của JVM nhận diện và thay bằng node, stub hoặc chuỗi lệnh chuyên biệt.
- **Auto-vectorization:** JIT tự phát hiện nhiều phép toán scalar độc lập và gộp chúng thành phép toán SIMD trên nhiều phần tử.
- **Vector API:** API Java cho phép lập trình viên mô tả phép toán trên vector một cách tường minh; JIT có thể ánh xạ chúng xuống SIMD phù hợp.

Cả ba cơ chế đều có thể cải thiện hiệu năng, nhưng không phải lúc nào cũng được sử dụng. Kết quả phụ thuộc vào JDK, JVM implementation, compiler tier, CPU instruction set, hệ điều hành, dữ liệu đầu vào và workload.

| Cơ chế | Ai mô tả ý định? | JVM làm gì? | Ví dụ |
|---|---|---|---|
| Intrinsic | Thư viện/JDK cung cấp method đã biết | Nhận diện method và thay đường gọi bằng implementation chuyên biệt | `System.arraycopy`, `Math.sqrt`, `Integer.bitCount` |
| Auto-vectorization | Lập trình viên viết code scalar | Phân tích vòng lặp và gom phép toán độc lập thành vector | Nhân/cộng các phần tử của hai array |
| Vector API | Lập trình viên viết phép toán vector | Biên dịch các thao tác vector sang SIMD hoặc đường thực thi phù hợp | `FloatVector.add()` |

Intrinsic không đồng nghĩa với SIMD: một intrinsic có thể dùng một lệnh CPU scalar, một stub tối ưu hoặc một chuỗi thao tác chuyên biệt. Ngược lại, auto-vectorization có thể tạo SIMD mà không cần gọi một method intrinsic nào.

Nguyên tắc xuyên suốt là viết code đúng ngữ nghĩa trước, sau đó đo và xác nhận đường thực thi trên môi trường mục tiêu. Không nên suy ra một tối ưu đã xảy ra chỉ từ tên API hoặc từ một kết quả benchmark đơn lẻ.

```mermaid
flowchart TD
    A["Java source"] --> B["JVM compiler và profile"]
    B --> C{"Cơ hội tối ưu"}
    C --> D["Intrinsic method"]
    C --> E["Auto-vectorization"]
    C --> F["Vector API"]
    D --> G["CPU instruction / runtime stub"]
    E --> G
    F --> G
    G --> H["Mã máy theo CPU mục tiêu"]
```

## 2. JVM intrinsic là gì?

### 2.1. Method được JVM nhận diện đặc biệt

Thông thường, một lời gọi method Java được biên dịch thành luồng thực thi tương ứng với bytecode của method đó. Với một số method trong JDK, HotSpot biết trước ý nghĩa và có thể thay lời gọi bằng implementation nội bộ được tối ưu.

Các method này được gọi là **intrinsic candidates**. Khi compiler nhận diện đúng method và điều kiện áp dụng, nó có thể:

- Thay lời gọi method bằng một node đặc biệt trong intermediate representation.
- Sinh trực tiếp lệnh máy phù hợp với CPU.
- Gọi một runtime stub chuyên biệt.
- Dùng một chuỗi lệnh tối ưu thay cho phần thân method thông thường.

Ví dụ, `Math.sqrt(double)` có thể được ánh xạ sang lệnh căn bậc hai của CPU nếu JVM và phần cứng hỗ trợ. `Integer.bitCount(int)` có thể được thực hiện bằng lệnh population count khi CPU có tính năng phù hợp, hoặc bằng chuỗi lệnh khác.

### 2.2. Intrinsic không phải là lời gọi native thông thường

Một native method thông thường cần cơ chế chuyển từ Java sang native code theo hợp đồng JNI hoặc một cơ chế native runtime khác. Intrinsic là quyết định của compiler: compiler nhận diện method và có thể không phát sinh lời gọi method như source thể hiện.

Vì vậy:

- Method có thể có phần triển khai Java hoặc native làm đường fallback.
- Intrinsic chỉ được dùng khi compiler hỗ trợ đúng method và điều kiện.
- Nếu intrinsic không áp dụng, JVM vẫn phải thực hiện hành vi Java bằng đường code phù hợp.
- Intrinsic không tạo ra một API Java mới; source vẫn gọi method công khai như bình thường.

Không nên giả định mọi JVM đều có cùng danh sách intrinsic. HotSpot, OpenJ9 và các runtime khác có thể hỗ trợ những tập method và cách triển khai khác nhau.

### 2.3. Intrinsic có thể dùng CPU instruction hoặc runtime stub

Một số intrinsic ánh xạ khá trực tiếp sang instruction của CPU. Một số khác cần nhiều thao tác, kiểm tra điều kiện hoặc lời gọi stub.

Ví dụ, `System.arraycopy` có thể dùng đường copy chuyên biệt tùy kiểu array, độ dài, vùng nhớ và yêu cầu write barrier. Nếu copy object reference, JVM vẫn phải giữ các kiểm tra kiểu và cơ chế GC barrier cần thiết. Không thể hiểu intrinsic này đơn giản là luôn gọi một lệnh SIMD copy.

Intrinsic là một hợp đồng tối ưu nội bộ: JVM được tự do chọn cách triển khai nhanh miễn là kết quả và hành vi quan sát được phù hợp với Java API.

## 3. Các ví dụ intrinsic thường gặp

Danh sách dưới đây là ví dụ đại diện trong các JDK/HotSpot phổ biến. Việc có intrinsic cụ thể hay không còn phụ thuộc JDK build, compiler, kiến trúc và CPU feature.

| API hoặc nhóm thao tác | Tối ưu có thể áp dụng | Phụ thuộc phần cứng điển hình |
|---|---|---|
| `System.arraycopy` | Runtime stub hoặc đường copy chuyên biệt | Tối ưu copy của JVM và kiến trúc |
| `Math.sqrt` | Ánh xạ sang phép căn bậc hai của CPU | Instruction set có hỗ trợ phép toán |
| `Integer.bitCount` | Population count hoặc chuỗi bit operation | POPCNT hoặc lệnh tương đương |
| `Long.numberOfTrailingZeros` | Đếm bit 0 ở cuối bằng instruction phù hợp | Lệnh bit scan/count tùy ISA |
| `CRC32C` | Tính checksum bằng lệnh chuyên dụng hoặc stub | SSE4.2 trên một số CPU x86, CRC extension trên ARM |
| AES/GCM trong thư viện mật mã | Tăng tốc round cipher và một số bước xác thực | AES-NI, VAES hoặc ARM crypto extension tùy JDK |
| SHA trong thư viện mật mã | Tăng tốc các bước hash | SHA extension nếu CPU/JVM hỗ trợ |
| Một số thao tác `String` | So sánh, tìm kiếm hoặc copy bằng routine tối ưu | SIMD và đặc điểm encoding/CPU tùy implementation |

### 3.1. Ví dụ System.arraycopy

```java
int[] source = { 2, 4, 6, 8 };
int[] target = new int[source.length];

System.arraycopy(source, 0, target, 0, source.length);
```

API này có ngữ nghĩa rõ ràng về null, chỉ số, độ dài, kiểu array và vùng source/target chồng lấn. JVM có thể chọn đường copy nhanh hơn vòng lặp Java thông thường, nhưng vẫn phải bảo toàn các điều kiện và exception của API.

### 3.2. Ví dụ Integer.bitCount

```java
int flags = 0b1011_0101;
int enabledCount = Integer.bitCount(flags);
```

Method trả về số bit 1 trong biểu diễn nhị phân của giá trị. Nếu CPU có instruction population count và JVM sử dụng được, compiler có thể sinh instruction đó. Nếu không, JVM vẫn có thể dùng chuỗi phép toán bit để cho cùng kết quả.

### 3.3. Ví dụ CRC32C

```java
import java.util.zip.CRC32C;

public final class ChecksumExample {
    public static long checksum(byte[] data) {
        CRC32C crc = new CRC32C();
        crc.update(data, 0, data.length);
        return crc.getValue();
    }
}
```

Trên môi trường hỗ trợ, JDK có thể tận dụng lệnh CRC chuyên dụng. Nếu chạy trên CPU khác hoặc JDK không có đường tăng tốc tương ứng, implementation vẫn phải trả checksum đúng bằng đường fallback.

Khi benchmark checksum, cần dùng payload đủ lớn và đo nhiều kích thước. Với input rất ngắn, chi phí tạo object, gọi method và setup có thể lớn hơn chi phí tính checksum.

## 4. SIMD và vector hóa hoạt động như thế nào?

### 4.1. Scalar execution

Trong cách thực thi scalar, một instruction xử lý một giá trị tại một thời điểm:

```java
for (int i = 0; i < length; i++) {
    output[i] = left[i] + right[i];
}
```

Ở mức khái niệm, CPU lần lượt tải hai phần tử, cộng chúng và ghi kết quả cho từng index.

### 4.2. SIMD execution

SIMD là viết tắt của **Single Instruction, Multiple Data**. Một instruction vector có thể áp dụng cùng phép toán lên nhiều lane dữ liệu cùng lúc.

Nếu vector có 4 lane số nguyên 32-bit, một phép cộng vector có thể tính bốn cặp phần tử:

```text
left:   [a0, a1, a2, a3]
right:  [b0, b1, b2, b3]
             vector add
output: [a0+b0, a1+b1, a2+b2, a3+b3]
```

Vector width thường được biểu diễn bằng số bit. Với vector 128-bit, có thể chứa 4 lane 32-bit hoặc 2 lane 64-bit. Với vector 256-bit, số lane tăng gấp đôi nếu kiểu dữ liệu giữ nguyên. Vector API làm việc với lane và vector species thay vì yêu cầu lập trình viên tự quản lý thanh ghi phần cứng.

SIMD đặc biệt hữu ích khi cùng một phép toán được thực hiện độc lập trên nhiều phần tử, chẳng hạn xử lý pixel, âm thanh, mã hóa, checksum, số liệu hoặc array số học.

### 4.3. Vectorization không làm mọi workload nhanh hơn

Vectorization có thể không có lợi khi:

- Vòng lặp quá ngắn, overhead setup lớn hơn phần việc tiết kiệm.
- Dữ liệu không nằm gần nhau hoặc truy cập bộ nhớ thiếu locality.
- Phép toán phụ thuộc kết quả của vòng lặp trước.
- Nhánh điều kiện khiến lane phải đi theo các đường khác nhau.
- Workload đã bị giới hạn bởi băng thông memory.
- Phần lớn thời gian nằm trong I/O, lock hoặc lời gọi method khác.
- CPU/JVM không hỗ trợ vector instruction phù hợp.

SIMD tăng số phần tử xử lý trên mỗi instruction, nhưng không đảm bảo throughput tăng tuyến tính theo số lane. Giới hạn có thể đến từ load/store, cache, memory bandwidth, dependency chain, tần số CPU và khả năng thực thi của từng instruction.

## 5. Auto-vectorization trong JIT

### 5.1. Compiler tự phát hiện phép toán độc lập

Auto-vectorization cho phép lập trình viên viết vòng lặp scalar bình thường. JIT phân tích dữ liệu và có thể nhận ra các phép toán trên các index độc lập để gộp thành vector instruction.

Ví dụ:

```java
static void multiplyAdd(float[] input, float[] output, float factor, float bias) {
    for (int i = 0; i < input.length; i++) {
        output[i] = input[i] * factor + bias;
    }
}
```

Mỗi iteration chỉ đọc `input[i]` và ghi `output[i]`. Các iteration khác nhau không phụ thuộc lẫn nhau nếu array reference và vùng dữ liệu không tạo alias gây thay đổi kết quả. Đây là kiểu loop có tiềm năng vector hóa.

HotSpot C2 có tối ưu SuperWord để gom các thao tác scalar độc lập trong một basic block hoặc vùng code phù hợp thành thao tác vector. Tên và chi tiết thuật toán là implementation detail; không phải mọi JVM đều dùng SuperWord.

### 5.2. Điều kiện thuận lợi cho auto-vectorization

Compiler thường dễ vector hóa hơn khi:

- Vòng lặp có số bước rõ ràng.
- Index tăng đều và truy cập array liên tiếp.
- Mỗi iteration độc lập với iteration khác.
- Kiểu dữ liệu và phép toán được hỗ trợ.
- Không có side effect phức tạp trong loop body.
- Aliasing giữa input và output được kiểm soát hoặc có thể chứng minh an toàn.
- Nhánh điều khiển đơn giản.
- Method đủ nóng để được tối ưu bởi compiler phù hợp.

Code đơn giản, biểu diễn rõ invariant và không tạo side effect không cần thiết thường giúp optimizer dễ phân tích hơn.

### 5.3. Những điều cản trở vectorization

Ví dụ có dependency:

```java
static void prefixSum(int[] values) {
    for (int i = 1; i < values.length; i++) {
        values[i] += values[i - 1];
    }
}
```

Iteration tại index `i` đọc kết quả đã được ghi ở iteration trước. Đây là loop-carried dependency; compiler không thể tùy tiện tính nhiều index độc lập cùng lúc mà làm thay đổi kết quả.

Các trường hợp khó khác:

- Truy cập array với stride hoặc index không đều.
- Vòng lặp chứa method call mà compiler không inline/phân tích được.
- Nhiều nhánh có side effect khác nhau.
- Phụ thuộc dữ liệu giữa các iteration.
- Alias giữa vùng đọc và vùng ghi làm thay đổi giá trị mà iteration sau quan sát.
- Số iteration nhỏ hoặc loop body quá phức tạp so với lợi ích vector hóa.

Không phải cứ dùng array primitive là JVM tự vector hóa. Phải xem code shape và compiled code thực tế.

### 5.4. Reduction và phép toán dấu phẩy động

Reduction là phép gộp nhiều phần tử thành một kết quả, ví dụ tổng hoặc tích:

```java
static long sum(int[] values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

Với số nguyên, cộng theo modulo của kiểu có tính kết hợp theo quy tắc overflow của Java, nhưng compiler vẫn cần xử lý đúng kiểu dữ liệu và các điều kiện khác.

Với floating point, phép cộng không có tính kết hợp tuyệt đối do làm tròn. Hai cách nhóm phép cộng có thể cho kết quả khác nhau:

```text
(a + b) + c
a + (b + c)
```

Do đó, vector hóa reduction dấu phẩy động có thể bị giới hạn bởi yêu cầu bảo toàn ngữ nghĩa số học. Không nên dùng cờ relaxed math hoặc đổi thứ tự phép toán nếu ứng dụng yêu cầu kết quả ổn định và chính xác theo hợp đồng hiện tại.

## 6. Vector API: lập trình vector tường minh

### 6.1. Khi nào dùng Vector API?

Auto-vectorization phụ thuộc vào khả năng nhận diện loop của JIT. Khi cần diễn đạt rõ phép toán vector hoặc muốn chủ động kiểm soát lane, mask và species, có thể dùng Vector API.

Vector API được phát triển trong module `jdk.incubator.vector` qua nhiều phiên bản JDK; trạng thái và chữ ký API có thể thay đổi theo JDK mục tiêu. Đây không phải một cam kết rằng mọi vector operation luôn ánh xạ thành một instruction phần cứng duy nhất.

Các khái niệm chính:

- **Vector species:** mô tả kiểu phần tử và shape/độ dài vector.
- **Preferred species:** vector shape được runtime ưu tiên trên nền tảng hiện tại.
- **Lane:** một phần tử bên trong vector.
- **Mask:** mặt nạ bật/tắt lane cho thao tác có điều kiện hoặc phần tử còn lại.
- **Vector operation:** phép cộng, nhân, so sánh, chọn, reduction và các thao tác được API hỗ trợ.

### 6.2. Ví dụ cộng hai array float

Ví dụ sau dùng Vector API trên JDK có module `jdk.incubator.vector`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void add(float[] left, float[] right, float[] output) {
        if (left.length != right.length || left.length != output.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector a = FloatVector.fromArray(SPECIES, left, i);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i);
            FloatVector sum = a.add(b);
            sum.intoArray(output, i);
        }

        for (; i < left.length; i++) {
            output[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        float[] left = { 1f, 2f, 3f, 4f, 5f };
        float[] right = { 10f, 20f, 30f, 40f, 50f };
        float[] output = new float[left.length];

        add(left, right, output);
        System.out.println(java.util.Arrays.toString(output));
    }
}
```

Ý nghĩa:

1. `SPECIES_PREFERRED` chọn vector species được runtime ưu tiên cho kiểu `float`.
2. `loopBound` tính giới hạn lớn nhất để vòng lặp vector chỉ xử lý các nhóm đủ lane.
3. `fromArray` tải một vector từ array.
4. `add` cộng từng lane tương ứng.
5. `intoArray` ghi kết quả vector vào output.
6. Vòng lặp scalar cuối xử lý phần tử còn lại nếu độ dài array không chia hết cho số lane.

Phần scalar tail rất quan trọng. Không được đọc quá cuối array chỉ vì muốn xử lý một vector đầy đủ. Một cách khác là dùng mask nếu API và phép toán phù hợp.

### 6.3. Biên dịch và chạy

Với JDK có Vector API incubator:

```bash
javac --add-modules jdk.incubator.vector VectorAdd.java
java --add-modules jdk.incubator.vector VectorAdd
```

Ví dụ có `main` để chạy độc lập; kết quả mẫu là `[11.0, 22.0, 33.0, 44.0, 55.0]`. Tên module và API phải khớp với JDK đang dùng. Khi nâng cấp JDK, kiểm tra lại tài liệu Vector API của phiên bản đó vì incubator API có thể thay đổi.

### 6.4. Species không đồng nghĩa bảo đảm instruction width

`SPECIES_PREFERRED` cho biết vector shape mà runtime ưu tiên. Nó không phải cam kết rằng mỗi operation sẽ trở thành đúng một instruction AVX, NEON hay SVE.

Compiler có thể:

- Dùng instruction vector phù hợp.
- Chia operation thành nhiều instruction.
- Dùng scalar sequence nếu target không hỗ trợ.
- Chọn một đường runtime khác để giữ đúng semantics.

Vector API cung cấp cách diễn đạt vector portable hơn assembly, nhưng performance vẫn phụ thuộc JDK và CPU.

## 7. CPU instruction set và độ rộng vector

### 7.1. x86-64

Trên x86-64, các nhóm instruction set thường gặp gồm:

| Nhóm | Độ rộng vector phổ biến | Ghi chú |
|---|---:|---|
| SSE/SSE2 | 128 bit | Hỗ trợ rộng trên CPU x86 hiện đại |
| AVX/AVX2 | 256 bit | Thêm thao tác vector rộng và integer vector operations trong AVX2 |
| AVX-512 | 512 bit | Tập instruction mở rộng; không có trên mọi CPU và gồm nhiều extension con |

Không thể suy luận chỉ từ tên CPU rằng mọi extension đều có sẵn. Các tính năng AVX còn phụ thuộc hỗ trợ của hệ điều hành đối với trạng thái thanh ghi mở rộng và việc JVM nhận diện đúng khả năng đó.

### 7.2. ARM

Trên ARM, các nhóm vector phổ biến gồm:

- **NEON/Advanced SIMD:** vector fixed-width 128-bit trên nhiều nền tảng ARM.
- **SVE:** Scalable Vector Extension, có vector length phụ thuộc triển khai.
- **SVE2:** mở rộng thêm thao tác vector cho một số thế hệ CPU.

Không phải mọi ARM CPU đều hỗ trợ cùng extension. Một JVM build cho ARM phải nhận diện đúng CPU feature và dùng đường code tương ứng.

### 7.3. Vector width và lane count

Số lane phụ thuộc cả vector width lẫn kiểu dữ liệu:

| Vector width | Lane 32-bit | Lane 64-bit |
|---:|---:|---:|
| 128 bit | 4 | 2 |
| 256 bit | 8 | 4 |
| 512 bit | 16 | 8 |

Bảng chỉ minh họa số phần tử có thể đóng gói về mặt kích thước. Số lane thực tế được API/ISA hỗ trợ còn tùy kiểu dữ liệu và instruction cụ thể.

### 7.4. Vector width lớn hơn không luôn nhanh hơn

Vector rộng hơn có thể xử lý nhiều lane trong một instruction, nhưng tốc độ không nhất thiết tăng theo tỷ lệ. Một số yếu tố:

- CPU có throughput khác nhau cho từng instruction width.
- Vector rộng có thể làm tăng áp lực register.
- Workload có thể bị giới hạn bởi memory bandwidth.
- Một số CPU điều chỉnh tần số khi thực hiện instruction vector nặng.
- Tail handling và alignment có thể làm giảm lợi ích với array ngắn.
- Compiler có thể chọn vector width nhỏ hơn nếu phù hợp hơn.

Không nên mặc định AVX-512 luôn nhanh hơn AVX2 hoặc NEON luôn có cùng hiệu năng giữa các dòng chip.

## 8. JVM quyết định sử dụng CPU feature như thế nào?

### 8.1. CPU feature detection

Khi JVM khởi động, runtime có thể kiểm tra khả năng CPU và các điều kiện hệ điều hành cần thiết. Compiler dùng thông tin này để quyết định instruction nào được phép sinh ra.

Các yếu tố liên quan:

- Kiến trúc CPU và instruction set extensions.
- Hỗ trợ của OS đối với trạng thái vector/register.
- JVM build và compiler backend.
- Tính năng CPU được hypervisor/container cho phép hiển thị.
- Flags runtime có thể giới hạn một số feature.
- Khả năng đồng nhất của CPU core mà process có thể chạy trên.

Một ứng dụng trong container có thể nhìn thấy feature set khác so với máy host nếu môi trường ảo hóa giới hạn CPU capabilities. Vì vậy, kết quả benchmark trên máy phát triển có thể không đại diện cho container production.

### 8.2. JDK và JVM implementation

Hai JVM cùng chạy trên một CPU có thể chọn code khác nhau vì:

- Phiên bản JDK khác nhau.
- HotSpot và JVM implementation khác có compiler và intrinsic set khác.
- C1/C2 hoặc compiler tier khác nhau.
- Cấu hình compilation threshold và profile khác.
- Một số intrinsic/Vector API operation mới chỉ được tối ưu trong JDK mới hơn.
- Runtime flags hoặc build options khác nhau.

Khi so sánh hiệu năng, phải ghi lại `java -version`, JVM vendor, VM flags, CPU model và môi trường chạy.

### 8.3. Tiered compilation và profile

HotSpot thường dùng tiered compilation: method có thể bắt đầu bằng interpreter, được biên dịch ở tier thấp, rồi được compiler tối ưu hơn biên dịch lại khi đủ nóng.

Điều đó có nghĩa:

- Benchmark quá ngắn có thể chỉ đo interpreter hoặc compiled code chưa tối ưu.
- Cùng method có thể chạy ở các phiên bản compiled code khác nhau theo thời gian.
- Profile của dữ liệu đầu vào có thể ảnh hưởng quyết định inline và vector hóa.
- Một method ít được gọi có thể không bao giờ đi đến tier tối ưu nhất.

Warmup là điều kiện quan trọng khi đo hiệu năng JIT. Nhưng không nên cố kéo dài warmup đến khi đạt kết quả đẹp; hãy dùng workload và thời gian đại diện cho ứng dụng thật.

### 8.4. Flags không thay thế việc hiểu runtime

Có thể xem các flag cuối cùng:

```bash
java -XX:+PrintFlagsFinal -version
```

Một số HotSpot build cung cấp flag liên quan đến vectorization hoặc CPU feature. Tên và khả năng sử dụng có thể thay đổi theo JDK. Chỉ dùng flag chẩn đoán khi đã kiểm tra nó tồn tại trong runtime đang chạy; không copy flags của một phiên bản sang mọi môi trường.

Không nên ép JVM dùng một ISA mà CPU/OS không hỗ trợ. JVM phải bảo đảm không phát sinh instruction không hợp lệ trên môi trường mục tiêu.

## 9. Correctness: vector hóa phải giữ semantics

### 9.1. Bounds và tail

Vòng lặp vector cần bảo đảm mỗi lần load/store chỉ truy cập vùng hợp lệ. Với array có độ dài không chia hết cho lane count, xử lý phần dư bằng scalar tail hoặc masked operation.

Nếu xử lý nhiều array, phải bảo đảm từng array có đủ phần tử. `left.length` không tự chứng minh `right.length` hay `output.length` bằng nhau.

### 9.2. Aliasing và thứ tự đọc/ghi

Nếu input và output có thể trỏ đến cùng array hoặc các vùng dữ liệu chồng lấn, việc gom nhiều iteration thành vector có thể thay đổi thứ tự đọc/ghi so với vòng lặp scalar.

Ví dụ một phép dịch phần tử trong cùng array có thể cần thứ tự từ trái sang phải hoặc phải sang trái. Không được giả định phép vector load/store luôn tương đương nếu source và destination overlap.

Hãy xác định rõ hợp đồng aliasing của API. Nếu cần hỗ trợ overlap, dùng operation có semantics phù hợp như `System.arraycopy` hoặc triển khai hướng copy đúng chiều.

### 9.3. Số nguyên và overflow

Java `int` và `long` dùng phép toán số nguyên có wraparound theo độ rộng kiểu; không tự ném exception khi cộng/trừ tràn. Tuy nhiên, phép chia, shift và các operation khác có quy tắc riêng. Khi chuyển sang Vector API, hãy kiểm tra operation có semantics tương ứng với kiểu scalar mong muốn.

### 9.4. Floating point

Floating-point có các chi tiết cần chú ý:

- Làm tròn sau phép toán.
- NaN và infinities.
- Positive zero và negative zero.
- Thứ tự phép toán trong reduction.
- Fused multiply-add có thể làm tròn khác so với multiply rồi add riêng.
- Các hàm toán học có quy định độ chính xác và đặc tính riêng.

Không nên giả định vector result luôn bit-for-bit giống scalar result khi thay đổi thứ tự phép toán hoặc dùng fused operation. Nếu ứng dụng yêu cầu kết quả chính xác theo hợp đồng, hãy so sánh kết quả, xác định tolerance hợp lệ hoặc giữ cách tính tương ứng.

### 9.5. Exception và side effect

Một vector loop không được bỏ qua null check, bounds behavior hoặc side effect cần thiết của code. Nếu scalar implementation gọi method có side effect mỗi iteration, thay bằng vector operation có thể không còn cùng semantics.

Vectorization phù hợp nhất với phép toán dữ liệu thuần, độc lập và có hợp đồng input rõ ràng.

## 10. Khi nào intrinsic và vectorization không giúp ích?

| Tình huống | Vì sao không hiệu quả | Hướng xử lý |
|---|---|---|
| Array rất ngắn | Setup và tail cost lớn hơn phần việc tiết kiệm | Đo ngưỡng kích thước; giữ scalar path nếu phù hợp |
| Workload bị giới hạn bởi memory bandwidth | CPU đã chờ dữ liệu từ RAM/cache | Cải thiện locality, giảm lượng dữ liệu đọc/ghi |
| Loop có dependency | Không thể xử lý nhiều iteration độc lập | Tái thiết kế thuật toán nếu semantics cho phép |
| Nhiều branch khác nhau giữa lane | SIMD có thể phải dùng mask hoặc thực hiện thêm thao tác | Đo branch distribution và vector implementation |
| Method chưa đủ nóng | JIT chưa áp dụng tối ưu tier cao | Dùng workload warmup đúng |
| CPU thiếu ISA | Không có instruction phù hợp | Dùng fallback; không ép feature không hỗ trợ |
| I/O hoặc lock là bottleneck | Vector hóa phép toán nhỏ không thay đổi thời gian chờ chính | Profile toàn ứng dụng và xử lý bottleneck thật |
| Allocation/setup chiếm nhiều thời gian | Phần tính vector chỉ chiếm tỷ lệ nhỏ | Giảm setup, reuse dữ liệu đúng vòng đời |

Định luật Amdahl nhắc rằng tăng tốc một đoạn code chỉ cải thiện tổng thời gian theo tỷ lệ đoạn đó chiếm trong toàn workload. Nếu phép toán vector chỉ chiếm 5% thời gian request, tăng tốc phần đó rất mạnh vẫn chỉ tạo cải thiện tổng thể giới hạn.

## 11. Quan sát intrinsic và vector code

### 11.1. Xem phiên bản JVM và CPU

Bắt đầu bằng:

```bash
java -version
java -XX:+PrintFlagsFinal -version
```

Ghi nhận CPU model, kiến trúc, feature flags từ hệ điều hành hoặc môi trường triển khai. Trên Linux, có thể xem `/proc/cpuinfo`; trên Windows, dùng công cụ hệ thống hoặc công cụ chẩn đoán CPU phù hợp.

Trong container hoặc VM, hãy kiểm tra feature mà process thực sự nhìn thấy, không chỉ thông số của host vật lý.

### 11.2. Xem compilation và inlining

HotSpot có thể in thông tin compilation:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

Thông tin này cho biết method nào được biên dịch và method nào được inline. Nó không trực tiếp chứng minh mọi intrinsic hoặc vector instruction đã được sinh ra.

### 11.3. Xem compiler log

Có thể bật compilation log trên HotSpot:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.xml -jar app.jar
```

Dùng JITWatch hoặc công cụ tương thích để xem compilation, inlining và một số quyết định tối ưu. Cấu trúc log và mức chi tiết thay đổi theo JDK/compiler.

### 11.4. Xem assembly

Để xác nhận có SIMD instruction, cần xem native assembly của method đã được compile. Một số môi trường dùng `hsdis` kết hợp diagnostic flags hoặc JMH perfasm để hiển thị assembly.

Ví dụ lệnh minh họa trên HotSpot khi đã cài disassembler phù hợp:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintAssembly -XX:CompileCommand=print,VectorAdd::add -jar app.jar
```

Khả năng in assembly phụ thuộc JDK build, `hsdis`, compiler và cú pháp CompileCommand của phiên bản. Output có thể rất lớn và làm thay đổi timing.

Khi đọc assembly, tìm các instruction vector phù hợp với kiến trúc như lệnh AVX/AVX2/AVX-512 hoặc NEON/SVE. Không chỉ tìm mnemonic có chữ v: cần xác nhận register width, lane type, load/store, loop body và code path thực sự được chạy.

### 11.5. JFR và profiler

JFR hữu ích để xem bối cảnh runtime như execution samples, allocation, GC và một số hoạt động compilation. Profiler CPU có thể giúp xác định method nóng và tỷ lệ thời gian trong loop.

JFR không phải lúc nào cũng ghi một event riêng nói rằng method đã được vector hóa. Để xác nhận instruction-level behavior, kết hợp compiler log, assembly và benchmark.

## 12. Benchmark vectorization một cách công bằng

### 12.1. Dùng JMH cho microbenchmark

JMH giúp giảm sai lệch phổ biến khi đo JIT:

- Warmup đủ để method đi qua các tier cần thiết.
- Nhiều measurement iteration và nhiều fork.
- Input không bị constant-fold thành một kết quả dễ đo.
- Kết quả được tiêu thụ để tránh dead-code elimination.
- Kích thước dữ liệu đại diện cho workload.
- So sánh cùng JDK, flags, CPU và collector.

Không nên tự viết vòng lặp đo thời gian bằng một lần gọi `System.nanoTime()` rồi kết luận scalar hay vector nhanh hơn.

### 12.2. So sánh ba implementation

Một benchmark hữu ích có thể so sánh:

1. Scalar loop viết rõ ràng.
2. Scalar loop có cấu trúc thuận lợi cho auto-vectorization.
3. Vector API implementation.

Giữ nguyên dữ liệu, semantics, output và điều kiện aliasing. Đo nhiều kích thước input, vì scalar có thể thắng ở array nhỏ trong khi vector thắng ở array lớn.

### 12.3. Đo nhiều chỉ số

Không chỉ xem ops/s. Hãy xem:

- Throughput hoặc bytes processed mỗi giây.
- Latency và độ biến động.
- CPU utilization.
- Allocation rate nếu setup tạo object.
- Cache miss và memory bandwidth nếu profiler hỗ trợ.
- Kết quả correctness và sai số số học.
- Tần số CPU hoặc ảnh hưởng thermal khi chạy lâu.

Nếu benchmark vector nhanh hơn nhưng toàn ứng dụng không cải thiện, có thể bottleneck nằm ở nơi khác hoặc dữ liệu thực tế không giống benchmark.

### 12.4. Không ép kết luận từ một CPU

Kết quả trên AVX-512 không đại diện cho máy AVX2, ARM NEON hay SVE. Nếu phần mềm chạy trên nhiều nền tảng, benchmark trên từng nhóm CPU mục tiêu và kiểm tra fallback.

Đặc biệt trong môi trường cloud, VM hoặc container, CPU feature được expose có thể khác host. Hãy lưu metadata môi trường cùng kết quả benchmark.

## 13. Thực hành: so sánh scalar loop và Vector API

### 13.1. Scalar implementation

```java
public final class ScalarAdd {
    public static void add(float[] left, float[] right, float[] output) {
        if (left.length != right.length || left.length != output.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < left.length; i++) {
            output[i] = left[i] + right[i];
        }
    }
}
```

Đây là baseline rõ ràng. JIT có thể tự vector hóa loop này nếu compiler nhận diện được phép toán và điều kiện phù hợp.

### 13.2. Vector implementation

Dùng implementation `VectorAdd` ở phần Vector API. Cần xác nhận:

- Mọi input có cùng độ dài.
- Tail được xử lý đúng.
- Không có aliasing ngoài hợp đồng.
- Kết quả được so sánh với scalar baseline.
- JDK có module và operation cần thiết.

### 13.3. Kiểm tra kết quả

Với phép cộng float đơn giản, có thể so sánh từng phần tử theo cùng phép toán và cùng thứ tự. Với các phép reduction hoặc fused operation, cần xác định chính sách sai số trước khi so sánh.

Một test kiểm tra cơ bản:

```java
static void assertSame(float[] expected, float[] actual) {
    if (expected.length != actual.length) {
        throw new AssertionError("Length mismatch");
    }

    for (int i = 0; i < expected.length; i++) {
        if (Float.floatToIntBits(expected[i])
                != Float.floatToIntBits(actual[i])) {
            throw new AssertionError("Mismatch at index " + i);
        }
    }
}
```

Test bitwise phù hợp khi hợp đồng yêu cầu kết quả bit-for-bit giống nhau. Nếu thuật toán thay đổi thứ tự floating-point operation, cần định nghĩa tolerance và kiểm tra NaN/signed zero theo yêu cầu nghiệp vụ.

### 13.4. Đo theo nhiều kích thước

Dùng các kích thước nhỏ, vừa và lớn, gồm cả trường hợp không chia hết cho lane count. Đo warmup riêng, chạy nhiều fork và báo kết quả trên đúng CPU/JDK mục tiêu.

Nếu Vector API chỉ nhanh hơn ở array lớn, có thể cân nhắc dispatch theo kích thước khi lợi ích đủ lớn và logic bổ sung không làm code phức tạp quá mức. Chỉ giữ ngưỡng sau khi benchmark ổn định trên các nền tảng cần hỗ trợ.

## 14. Cách lựa chọn giữa intrinsic, auto-vectorization và Vector API

| Nhu cầu | Lựa chọn thường phù hợp | Điều cần kiểm tra |
|---|---|---|
| Dùng một phép toán JDK đã tối ưu | Gọi API chuẩn như `System.arraycopy`, `Math.sqrt`, `CRC32C` | JDK/CPU có đường intrinsic hay không; fallback vẫn đúng |
| Loop scalar đơn giản, độc lập | Để JIT thử auto-vectorization | Loop shape, profile và assembly |
| Cần kiểm soát lane/mask/operation | Vector API | JDK module/version, species, tail và portability |
| Cần semantics mật mã hoặc checksum | Dùng API thư viện chuẩn | Provider/JDK/CPU acceleration và correctness |
| Code chạy trên nhiều CPU | Giữ scalar fallback và đo từng nền tảng | CPU feature detection và đường code portable |
| Chưa rõ bottleneck | Profile trước | Xác định CPU, memory, lock hay I/O bottleneck |

Ưu tiên API thư viện chuẩn khi nó diễn đạt đúng nghiệp vụ và có implementation được JDK tối ưu. Chọn Vector API khi cần kiểm soát phép toán vector rõ ràng hoặc auto-vectorization không đủ cho workload. Chỉ viết native code hoặc assembly riêng khi có yêu cầu rất cụ thể và chi phí duy trì đa nền tảng được chấp nhận.

## 15. Ghi nhớ

JVM intrinsic, auto-vectorization và Vector API là ba cơ chế khác nhau. Intrinsic cho phép compiler nhận diện method và thay bằng implementation chuyên biệt; auto-vectorization biến các phép toán scalar độc lập thành SIMD; Vector API mô tả phép toán vector tường minh trong Java.

Hiệu năng phụ thuộc CPU instruction set, OS support, JVM implementation, JDK version, compiler tier, runtime profile và workload. Vector width lớn hơn không luôn nhanh hơn; loop đơn giản không bảo đảm đã vector hóa; một method có tên quen thuộc cũng không bảo đảm được intrinsic trên mọi JVM.

Để xác nhận, hãy benchmark bằng JMH với warmup, nhiều fork và input đại diện; xem compilation log, profiler và assembly khi cần. Đồng thời giữ đúng bounds, aliasing, overflow, floating-point semantics và exception behavior. Tối ưu chỉ có giá trị khi kết quả vẫn đúng và số liệu cho thấy lợi ích trên môi trường triển khai thực tế.
