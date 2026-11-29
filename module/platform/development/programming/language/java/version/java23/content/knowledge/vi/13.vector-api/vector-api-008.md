# Xử lý phần đuôi bằng mặt nạ hoặc vòng lặp vô hướng

Một vector có số lane cố định theo `VectorSpecies`, trong khi độ dài mảng thường không chia hết cho số lane đó. Sau khi xử lý các nhóm phần tử đầy đủ, có thể còn một số phần tử cuối chưa đủ tạo thành vector hoàn chỉnh. Phần này gọi là *tail* hoặc *remainder*.

Vector API cung cấp hai cách xử lý tail an toàn: dùng `VectorMask` để chỉ đọc, tính toán và ghi các lane hợp lệ; hoặc dùng vector cho phần đầu chia hết rồi xử lý phần dư bằng vòng lặp vô hướng. **Cả hai cách đều là API hiện hành của JDK 27.** Vector API vẫn là incubator ở JDK 27 (JEP 537), nên cần bật module `jdk.incubator.vector`; không cần bật `--enable-preview`.

## 1. Vì sao cần xử lý tail?

Vector xử lý nhiều phần tử cùng lúc. Số phần tử trong một vector được xác định bởi `VectorSpecies.length()`:

```java
VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
int lanes = species.length();
```

Ví dụ, nếu species hiện tại có 8 lane `float`, mỗi vòng vector xử lý 8 phần tử. Mảng có 19 phần tử sẽ được chia thành hai nhóm đầy đủ (16 phần tử) và 3 phần tử còn lại.

Không được tải vector đầy đủ tại vị trí tail nếu một hoặc nhiều lane vượt khỏi giới hạn mảng. Lệnh `FloatVector.fromArray(species, array, offset)` không có mask yêu cầu mọi lane phải nằm trong mảng; nếu bất kỳ lane nào vượt giới hạn, API ném `IndexOutOfBoundsException`. Tương tự, ghi vector đầy đủ ở cuối mảng có thể ghi vượt phạm vi.

Hai API hỗ trợ việc này là:

| API | Vai trò |
|---|---|
| `species.indexInRange(offset, limit)` | Tạo mask bật những lane có chỉ số `offset + lane` nằm trong khoảng `[0, limit)` |
| `species.loopBound(length)` | Tính độ dài lớn nhất không vượt `length` và chia hết cho số lane; dùng làm điểm kết thúc của vòng vector không mask |

`limit` của `indexInRange` là cận trên loại trừ. Nếu `offset` là vị trí bắt đầu của vector và `limit` là độ dài mảng, mask tự tắt những lane ở ngoài mảng.

## 2. Cách 1: dùng VectorMask cho mọi vòng lặp

`VectorMask` biểu diễn lane nào được tham gia vào một thao tác. Với tail, có thể tạo mask bằng `VectorSpecies.indexInRange()` ở mỗi vòng lặp:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

final class MaskedMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            FloatVector product = va.mul(vb, mask);

            product.intoArray(result, i, mask);
        }
    }
}
```

Trong mỗi vòng lặp:

1. `indexInRange(i, a.length)` bật lane có chỉ số nằm trong mảng.
2. `fromArray(..., mask)` chỉ tải các lane được bật. Lane bị tắt nhận giá trị mặc định của kiểu phần tử, với `float` là `+0.0f`.
3. `mul(vb, mask)` chỉ thực hiện phép nhân ở lane được bật.
4. `intoArray(..., mask)` chỉ ghi các lane hợp lệ, giữ nguyên mọi vị trí ngoài mask.

Nếu độ dài mảng chia hết cho số lane, mọi vòng lặp có mask bật toàn bộ lane. Nếu không chia hết, chỉ vòng cuối có mask một phần. Nếu mảng ngắn hơn một vector, vòng lặp vẫn chạy một lần với các lane hợp lệ được bật. Nếu mảng rỗng, thân vòng lặp không chạy.

Mask bảo vệ cả thao tác tải lẫn lưu. Chỉ mask phép toán nhưng vẫn gọi `fromArray` hoặc `intoArray` không mask ở tail thì chưa đủ an toàn.

## 3. Cách 2: vector cho phần đầy đủ, scalar cho tail

Một lựa chọn khác là chỉ chạy vector ở những vị trí mà toàn bộ lane chắc chắn nằm trong mảng. `VectorSpecies.loopBound(length)` trả về bội số lớn nhất của số lane không vượt quá `length`:

```java
int vectorEnd = SPECIES.loopBound(a.length);
```

Sau đó, vòng vector dừng ở `vectorEnd`, còn vòng vô hướng xử lý phần tử từ `vectorEnd` đến `a.length - 1`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

final class ScalarTailMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        // Chỉ còn tối đa SPECIES.length() - 1 phần tử.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }
}
```

