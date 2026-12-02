# Mask, vòng lặp phần đuôi và xử lý chiều dài không chia hết

## 1. Vì sao cần mask trong Vector API?

Khi xử lý dữ liệu số theo từng phần tử, vòng lặp scalar có thể truy cập chính xác từng vị trí trong mảng:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
```

**Vector API** của Java cho phép biểu diễn phép cộng theo nhóm phần tử bằng SIMD (*Single Instruction, Multiple Data*). Một `FloatVector` chứa nhiều **lane** `float`, ví dụ 4, 8 hoặc 16 lane tùy `VectorSpecies` và khả năng của CPU/JVM. Nhưng độ dài mảng thường **không chia hết cho số lane**: mảng có 10 phần tử và vector 4 lane sẽ có 2 vector đầy đủ và **2 phần tử dư**.

Nếu cố nạp đủ 4 lane tại vị trí cuối `i = 8` mà không giới hạn, code sẽ đọc vượt mảng. **`VectorMask<Float>`** biểu diễn các lane **được phép tham gia** một thao tác. Nó cho phép nạp/ghi đúng phần còn lại mà không dùng chỉ số nằm ngoài phạm vi.

Chủ đề **Vector API** trong module **`JAVA_VERSION_JAVA24`** tập trung vào ba cách xử lý phần đuôi (*tail*):

1. Dùng **mask ở mọi vòng** với `VectorSpecies.indexInRange(...)`.
2. Dùng `VectorSpecies.loopBound(...)` để xử lý các vector đầy đủ, sau đó **vòng scalar** cho phần dư.
3. Dùng `loopBound(...)` cho thân chính và **một vector có mask** cho phần dư.

Khi hiểu ba mẫu này, bạn có thể chọn cách đúng và đo hiệu năng trên CPU thực tế mà không giả định chiều dài vector cố định.

### Trạng thái tính năng hiện nay: incubator, không phải preview

Đến **tháng 11/2026**, Vector API **vẫn là incubating API**, chưa trở thành API chuẩn:

| JDK | Đề xuất | Trạng thái |
| --- | --- | --- |
| **Java 24** | JEP 489 | **Ninth Incubator** |
| **Java 25** | JEP 508 | **Tenth Incubator** |
| **Java 26** | JEP 529 | **Eleventh Incubator** |
| **Java 27** | JEP 537 | **Twelfth Incubator** |

Tên module là **`jdk.incubator.vector`**, các lớp nằm trong package **`jdk.incubator.vector`**. Để biên dịch và chạy, phải thêm **`--add-modules jdk.incubator.vector`**. **Không dùng `--enable-preview` chỉ để truy cập Vector API**: preview feature và incubator module là hai cơ chế triển khai khác nhau.

> Các ví dụ trong bài dựa trên **JDK 24** và API `FloatVector`/`VectorSpecies`/`VectorMask` vẫn còn tồn tại trên Java 25–27. Vì incubator có thể thay đổi hoặc biến mất ở bản JDK tương lai, không coi chương trình phụ thuộc API này là một giao diện đã được Java SE bảo đảm ổn định. Java 24 là bản non-LTS cũ; trong ứng dụng mới cần duy trì lâu dài, chọn JDK còn được hỗ trợ và kiểm thử riêng tính tương thích của incubator. Các API chuẩn khác của Java 24 như Stream Gatherers hay Class-File API có trạng thái khác.

## 2. Các khái niệm cần nắm

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
int lanes = SPECIES.length();
```

Đoạn trên minh họa việc khai báo `SPECIES` làm **field của class**. Các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `FloatVector` | Một vector chứa nhiều phần tử `float`; có các phép `add`, `sub`, `mul`, `compare`, `reduceLanes` và nạp/ghi mảng. |
| `VectorSpecies<Float>` | Mô tả kiểu phần tử và shape; `length()` trả **số lane**, không phải byte. |
| `FloatVector.SPECIES_PREFERRED` | Chọn shape phù hợp với khả năng nền tảng hiện tại; **không bảo đảm cùng số lane trên mọi máy**. |
| `VectorMask<Float>` | Chuỗi các cờ boolean tương ứng với từng lane; `true` là lane được chọn, `false` là lane bị loại. |
| `SPECIES.indexInRange(i, n)` | Tạo mask đúng với các chỉ số `i + laneIndex` nằm trong đoạn `[0, n)`. |
| `SPECIES.loopBound(n)` | Trả **bội số lớn nhất của `lanes` không vượt quá `n`**, dùng làm điểm kết thúc thân vòng vector đầy đủ. |

