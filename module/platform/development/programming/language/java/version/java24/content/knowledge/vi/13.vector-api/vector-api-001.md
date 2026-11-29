# JEP 489: Vector API, incubator lần 9 trong Java 24

## 1. JEP 489 giải quyết vấn đề gì?

Khi xử lý các mảng số lớn, một vòng lặp Java thông thường thường tính toán **từng phần tử**:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
```

Trên CPU hiện đại, một lệnh **SIMD (Single Instruction, Multiple Data)** có thể áp dụng cùng một phép toán cho **nhiều phần tử** trong các *lane* của một thanh ghi vector. Trình biên dịch JIT đôi khi tự vector hóa vòng lặp scalar (*auto-vectorization*), nhưng không phải mọi thuật toán hay cấu trúc vòng lặp đều được nhận diện tốt.

**Vector API** cho phép chương trình Java **biểu đạt trực tiếp ý định tính toán theo lane**. Trên kiến trúc và JVM hỗ trợ, JIT có thể biên dịch sang những lệnh SIMD như AVX trên x64 hoặc NEON trên AArch64; nếu không có khả năng tăng tốc phù hợp, API vẫn có cách thực thi tương đương bằng scalar. Mục tiêu là mã số học dễ đọc hơn so với viết native intrinsics và có khả năng chạy trên nhiều nền tảng.

Trong module `JAVA_VERSION_JAVA24`, [JEP 489 – Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) **tiếp tục thử nghiệm Vector API lần thứ chín**. Đây **không phải bản phát hành final** và cũng không phải một API SIMD hoàn toàn mới xuất hiện lần đầu trong Java 24: Vector API bắt đầu incubate từ **JDK 16 (JEP 338)**. JEP 489 chủ yếu duy trì API/implementation để tiếp tục thu nhận phản hồi; không có một thay đổi lớn ở bề mặt API so với lần incubator trước đó.

### Mục tiêu bài học

1. Phân biệt **incubator module**, **preview feature** và **API đã chuẩn hóa**.
2. Hiểu SIMD, lane, `VectorSpecies`, shape, masked operation và fallback scalar.
3. Viết chương trình Java 24 dùng `IntVector`, chạy đúng với `--add-modules jdk.incubator.vector`.
4. Xử lý chiều dài mảng không chia hết số lane bằng **`loopBound` + scalar tail** hoặc **`VectorMask`**.
5. Kiểm thử tính đúng, đánh giá hiệu năng và quản lý rủi ro khi phụ thuộc incubator qua các JDK mới.

## 2. Trạng thái hiện hành: lần thứ 9 không đồng nghĩa đã final

Theo ghi chú cập nhật **29/11/2026**, Vector API vẫn thuộc **`jdk.incubator.vector`**. Các mốc quan trọng:

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| **16** | [JEP 338](https://openjdk.org/jeps/338) | Vector API xuất hiện lần đầu ở dạng **incubator**. |
| **23** | [JEP 469](https://openjdk.org/jeps/469) | **Eighth Incubator** (lần 8), mốc trước Java 24. |
| **24** | **[JEP 489](https://openjdk.org/jeps/489)** | **Ninth Incubator** (lần 9) – chủ đề chính của bài này. |
| **25 LTS** | [JEP 508](https://openjdk.org/jeps/508) | **Tenth Incubator** (lần 10), **chưa final dù là JDK LTS**. |
| **26** | [JEP 529](https://openjdk.org/jeps/529) | **Eleventh Incubator** (lần 11). |
| **27** | [JEP 537](https://openjdk.org/jeps/537) | **Twelfth Incubator** (lần 12); tại thời điểm viết vẫn **không thuộc API Java SE chuẩn**. |

Các vòng incubator về sau chủ yếu duy trì và hoàn thiện cơ chế hiện có, chờ những khả năng liên quan của **Project Valhalla** đạt độ trưởng thành để có thể xem xét chuyển Vector API sang giai đoạn **preview**. Đây là **định hướng của dự án**, không phải một lời hứa rằng API sẽ final trong JDK 28 hoặc bất kỳ phiên bản cụ thể nào.

### 2.1. Incubator khác preview như thế nào?

| Thuộc tính | Vector API: **incubator** | Preview language/API feature | API **final** |
| --- | --- | --- | --- |
| Mục đích | Cung cấp module thử nghiệm trước chuẩn hóa; có thể đổi hoặc loại bỏ | Thu nhận phản hồi cho tính năng đang tiến đến hoàn thiện | API/ngôn ngữ chính thức trong phiên bản đích |
| Cách bật với Vector API | `--add-modules jdk.incubator.vector` để resolve module | Thường dùng `--enable-preview` cho tính năng preview đúng phiên bản JDK | Không cần cờ riêng để bật feature |
| Kỳ vọng tương thích | Không có cam kết ổn định như Java SE API; phải kiểm thử khi nâng JDK | Có thể đổi giữa các vòng preview, thường gắn với JDK đang dùng | Tuân theo chính sách tương thích Java SE |
| Ví dụ cùng Java 24 | **JEP 489 Vector API** | Structured Concurrency trong Java 24 là preview | Stream Gatherers (JEP 485) và Class-File API (JEP 484) đã final |

**Không dùng `--enable-preview` để thay `--add-modules`.** Hai cờ giải quyết hai cơ chế khác nhau. Cũng không thêm dependency Maven từ bên ngoài để “cài” `jdk.incubator.vector`: đây là **module đi kèm JDK phù hợp**, không phải một JAR thư viện thông thường.

### 2.2. Tại sao còn incubator lâu như vậy?

Vector API hiện được tối ưu để JIT có cơ hội biểu diễn vector operations hiệu quả. Tuy nhiên, Vector API có định hướng tận dụng cơ chế biểu diễn giá trị/đối tượng hiệu quả hơn từ Project Valhalla trước khi chuẩn hóa lâu dài. Điều này giúp giải thích chuỗi tái incubate qua nhiều bản JDK: **đừng hiểu mỗi lần đánh số mới là một chức năng mới**, cũng đừng suy rằng “đã incubate chín lần” nghĩa là nó đã là API ổn định.

Nếu sử dụng trong sản phẩm, coi đây là **phụ thuộc có rủi ro nâng cấp**, dù cú pháp hôm nay trông khá hoàn thiện.

## 3. Mô hình SIMD: vector, lane, element type và species

Giả sử mảng có hai dãy:

```text
a = [ 1,  2,  3,  4]
b = [10, 20, 30, 40]
             +