Ở vòng vector, `i` luôn nhỏ hơn `vectorEnd`, và `vectorEnd` là bội số của số lane. Do đó, mọi lần tải và lưu vector đều có đủ lane hợp lệ. Khi vòng vector kết thúc, `i == vectorEnd`; vòng scalar xử lý số phần tử còn lại, nhỏ hơn số lane của species.

Ví dụ với 19 phần tử và species có 8 lane:

| Giai đoạn | Chỉ số | Số phần tử |
|---|---:|---:|
| Vector lần 1 | 0–7 | 8 |
| Vector lần 2 | 8–15 | 8 |
| Scalar tail | 16–18 | 3 |

Nếu mảng có độ dài 16, `loopBound(16)` bằng 16 và vòng scalar không chạy. Nếu mảng chỉ có 5 phần tử, `loopBound(5)` bằng 0; toàn bộ phép tính được xử lý bằng vòng scalar.

## 4. So sánh hai cách

| Tiêu chí | Mask ở mọi vòng | Vector prefix + scalar tail |
|---|---|---|
| Cấu trúc vòng lặp | Một vòng lặp vector | Một vòng vector và một vòng scalar |
| Xử lý tail | Mask tự tắt lane vượt giới hạn | Vòng scalar xử lý phần dư |
| Tải và lưu | Dùng masked load/store ở mọi vòng | Dùng load/store đầy đủ ở vòng vector |
| Độ phức tạp mã | Gọn, dễ mở rộng cho nhiều thao tác | Có thêm điểm kết thúc vector và vòng scalar |
| Hiệu năng | Có thể có chi phí mask ở cả các nhóm đầy đủ | Có thể hiệu quả hơn với mảng lớn vì phần vector không dùng mask |
| Trường hợp phù hợp | Mã đơn giản, tail linh hoạt, thuật toán đã tối ưu tốt với mask | Kernel lớn, thao tác vector đơn giản và muốn giữ vòng vector không mask |

Không có cách nào luôn nhanh hơn. Tài liệu Vector API của JDK 27 lưu ý rằng dùng mask ở mọi vòng có thể không đạt hiệu năng tối ưu với mảng lớn; biến thể `loopBound` kết hợp scalar tail là cách triển khai thay thế. Tuy nhiên, hiệu năng thực tế còn phụ thuộc CPU, JIT, kích thước dữ liệu và loại phép toán.

Hãy benchmark cả hai cách bằng JMH trên JDK, CPU và dữ liệu mục tiêu. Benchmark cần có warm-up, nhiều fork và kích thước mảng đại diện. Không kết luận chỉ từ một lần chạy hoặc một CPU. Với kernel nhỏ, chi phí gọi hàm và điều phối có thể lớn hơn phần tiết kiệm nhờ SIMD.

## 5. Không tự tính biên bằng bit mask

Không nên thay `SPECIES.loopBound(length)` bằng công thức như:

```java
int vectorEnd = length & ~(SPECIES.length() - 1);
```

Công thức trên chỉ đúng khi số lane là lũy thừa của hai. Không nên giả định mọi `VectorSpecies` đều có độ dài như vậy. Species ưu tiên có thể phụ thuộc kiến trúc và shape vector được hỗ trợ. `loopBound()` được thiết kế để tính bội số đúng cho species đang dùng, vì vậy hãy ưu tiên API này thay cho phép bitwise tự viết.