Ví dụ, nếu máy có `lanes = 4` và `n = 10`:

```text
Chỉ số mảng:        0  1  2  3  4  5  6  7  8  9
Lượt vector:       [0  1  2  3] [4  5  6  7] [8  9  ?  ?]
offset (i):         0             4             8
indexInRange:      T  T  T  T     T  T  T  T     T  T  F  F

lanes = 4, n = 10
loopBound(10) = 8
tail length = n - loopBound(n) = 2
```

Đoạn `[0, n)` có **cận trên loại trừ**: chỉ các vị trí 0 đến `n - 1` hợp lệ. Tại lượt cuối, các lane `8` và `9` được bật; hai lane vượt khỏi mảng bị tắt.

### Công thức kiểm soát phần đuôi

Gọi `n >= 0` là số phần tử, `L = SPECIES.length() >= 1`:

- `bound = SPECIES.loopBound(n)`.
- `bound = floor(n / L) * L`.
- Số vector **đầy đủ** là `floor(n / L)`.
- Số phần tử **phần đuôi** là `r = n - bound`, với `0 <= r < L`.
- Nếu `r = 0`, **không có phần đuôi**, kể cả khi `n = 0`.
- Nếu `0 < n < L`, thân vector đầy đủ không chạy; chỉ xử lý đuôi.

**Không hard-code `L = 4` hoặc `L = 8`** chỉ vì máy đang dùng SIMD 128/256 bit. Với `float` 32 bit, một species 128 bit có 4 lane, nhưng `SPECIES_PREFERRED` có thể chọn shape khác tùy CPU và VM.

## 3. `VectorMask` hoạt động như thế nào?

Một `VectorMask<Float>` có cùng số lane và species tương thích với `FloatVector` sử dụng nó:

```java
VectorMask<Float> mask = SPECIES.indexInRange(offset, limit);
```

Với từng lane thứ `j`, mask bật khi và chỉ khi `0 <= offset + j < limit`. Ví dụ giả sử `lanes = 4` và `offset = 8`, `limit = 10` thì mask logic là **`[true, true, false, false]`**.

Bạn có thể kiểm tra:

```java
int validLanes = mask.trueCount();
boolean someValid = mask.anyTrue();
boolean allValid = mask.allTrue();
```

**Các ý nghĩa cần phân biệt:**

- **Masked load**: `FloatVector.fromArray(SPECIES, array, i, mask)` chỉ đọc vị trí có lane `true`; lane `false` được nạp giá trị mặc định **`+0.0f`**. Kiểm tra ranh giới mảng chỉ áp dụng cho lane được bật.
- **Masked store**: `vector.intoArray(array, i, mask)` chỉ ghi lane `true`; lane `false` **không làm thay đổi** phần tử đích và không đòi vị trí vượt mảng phải tồn tại.
- **Masked arithmetic**: ví dụ `a.add(b, mask)` chỉ cộng trên lane `true`, còn lane `false` **giữ giá trị từ vector `a`**, không phải tự biến thành 0.
- **Masked reduction**: `vector.reduceLanes(VectorOperators.MIN, mask)` chỉ lấy các lane được chọn; điều này quan trọng vì giá trị 0 từ masked load có thể làm sai phép `MIN`/`MAX`.

**Không nhầm mask với `boolean[]` bình thường:** mask là đối tượng chuyên dụng cho các phép SIMD và có ràng buộc species. Không dùng một `VectorMask<Integer>` để nạp `FloatVector` khi các species không tương thích.

### Vì sao cần mask cả lúc đọc và lúc ghi?

Giả sử `n = 10, L = 4, i = 8`:

```java
var mask = SPECIES.indexInRange(i, n);

var va = FloatVector.fromArray(SPECIES, a, i, mask);
var vb = FloatVector.fromArray(SPECIES, b, i, mask);
var vc = va.add(vb);

vc.intoArray(result, i, mask);
```

