# Reduction, thứ tự tính toán và sai khác số thực trong Java Vector API

## 1. Mục tiêu và trạng thái công nghệ hiện nay

**Reduction** là phép **gộp nhiều giá trị thành một giá trị**: cộng tổng, nhân tích, tìm min/max, hay kết hợp các bit. Trong chương **Vector API** của học phần `JAVA_VERSION_JAVA24`, chúng ta quan tâm tới reduction **giữa các lane** của một vector SIMD bằng các phương thức như `FloatVector.reduceLanes(...)` và `IntVector.reduceLanes(...)`. Vấn đề kỹ thuật cốt lõi: để tối ưu hiệu năng, phần cứng và JVM có thể **thay đổi thứ tự kết hợp các phép tính**, trong khi phép cộng/nhân số thực dấu phẩy động **không thực sự có tính kết hợp** do làm tròn.

Sau bài này, bạn có thể:

- Phân biệt *lane-wise operation* với *cross-lane reduction* và hiểu `VectorOperators.Associative`.
- Phân tích tại sao `(a + b) + c` có thể khác `a + (b + c)` với `float`/`double`.
- Dùng `reduceLanes(ADD)`, `reduceLanes(MUL)`, `reduceLanes(MIN/MAX)` và reduction có `VectorMask`.
- Xử lý phần tử còn lại khi độ dài mảng không chia hết cho số lane.
- Thiết kế tiêu chí kiểm thử số học, kiểm soát sai số, benchmark và chọn cách tính thích hợp với nghiệp vụ.
- Xác định **đúng tình trạng incubator của Java Vector API** để không coi API thử nghiệm là đã ổn định.

### 1.1. Không nhầm incubator với preview hay API chuẩn

| JDK | JEP | Tình trạng Vector API |
| --- | --- | --- |
| **Java 24** | **JEP 489** | **Vector API — Ninth Incubator** |
| **Java 25** | **JEP 508** | Tenth Incubator |
| **Java 26** | **JEP 529** | Eleventh Incubator |
| **Java 27** | **JEP 537** | **Twelfth Incubator**, vẫn nằm trong module `jdk.incubator.vector` |

Tại **tháng 11/2026**, Vector API **chưa phải API Java SE chuẩn**. Nó vẫn được phát hành để thử nghiệm và lấy phản hồi, nhưng các khái niệm `VectorSpecies`, `VectorMask` và `reduceLanes` còn hiện diện trong JDK 27. Không nên bỏ qua một công nghệ đang hoạt động chỉ vì nó là incubator; đồng thời **không được cam kết source/binary compatibility qua các bản JDK tương lai như một API chuẩn**.

Để biên dịch/chạy Vector API trên các JDK trên, thêm **`--add-modules jdk.incubator.vector`**. Đây là **incubator module**, không phải *preview feature*: **`--enable-preview` không phải cờ cần dùng chỉ để bật Vector API**.

> **Định hướng áp dụng:** Hiểu semantics và cách đo đạc trước; benchmark trên CPU và JDK đích. Nếu sản phẩm yêu cầu tuyệt đối không phụ thuộc incubator, ưu tiên vòng lặp scalar hoặc mã được JIT tự vector hóa, rồi chỉ chuyển sang Vector API khi yêu cầu kỹ thuật và chính sách triển khai cho phép.

## 2. Lane-wise và cross-lane: hai phép tính khác nhau

Một vector `FloatVector` là dãy bất biến có một số lane cố định. Với vector 128-bit chứa `float` 32-bit, có bốn lane:

```text
VectorSpecies<Float> = 128 bit / 32 bit mỗi float = 4 lane

Vector A:       [ 1.0,  2.0,  3.0,  4.0 ]
Vector B:       [10.0, 20.0, 30.0, 40.0 ]

Lane-wise A+B:  [11.0, 22.0, 33.0, 44.0 ]   → vẫn là vector
Reduction ADD:  1.0 + 2.0 + 3.0 + 4.0        → một giá trị scalar
```

Trong API:

```java
// Đoạn biểu thức minh họa; giả định a, b là FloatVector cùng species.
FloatVector sums = a.add(b);                     // lane-wise
float total = a.reduceLanes(VectorOperators.ADD); // cross-lane
```

`add` kết hợp các lane **cùng vị trí** của hai vector, còn `reduceLanes` gộp **các lane khác nhau trong một vector**. Một phép giảm vector không có nghĩa được chạy trên nhiều Java threads; đây là **SIMD trong CPU/JIT**, khác với xử lý đồng thời bằng virtual threads.

### 2.1. Các operator thường dùng

| Operator | Ví dụ | Áp dụng phổ biến | Lưu ý |
| --- | --- | --- | --- |
| `VectorOperators.ADD` | `v.reduceLanes(ADD)` | Tổng | `float`/`double` có thể cho sai khác do thứ tự |
| `VectorOperators.MUL` | `v.reduceLanes(MUL)` | Tích | `float`/`double` có thể cho sai khác do thứ tự |
| `VectorOperators.MIN` | `v.reduceLanes(MIN)` | Tìm nhỏ nhất | Phải xét quy tắc `NaN` và `-0.0` |
| `VectorOperators.MAX` | `v.reduceLanes(MAX)` | Tìm lớn nhất | Phải xét quy tắc `NaN` và `+0.0` |
| `VectorOperators.AND/OR/XOR` | `intVector.reduceLanes(AND)` | Kết hợp bit | Chỉ cho kiểu nguyên thích hợp |
| `VectorOperators.FIRST_NONZERO` | `v.reduceLanes(FIRST_NONZERO)` | Lane đầu tiên có biểu diễn khác zero | **Giữ thứ tự lane**; không thay bằng phép cộng |

Không phải toán tử lane-wise nào cũng là toán tử reduction. Chẳng hạn `SUB` và `DIV` là phép hai ngôi nhưng **không** phải `VectorOperators.Associative` để truyền cho `reduceLanes`. Dùng một toán tử không được hỗ trợ cho kiểu vector có thể ném `UnsupportedOperationException`.

### 2.2. Ví dụ reduction với số nguyên

Tạo `IntegerReduction.java`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

public class IntegerReduction {
    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4};
        IntVector vector = IntVector.fromArray(
            IntVector.SPECIES_128, values, 0
        );

        System.out.println("ADD = " + vector.reduceLanes(VectorOperators.ADD));
        System.out.println("MIN = " + vector.reduceLanes(VectorOperators.MIN));
        System.out.println("MAX = " + vector.reduceLanes(VectorOperators.MAX));
    }
}
```

Với **JDK 24 trở lên có module incubator**, biên dịch và chạy:

```bash
javac --add-modules jdk.incubator.vector IntegerReduction.java
java --add-modules jdk.incubator.vector IntegerReduction
```

Kết quả:

```text
ADD = 10
MIN = 1
MAX = 4
```

Lưu ý: `int` trong Java có **tràn số theo 32-bit**; phép cộng `int` chỉ bảo toàn kết quả theo số học modulo \(2^{32}\), không tự trở thành phép cộng nguyên chính xác không giới hạn. Nếu cần tránh overflow ở tổng lớn, tính bằng kiểu rộng hơn hoặc kiểm tra overflow; đừng coi reduction là giải pháp cho mọi sai số.

## 3. Vì sao reduction số thực có thể khác phép cộng tuần tự?

### 3.1. Tính kết hợp trong toán học không còn đúng tuyệt đối

Trên số thực chính xác, cộng và nhân có tính kết hợp:

\[
(a+b)+c=a+(b+c).
\]

Nhưng `float` và `double` dùng độ chính xác hữu hạn theo IEEE 754. **Mỗi phép toán có thể làm tròn** nên kết quả của các cách đặt ngoặc có thể khác nhau. Những phần tử có độ lớn rất chênh lệch là trường hợp dễ nhìn thấy sự mất mát chữ số có nghĩa.

Xét bốn giá trị `float`:

```text
[1.0e20f, 1.0f, -1.0e20f, 1.0f]
```

Ba cách gộp:

```text
Trái sang phải:
  (((1e20 + 1) + (-1e20)) + 1)  → 1.0f
           ^ 1 bị mất khi cộng với 1e20