c = [11, 22, 33, 44]
```

Trong phép cộng SIMD, bốn phép cộng độc lập có thể được thể hiện bằng **một phép cộng vector theo lane**, nếu kích thước vector và phần cứng cho phép. Kết quả mỗi lane tương ứng một cặp phần tử.

Các kiểu cơ bản:

| Thành phần | Ý nghĩa |
| --- | --- |
| `Vector<E>` | Kiểu tổng quát cho một chuỗi bất biến các lane; `E` là wrapper type của kiểu nguyên thủy, ví dụ `Integer`. |
| `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector`, `DoubleVector` | Các kiểu vector cho sáu loại số nguyên thủy mà API hỗ trợ. Không có `BooleanVector` hoặc `CharVector` tương ứng. |
| `VectorSpecies<E>` | Mô tả kết hợp **element type + shape** để tạo vector tương thích. |
| `VectorShape` | Tổng kích thước bit của vector, chẳng hạn 128 hoặc 256 bit; phần cứng/JDK có thể hỗ trợ khác nhau. |
| **Lane** | Một phần tử nguyên thủy trong vector. `VectorSpecies.length()` trả số lane. |
| `VectorMask<E>` | Tập các cờ boolean tương ứng từng lane, kiểm soát lane nào được nạp, ghi hoặc xử lý. |
| `VectorShuffle<E>` | Thứ tự/chỉ số ánh xạ lại các lane cho phép hoán vị dữ liệu. |
| `VectorOperators` | Các token như `ADD`, `MUL`, `GT` để chỉ phép toán theo lane. |

Ví dụ, một vector rộng **256 bit** với lane kiểu `int` (**32 bit**) có thể chứa **8 lane**. Nhưng code **không nên hardcode “8 lane”** chỉ vì máy phát triển hôm nay hỗ trợ vector 256 bit.

### 3.1. Vì sao dùng `SPECIES_PREFERRED`?

`IntVector.SPECIES_PREFERRED` chọn species ưu tiên cho kiểu `int` trên runtime hiện tại. Với thao tác đơn giản theo lane, đây thường là lựa chọn hợp lý để mã có thể thích nghi với kiến trúc CPU/JVM khác nhau.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;

int lanes = SPECIES.length();
```

- `SPECIES.length()` là **số phần tử**, không phải tổng số bit.
- `SPECIES.vectorBitSize()` biểu thị số bit của vector species.
- `SPECIES_PREFERRED` **phụ thuộc nền tảng**. Ví dụ chạy trên hai máy có thể in số lane khác nhau nhưng phải cho cùng kết quả tính toán.
- `SPECIES_MAX` hay `S_512_BIT` không tự động tốt hơn `SPECIES_PREFERRED`. Chọn shape vượt khả năng phần cứng có thể khiến JVM dùng fallback scalar hoặc sinh mã kém hiệu quả.
- Không so sánh đối tượng vector bằng `==` để quyết định nội dung số học: nhiều đối tượng của API thuộc loại **value-based**, nên tránh phụ thuộc identity.

### 3.2. SIMD không phải multi-threading

`IntVector.add(...)` có thể thực hiện nhiều phép cộng **trên một thread**, thông qua instruction SIMD. Nó không tự tạo worker threads. Ngược lại, `parallelStream()` hoặc virtual threads giải quyết chuyện **phân phối công việc giữa các thread**; không bảo đảm CPU sinh instruction vector.

Có thể kết hợp chia dữ liệu thành các phần lớn rồi SIMD hóa từng phần, nhưng phải tính chi phí phân vùng, bộ nhớ, thứ tự kết quả và sự cạnh tranh tài nguyên CPU. Với bài toán nhỏ, một vòng lặp scalar có thể nhanh hơn cả hai.

## 4. Chuẩn bị JDK và giải quyết incubator module