Tương tự, không hard-code `SPECIES_128`, `SPECIES_256` hoặc số lane cụ thể chỉ để tính tail. Dùng `SPECIES_PREFERRED` khi thuật toán không có yêu cầu cố định về shape; nó cho phép JVM chọn species phù hợp với nền tảng.

Việc chọn species phù hợp và xử lý tail đúng chỉ bảo đảm thuật toán có thể chạy an toàn trên độ dài dữ liệu khác nhau. Nó không bảo đảm mọi phép toán sẽ được phát thành lệnh SIMD trên mọi CPU. Nếu runtime không thể biên dịch shape hoặc phép toán tương ứng thành lệnh vector phần cứng, Vector API có triển khai scalar mặc định. Vì vậy, nên kiểm tra hiệu năng trên phần cứng mục tiêu thay vì suy ra tốc độ chỉ từ việc mã sử dụng `FloatVector`.

## 6. Xử lý một đoạn con của mảng

Trong một số thuật toán, chỉ cần xử lý khoảng `[from, to)` thay vì toàn bộ mảng. Khi đó, `loopBound` nhận độ dài đoạn con, còn chỉ số vector vẫn bắt đầu từ `from`:

```java
static void multiplyRange(
        float[] a, float[] b, float[] result, int from, int to) {
    if (from < 0 || to < from
            || to > a.length || to > b.length || to > result.length) {
        throw new IndexOutOfBoundsException("Invalid range");
    }

    int length = to - from;
    int i = from;
    int vectorEnd = from + FloatVector.SPECIES_PREFERRED.loopBound(length);
    int lanes = FloatVector.SPECIES_PREFERRED.length();

    for (; i < vectorEnd; i += lanes) {
        FloatVector va = FloatVector.fromArray(
                FloatVector.SPECIES_PREFERRED, a, i);
        FloatVector vb = FloatVector.fromArray(
                FloatVector.SPECIES_PREFERRED, b, i);
        va.mul(vb).intoArray(result, i);
    }

    for (; i < to; i++) {
        result[i] = a[i] * b[i];
    }
}
```

Trong mã thực tế, nên lưu `FloatVector.SPECIES_PREFERRED` vào một field `static final` rồi dùng cùng species cho `loopBound`, `length`, tải, phép toán và lưu. Đoạn trên nhấn mạnh cách tính biên: `vectorEnd` là `from + loopBound(to - from)`, không phải `loopBound(to)` nếu `from` khác 0.

Với cách dùng mask, bắt đầu `i` từ `from` và tạo mask bằng `SPECIES.indexInRange(i, to)`. Vì `to` là cận trên loại trừ, mask chỉ bật các lane có chỉ số nhỏ hơn `to`.

## 7. Kiểm tra các trường hợp biên

Một triển khai tail nên được kiểm tra với các độ dài đại diện sau:

| Độ dài | Điều cần xác nhận |
|---|---|
| `0` | Không có lần tải/lưu vector nào và không có lỗi |
| `1` | Một lane hợp lệ được xử lý; các lane khác không đọc/ghi ngoài mảng |
| `lanes - 1` | Mảng ngắn hơn một vector vẫn được xử lý đầy đủ |
| `lanes` | Một vector đầy đủ, không có scalar tail |
| `lanes + 1` | Một vector đầy đủ và một phần tử scalar hoặc một mask một lane |
| `2 * lanes` | Hai vector đầy đủ, không có tail |
| `2 * lanes + k` | Nhiều vector đầy đủ và tail có `k` phần tử, với `0 < k < lanes` |

