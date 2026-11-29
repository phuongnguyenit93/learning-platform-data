# Chọn species phù hợp với nền tảng

> Cập nhật ngày 29-11-2026. Vector API vẫn là incubating API trong JDK 27 (lần incubator thứ 12, JEP 537); chưa phải API Java SE ổn định. Các ví dụ dùng API JDK 27 và cần thêm module `jdk.incubator.vector` khi biên dịch, chạy. Đây không phải preview feature nên không cần `--enable-preview`.

Khi viết chương trình với Vector API, cần chọn một `VectorSpecies` để xác định kiểu phần tử, kích thước vector và số lane. Việc chọn species ảnh hưởng cách dữ liệu được chia thành từng nhóm để xử lý, khả năng tận dụng SIMD và mức độ thích nghi với CPU khác nhau.

Với ứng dụng chạy trên nhiều nền tảng, lựa chọn an toàn để bắt đầu thường là species được nền tảng ưu tiên, chẳng hạn `IntVector.SPECIES_PREFERRED`. Chỉ chọn kích thước cố định hoặc species lớn nhất khi có yêu cầu cụ thể và đã đo hiệu năng trên phần cứng mục tiêu.

## 1. Species xác định điều gì?

`VectorSpecies<E>` mô tả một vector có kiểu lane `E` và một `VectorShape` cụ thể. Mỗi tổ hợp kiểu phần tử và shape tương ứng với một species. Ví dụ, `IntVector.SPECIES_256` là species của vector `int` có tổng kích thước 256 bit.

Ba thông tin gắn với species cần phân biệt:

- **Element type:** kiểu primitive của mỗi lane, như `int`, `long`, `float` hoặc `double`.
- **Vector shape:** tổng kích thước vector tính bằng bit, ví dụ 128, 256 hoặc 512 bit.
- **Lane count:** số phần tử mà vector chứa. Số lane bằng tổng số bit chia cho số bit của một phần tử.

Ví dụ với các shape cố định:

| Kiểu vector | 128 bit | 256 bit | 512 bit |
| --- | ---: | ---: | ---: |
| `IntVector` / `FloatVector` | 4 lane | 8 lane | 16 lane |
| `LongVector` / `DoubleVector` | 2 lane | 4 lane | 8 lane |
| `ShortVector` | 8 lane | 16 lane | 32 lane |
| `ByteVector` | 16 lane | 32 lane | 64 lane |

Vì vậy, không thể nói một vector 256 bit luôn chứa tám lane: điều đó đúng với `int` và `float`, nhưng vector `double` 256 bit chỉ có bốn lane.

Có thể truy vấn các thông tin này trực tiếp:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class SpeciesInfo {
    static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void print() {
        System.out.println("Shape: " + SPECIES.vectorShape());
        System.out.println("Số bit: " + SPECIES.vectorBitSize());
        System.out.println("Số byte: " + SPECIES.vectorByteSize());
        System.out.println("Kích thước lane: " + SPECIES.elementSize());
        System.out.println("Số lane: " + SPECIES.length());
    }
}
```

## 2. Các species có sẵn

Các lớp vector chuyên biệt cung cấp những hằng số species phổ biến:

| Hằng số | Ý nghĩa | Khi cân nhắc sử dụng |
| --- | --- | --- |
| `SPECIES_64` | Shape cố định 64 bit | Khi thuật toán hoặc giao thức yêu cầu nhóm dữ liệu nhỏ cố định |
| `SPECIES_128` | Shape cố định 128 bit | Khi cần kiểm soát rõ kích thước vector hoặc so sánh một cấu hình cụ thể |
| `SPECIES_256` | Shape cố định 256 bit | Khi phần cứng và benchmark mục tiêu xác nhận kích thước này phù hợp |
| `SPECIES_512` | Shape cố định 512 bit | Khi muốn thử nghiệm vector rộng và đã xác minh hiệu năng trên máy đích |
| `SPECIES_MAX` | Shape lớn nhất được hỗ trợ cho kiểu lane đó | Khi thuật toán chỉ làm việc với một kiểu lane và đã đo lợi ích của kích thước lớn nhất |
| `SPECIES_PREFERRED` | Shape được nền tảng ưu tiên cho kiểu lane đó | Lựa chọn mặc định cho phần lớn thuật toán portable |

Ví dụ:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class SpeciesChoices {
    static final VectorSpecies<Integer> PREFERRED = IntVector.SPECIES_PREFERRED;
    static final VectorSpecies<Integer> FIXED_128 = IntVector.SPECIES_128;
    static final VectorSpecies<Integer> FIXED_256 = IntVector.SPECIES_256;
    static final VectorSpecies<Integer> MAX = IntVector.SPECIES_MAX;
}
```