Trước khi viết code, xác minh **compiler và runtime thật sự dùng đúng JDK**:

```bash
java -version
javac -version
java --list-modules
java --describe-module jdk.incubator.vector
```

Trong kết quả `--list-modules`, tìm `jdk.incubator.vector@...`; lệnh `--describe-module` cho biết module có sẵn hay không. Trên JDK 24–27 đầy đủ, module này được cung cấp cùng JDK. Một **custom runtime image** được tạo với `jlink` có thể **không chứa module**, do đó không thể giả định mọi ảnh runtime đều có nó.

Đối với chương trình ở **unnamed module/classpath**, cần đưa module incubator vào **root modules cần resolve** ở cả bước compile và run:

```bash
javac --add-modules jdk.incubator.vector VectorAddJep489.java
java --add-modules jdk.incubator.vector VectorAddJep489
```

Bạn có thể thấy thông báo dạng:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

Đây là **cảnh báo có chủ đích**, không phải lỗi biên dịch. Nhưng nó nhắc rằng API vẫn đang thử nghiệm. Không nên tắt cảnh báo bằng những thủ thuật che log rồi trình bày API như đã final.

**Không bật `--enable-preview`** cho ví dụ chỉ dùng Vector API, vì Vector API là **incubator module**, không phải preview feature. Khi một ứng dụng cũng dùng một preview khác, các cờ của tính năng kia là vấn đề độc lập.

## 5. Ví dụ chạy được: cộng hai mảng bằng `IntVector`

Đây là ví dụ trọng tâm của JEP 489. Nó giữ hai implementation: **scalar chuẩn** và **Vector API**, sau đó so sánh kết quả. Độ dài mảng được chọn bằng `SPECIES.length() + 1` để có **một block vector đầy đủ và một phần tử cuối** khi species có nhiều hơn một lane.

Tạo một file duy nhất **`VectorAddJep489.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAddJep489 {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    private static void checkSameLength(int[] a, int[] b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException("arrays must not be null");
        }
        if (a.length != b.length) {
            throw new IllegalArgumentException("array lengths differ");
        }
    }

    public static int[] addScalar(int[] a, int[] b) {
        checkSameLength(a, b);
        int[] result = new int[a.length];
        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    public static int[] addVector(int[] a, int[] b) {
        checkSameLength(a, b);
        int[] result = new int[a.length];
        int i = 0;

        // Chỉ vào vòng lặp vector khi đủ lane.
        int upperBound = SPECIES.loopBound(a.length);
        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);

            IntVector vc = va.add(vb);
            vc.intoArray(result, i);
        }

        // Xử lý phần dư có ít hơn SPECIES.length() phần tử.
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    public static void main(String[] args) {
        int n = SPECIES.length() + 1;
        int[] a = new int[n];
        int[] b = new int[n];

        for (int i = 0; i < n; i++) {
            a[i] = i + 1;
            b[i] = (i + 1) * 10;
        }

        int[] scalar = addScalar(a, b);
        int[] vector = addVector(a, b);

        System.out.println("Preferred lanes = " + SPECIES.length());
        System.out.println("Vector == scalar: "
                + Arrays.equals(scalar, vector));
        System.out.println("First = " + vector[0]);
        System.out.println("Last = " + vector[n - 1]);
    }
}
```

Chạy **bằng JDK 24, 25, 26 hoặc 27** có module `jdk.incubator.vector`:

```bash
javac --add-modules jdk.incubator.vector VectorAddJep489.java
java --add-modules jdk.incubator.vector VectorAddJep489
```

Kết quả có dạng:

```text
Preferred lanes = <số lane của máy đang chạy>
Vector == scalar: true
First = 11
Last = <11 * (Preferred lanes + 1)>
```

Hai vị trí đặt trong dấu góc là **giá trị cần tính khi chạy**, không phải chuỗi literal chương trình sẽ in. Giá trị `Preferred lanes` khác nhau theo runtime/CPU; dòng `Vector == scalar: true` và `First = 11` mới là các kỳ vọng bất biến quan trọng.

**Mã này dùng `int` arithmetic theo quy tắc Java**, kể cả overflow (wrap-around). `IntVector.add` trên các lane `int` giữ ngữ nghĩa cộng số nguyên tương ứng; nếu muốn **báo lỗi khi tràn** theo chính sách tài chính hoặc đo lường, cần thiết kế cách kiểm tra riêng, không mặc định Vector API phát hiện tràn thay cho `Math.addExact`.

### 5.1. Diễn giải từng bước

| Dòng lệnh | Ý nghĩa |
| --- | --- |
| `IntVector.SPECIES_PREFERRED` | Chọn kiểu lane `int` và shape phù hợp runtime. |
| `SPECIES.loopBound(a.length)` | Trả về bội lớn nhất của số lane không vượt `a.length`. |
| `IntVector.fromArray(SPECIES, a, i)` | Nạp `SPECIES.length()` phần tử liên tiếp bắt đầu từ offset `i`. |
| `va.add(vb)` | Cộng hai vector theo lane; kết quả là một vector mới. |
| `vc.intoArray(result, i)` | Ghi các lane vào `result` tại vị trí tương ứng. |
| Vòng lặp `for (; i < a.length; i++)` | Xử lý **phần dư**, tránh truy cập vượt cuối mảng. |