Có thể dùng một chương trình nhỏ để so sánh kết quả hai cách xử lý với cùng phép tính vô hướng tham chiếu:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public final class VectorTailExample {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void checkLengths(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    static void multiplyMasked(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.mul(vb, mask).intoArray(result, i, mask);
        }
    }

    static void multiplyScalarTail(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    private static void verifyLength(int length) {
        float[] a = new float[length];
        float[] b = new float[length];
        float[] masked = new float[length];
        float[] scalarTail = new float[length];
        float[] expected = new float[length];

        for (int i = 0; i < length; i++) {
            a[i] = i + 1.25f;
            b[i] = i + 2.5f;
            expected[i] = a[i] * b[i];
        }

        multiplyMasked(a, b, masked);
        multiplyScalarTail(a, b, scalarTail);

        if (!Arrays.equals(expected, masked)
                || !Arrays.equals(expected, scalarTail)) {
            throw new AssertionError("Mismatch at length " + length);
        }
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        int[] lengths = {
                0,
                1,
                Math.max(0, lanes - 1),
                lanes,
                lanes + 1,
                2 * lanes,
                2 * lanes + 3
        };

        for (int length : lengths) {
            verifyLength(length);
            System.out.printf("length=%d: OK%n", length);
        }
    }
}
```

Chương trình dùng cùng `SPECIES_PREFERRED` cho mọi thao tác và kiểm tra các độ dài từ mảng rỗng đến nhiều vector cộng phần dư. `Arrays.equals` xác nhận hai kết quả vector khớp với phép nhân scalar tham chiếu theo từng phần tử.

## 8. Cấu hình sử dụng trên JDK 27

Vector API vẫn là incubator module trong JDK 27, ở vòng thứ mười hai qua JEP 537. Java 23 trước đó dùng JEP 469 (vòng thứ tám). Đây là lịch sử phát triển của cùng API; không nên lấy trạng thái preview của một bản Java cũ làm cách bật API hiện tại.

Với ứng dụng chạy trên classpath, biên dịch và chạy bằng JDK 27 như sau:

```bash
javac --add-modules jdk.incubator.vector VectorTailExample.java
java --add-modules jdk.incubator.vector VectorTailExample
```

Với ứng dụng modular, khai báo phụ thuộc trong `module-info.java`:

```java
module example.vector {
    requires jdk.incubator.vector;
}
```

Không cần `--enable-preview` cho Vector API. Module incubator có thể phát cảnh báo khi biên dịch hoặc chạy; đó là trạng thái incubator của API.

## 9. Nguyên tắc áp dụng

- Dùng `SPECIES_PREFERRED` khi thuật toán không cần shape vector cố định.
- Dùng `indexInRange` cùng masked load/store nếu muốn một vòng lặp vector xử lý cả nhóm đầy đủ lẫn tail.
- Dùng `loopBound` cùng scalar tail nếu muốn vòng vector chỉ chạy với các nhóm đầy đủ, không mask.
- Không tải hoặc lưu vector đầy đủ khi chưa chứng minh mọi lane nằm trong giới hạn mảng.
- Không tự giả định số lane là lũy thừa của hai; dùng `loopBound` thay cho bit mask tự tính.
- Kiểm tra mảng rỗng, nhỏ hơn một vector, đúng bội số lane và có phần dư.
- Đo hiệu năng trên JDK và CPU mục tiêu trước khi chọn chiến lược cho kernel quan trọng.
- Giữ phiên bản scalar làm kết quả tham chiếu để kiểm tra tính đúng đắn và so sánh hiệu năng.

## Kết luận

Tail xuất hiện khi số phần tử không chia hết cho số lane của vector. Với Vector API hiện hành, có thể dùng `VectorSpecies.indexInRange()` để tạo mask cho các lane hợp lệ, hoặc dùng `VectorSpecies.loopBound()` để xác định phần vector đầy đủ rồi xử lý số phần tử còn lại bằng vòng scalar. Cách dùng mask ngắn gọn và xử lý mọi độ dài trong một vòng lặp; cách scalar tail tránh mask ở các vòng vector đầy đủ và có thể phù hợp hơn với kernel lớn. Cần benchmark thực tế để chọn phương án, đồng thời tuyệt đối không đọc hoặc ghi vượt giới hạn mảng.

## Tài liệu tham khảo

- [Java SE 27 API — package `jdk.incubator.vector`, ví dụ masked tail và scalar tail](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 API — `VectorSpecies.indexInRange()` và `loopBound()`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java SE 27 API — `FloatVector.fromArray()` và `intoArray()` với mask](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