Masked load tránh đọc `a[10]`/`a[11]`, còn masked store tránh ghi `result[10]`/`result[11]`. Nếu bỏ mask ở **bất kỳ phía** khi đến đuôi, code có thể ném `IndexOutOfBoundsException`. Với phép cộng thuần túy, `vc` ở các lane không hoạt động có giá trị không liên quan đến kết quả: không nên quan sát chúng như dữ liệu nghiệp vụ.

## 4. Cách A – Dùng mask ở **mọi** lượt vector

Đây là cách ngắn và dễ chứng minh tính đúng đắn. Với mảng có kích thước bằng nhau:

```java
static float[] addAllMasked(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];

    for (int i = 0; i < n; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, n);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.add(vb).intoArray(result, i, mask);
    }
    return result;
}
```

Trong mỗi vòng, `indexInRange` tạo mask tương ứng với vị trí `i`. Ở mọi lượt đầy đủ, mask có `allTrue() == true`; lượt cuối (nếu thiếu) có một số lane false. Kết quả:

```text
a      = [1, 2, 3, 4, 5]
b      = [9, 8, 7, 6, 5]
result = [10, 10, 10, 10, 10]
```

**Ưu điểm:** ít nhánh, xử lý được mảng rỗng, mảng ngắn và mảng dài bằng một cấu trúc thống nhất. **Đổi lại:** phải tạo/áp dụng mask ở tất cả lượt, kể cả những lượt vector đầy đủ; hiệu năng còn phụ thuộc JIT và CPU. Không mặc định rằng overhead này luôn lớn, vì JIT có thể tối ưu hóa.

## 5. Cách B – `loopBound` và vòng phần đuôi **scalar**

Cách này ưu tiên nạp và ghi vector **không mask** ở phần lớn dữ liệu, rồi xử lý phần đuôi bằng vòng scalar:

```java
static float[] addScalarTail(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];
    int i = 0;
    int bound = SPECIES.loopBound(n);

    for (; i < bound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        va.add(vb).intoArray(result, i);
    }

    // Chạy tối đa SPECIES.length() - 1 lần.
    for (; i < n; i++) {
        result[i] = a[i] + b[i];
    }
    return result;
}
```

Với `n = 10, L = 4`, `bound = 8`:

```text
Vector 1: i=0 → xử lý 0..3
Vector 2: i=4 → xử lý 4..7
Scalar:   i=8,9 → xử lý 8..9
```

**Vì sao không vượt mảng?** Trong vòng vector, `i < bound` nên cả dải `i .. i+L-1` đều có chỉ số hợp lệ. Sau đó `i` bằng `bound`, và vòng scalar tự dừng ở `i == n`.

Đặc biệt:

- `n = 0` → cả hai vòng không chạy, trả mảng rỗng.
- `n < L` → phần vector không chạy, toàn bộ `n` phần tử do scalar xử lý.
- `n` chia hết cho `L` → vòng scalar không chạy.

Đây là mẫu dễ benchmark với dữ liệu dài. **Không** tự tính bound bằng `n & ~(L - 1)`: phép toán bit đó chỉ tương đương khi `L` là lũy thừa của hai, trong khi Vector API cho phép một số dạng species mà giả định đó không đúng. Dùng **`SPECIES.loopBound(n)`** theo hợp đồng API.

## 6. Cách C – `loopBound` và một vector đuôi có mask

Nếu muốn giữ phần dư trong mô hình vector thay vì quay về scalar, hãy xử lý các vector đầy đủ trước, sau đó **chỉ thêm một vòng tail có mask**:

```java
static float[] addMaskedTail(float[] a, float[] b) {
    requireSameLength(a, b);
    int n = a.length;
    float[] result = new float[n];
    int i = 0;
    int bound = SPECIES.loopBound(n);

    for (; i < bound; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        va.add(vb).intoArray(result, i);
    }

    if (i < n) { // chỉ có đuôi khi n không chia hết L
        VectorMask<Float> mask = SPECIES.indexInRange(i, n);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.add(vb).intoArray(result, i, mask);
    }
    return result;
}
```

Không dùng `if (i <= n)`: khi `i == n` thì không còn dữ liệu, việc load vector đuôi rỗng là không cần thiết. Với `i < n`, mask có ít nhất một lane true; số lane true bằng `n - i`.

**So sánh 3 cách:**