Không phải mọi nền tảng đều có phần cứng SIMD chuyên dụng cho mọi shape. Một shape cố định vẫn mô tả kích thước vector trong API, nhưng nếu phần cứng/JIT hiện tại không hỗ trợ tối ưu shape đó, phép toán có thể chạy bằng implementation scalar mặc định. Việc dùng `SPECIES_512` vì thế không bảo đảm chương trình sẽ chạy nhanh hơn `SPECIES_256` hoặc `SPECIES_PREFERRED`.

## 3. Vì sao nên bắt đầu bằng `SPECIES_PREFERRED`?

`SPECIES_PREFERRED` là species có shape được nền tảng ưu tiên cho kiểu lane tương ứng. Runtime chọn shape phù hợp với khả năng của nền tảng và hỗ trợ tất cả các kiểu lane của Vector API. Cùng một nền tảng, các preferred species của `byte`, `short`, `int`, `long`, `float` và `double` có cùng vector shape và cùng dung lượng bit.

Điều này mang lại một số lợi ích:

- **Thích nghi với nền tảng:** chương trình không giả định CPU có vector 128, 256 hay 512 bit.
- **Giữ cách viết thống nhất:** vòng lặp tăng theo `SPECIES.length()` nên tự thích nghi với số lane thực tế.
- **Hỗ trợ đổi cách diễn giải dữ liệu:** các preferred species có cùng tổng kích thước bit, nhờ đó những phép reinterpret giữa các kiểu lane preferred không làm mất lane hoặc tự thêm lane mặc định do khác kích thước vector.
- **Dễ bảo trì:** khi chạy trên CPU khác, runtime có thể chọn shape ưu tiên mà không cần viết riêng một nhánh cho từng kiến trúc.

Ví dụ khai báo species trong `static final` field:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

class FloatKernel {
    private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