`loopBound` giúp code không phải đoán shape phần cứng. **Không thay `loopBound` bằng phép bit mask giả định một độ dài lane cố định**; API cho phép shape do nền tảng quyết định.

### 5.2. Đừng bỏ qua phần dư

Nếu `a.length` không chia hết `SPECIES.length()` thì lệnh `IntVector.fromArray(SPECIES, a, i)` **không có mask** sẽ yêu cầu đầy đủ số lane hợp lệ. Nạp tại offset nằm quá gần cuối mảng có thể ném `IndexOutOfBoundsException`.

Sai:

```java
// SAI khi số phần tử không chia hết số lane:
for (int i = 0; i < a.length; i += SPECIES.length()) {
    IntVector va = IntVector.fromArray(SPECIES, a, i);
    // ... có thể vượt cuối mảng!
}
```

Đúng: dùng `loopBound + scalar tail` như ví dụ trên, **hoặc** dùng mask như mục tiếp theo.

## 6. Cách thứ hai: xử lý phần dư với `VectorMask`

`VectorMask<Integer>` cho biết những lane nào còn tương ứng với phần tử nằm trong mảng. `SPECIES.indexInRange(i, a.length)` tạo một mask có các lane `true` ở vị trí hợp lệ.

Phương thức thay thế dưới đây có thể thêm vào class `VectorAddJep489`:

```java
import jdk.incubator.vector.VectorMask;

// Thêm trong class VectorAddJep489:
public static int[] addVectorMasked(int[] a, int[] b) {
    checkSameLength(a, b);
    int[] result = new int[a.length];

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Integer> valid = SPECIES.indexInRange(i, a.length);
        IntVector va = IntVector.fromArray(SPECIES, a, i, valid);
        IntVector vb = IntVector.fromArray(SPECIES, b, i, valid);

        // Chỉ các lane hợp lệ mới được ghi xuống mảng kết quả.
        va.add(vb).intoArray(result, i, valid);
    }
    return result;
}
```

**Lưu ý:** Vì đây là đoạn thêm vào file đã có, đặt `import jdk.incubator.vector.VectorMask;` cùng các import **ở đầu file**, không đặt câu lệnh `import` giữa thân class.

Với input có `SPECIES.length() + 1` phần tử, lần nạp cuối chỉ bật mask cho **một lane**; các lane bị tắt được nạp với giá trị mặc định của `int` là 0, và bị bỏ qua khi ghi kết quả. Do đó không có thao tác array load/store vượt phạm vi ở các lane bị tắt.

So sánh hai cách:

| `loopBound + scalar tail` | Mask cho mỗi block |
| --- | --- |
| Dùng vector unmasked cho các block đầy đủ, scalar cho cuối mảng. | Dùng `indexInRange` và masked load/store ở mọi vòng. |
| Thường rõ ràng và có thể thuận lợi khi mảng lớn. | Mã vòng lặp thống nhất, xử lý cả trường hợp mảng ngắn hơn số lane. |
| Có hai đoạn code cần duy trì; phải bảo đảm cùng ngữ nghĩa. | Chi phí tạo/áp dụng mask và codegen phụ thuộc CPU/JVM. |
| Không cố đọc vượt mảng vì vòng vector dừng ở `loopBound`. | Mask đảm bảo không truy cập các lane ngoài phạm vi. |

**Không khẳng định mask lúc nào nhanh hơn hoặc chậm hơn.** Tùy CPU, shape, dữ liệu và JIT, khác biệt có thể thay đổi. Đo trên workload đại diện và **đối chiếu với scalar**.

## 7. Không chỉ cộng: phép toán theo lane, so sánh và blend

Vector API cung cấp nhiều thao tác, chẳng hạn:

| Loại | Ví dụ API | Ý nghĩa |
| --- | --- | --- |
| Số học theo lane | `add`, `sub`, `mul` | Áp dụng cùng phép toán lên các cặp lane. |
| So sánh | `compare(VectorOperators.GT, 0)` | Trả về mask boolean của từng lane. |
| Chọn dữ liệu có điều kiện | `blend(other, mask)` | Chọn lane từ vector thứ hai tại nơi mask là `true`. |
| Tổ hợp theo lane | `lanewise(VectorOperators.ADD, ...)` | Cú pháp biểu đạt toán tử dưới dạng token. |
| Gộp lane thành scalar | `reduceLanes(VectorOperators.ADD)` | Hữu ích cho phép tổng hợp; ngữ nghĩa của reduction cần kiểm thử kỹ. |
| Di chuyển dữ liệu | `rearrange`, `VectorShuffle` | Hoán vị hoặc sắp xếp lại các lane theo ánh xạ. |

Ví dụ xử lý ảnh/số liệu: chỉ giữ phần tử **dương**, thay phần tử âm và 0 bằng 0.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