| Tiêu chí | Mask tất cả lượt | Vector + scalar tail | Vector + masked tail |
| --- | --- | --- | --- |
| Thân vòng đầy đủ | Có mask | Không mask | Không mask |
| Cách xử lý đuôi | Mask ở lượt cuối | Từng phần tử scalar | Một vector có mask |
| Mảng rỗng | Không chạy | Không chạy | Không chạy |
| Mảng ngắn hơn `L` | Một lượt vector masked | Toàn scalar | Một lượt vector masked |
| Khả năng code dễ đọc | Rất gọn | Rất rõ cấu trúc | Cân bằng thân vector/đuôi |
| Nhanh nhất? | **Phụ thuộc máy/JIT** | **Phụ thuộc máy/JIT** | **Phụ thuộc máy/JIT** |

Đừng đoán “một vector đuôi luôn nhanh hơn vài phép cộng scalar”: chi phí tạo mask, tối ưu hóa JIT và bản chất phép toán quyết định kết quả.

## 7. Chương trình Java 24 hoàn chỉnh: đối chiếu ba cách với scalar

Tạo tệp **`VectorTailDemo.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorTailDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private static void requireSameLength(float[] a, float[] b) {
        if (a == null || b == null || a.length != b.length) {
            throw new IllegalArgumentException(
                    "Hai mảng phải khác null và cùng chiều dài");
        }
    }

    private static float[] addScalar(float[] a, float[] b) {
        requireSameLength(a, b);
        float[] result = new float[a.length];
        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    private static float[] addAllMasked(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        for (int i = 0; i < n; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, n);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.add(vb).intoArray(result, i, mask);
        }
        return result;
    }

    private static float[] addScalarTail(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(result, i);
        }
        for (; i < n; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    private static float[] addMaskedTail(float[] a, float[] b) {
        requireSameLength(a, b);
        int n = a.length;
        float[] result = new float[n];
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(result, i);
        }
        if (i < n) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, n);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
            va.add(vb).intoArray(result, i, mask);
        }
        return result;
    }

    private static void checkLength(int n) {
        float[] a = new float[n];
        float[] b = new float[n];
        for (int i = 0; i < n; i++) {
            a[i] = i + 0.25f;
            b[i] = 2.0f * i - 0.5f;
        }

        float[] expected = addScalar(a, b);
        float[] masked = addAllMasked(a, b);
        float[] scalarTail = addScalarTail(a, b);
        float[] maskedTail = addMaskedTail(a, b);

        if (!Arrays.equals(expected, masked)
                || !Arrays.equals(expected, scalarTail)
                || !Arrays.equals(expected, maskedTail)) {
            throw new AssertionError("Sai kết quả tại n=" + n);
        }
        System.out.printf("n=%-4d tail=%-3d OK%n",
                n, n - SPECIES.loopBound(n));
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        System.out.println("JDK=" + Runtime.version());
        System.out.println("Species=" + SPECIES);
        System.out.println("Lanes=" + lanes);

        int[] lengths = {
                0, 1, Math.max(0, lanes - 1),
                lanes, lanes + 1, 2 * lanes + 3
        };
        for (int n : lengths) {
            checkLength(n);
        }
    }
}
```

### Biên dịch và chạy bằng JDK 24

```bash
java -version
javac -version
javac --add-modules jdk.incubator.vector VectorTailDemo.java
java --add-modules jdk.incubator.vector VectorTailDemo
```

**Phải chọn đúng JDK 24 ở cả compiler và runtime** nếu đang học Java 24. Các lệnh trên có thể in dòng `warning: using incubating module(s): jdk.incubator.vector`: đây là **cảnh báo hợp lệ**, không phải lỗi compile hay dấu hiệu cần bật preview.

Đầu ra có dạng:

```text
JDK=24...
Species=Species[float, ...]
Lanes=<số lane tùy máy>
n=0    tail=0   OK
n=1    tail=... OK
...
```

Số lane và giá trị `tail` tương ứng tùy hardware/JVM, vì vậy bài kiểm tra **không hard-code expected lane count**. Điều kiện để thông qua là **mọi dòng đều báo `OK`**, tức là ba phiên bản vector cho kết quả giống scalar.