    static int lanesPerVector() {
        return SPECIES.length();
    }
}
```

Javadoc khuyến nghị giữ species trong biến cục bộ, tham số hoặc `static final` field. Không nên lưu chúng trong các field thông thường khác hoặc trong phần tử mảng nếu không cần thiết, vì có thể gây chi phí cho runtime compiler.

## 4. Phân biệt `SPECIES_PREFERRED` và `SPECIES_MAX`

Hai lựa chọn này gần nhau nhưng không có cùng hợp đồng:

- `SPECIES_PREFERRED` dùng shape ưu tiên chung của nền tảng, shape này hỗ trợ mọi kiểu lane. Các preferred species có cùng dung lượng bit.
- `SPECIES_MAX` chọn shape lớn nhất mà nền tảng hỗ trợ cho kiểu lane cụ thể. Shape lớn nhất của một kiểu có thể không hỗ trợ tất cả kiểu lane khác.

Ví dụ, một nền tảng có thể hỗ trợ shape lớn hơn cho `byte` hoặc `int` so với shape ưu tiên chung. Dùng `SPECIES_MAX` cho một thuật toán chỉ xử lý `int` có thể là lựa chọn đáng thử, nhưng nếu thuật toán cần reinterpret vector giữa nhiều kiểu lane, shape lớn nhất riêng lẻ có thể làm mất tính tương thích về kích thước.

Vector API cũng cung cấp các factory method tương ứng:

```java
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> preferred = VectorSpecies.ofPreferred(Integer.class);
VectorSpecies<Integer> largest = VectorSpecies.ofLargestShape(Integer.class);
```

`ofPreferred(Integer.class)` tương đương với việc lấy preferred species của kiểu `int`. `ofLargestShape(Integer.class)` lấy shape lớn nhất cho kiểu đó. Hai cách gọi tổng quát này hữu ích khi kiểu lane được chọn trong code generic hoặc khi không muốn tham chiếu trực tiếp đến hằng số của lớp vector chuyên biệt.

Với phần lớn thuật toán tổng quát, nên chọn `SPECIES_PREFERRED`. Chỉ chọn `SPECIES_MAX`/`ofLargestShape` khi đã xác định thuật toán không cần shape chung giữa các kiểu lane và benchmark cho thấy lợi ích thực tế.

## 5. Khi nào dùng species có kích thước cố định?

Các species cố định như `SPECIES_128`, `SPECIES_256` và `SPECIES_512` có ích khi kích thước vector là một phần của thiết kế thuật toán. Ví dụ:

- Một thuật toán cần khớp kích thước khối với định dạng dữ liệu hoặc một kernel khác.
- Muốn so sánh hiệu năng giữa các shape trên cùng máy để hiểu giới hạn của workload.
- Ứng dụng triển khai trên một tập phần cứng được kiểm soát và đã benchmark từng cấu hình.
- Cần xử lý các vector có shape được quy định rõ khi kết hợp với API hoặc dữ liệu khác.

Không nên chọn shape cố định chỉ vì một bài benchmark trên CPU của người phát triển cho kết quả tốt. Khi triển khai trên CPU khác, shape đó có thể không được hỗ trợ tối ưu và rơi về scalar implementation.

Nếu cần kiểm tra shape và số lane trong log chẩn đoán, hãy ghi nhận thông tin runtime thay vì giả định:

```java
static void logSpecies(VectorSpecies<Integer> species) {
    System.out.printf(
            "shape=%s, bits=%d, lanes=%d%n",
            species.vectorShape(),
            species.vectorBitSize(),
            species.length());
}
```

Điều này giúp so sánh hành vi giữa các máy chạy cùng một binary.

## 6. Viết vòng lặp không phụ thuộc số lane

Khi chọn species động theo nền tảng, tuyệt đối không viết vòng lặp giả định một vector luôn có số lane cố định. Hãy dùng `species.length()` để tăng chỉ số và `species.loopBound(length)` để tìm phần cuối có thể xử lý bằng các vector đầy đủ.

Ví dụ cộng hai mảng `int`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAdd {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void add(int[] left, int[] right, int[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Các mảng phải có cùng độ dài");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Xử lý số phần tử còn lại không đủ tạo thành một vector đầy đủ.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 3, 4, 5, 6, 7};
        int[] right = {10, 20, 30, 40, 50, 60, 70};
        int[] result = new int[left.length];

        add(left, right, result);
        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Kết quả là `[11, 22, 33, 44, 55, 66, 77]`. Vòng vector xử lý phần đầu có độ dài là bội số của `SPECIES.length()`. Vòng scalar xử lý phần đuôi còn lại. Cả hai phần đều đúng bất kể preferred species có bao nhiêu lane.

Không tự thay `loopBound` bằng biểu thức bit như:

```java
int upperBound = length & ~(SPECIES.length() - 1);
```

Biểu thức này chỉ tương đương trong trường hợp số lane là lũy thừa của hai. Javadoc Vector API lưu ý shape lớn nhất của một nền tảng có thể có kích thước không phải lũy thừa của hai, ví dụ 384 bit; với lane `int`, số lane sẽ là 12. `loopBound` xử lý đúng cả trường hợp này.

## 7. Xử lý phần đuôi bằng mask

Một lựa chọn khác là dùng `species.indexInRange(offset, limit)` để tạo mask cho những lane có chỉ số hợp lệ. Cách này hữu ích khi muốn giữ toàn bộ xử lý trong vector operation và tránh vòng scalar riêng:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

class MaskedVectorAdd {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void add(int[] left, int[] right, int[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Các mảng phải có cùng độ dài");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Integer> valid = SPECIES.indexInRange(i, left.length);
            IntVector a = IntVector.fromArray(SPECIES, left, i, valid);
            IntVector b = IntVector.fromArray(SPECIES, right, i, valid);
            a.add(b).intoArray(result, i, valid);
        }
    }
}
```

Ở lần lặp cuối, các lane nằm ngoài mảng là unset nên masked load không đọc ngoài giới hạn và masked store không ghi ra ngoài. Tuy nhiên, dùng mask cho mọi vòng lặp có thể kém tối ưu hơn vì ngay cả các vòng đầy đủ cũng phải mang theo mask. Với mảng lớn, cách `loopBound` cộng scalar tail thường là điểm khởi đầu tốt; hãy benchmark cả hai nếu hiệu năng quan trọng.

## 8. Khi thuật toán làm việc với nhiều kiểu lane