// Có thể đặt trong class sử dụng SPECIES như ví dụ chính:
static int[] keepPositive(int[] input) {
    int[] output = new int[input.length];

    for (int i = 0; i < input.length; i += SPECIES.length()) {
        VectorMask<Integer> valid = SPECIES.indexInRange(i, input.length);
        IntVector values = IntVector.fromArray(SPECIES, input, i, valid);
        VectorMask<Integer> positive =
                values.compare(VectorOperators.GT, 0);
        IntVector selected =
                IntVector.zero(SPECIES).blend(values, positive);
        selected.intoArray(output, i, valid);
    }
    return output;
}
```

Đây là **đoạn method để tích hợp**, không phải file Java độc lập. `blend` lấy giá trị từ `values` ở lane dương, giữ 0 ở lane còn lại. `valid` là **mask biên mảng**, trong khi `positive` là **mask điều kiện nghiệp vụ**. Hai mask có vai trò khác nhau; không được quên `valid` trong lời gọi `intoArray` ở block cuối.

**Ví dụ kiểm tra:** với input `[-3, 2, 0, 5, -1]`, kết quả phải là `[0, 2, 0, 5, 0]` trên mọi máy.

### 7.1. Những phép toán khó cần thận trọng

- **Floating-point:** `float`/`double` có làm tròn, `NaN`, infinities, `+0.0`/`-0.0`. Một phép reduction hoặc sắp xếp lại thứ tự cộng có thể cho kết quả khác bản scalar do tính **không kết hợp** của số thực.
- **FMA (fused multiply-add):** có thể làm tròn khác cách nhân rồi cộng tách rời; không so sánh kết quả với tolerance tùy tiện khi cần tính đúng bit-for-bit.
- **Chuyển kiểu lane:** một số conversion thay đổi số lane/shape hoặc có mất thông tin. Kiểm tra Javadoc của toán tử và element types đích.
- **Các phép gather/scatter:** truy cập theo index map không giống load/store liên tục. Cần kiểm tra chỉ số, khả năng truy cập bất quy tắc và chi phí bộ nhớ.
- **Mask:** tránh giả định lane tắt được kiểm tra tràn/ngoại lệ hoặc ghi bộ nhớ như lane bật; đọc hợp đồng API cụ thể.

Khi tính toán liên quan tiền tệ hay số lượng yêu cầu không được sai số, hãy xác định rõ phép tính số học, khả năng overflow, chính sách rounding và tiêu chí so sánh trước khi thay bằng vector.

## 8. Ranh giới phần cứng: khả năng tăng tốc không phải lời hứa

Vector API **biểu đạt** phép tính theo lane, còn **tối ưu thành instruction phần cứng** do runtime/JIT quyết định. Những yếu tố ảnh hưởng:

1. **CPU và instruction set:** các kiến trúc có đặc điểm vector khác nhau, ví dụ x64 AVX và AArch64 NEON. Không phải mọi máy có cùng shape hoặc tập instruction.
2. **JVM/JIT:** thuật toán vectorization, warmup, escape analysis, register pressure và các tối ưu hóa khác có thể ảnh hưởng codegen.
3. **Species:** `SPECIES_PREFERRED` thường là điểm bắt đầu hợp lý, nhưng không bảo đảm nhanh nhất trong mọi phép toán.
4. **Bộ nhớ:** với tính toán nhẹ như cộng hai mảng, tốc độ có thể bị giới hạn bởi **memory bandwidth/cache** thay vì số lệnh cộng.
5. **Kích thước dữ liệu:** với input nhỏ, chi phí setup vector hoặc xử lý tail có thể lấn át lợi ích.
6. **Scalar auto-vectorization:** vòng lặp scalar đơn giản đôi khi đã được JIT vector hóa, nên lợi ích khi tự dùng Vector API có thể nhỏ hoặc bằng 0.
7. **Mẫu truy cập:** liên tục và tuần tự thường dễ tối ưu hơn truy cập phân tán theo index map.

Tài liệu `jdk.incubator.vector` mô tả **scalar fallback** cho các phép toán mà JVM không thể biên dịch thành instruction vector phù hợp. Điều đó giúp duy trì **kết quả hợp lệ**, chứ **không đồng nghĩa đảm bảo tăng tốc** hoặc hỗ trợ API nếu module bị thiếu hoàn toàn.

### 8.1. Cách đánh giá hiệu năng đúng

Khuyến nghị dùng **JMH** cho benchmark micro và load test cho ứng dụng thực tế:

- So sánh **cùng thuật toán**, cùng input, cùng phép kiểm tra độ dài, tránh bản scalar có thêm công việc không tồn tại ở bản vector.
- Warm up đủ để JIT biên dịch code; chạy nhiều forks/iterations và báo phân phối kết quả thay vì chỉ một lần `System.nanoTime()`.
- Dùng kích thước mảng khác nhau: `0`, `1`, nhỏ hơn số lane, đúng số lane, số lane + 1, số lớn và rất lớn.
- Đo trên CPU/JDK/JVM mục tiêu; ghi phiên bản JDK, flags, species length, CPU features, GC và cách bố trí dữ liệu.
- Tránh dead-code elimination: tiêu thụ kết quả bằng JMH `Blackhole` hoặc phép kiểm tra hợp lệ có phương pháp; không in ra console trong hot loop.
- Nếu dùng số thực, xác nhận tiêu chí số học trước khi đưa số liệu hiệu năng vào quyết định.
- Nếu ứng dụng đang chạy với `parallel()`/nhiều thread, tách riêng đo SIMD và đo lợi ích từ song song theo thread.

**Mục tiêu thực tế:** kiểm tra xem phiên bản Vector API có nhanh hơn baseline scalar **trên chính workload của sản phẩm** hay không. Không gắn một hệ số tăng tốc cố định như “nhanh hơn 8 lần vì có 8 lane”.

## 9. Tích hợp vào dự án: classpath, named module, build và runtime

### 9.1. Chương trình classpath

Đối với file `VectorAddJep489.java`:

```bash
# Biên dịch (JDK 24+).
javac --add-modules jdk.incubator.vector VectorAddJep489.java