Gom hai cặp kề nhau:
  (1e20 + 1) + ((-1e20) + 1)    → 0.0f

Gom hai cặp khác nhau:
  (1e20 + (-1e20)) + (1 + 1)    → 2.0f
```

Đây đều là cách kết hợp phép cộng của **cùng bốn số**, nhưng việc làm tròn tạo ra kết quả khác nhau. Bởi vậy, giả định “đổi thứ tự phép cộng không làm đổi kết quả” là **không an toàn** với số thực dấu phẩy động.

### 3.2. Hợp đồng của `reduceLanes(ADD/MUL)`

Theo Javadoc `VectorOperators` và `FloatVector.reduceLanes`, khi dùng **`ADD` hoặc `MUL` để reduction giữa các lane `float`/`double`**:

1. JVM có quyền chọn thứ tự tổ hợp các lane để sử dụng chỉ thị phần cứng tối ưu.
2. **Thứ tự đó được để ngỏ**; không bắt buộc đi từ lane 0 đến lane cuối.
3. Kết quả chính xác ở mức bit **có thể khác**, ngay cả với cùng giá trị đầu vào, do cách triển khai và tối ưu hóa của nền tảng.
4. Một vòng lặp scalar mặc định từ trái sang phải và một reduction SIMD **không có hợp đồng phải khớp bit-for-bit**.

Điều này **không phải bug chỉ vì hai kết quả khác vài ULP**. Đây là lựa chọn thiết kế được mô tả công khai để JVM có khả năng dùng chỉ thị vector nhanh.

**Điều cũng không được suy ra:** “Vector API luôn cho kết quả khác” hoặc “Vector API luôn nhanh”. Trên một CPU/JVM, cách reduction cụ thể có thể tình cờ cho đúng cùng một số như vòng lặp scalar; trên nền tảng khác hoặc sau warm-up, thứ tự nội bộ có thể khác. Hiệu năng phụ thuộc hỗ trợ SIMD, kích thước dữ liệu, tải/băng thông bộ nhớ và chi phí xử lý.

## 4. Ví dụ chạy được: quan sát sai khác thứ tự cộng

Tạo tệp `FloatOrderDemo.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;

public class FloatOrderDemo {
    public static void main(String[] args) {
        float[] data = {1.0e20f, 1.0f, -1.0e20f, 1.0f};

        float sequential = 0.0f;
        for (float x : data) {
            sequential += x; // Trái sang phải, từng bước làm tròn
        }

        float adjacentPairs =
            (data[0] + data[1]) + (data[2] + data[3]);
        float otherPairs =
            (data[0] + data[2]) + (data[1] + data[3]);

        var species = FloatVector.SPECIES_128; // 4 lane float
        var vector = FloatVector.fromArray(species, data, 0);
        float vectorReduced = vector.reduceLanes(VectorOperators.ADD);

        System.out.println("Tuần tự: " + sequential);
        System.out.println("Cặp kề: " + adjacentPairs);
        System.out.println("Cặp khác: " + otherPairs);
        System.out.println("Vector: " + vectorReduced);
        System.out.println(
            "Vector raw bits: 0x" +
            Integer.toHexString(Float.floatToRawIntBits(vectorReduced))
        );
    }
}
```

Chạy bằng JDK 24–27:

```bash
java --version
javac --add-modules jdk.incubator.vector FloatOrderDemo.java
java --add-modules jdk.incubator.vector FloatOrderDemo
```

**Ba dòng scalar có kết quả xác định** với dữ liệu này:

```text
Tuần tự: 1.0
Cặp kề: 0.0
Cặp khác: 2.0
```

**Không quy định trước dòng `Vector: ...`**: giá trị do `reduceLanes(ADD)` trả về được JVM tính theo một thứ tự kết hợp được phép, không nhất thiết trùng một trong các ví dụ đặt ngoặc minh họa mà bạn dự đoán. Dòng `Vector raw bits` giúp so sánh biểu diễn khi điều tra sai khác; không nên dùng giá trị thập lục phân của một lần chạy làm chuẩn cố định trên mọi CPU/JDK.

> **Lưu ý khi chạy thử:** `FloatVector.SPECIES_128` dùng shape 128-bit nhằm dễ hình dung bốn lane; trên CPU không hỗ trợ hiệu quả shape này, JVM có thể dùng fallback. Điều đó không thay đổi quy tắc về thứ tự reduction. Khi tối ưu ứng dụng thật, `SPECIES_PREFERRED` thích hợp để JDK chọn kích thước vector theo nền tảng.

## 5. Gộp nhiều vector và ảnh hưởng của kích thước lane

Với mảng hàng nghìn phần tử, một reduction thường có **hai tầng gộp**:

1. **Trong từng vector:** `reduceLanes(ADD)` gộp các lane thành một scalar, với thứ tự nội bộ không xác định đối với `float`/`double`.
2. **Giữa các block:** chương trình cộng các scalar vừa thu được vào biến tổng. Việc thay đổi kích thước mỗi block cũng thay đổi các nhóm số được làm tròn cùng nhau.

```text
Mảng: x0 x1 x2 x3 | x4 x5 x6 x7 | x8 x9 ...
       └─ vector A ─┘ └─ vector B ─┘
             ↓               ↓
          reduce A        reduce B
             └───── cộng dồn các kết quả ───→ total