**Vì sao dùng `Arrays.equals(...)` ở đây?** Các giá trị thử là những số hữu hạn, phép cộng cùng thứ tự từng phần tử, và không có thay đổi thứ tự giảm/chia tổng; phép so sánh trực tiếp phù hợp. Với phép giảm tổng, `fma` hay thuật toán dùng độ chính xác khác, cân nhắc **sai số số thực, `NaN`, `-0.0f` và thứ tự phép toán**; không mặc định mọi vector computation phải cho cùng bit kết quả.

### Chạy với Java 25/26/27

Trên các JDK có module Vector API tương ứng, dùng cùng lựa chọn module:

```bash
javac --add-modules jdk.incubator.vector VectorTailDemo.java
java --add-modules jdk.incubator.vector VectorTailDemo
```

Điểm quan trọng là **biên dịch lại và kiểm thử trên từng JDK đích**. Incubator không có cam kết tương thích API và binary như một API Java SE đã chính thức. Khi chạy Java 24 `.class` với JDK khác, không mặc định Java mới luôn chấp nhận mọi chi tiết incubator; pin version/toolchain trong build và CI.

## 8. Mở rộng: kết hợp mask hợp lệ và điều kiện nghiệp vụ

Mask không chỉ để tránh vượt mảng. Ví dụ, chỉ ghi **các phần tử dương** vào một mảng đầu ra ban đầu toàn `-1.0f`:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

static float[] keepPositive(float[] source) {
    VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
    float[] target = new float[source.length];
    Arrays.fill(target, -1.0f);

    for (int i = 0; i < source.length; i += species.length()) {
        VectorMask<Float> inRange =
                species.indexInRange(i, source.length);
        FloatVector values =
                FloatVector.fromArray(species, source, i, inRange);

        VectorMask<Float> positive =
                values.compare(VectorOperators.GT, 0.0f);
        VectorMask<Float> selected = inRange.and(positive);

        values.intoArray(target, i, selected);
    }
    return target;
}
```

Đây là **đoạn hàm minh họa**, đặt bên trong class có các import tương ứng. Với `source = [1f, -2f, 3f, 0f, 5f]`, đầu ra:

```text
[1.0, -1.0, 3.0, -1.0, 5.0]
```

**Cách hoạt động:**

1. `inRange` chọn các lane thực sự thuộc mảng.
2. `positive` chọn các lane có giá trị lớn hơn 0.
3. `inRange.and(positive)` chỉ chọn những lane **vừa hợp lệ vừa đúng điều kiện nghiệp vụ**.
4. `intoArray(..., selected)` **bỏ qua** các lane false, do đó những phần tử target ở vị trí không được chọn **giữ giá trị cũ** là `-1.0f`.

Nếu chỉ áp dụng `positive` mà bỏ kiểm soát `inRange`, hành vi ở đuôi phụ thuộc việc những lane từ masked load được lấp giá trị nào và điều kiện nào sẽ chọn chúng. Tốt nhất luôn **kết hợp điều kiện nghiệp vụ với mask ranh giới** để tránh lỗi khó phát hiện khi đổi thuật toán từ `GT` sang `GE` hoặc thay giá trị mặc định.

### Lưu ý khi dùng masked reduction

Nếu cần giá trị nhỏ nhất, **không** nạp phần đuôi bằng mask rồi gọi `reduceLanes(MIN)` trên **tất cả** lane: các lane không hợp lệ từ masked load có giá trị `+0.0f`, có thể làm sai min của dãy toàn giá trị dương.

```java
VectorMask<Float> mask = SPECIES.indexInRange(i, n);
FloatVector chunk = FloatVector.fromArray(SPECIES, source, i, mask);
float minOfValidLanes =
        chunk.reduceLanes(VectorOperators.MIN, mask);