# Chạy class đã biên dịch.
java --add-modules jdk.incubator.vector VectorAddJep489
```

Nếu có thư mục output `out`:

```bash
javac --add-modules jdk.incubator.vector -d out VectorAddJep489.java
java --add-modules jdk.incubator.vector -cp out VectorAddJep489
```

**Nhớ đặt `--add-modules` ở cả compile và run**, kể cả khi source chỉ gọi một method từ Vector API.

### 9.2. Named module với `requires`

Khi ứng dụng dùng JPMS, ví dụ:

```text
src/
  vectordemo/
    module-info.java
    demo/
      VectorMain.java
```

File `src/vectordemo/module-info.java`:

```java
module vectordemo {
    requires jdk.incubator.vector;
}
```

File `src/vectordemo/demo/VectorMain.java`:

```java
package demo;

import jdk.incubator.vector.IntVector;

public class VectorMain {
    public static void main(String[] args) {
        System.out.println("lanes = " + IntVector.SPECIES_PREFERRED.length());
    }
}
```

Biên dịch và chạy:

```bash
javac --module-source-path src -d out -m vectordemo
java --module-path out -m vectordemo/demo.VectorMain
```

`requires jdk.incubator.vector;` trong `module-info.java` biểu diễn **phụ thuộc module tường minh**; khi resolve module `vectordemo`, hệ thống module resolve module được yêu cầu. Vì vậy ví dụ JPMS thường **không cần lặp `--add-modules`**, khác với unnamed module/classpath. Nếu hệ thống build, test runner hoặc launcher tổ chức module theo cách khác, hãy kiểm tra module graph thực tế.

Incubator module **không đồng nghĩa với module trên module path do bạn tải xuống**; nó là một module được JDK cung cấp. Nếu custom runtime image không chứa `jdk.incubator.vector` thì cách khai báo `requires` không thể tạo module đó từ hư không.

### 9.3. Maven, Gradle, CI và môi trường chạy

Với dự án **không dùng `module-info.java`**, cần truyền cờ sang cả công cụ compile và các JVM thực thi tests/chương trình:

| Giai đoạn | Cần bảo đảm |
| --- | --- |
| Java compiler | Cấu hình `javac` với `--add-modules jdk.incubator.vector`. |
| Unit/integration tests | Thêm cùng JVM arg cho Surefire/Failsafe hoặc test task tương ứng. |
| Chạy qua IDE | Thêm VM option trong Run/Debug configuration; kiểm tra IDE dùng cùng JDK với build. |
| Chạy JAR/service/container | JVM khởi chạy phải có `--add-modules jdk.incubator.vector` và module có thật trong runtime. |
| Custom runtime image | Xem danh sách module được đóng gói; đừng loại `jdk.incubator.vector` nếu code cần nó. |
| CI trên nhiều JDK | Build và chạy bộ test phù hợp từng phiên bản. Incubator API có thể thay đổi qua bản JDK. |

Ví dụ **Gradle Kotlin DSL**, chỉ là đoạn cấu hình trong `build.gradle.kts`:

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

Cấu hình toolchain phù hợp với JDK thực thi. Đối với Maven, đặt `--add-modules` ở `maven-compiler-plugin` và `argLine` của các plugin chạy test; đồng thời đưa cờ vào lệnh `java` khi triển khai. Những tham số này **không làm cho incubator module trở thành dependency stable**.

### 9.4. Vì sao không nên kỳ vọng `--release 21`?

Vector API **không phải Java SE API chuẩn trong `java.base`**. Ngay cả khi JDK 24/27 có module, việc chọn `javac --release 21` không tự cung cấp API Vector cho môi trường chạy Java 21. Nếu sản phẩm bắt buộc chạy Java 21, nên chọn thuật toán scalar hoặc một backend khác phù hợp, thay vì cố gắng ép chương trình phụ thuộc `jdk.incubator.vector` thành bytecode Java 21.

Với mã sử dụng module incubator, thực tiễn an toàn là **biên dịch và chạy/kiểm thử với JDK đích cụ thể**; không giả định chỉ nhờ `--release` là có tương thích xuyên các vòng incubator.

## 10. Thiết kế kiến trúc để hạn chế rủi ro incubator

Một thư viện dùng Vector API trong production có thể có lợi ích đáng kể nhưng cũng mang rủi ro đổi API/hành vi khi nâng JDK. Đừng để phần lớn business logic tham chiếu trực tiếp `jdk.incubator.vector`.

**Phân tách giao diện nghiệp vụ và implementation**:

```text
Application / domain logic
          |
          v