```

Nếu máy có vector 128-bit, mỗi block `float` có thể gồm 4 lane; với `SPECIES_PREFERRED` trên máy khác, vector có thể gồm 8 hoặc 16 lane. **Cùng một dãy đầu vào có thể được nhóm khác nhau**, do đó kết quả số thực có thể khác khi đổi CPU, JVM, cấu hình hoặc phiên bản.

### 5.1. Tổng bằng `SPECIES_PREFERRED`, xử lý phần cuối có mask

Tạo `FloatArrayReduction.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;
import jdk.incubator.vector.VectorMask;

public class FloatArrayReduction {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static float scalarSum(float[] values) {
        float result = 0.0f;
        for (float value : values) {
            result += value;
        }
        return result;
    }

    static float vectorSum(float[] values) {
        int lanes = SPECIES.length();
        int upperBound = SPECIES.loopBound(values.length);
        float result = 0.0f;

        // Các block đầy đủ; không cần mask.
        for (int i = 0; i < upperBound; i += lanes) {
            var v = FloatVector.fromArray(SPECIES, values, i);
            result += v.reduceLanes(VectorOperators.ADD);
        }

        // Phần dư: mask để không đọc quá cuối mảng.
        if (upperBound < values.length) {
            VectorMask<Float> tail =
                SPECIES.indexInRange(upperBound, values.length);
            var v = FloatVector.fromArray(
                SPECIES, values, upperBound, tail
            );
            result += v.reduceLanes(VectorOperators.ADD, tail);
        }
        return result;
    }