Nếu một thuật toán cần đổi cách diễn giải vector giữa nhiều kiểu primitive, nên chọn các preferred species để giữ chung vector shape:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class ReinterpretationSetup {
    static final VectorSpecies<Integer> INT_SPECIES = IntVector.SPECIES_PREFERRED;
    static final VectorSpecies<Float> FLOAT_SPECIES = FloatVector.SPECIES_PREFERRED;

    static void printShapes() {
        System.out.println(INT_SPECIES.vectorBitSize());
        System.out.println(FLOAT_SPECIES.vectorBitSize());
    }
}
```

Hai preferred species trên có cùng shape và tổng số bit trên cùng nền tảng. Vì `int` và `float` đều có lane 32 bit nên ví dụ này có cùng số lane. Nếu đổi một phía sang `long` hoặc `double`, số lane của kiểu 64 bit sẽ giảm một nửa nhưng tổng dung lượng vector vẫn giữ nguyên.

Nếu dùng `SPECIES_MAX` cho từng kiểu riêng, các shape có thể khác nhau. Khi đó, các thao tác reinterpret hoặc chuyển đổi cần được xem xét cẩn thận vì có thể làm thay đổi số lane hoặc yêu cầu xử lý phần dữ liệu bị thêm/bớt.

## 9. Benchmark để xác nhận lựa chọn

Species preferred là lựa chọn portable và thường là điểm bắt đầu tốt, nhưng không phải cam kết rằng mọi thuật toán đều đạt hiệu năng cao nhất với shape đó. Hiệu năng phụ thuộc vào:

- CPU và tập lệnh SIMD mà CPU hỗ trợ.
- Phiên bản JDK và khả năng vector hóa của JIT compiler.
- Kích thước dữ liệu, alignment và pattern truy cập bộ nhớ.
- Tỷ lệ phần đuôi so với số phần tử được xử lý theo vector.
- Số phép toán trên mỗi lần load/store và mức độ giới hạn bởi băng thông bộ nhớ.
- Chi phí scalar fallback nếu shape đã chọn không được phần cứng hỗ trợ tối ưu.

Khi so sánh preferred với shape cố định hoặc largest shape:

1. Dùng cùng dữ liệu đầu vào và xác nhận kết quả giống nhau.
2. Warm up JVM trước khi lấy số đo để JIT có thời gian biên dịch mã nóng.
3. Đo nhiều lần và so sánh throughput/latency ổn định, không lấy một lần chạy duy nhất.
4. Thử kích thước dữ liệu nhỏ, vừa và lớn để thấy ảnh hưởng của overhead và tail.
5. Chạy trên đúng CPU/JDK mục tiêu, đồng thời kiểm tra log hoặc assembly khi cần xác nhận JIT đã sinh vector instruction.

Không nên suy luận rằng vector rộng hơn luôn nhanh hơn. Vector rộng có thể xử lý nhiều phần tử mỗi vòng, nhưng có thể làm tăng chi phí register pressure, giảm tần suất xử lý, hoặc không có instruction tương ứng trên CPU đang chạy.

## 10. Trạng thái Vector API và cách bật module

Vector API bắt đầu ở dạng incubator từ JDK 16. Tại ngày 29-11-2026, các mốc liên quan là:

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| 23 | [JEP 469](https://openjdk.org/jeps/469) | Incubator lần 8 |
| 24 | [JEP 489](https://openjdk.org/jeps/489) | Incubator lần 9 |
| 25 | [JEP 508](https://openjdk.org/jeps/508) | Incubator lần 10 |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | Incubator lần 11 |
| 27 | [JEP 537](https://openjdk.org/jeps/537) | Incubator lần 12; JDK GA mới nhất tại ngày cập nhật |
| 28 Early Access | — | Package `jdk.incubator.vector` vẫn được đánh dấu là incubating; chưa phải API ổn định |

Vector API không phải preview feature. Với chương trình classpath, thêm module trong cả hai bước:

```bash
javac --add-modules jdk.incubator.vector VectorAdd.java
java --add-modules jdk.incubator.vector VectorAdd
```

Với ứng dụng modular, khai báo trong `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Vì API vẫn là incubator, có thể có thay đổi giữa các JDK. Hãy biên dịch và kiểm thử với đúng phiên bản JDK mục tiêu; không dựa vào các ví dụ hoặc chữ ký API từ những vòng incubator cũ.

## Tóm tắt cách chọn

| Nhu cầu | Lựa chọn nên bắt đầu |
| --- | --- |
| Ứng dụng chạy trên nhiều CPU | `SPECIES_PREFERRED` |
| Thuật toán chỉ xử lý một kiểu lane và muốn thử shape lớn nhất | Benchmark `SPECIES_MAX` / `ofLargestShape` |
| Kích thước vector là yêu cầu cố định của thuật toán | `SPECIES_64`, `SPECIES_128`, `SPECIES_256` hoặc `SPECIES_512` sau khi xác nhận hỗ trợ |
| Reinterpret giữa nhiều kiểu lane | Preferred species để giữ chung vector shape |
| Xử lý mảng có phần đuôi | `loopBound` + scalar tail hoặc `indexInRange` + masked load/store |

## Tài liệu tham khảo

- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorShape — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html)
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