NumericKernel (hợp đồng: add(int[], int[]))
          |
          +---- ScalarKernel (không phụ thuộc Vector API)
          |
          +---- VectorKernel (phụ thuộc jdk.incubator.vector)
```

Hợp đồng minh họa:

```java
public interface NumericKernel {
    int[] add(int[] left, int[] right);
}
```

- `ScalarKernel` là fallback độc lập với incubator, có thể kiểm thử trên baseline JDK cũ hơn.
- `VectorKernel` cô lập import `jdk.incubator.vector.*` và flags của module.
- Chọn backend thông qua **build variant/packaging hoặc cơ chế khởi tạo có kiểm soát**. Nếu muốn ứng dụng hoạt động khi runtime **không có** module, cần **tách việc load/link backend vector** để không vô tình nạp class tham chiếu incubator khi chọn scalar.
- Khởi động có thể kiểm tra `ModuleLayer.boot().findModule("jdk.incubator.vector")` để phát hiện module đã được resolve, nhưng **chỉ kiểm tra không đủ để tự resolve module**. Với unnamed module, vẫn cần `--add-modules` khi launcher bắt đầu.
- Thường nên dùng một giao diện stable trong module/package của ứng dụng; không đưa `IntVector`/`VectorSpecies` vào public API yêu cầu hỗ trợ lâu dài nếu không chấp nhận rủi ro incubator.

### 10.1. Rủi ro tính đúng riêng của thuật toán số

Một backend vector cần đối chiếu với backend scalar theo **hợp đồng đầu ra**:

- Mảng `null`, mảng rỗng, chiều dài lệch và các độ dài sát ranh giới species.
- `int` overflow, chỉ số offset, mask bị tắt và exception đúng trường hợp.
- `float`/`double`: `NaN`, infinities, signed zero, subnormal values, phép reduction; phân biệt exact-bit contract và tolerance contract.
- Dữ liệu phát sinh nhiều kiểu nguồn: input được tạo từ file, buffer, `MemorySegment` hoặc API bên ngoài.
- CPU khác nhau, VM flags khác nhau; trường hợp runtime không sinh mã SIMD tối ưu vẫn phải cho **kết quả đúng**.

Cân nhắc `Math.addExact`/`BigInteger` khi hợp đồng yêu cầu **phát hiện tràn** thay vì wrap-around; đừng đánh đồng kết quả số học vector với phép toán số học có kiểm soát overflow.

## 11. Lỗi thường gặp

| Thông báo/triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `package jdk.incubator.vector is not visible` | Module có trên JDK nhưng **chưa được resolve** cho compilation hiện tại. | Với classpath thêm `--add-modules jdk.incubator.vector`; với named module khai báo `requires`. |
| `module jdk.incubator.vector not found` | JDK không phù hợp hoặc custom runtime thiếu module. | Kiểm tra `java -version`, `java --list-modules`, toolchain/container image. |
| `NoClassDefFoundError`/`ClassNotFoundException` liên quan vector | Runtime thiếu module, chưa bật hoặc classpath/module graph khác build. | Kiểm tra launcher và JVM arg thực tế; isolate fallback nếu môi trường không có module. |
| `WARNING: Using incubator modules` | Incubator đang được nạp theo thiết kế. | Cảnh báo thông tin; vẫn cần xét rủi ro tương thích và test. |
| `IndexOutOfBoundsException` ở cuối mảng | Nạp/ghi đủ lane khi dữ liệu còn lại ngắn hơn `SPECIES.length()`. | Dùng `loopBound + scalar tail` hoặc `VectorMask` cho load/store. |
| `IllegalArgumentException` do vector khác species | Trộn shape hoặc element type không tương thích. | Dùng cùng `VectorSpecies` hoặc chuyển đổi có chủ đích. |
| Kết quả đúng trên máy A nhưng sai trên B | Hardcode lane count, bỏ tail hoặc giả định dữ liệu/mask. | Chọn `SPECIES_PREFERRED`, kiểm thử các chiều dài và shape khác nhau. |
| Vector chậm hơn scalar | JIT đã auto-vectorize scalar, dữ liệu nhỏ, memory-bound, shape không hỗ trợ, overhead mask. | Benchmark JMH, xem codegen và profiling theo CPU/JDK đích. |
| `--enable-preview` không sửa lỗi module | Nhầm **preview** với **incubator**. | Dùng `--add-modules` (hoặc JPMS `requires`) đúng chỗ. |
| `UnsupportedClassVersionError` | Class biên dịch bằng JDK mới hơn runtime. | Đồng bộ JDK và bytecode target; không đoán khả năng hỗ trợ incubator từ số phiên bản bytecode. |
| Ứng dụng ngừng chạy sau nâng JDK | Incubator API, toolchain/flags hoặc cấu trúc runtime thay đổi. | Pin phiên bản, build lại, chạy regression và kiểm tra JEP/Javadoc bản đích. |

## 12. Bộ kiểm thử và bài tập áp dụng

### Checklist tối thiểu

Đối với `addVector` và `addVectorMasked`, tạo test so sánh với `addScalar` trên những chiều dài:

| Kích thước | Vì sao cần test |
| --- | --- |
| `0` | Không có vòng lặp; kết quả là mảng rỗng. |
| `1` | Dữ liệu ngắn hơn vector. |
| `SPECIES.length() - 1` | Ranh giới ngay trước một block đầy đủ. |
| `SPECIES.length()` | Đúng một block, không có tail. |
| `SPECIES.length() + 1` | Block đầy đủ cộng một phần tử dư. |
| `2 * SPECIES.length() + 1` | Nhiều block cùng tail một phần tử. |
| Một mảng lớn ngẫu nhiên | Tìm lỗi chỉ xuất hiện khi lặp nhiều block; đồng thời làm baseline cho benchmark. |

Ngoài kiểm tra chiều dài, hãy thử:

1. Các phần tử `Integer.MIN_VALUE` và `Integer.MAX_VALUE` để xác nhận `int` wrap-around giống bản scalar.
2. Mảng đầu vào có `null` hoặc khác chiều dài để bảo đảm exception theo hợp đồng được định nghĩa.
3. Giá trị âm, 0, dương với `keepPositive`, kể cả khi dữ liệu cuối mảng nằm trong masked tail.
4. Test trên ít nhất hai môi trường có `SPECIES.length()` khác nhau nếu CI/hạ tầng cho phép.
5. So sánh codegen/hiệu năng với các kích thước mảng khác nhau. Không coi số lane cao hơn là bằng chứng đương nhiên của lợi ích thực tế.
6. Kiểm tra lệnh compile/run trong CI và runtime image, không chỉ môi trường IDE.

### Bài tập thực hành

1. Thay `add` thành `mul` trong ví dụ vector, viết đối chiếu scalar rồi đo chiều dài `0`, `1`, `SPECIES.length() + 2`.
2. Viết `subtractVector(int[] a, int[] b)` và `subtractScalar`, đảm bảo hai cách xử lý tail cho kết quả giống nhau.
3. Thử `FloatVector` với dữ liệu số thực có `NaN`, vô cực và signed zero. Chọn tiêu chí so sánh rõ ràng trước khi benchmark.
4. Viết phép biến đổi `max(value, 0)` bằng `VectorMask` và `blend`, thử mảng âm/dương xen kẽ.
5. Cố tình hardcode 8 lane, sau đó giải thích vì sao nó có thể sai trên phần cứng khác; sửa bằng `SPECIES.length()`.
6. Biên dịch/chạy cùng ví dụ trên **JDK 24 và JDK 27**; lưu lại cảnh báo incubator, số lane, kết quả regression. Không dùng kết quả của máy này để khẳng định tốc độ trên máy khác.
7. Thiết kế interface `NumericKernel` với hai implementation: scalar và vector. Mô tả cách build/deploy khi runtime không cung cấp `jdk.incubator.vector`.
8. Lập một kế hoạch đo JMH và load test: metric cần thu, biến cần cố định, tiêu chí công nhận vector backend nhanh hơn.

## 13. Tài liệu đối chiếu hiện hành

- [OpenJDK JEP 489 — Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): bối cảnh Vector API trên **JDK 24**.
- [Oracle JDK 24 — Vector API module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/module-summary.html): mục đích và trạng thái **incubating** của module.
- [Oracle JDK 24 — Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): ví dụ vectorization với `SPECIES_PREFERRED`, `indexInRange` và `loopBound`, lưu ý hiệu năng và fallback.
- [Oracle JDK 24 — `IntVector`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html): các thao tác `fromArray`, `add`, `intoArray` và hỗ trợ mask.
- [Oracle JDK 24 — `VectorSpecies`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): shape, length, `loopBound` và `indexInRange`.
- [Oracle JDK 24 — `VectorMask`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): masked operations, sự tương thích với species.
- [OpenJDK JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): trạng thái trên **JDK 25 LTS**.
- [OpenJDK JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): trạng thái trên **JDK 26**.
- [OpenJDK JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) và [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): xác nhận Vector API vẫn **incubator lần 12** trên JDK 27.
- [Oracle JDK 27 — Vector API package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): cách dùng còn áp dụng hiện nay, các lưu ý về SIMD và fallback.
- [OpenJDK JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): ý nghĩa và vòng đời của module incubator.
- [Oracle JDK 24 — `javac`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): cách thêm root module khi biên dịch.

**Ghi nhớ:** **JEP 489 = Vector API incubator lần 9 trên Java 24**, không phải API Java SE final. Vector API biểu đạt phép toán **SIMD theo lane**, dùng `VectorSpecies` để chọn shape, `IntVector`/`FloatVector` để tính toán và `loopBound` hoặc `VectorMask` để xử lý phần tử cuối. Với code classpath, cần `--add-modules jdk.incubator.vector` khi **biên dịch và chạy**; **`--enable-preview` không thay thế cờ này**. Đến **JDK 27, Vector API vẫn incubator lần 12 (JEP 537)**. Khi ứng dụng cần tương thích bền vững, hãy **giữ một scalar baseline**, cô lập backend incubator, xác minh kết quả trên nhiều CPU/JDK và chỉ tối ưu sau khi benchmark thực tế.