    public static void main(String[] args) {
        float[] values = {
            1.0e20f, 1.0f, -1.0e20f, 1.0f,
            1.5f, 2.5f, 3.5f
        };
        System.out.println("Số lane: " + SPECIES.length());
        System.out.println("Scalar sum: " + scalarSum(values));
        System.out.println("Vector sum: " + vectorSum(values));
    }
}
```

Biên dịch/chạy:

```bash
javac --add-modules jdk.incubator.vector FloatArrayReduction.java
java --add-modules jdk.incubator.vector FloatArrayReduction
```

**Không hardcode kết quả vector** cho mảng có mức độ lớn nhỏ chênh lệch cao này. Số lane và cách làm tròn phụ thuộc nền tảng, nên ví dụ cố tình in cả hai tổng để người học đối chiếu. Với mảng rỗng, cả hai hàm trả `0.0f`; với mảng ngắn hơn một vector, nhánh tail vẫn hợp lệ.

### 5.2. Mask có vai trò gì?

- `SPECIES.loopBound(length)` trả chỉ số đầu tiên của phần dư sau những block đầy đủ.
- `SPECIES.indexInRange(offset, length)` cho các lane hợp lệ ở block cuối.
- `FloatVector.fromArray(..., mask)` chỉ tải phần tử có lane được bật; lane tắt được điền giá trị mặc định.
- `reduceLanes(ADD, mask)` **chỉ gộp các lane bật**. Không dựa vào giá trị tình cờ trong lane tắt.

Nếu quên mask khi mảng có độ dài không chia hết cho `SPECIES.length()`, một lần `fromArray` toàn vector ở cuối mảng có thể ném `IndexOutOfBoundsException`. Nếu vô tình mở rộng mảng bằng dữ liệu “rác” thay cho mask, số bị cộng cũng sai dù không ném ngoại lệ.

**Không phải mọi phép reduction có identity bằng 0.** `ADD` dùng +0, `MUL` dùng 1; đối với `MIN/MAX` phải dùng identity phù hợp, nếu không dễ làm sai kết quả âm/dương.

## 6. Masked reduction và giá trị identity

Javadoc `FloatVector.reduceLanes(op, mask)` quy định: nếu **không có lane nào được chọn**, reduction trả về **giá trị đơn vị/identity của toán tử**:

| Toán tử `float` | Giá trị khi không chọn lane nào |
| --- | --- |
| `ADD` | `+0.0f` |
| `MUL` | `1.0f` |
| `MAX` | `Float.NEGATIVE_INFINITY` |
| `MIN` | `Float.POSITIVE_INFINITY` |
| `FIRST_NONZERO` | `+0.0f` |

Tại sao `MAX` không dùng 0? Với mảng `[-8, -4, -2]`, identity `0` sẽ làm kết quả max thành 0, dù mảng **không có số 0**. Identity `-∞` không lấn át giá trị hữu hạn nào. Tương tự, `MIN` dùng `+∞` để không lấn át số dương.

Ví dụ kiểm tra:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorMask;

public class MaskedReduction {
    public static void main(String[] args) {
        var species = FloatVector.SPECIES_128;
        var data = new float[] {-8.0f, -4.0f, -2.0f, 99.0f};
        var v = FloatVector.fromArray(species, data, 0);

        // Chọn ba lane đầu, bỏ lane có 99.
        VectorMask<Float> firstThree = species.indexInRange(0, 3);
        System.out.println(v.reduceLanes(VectorOperators.MAX, firstThree));
        System.out.println(v.reduceLanes(VectorOperators.ADD, firstThree));

        VectorMask<Float> none = species.indexInRange(4, 4);
        System.out.println(v.reduceLanes(VectorOperators.ADD, none));
        System.out.println(v.reduceLanes(VectorOperators.MUL, none));
        System.out.println(v.reduceLanes(VectorOperators.MIN, none));
    }
}
```

Kết quả:

```text
-2.0
-14.0
0.0
1.0
Infinity
```

Điểm quan trọng: **mask của phép load** và **mask của phép reduction** là hai thao tác riêng. Dù masked load đưa `0` vào lane không hợp lệ, khi tính `MUL` hoặc `MIN/MAX` vẫn phải dùng **masked reduction** để loại lane giả khỏi phép gộp.

### 6.1. Signed zero, NaN và infinity

Với số thực, các giá trị đặc biệt làm bài toán phức tạp hơn:

- `+0.0f` và `-0.0f` so sánh bằng nhau với toán tử `==`, nhưng **khác raw bits** và có thể ảnh hưởng phép chia hoặc `MIN/MAX`.
- `Float.NaN` không bằng chính nó theo `==`; test bằng `Float.isNaN`.
- `Float.POSITIVE_INFINITY` và `NEGATIVE_INFINITY` có quy tắc đại số riêng; `+∞ + (-∞)` tạo NaN.
- `MIN`/`MAX` có ngữ nghĩa số thực theo toán tử Java tương ứng, bao gồm cách đối xử với `NaN` và dấu của zero; không tự giả định chúng tương đương so sánh `<`, `>` bỏ qua NaN.
- `FIRST_NONZERO` ưu tiên **lane có chỉ số nhỏ nhất có biểu diễn bits khác zero**. Do đó `-0.0f` có thể được xem là khác `+0.0f` trong reduction này.