```

Với `MIN`, phép reduce có mask chỉ xét các lane được chọn; khi không lane nào được chọn, API có **giá trị đơn vị** tương ứng (`Float.POSITIVE_INFINITY` cho `MIN`). Đối với mảng rỗng, ứng dụng cần có chính sách riêng (ném ngoại lệ hoặc biểu diễn kết quả vắng mặt), không nên coi giá trị đơn vị này luôn là giá trị nghiệp vụ hợp lệ.

## 9. Các lỗi dễ mắc ở phần đuôi

| Hiện tượng | Vì sao xảy ra | Cách sửa |
| --- | --- | --- |
| `IndexOutOfBoundsException` ở lượt cuối | Nạp/ghi nguyên vector khi `n - i < SPECIES.length()` | Dùng `indexInRange` cho cả masked load/store, hoặc xử lý đuôi scalar. |
| Sai một vài phần tử cuối nhưng không ném lỗi | Vòng lặp dừng ở `loopBound` rồi bỏ quên phần đuôi | Thêm vòng scalar `i < n` hoặc một lượt masked tail. |
| Cùng mã chạy đúng trên máy này, sai trên máy khác | Giả định cố định `SPECIES_PREFERRED.length()` | Tính `lanes` và `loopBound` khi chạy, test nhiều kích thước. |
| Kết quả rỗng bị bỏ sót | Không test `n = 0` | Thêm test mảng rỗng; không gọi vector load tại offset 0 khi không có lane hợp lệ. |
| Sai `MIN`/`MAX` ở lượt cuối | Dùng masked load tạo các lane 0 nhưng reduce không dùng mask | Gọi `reduceLanes(op, mask)` đúng loại operation. |
| Giá trị ở target bị thay đổi ngoài vùng chọn | Store không mask hoặc dùng mask khác khi load/store | Dùng cùng mask hợp lệ, kết hợp với mask nghiệp vụ bằng `and`. |
| `ClassNotFoundException`/`package jdk.incubator.vector not visible` | Chưa thêm incubator module, toolchain sai | Dùng `--add-modules jdk.incubator.vector` khi compile **và** run; cấu hình tương ứng trong IDE/build. |
| Có warning về incubator | Đó là cảnh báo từ hệ thống module | Ghi nhận rủi ro tương thích, **không** bật `--enable-preview` để “chữa” warning. |
| Dùng vòng kiểu `i <= n` rồi load không mask | Thực hiện lượt thừa ở cuối/đọc vượt mảng | Dùng `i < n`; với masked tail chỉ chạy khi `i < n`. |
| Kết quả trên CPU không nhanh hơn scalar | Mảng ngắn, vector width nhỏ, overhead, JIT tối ưu vòng scalar, memory bandwidth | Benchmark đúng cách; không bảo đảm SIMD luôn nhanh. |

**Lỗi phân tích đặc biệt:** Nếu hai đầu vào khác chiều dài mà dùng mask của `a.length` cho cả hai, mã vẫn có thể đọc vượt `b`. Các ví dụ trên chủ động xác minh **`a.length == b.length`** trước khi cấp mảng và bắt đầu tính.

## 10. Kiểm thử, hiệu năng và độ tin cậy

### 10.1. Ma trận kiểm thử tối thiểu

Không chỉ thử `n = L` hoặc `n = 2L`, vì cả hai **không có phần đuôi**. Nên kiểm thử:

| Độ dài | Kiểm tra điều gì? |
| --- | --- |
| `0` | Không có lượt vector/đuôi; trả mảng rỗng. |
| `1` | Một phần tử, thường nhỏ hơn chiều dài vector. |
| `L - 1` | Phần đuôi gần đầy vector; với `L = 1` thì là mảng rỗng. |
| `L` | Đúng một vector đầy đủ, không có tail. |
| `L + 1` | Một vector đầy đủ và **một** lane phần đuôi. |
| `2L + 3` | Nhiều lượt vector và có phần đuôi khi `L > 3`; trong trường hợp `L <= 3` có thể là bội số, nên vẫn cần thêm test linh hoạt. |
| `2L - 1` | Một lượt vector đầy đủ và gần một vector đuôi. |
| `1000L + 1` | Dữ liệu dài, kiểm thử vòng lặp, không chỉ trường hợp mảng nhỏ. |

Với các phép toán phức tạp hơn cộng, thêm đầu vào `NaN`, `+∞`, `-∞`, số âm, `-0.0f`, số rất lớn/nhỏ và giá trị biên của miền nghiệp vụ. Chỉ so sánh bit-exact khi phép toán và thuật toán bảo đảm; reduction dấu phẩy động có thể khác thứ tự cộng so với scalar.

### 10.2. Đo hiệu năng đúng cách

Hãy dùng **JMH** hoặc một harness benchmark chuyên dụng thay vì đo một lượt bằng `System.nanoTime()` rồi kết luận:

- Warm-up đủ để JIT biên dịch phương thức nóng.
- Đo đủ kích thước mảng: rất nhỏ, quanh `L`, vài nghìn và hàng triệu phần tử.
- Chạy trên ít nhất hai phần cứng/vector width khác nhau nếu sản phẩm phải đa nền tảng.
- Không cho phép compiler/JIT loại bỏ phép tính vì kết quả không được dùng; JMH có `Blackhole` và phương pháp kiểm soát tối ưu hóa.
- So sánh **scalar baseline** với cả ba chiến lược vector, chạy nhiều vòng, kiểm tra GC, CPU usage và memory bandwidth.
- Xác nhận ngữ nghĩa và kết quả trước khi đo; mã sai nhưng nhanh không có giá trị.

**Không dùng `SPECIES_512` trên mọi máy với kỳ vọng luôn tối ưu.** `SPECIES_PREFERRED` hỗ trợ code thích nghi với nền tảng; điều đó không khẳng định mọi CPU luôn dùng đúng vector instruction bạn tưởng. JIT có thể tự vector hóa vòng scalar, hoặc workload bị giới hạn bởi truy cập bộ nhớ.

### 10.3. Chính sách sử dụng trong production

Vì `jdk.incubator.vector` **vẫn incubator trong Java 27**, code business-critical không nên buộc vào module này nếu chưa đánh giá rủi ro. Nên:

1. Cô lập Vector API ở một lớp/hàm triển khai có **giao diện riêng** của ứng dụng, để có thể thay thế.
2. Duy trì một **phương án scalar** đã được test làm tham chiếu hoặc fallback.
3. Cố định phiên bản JDK và tùy chọn module trong CI/CD; không mặc định class chạy được khi nâng JDK.
4. Kiểm thử trên CPU, JVM, bộ dữ liệu và hệ điều hành đích.
5. Chỉ duy trì code vector phức tạp khi benchmark cho thấy lợi ích thực tế và độ đúng đắn đã được xác minh.

## 11. Bài tập tự kiểm chứng

1. **Vẽ mask:** Nếu `L = 8` và `n = 19`, hãy viết ba mask cho `i = 0, 8, 16`. Đáp án: `TTTTTTTT`, `TTTTTTTT`, `TTTFFFFF`; `loopBound(19) = 16`.
2. **Đuôi trống:** Với `n = 3L`, `addMaskedTail` có chạy đoạn `if (i < n)` không? **Không**, vì `i == n` sau vòng vector đầy đủ.
3. **Chỉ scalar:** Với `0 < n < L`, `addScalarTail` chạy bao nhiêu vòng vector? **Không vòng nào**; phần dư được xử lý scalar.
4. **Lỗi store:** Nếu đã dùng masked load nhưng gọi `intoArray(result, i)` không mask ở lượt cuối, điều gì xảy ra? Có thể **IndexOutOfBoundsException** vì store đòi đủ `L` vị trí.
5. **Masked MIN:** Vì sao `reduceLanes(MIN)` trên vector đã masked load có thể sai? Do các lane vô hiệu được điền `+0.0f`. Cần `reduceLanes(MIN, mask)`.
6. **Hai input khác chiều dài:** Vì sao không thể dùng `indexInRange(i, a.length)` để đảm bảo đọc `b` an toàn nếu `b.length < a.length`? Vì mask chỉ mô tả giới hạn của `a`. Phải kiểm tra chiều dài/thiết kế chính sách xử lý riêng.
7. **Version:** Java 24 cần flag nào để dùng Vector API? **`--add-modules jdk.incubator.vector`**; đó là incubator module, **không cần `--enable-preview`**.

## Tài liệu chính thức và đang áp dụng

- [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): trạng thái Vector API trong Java 24.
- [Oracle Java SE 24 — `jdk.incubator.vector` package](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): ví dụ chính thức với `indexInRange` và `loopBound`, cả vòng masked và scalar tail.
- [Oracle Java SE 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `length()`, `loopBound(...)`, `indexInRange(...)` và các quy tắc đối với shape.
- [Oracle Java SE 24 — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): `trueCount`, `anyTrue`, `allTrue`, `and` và quy tắc chọn lane.
- [Oracle Java SE 24 — `FloatVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): nạp/ghi có mask, phép số học và reduction trên lane.
- [Oracle Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): xác nhận incubator lần thứ 9.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), [Oracle Java 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html), [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): JEP 508/529/537, Vector API vẫn ở trạng thái incubator đến Java 27.