Nếu nghiệp vụ có dữ liệu NaN, infinity hoặc signed zero, nên thiết kế test riêng cho chúng. Đừng dùng chỉ một bộ số nguyên nhỏ để kết luận công thức reduction là đúng với mọi dữ liệu.

## 7. Cách xử lý sai khác kết quả phù hợp với yêu cầu nghiệp vụ

### 7.1. Đừng luôn dùng `==` cho kết quả `float`

Nếu mục tiêu là **tổng gần đúng** và chấp nhận sai số, kiểm thử theo ngưỡng đã được xác định từ nghiệp vụ. Ví dụ:

```java
static boolean closeEnough(float expected, float actual) {
    if (Float.isNaN(expected) || Float.isNaN(actual)) {
        return Float.isNaN(expected) && Float.isNaN(actual);
    }
    if (!Float.isFinite(expected) || !Float.isFinite(actual)) {
        return expected == actual;
    }
    float absoluteError = Math.abs(expected - actual);
    float scale = Math.max(Math.abs(expected), Math.abs(actual));
    float absoluteTolerance = 1.0e-4f;
    float relativeTolerance = 1.0e-5f;
    return absoluteError <=
        absoluteTolerance + relativeTolerance * scale;
}
```

**Đây chỉ là mẫu chính sách**, không phải ngưỡng mặc định đúng cho mọi hệ thống. Với dữ liệu dễ gây **catastrophic cancellation**, sai số có thể lớn; so sánh với chính một vòng lặp `float` tuần tự cũng không bảo đảm giá trị “thật” về mặt toán học. Cần định nghĩa độ chính xác chấp nhận được từ yêu cầu và đối chiếu bằng tính toán tham chiếu phù hợp.

Trong một số hệ thống, cần kiểm thử thêm:

- Sai số tuyệt đối: `|actual − reference|`, hữu ích gần zero.
- Sai số tương đối: tỉ lệ so với độ lớn reference, tránh chia khi reference gần zero.
- Khoảng ULP: so sánh độ lệch biểu diễn nếu có yêu cầu số học chuyên sâu.
- `NaN`/infinity: phải có chính sách chấp nhận/từ chối rõ ràng.
- `+0.0`/`-0.0`: kiểm tra raw bits nếu dấu của zero là thuộc tính nghiệp vụ quan trọng.

### 7.2. Muốn kết quả tái lập bit-for-bit?

Nếu cần **đúng cùng bits** với vòng lặp scalar trái-sang-phải trên mọi lần tính, **không dùng `reduceLanes(ADD/MUL)` như một thay thế mà giả định nó sẽ tuân thủ thứ tự đó**. Các lựa chọn:

1. **Giữ vòng lặp scalar theo thứ tự xác định** nếu đó là contract.
2. Nếu vẫn xử lý dữ liệu bằng vector, chỉ vector hóa các phép lane-wise có semantics phù hợp rồi **cộng dồn scalar theo thứ tự yêu cầu**; chi phí lấy lane/đảm bảo thứ tự có thể làm giảm lợi thế SIMD.
3. Với tính toán đòi độ chính xác cao, cân nhắc **tích lũy bằng `double`**, thuật toán bù sai số như **Kahan/Neumaier**, hoặc số học chính xác theo miền dữ liệu. Chúng giúp giảm sai số nhưng **không tự làm mọi phép vector reduction tái lập bit-for-bit**.
4. Quy định chuẩn chuyển đổi và làm tròn ở **điểm cuối** của phép tính, thay vì ngẫu nhiên cộng nhiều kết quả `float` có độ lớn chênh lệch.

Ví dụ tổng tham chiếu bằng accumulator `double`:

```java
static double sumInDouble(float[] values) {
    double sum = 0.0;
    for (float x : values) {
        sum += x;
    }
    return sum;
}
```

Phương pháp này có thể **giữ nhiều chữ số có nghĩa hơn** so với tích lũy bằng `float`, nhưng `double` cũng có giới hạn độ chính xác và phép cộng của nó vẫn không thực sự kết hợp. Nếu mỗi block đã bị làm tròn bởi `FloatVector.reduceLanes(ADD)`, cộng các kết quả block bằng `double` **không phục hồi phần thông tin đã mất trong block**. Đối với sổ sách tiền tệ, lựa chọn có thể là **`BigDecimal` hoặc số nguyên đơn vị nhỏ nhất theo quy định** thay vì `float`.

### 7.3. `strictfp` có sửa được thứ tự không?

Không. Từ Java 17, ngôn ngữ Java đã sử dụng semantics dấu phẩy động nghiêm ngặt, nên `strictfp` không phải công tắc “cố định thứ tự vector reduction”. **Javadoc Vector API vẫn cho phép `ADD`/`MUL` reduction có thứ tự tổ hợp không xác định**, bất kể bạn thêm `strictfp` vào lớp hay phương thức. Nếu yêu cầu bitwise reproducibility, phải chọn thuật toán với contract thích hợp, không dựa vào modifier này.

## 8. Benchmark đúng: tốc độ đi đôi với độ chính xác

Tính nhanh hơn không đồng nghĩa có thể thay thế đúng về mặt nghiệp vụ. Khi benchmark:

1. **Đối chiếu semantics**: scalar và vector có đang cùng kiểu, cùng cách xử lý NaN, overflow, tail mask và thứ tự gộp hay không?
2. **Dùng nhiều bộ dữ liệu**: số nhỏ, số rất lớn, các dấu trái ngược, NaN, ±∞, ±0.0, mảng rỗng, độ dài không chia hết cho `SPECIES.length()`.
3. **Đo trên phần cứng mục tiêu**: `SPECIES_PREFERRED` khác theo CPU, hệ điều hành, JDK và cấu hình VM.
4. **Tránh đo một lần chạy lạnh**: JVM có JIT và nhiều tầng tối ưu. Dùng **JMH** hoặc benchmark tương đương có warm-up, forks, đầu vào thực tế và kiểm soát dead-code elimination.
5. **Ghi cả sai số lẫn hiệu năng**: throughput, latency, biến động, sai số tối đa, RMS hoặc tiêu chí ứng dụng.
6. **Kiểm tra hardware acceleration**: một thao tác vector API không có nghĩa luôn được dịch thành chỉ thị SIMD tối ưu; đôi lúc compiler fallback về scalar.

**Bẫy kiểm thử thường gặp:** dùng `assertEquals(scalarSum, vectorSum)` cho mọi mảng và coi khác biệt float là sai. Hợp đồng của `reduceLanes(ADD)` đã cho phép thay đổi thứ tự gộp. Ngược lại, không được dùng “sai số là bình thường” để bỏ qua lỗi logic: thiếu phần tử, mask sai, mất NaN hoặc cộng trùng block vẫn là bug.

## 9. Những lựa chọn khi triển khai dự án thật

| Nhu cầu | Gợi ý kỹ thuật |
| --- | --- |
| Xử lý tín hiệu, đồ họa, tính toán số cho phép sai số đã định lượng | Cân nhắc Vector API; benchmark và so sánh theo tolerance |
| Tổng/số liệu kế toán, tiền tệ đòi chính xác thập phân | `BigDecimal` hoặc số nguyên đơn vị nhỏ nhất; không mặc định dùng `float` SIMD |
| Kết quả float phải giống phép cộng tuần tự bit-for-bit | Giữ thứ tự cộng được quy định, thường bằng scalar reduction |
| Tổng lớn, cần giảm sai số nhưng không bắt buộc bitwise identity | Xem xét tích lũy rộng hơn, Kahan/Neumaier hoặc pairwise theo một cây được quy định |
| Cần ổn định API/không chấp nhận incubator | Vòng lặp Java chuẩn và để JIT auto-vectorize nếu có thể |
| Thử tối ưu trên JDK 24–27 | Sử dụng `jdk.incubator.vector` cùng `--add-modules`; khóa cấu hình JDK để kiểm thử |

**Đừng nhầm `Vector API` với virtual threads.** Vector API nhắm tới tính toán SIMD *bên trong các core*, không quản lý tác vụ I/O và không cho phép giới hạn đồng thời kiểu `Gatherers.mapConcurrent`. Mỗi công cụ giải quyết một loại nút thắt cổ chai.

## 10. Các câu hỏi luyện tập

1. Với `float[] a = {1.0e20f, 1f, -1.0e20f, 1f}`, tính thủ công tổng theo thứ tự trái sang phải và hai cách ghép cặp ở mục 3. Giải thích từng lần mất độ chính xác.
2. Chạy `FloatOrderDemo` với `SPECIES_128` trên hai JDK/CPU khác nhau. Có được yêu cầu mọi máy in chính xác cùng `vectorReduced` không? Vì sao?
3. Trong `FloatArrayReduction`, thay `SPECIES_PREFERRED` bằng `SPECIES_128`; đo độ dài lane và kiểm tra kết quả. Vì sao cùng input có thể cho tổng khác?
4. Với mask bật các lane `0,1,2` của `[-8,-4,-2,99]`, dự đoán `MAX`, `ADD`; với mask tắt hết, dự đoán identity cho `ADD`, `MUL`, `MIN`.
5. Chỉ ra bug nếu tính `MIN` của mảng số dương nhưng tự chèn các lane tắt bằng `0` rồi reduction không mask.
6. Chọn tiêu chí kiểm thử phù hợp cho: (a) tính tổng điểm ảnh có sai số cho phép; (b) tính số dư ngân hàng; (c) bài toán số học cần kết quả giống hệt loop scalar.
7. Vector API trong Java 27 có phải API đã chuẩn hóa không? Khi biên dịch, có cần `--enable-preview` không? Cờ đúng là gì?
8. Vì sao chuyển accumulator từ `float` lên `double` ở **sau** một reduction float không chắc phục hồi phần sai số đã mất?

**Đáp án gợi ý:** (1) lần lượt có thể minh họa kết quả `1`, `0`, `2` theo các cách ghép đã cho; (4) `MAX=-2`, `ADD=-14`, mask trống lần lượt `+0`, `1`, `+∞`; (5) `0` có thể thành cực tiểu giả; (7) JDK 27 là **twelfth incubator (JEP 537)**, cần `--add-modules jdk.incubator.vector`, không cần preview chỉ vì Vector API.

## 11. Tài liệu chính thức và kiểm chứng phiên bản

- [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489): trạng thái Vector API trong JDK 24.
- [OpenJDK — JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537](https://openjdk.org/jeps/537): các đợt incubator tiếp theo ở JDK 25, 26, 27.
- [Oracle JDK 24 — `VectorOperators`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html): mục **Operations on floating point vectors** nêu rõ thứ tự `ADD/MUL` reduction được để ngỏ.
- [Oracle JDK 24 — `FloatVector.reduceLanes`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#reduceLanes(jdk.incubator.vector.VectorOperators.Associative)): reduction, thứ tự và semantics.
- [Oracle JDK 24 — `FloatVector.reduceLanes(op, mask)`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#reduceLanes(jdk.incubator.vector.VectorOperators.Associative,jdk.incubator.vector.VectorMask)): identity cho mask rỗng và cách chọn lane.
- [Oracle JDK 27 — `VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html): cùng nguyên tắc không cố định thứ tự cho `ADD/MUL` reduction trong JDK mới.
- [Oracle JDK 27 — `FloatVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): đối chiếu `SPECIES_PREFERRED`, `fromArray` và `reduceLanes`.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Vector API tiếp tục ở mức **Twelfth Incubator**.

**Ghi nhớ:** `reduceLanes` là phép **gộp lane**, không phải vòng lặp scalar theo thứ tự cố định. Với `ADD/MUL` trên `float`/`double`, Javadoc **cho phép thứ tự kết hợp không xác định**, nên kết quả có thể khác ở mức bit. **Mask** quyết định lane tham gia; **identity** phụ thuộc toán tử; **tolerance và thuật toán** phải phù hợp nghiệp vụ. Tính đến Java 27, Vector API vẫn là **incubator**, sử dụng bằng `--add-modules jdk.incubator.vector`.
