# Bài toán SIMD và quan hệ với phép tính vô hướng

Khi một chương trình thực hiện cùng một phép toán trên nhiều phần tử độc lập, CPU có thể xử lý nhiều giá trị trong một lệnh vector thay vì thực hiện từng phép toán vô hướng (*scalar*) riêng lẻ. Cách xử lý này gọi là **SIMD** (*Single Instruction, Multiple Data*). Java Vector API cho phép biểu diễn rõ các phép tính theo từng lane để JIT compiler có thể chuyển chúng thành lệnh SIMD phù hợp với CPU.

Ví dụ điển hình là cộng hai mảng số nguyên: với mỗi chỉ số `i`, kết quả là `c[i] = a[i] + b[i]`. Cách scalar xử lý từng phần tử; cách vector xử lý một nhóm phần tử trong mỗi vòng lặp. Hai cách biểu diễn cùng một phép toán, nhưng khác nhau ở mức độ song song dữ liệu mà chương trình thể hiện với runtime.

## 1. Trạng thái Vector API hiện hành

Vector API được phát triển theo quy trình incubator từ JDK 16. Đây là API thử nghiệm có module riêng, chưa phải API Java SE ổn định:

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| JDK 16 | JEP 338 | Incubator lần đầu |
| JDK 17 | JEP 414 | Incubator lần hai |
| JDK 18 | JEP 417 | Incubator lần ba |
| JDK 19 | JEP 426 | Incubator lần thứ tư |
| JDK 20 | JEP 438 | Incubator lần thứ năm |
| JDK 21 | JEP 448 | Incubator lần thứ sáu |
| JDK 22 | JEP 460 | Incubator lần thứ bảy |
| JDK 23 | JEP 469 | Incubator lần thứ tám |
| JDK 24 | JEP 489 | Incubator lần thứ chín |
| JDK 25 | JEP 508 | Incubator lần thứ mười |
| JDK 26 | JEP 529 | Incubator lần thứ mười một |
| **JDK 27** | **JEP 537** | **Incubator lần thứ mười hai; bản GA mới nhất** |
| JDK 28 | JEP 548 | Đề xuất incubator lần thứ mười ba; chưa phải API ổn định |

Ở JDK 27, API nằm trong module `jdk.incubator.vector`. Đây là **incubating API**, không phải preview feature. Khi dùng classpath, cần thêm module bằng `--add-modules jdk.incubator.vector` ở cả bước biên dịch và chạy. Không dùng `--enable-preview` cho Vector API.

JEP 548 đang được đề xuất cho JDK 28 và bổ sung hỗ trợ vector `Float16` với lane IEEE 754 `binary16`. Đây vẫn là hướng phát triển incubator; JDK 28 chưa phải bản GA tại thời điểm biên soạn. Không giả định API của đề xuất này đã có trong JDK 27 hoặc đã trở thành API ổn định.

Vector API tiếp tục ở giai đoạn incubator trong khi chờ các khả năng cần thiết của Project Valhalla. Khi những khả năng đó có mặt ở dạng preview, nhóm phát triển dự kiến điều chỉnh API và triển khai để chuyển Vector API từ incubator sang preview. Vì vậy, cần cô lập việc sử dụng module này trong phần triển khai nội bộ nếu ứng dụng có hợp đồng API dài hạn.

## 2. Scalar và SIMD giải quyết cùng một bài toán như thế nào?

Giả sử hai mảng `a` và `b` có cùng số phần tử. Ta muốn cộng từng cặp phần tử và ghi vào mảng `result`.

### Cách vô hướng

```java
static void addScalar(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}
```

Mỗi vòng lặp xử lý một cặp số nguyên. Về mặt logic, chương trình thực hiện `N` phép cộng cho `N` phần tử.

### Cách vector hóa bằng SIMD

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

static void addVector(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int upperBound = SPECIES.loopBound(a.length);
    int i = 0;

    // Xử lý nhiều phần tử trong mỗi vòng lặp vector.
    for (; i < upperBound; i += SPECIES.length()) {
        IntVector va = IntVector.fromArray(SPECIES, a, i);
        IntVector vb = IntVector.fromArray(SPECIES, b, i);
        IntVector sum = va.add(vb);
        sum.intoArray(result, i);
    }

    // Xử lý phần tử còn dư chưa đủ một vector.
    for (; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}
```

Với một species có `L` lane, mỗi vòng lặp vector xử lý `L` cặp phần tử. Nếu phần cứng và JIT hỗ trợ shape đã chọn, phép cộng trên các lane có thể được thực hiện bằng một hoặc một số ít lệnh SIMD. Vòng lặp cuối xử lý phần tử còn dư khi độ dài mảng không chia hết cho `L`.

Hai phương thức có cùng kết quả đối với phép cộng `int`: phép cộng số nguyên trong Java giữ ngữ nghĩa tràn số giống nhau ở từng lane. Ví dụ này giúp tách biệt ý nghĩa thuật toán với cách thực thi: thuật toán vẫn là cộng từng cặp phần tử, còn Vector API diễn đạt nhiều phép cộng độc lập trong một vector.

## 3. SIMD không đồng nghĩa với đa luồng

SIMD và xử lý đa luồng đều khai thác song song, nhưng hoạt động ở hai cấp khác nhau:

| Tiêu chí | SIMD | Đa luồng |
| --- | --- | --- |
| Đơn vị song song | Nhiều lane dữ liệu trong một vector | Nhiều luồng thực thi |
| Cách thực hiện | Một lệnh áp dụng cùng phép toán lên nhiều giá trị | Các thread chạy những luồng điều khiển riêng |
| Mục tiêu | Tăng lượng dữ liệu xử lý trong mỗi lệnh | Chạy nhiều tác vụ đồng thời, có thể trên nhiều core |
| Chi phí chính | Load/store vector, mask, shuffle, chuyển đổi lane | Tạo/lập lịch thread, đồng bộ và trao đổi dữ liệu |
| Ví dụ | Cộng 8 hoặc 16 số nguyên trong một nhóm vector tùy species | Chia mảng thành các đoạn để nhiều worker xử lý |

Một vòng lặp Vector API không tự tạo thêm thread. Nó vẫn chạy trong thread hiện tại, nhưng mỗi lệnh vector có thể tác động lên nhiều lane. Có thể kết hợp SIMD với đa luồng bằng cách chia dữ liệu thành các khối lớn cho nhiều worker, rồi dùng vector operation bên trong từng worker. Chỉ nên kết hợp khi benchmark cho thấy lợi ích, vì cả hai cách đều có thể bị giới hạn bởi băng thông bộ nhớ.

## 4. Lane, Vector và VectorSpecies

Một `Vector<E>` là một dãy có kích thước cố định gồm nhiều **lane**. Mỗi lane giữ một giá trị primitive cùng kiểu, chẳng hạn `int`, `long`, `float` hoặc `double`. Các phép toán phổ biến như `add`, `mul` và `compare` thường hoạt động theo từng lane:

```text
Vector A:  [a0] [a1] [a2] [a3] ...
Vector B:  [b0] [b1] [b2] [b3] ...
              +    +    +    +
Vector C:  [a0+b0] [a1+b1] [a2+b2] [a3+b3] ...
```

`VectorSpecies<E>` mô tả tổ hợp element type và vector shape. Nó cho biết:

- Kiểu phần tử của lane.
- Số lane trong vector qua `length()`.
- Kích thước vector qua `vectorBitSize()` hoặc `vectorByteSize()`.
- Shape mà các vector cùng species sử dụng.
- Các tiện ích tạo mask và tính giới hạn vòng lặp như `indexInRange()` và `loopBound()`.

Ví dụ, vector `int` có shape 256 bit chứa 8 lane vì mỗi `int` có 32 bit. Vector 512 bit chứa 16 lane. Đây chỉ là ví dụ minh họa; số lane thực tế phụ thuộc species được chọn và phần cứng/runtime.

Nên dùng species ưu tiên của nền tảng:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> INT_SPECIES = IntVector.SPECIES_PREFERRED;
static final VectorSpecies<Float> FLOAT_SPECIES = FloatVector.SPECIES_PREFERRED;
```

Không nên mặc định mọi CPU đều hỗ trợ shape 256 hoặc 512 bit. Nếu chọn shape không được phần cứng hỗ trợ, JIT có thể dùng triển khai scalar mặc định thay vì lệnh SIMD. `SPECIES_PREFERRED` giúp mã tự thích nghi với shape phù hợp mà runtime công bố.

## 5. Quan hệ giữa scalar loop và auto-vectorization của JIT

Một vòng lặp scalar không nhất thiết luôn được thực thi thành một phép tính cho mỗi phần tử. HotSpot JIT có thể nhận diện một số vòng lặp đơn giản và tự vector hóa chúng (*auto-vectorization* hoặc SuperWord optimization) khi chứng minh được các lần lặp độc lập và dạng mã phù hợp.

Do đó, khi so sánh hiệu năng cần phân biệt ba trường hợp:

1. **Scalar source:** mã Java viết theo từng phần tử. JIT có thể giữ nguyên dạng scalar hoặc tự vector hóa.
2. **Scalar source được JIT vector hóa:** vẫn dùng mã nguồn scalar, nhưng mã máy sau tối ưu có thể chứa lệnh SIMD.
3. **Vector API:** mã nguồn biểu diễn tường minh các phép toán theo lane; JIT ánh xạ các operation sang lệnh vector nếu runtime và phần cứng hỗ trợ.

Vector API không phải lúc nào cũng nhanh hơn một vòng lặp scalar đã được JIT tối ưu. Lợi ích của API là cho phép lập trình viên diễn đạt rõ tính độc lập của dữ liệu, dùng các phép vector hóa mà compiler có thể khó suy ra từ code scalar, và kiểm soát shape, mask, shuffle hoặc reduction.

## 6. Khi nào SIMD có lợi?

SIMD phù hợp nhất với workload có các đặc điểm:

- Cùng một phép toán được áp dụng cho nhiều phần tử primitive.
- Các phần tử tương đối độc lập, không cần kết quả phần tử trước để tính phần tử sau.
- Dữ liệu nằm trong mảng hoặc vùng nhớ liên tục, thuận tiện load/store theo vector.
- Có đủ lượng dữ liệu để bù chi phí chuẩn bị vector, vòng lặp và xử lý phần dư.
- CPU có tập lệnh vector phù hợp với shape và operation được sử dụng.

Các bài toán thường phù hợp gồm xử lý ảnh, âm thanh, tín hiệu, tính toán ma trận, mô phỏng số, xử lý cột dữ liệu và một số bước tiền xử lý trong machine learning.

### Những trường hợp SIMD có thể không đem lại lợi ích

- Mảng quá nhỏ: chi phí gọi phương thức, load/store và xử lý phần dư có thể lớn hơn phần thời gian tiết kiệm được.
- Phép tính phụ thuộc tuần tự: ví dụ `x[i]` phụ thuộc trực tiếp vào `x[i-1]`, khiến các lane không độc lập.
- Nhánh rẽ phức tạp và khác nhau nhiều giữa các phần tử: mask có thể giảm số lane thực sự làm việc.
- Workload bị giới hạn bởi băng thông bộ nhớ: tăng số phép tính trong mỗi lệnh không làm dữ liệu đến nhanh hơn.
- Có nhiều thao tác shuffle, gather, scatter hoặc chuyển đổi shape: di chuyển dữ liệu có thể tốn kém hơn phép toán số học.
- CPU không có SIMD chuyên dụng hoặc JIT không ánh xạ được operation: API vẫn chạy đúng bằng scalar implementation nhưng không có lợi thế hiệu năng đặc biệt.
- Dùng các phép toán transcendental như `SIN` hoặc `LOG`: JDK 27 chưa có triển khai lệnh vector tối ưu cho một số phép toán này.

## 7. Xử lý phần dư: `loopBound()` và `VectorMask`

Vector có số lane cố định. Nếu mảng có 19 phần tử và species có 8 lane, hai vòng lặp vector xử lý 16 phần tử; 3 phần tử còn lại phải được xử lý riêng hoặc dùng mask.

`VectorSpecies.loopBound(length)` trả về giới hạn lớn nhất không vượt quá `length` và chia hết cho số lane. Cách này tránh giả định số lane luôn là lũy thừa của hai:

```java
int upperBound = SPECIES.loopBound(length);
for (int i = 0; i < upperBound; i += SPECIES.length()) {
    // Load và xử lý một vector đầy đủ.
}
```

Khi muốn xử lý phần cuối bằng mask, có thể dùng `indexInRange()`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

// Trong một class có SPECIES = IntVector.SPECIES_PREFERRED,
// values, result và threshold đã được khai báo.
for (int i = 0; i < length; i += SPECIES.length()) {
    VectorMask<Integer> mask = SPECIES.indexInRange(i, length);
    IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
    IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);
    va.add(vb, mask).intoArray(result, i, mask);
}
```

Mask chỉ cho các lane hợp lệ tham gia phép toán và load/store. Các lane bị mask loại bỏ sẽ không truy cập vị trí ngoài mảng. Cách dùng mask gọn cho tail hoặc dữ liệu có điều kiện, nhưng nếu dùng mask ở mọi vòng lặp, hiệu năng có thể thấp hơn vòng lặp vector đầy đủ kết hợp scalar tail. Javadoc khuyến nghị đo hiệu năng thay vì mặc định một cách viết luôn tối ưu.

## 8. Điều kiện và mask thay cho nhánh scalar

Trong scalar code, điều kiện thường được viết bằng `if` cho từng phần tử:

```java
for (int i = 0; i < values.length; i++) {
    if (values[i] > threshold) {
        result[i] = values[i];
    } else {
        result[i] = 0;
    }
}
```

Với Vector API, có thể so sánh cả vector để tạo `VectorMask`, sau đó dùng `blend` chọn giá trị theo từng lane:

```java
IntVector value = IntVector.fromArray(SPECIES, values, i);
VectorMask<Integer> above = value.compare(VectorOperators.GT, threshold);
IntVector selected = value.blend(0, above.not());
selected.intoArray(result, i);
```

Mask cho phép biểu diễn hiệu ứng điều kiện mà vẫn giữ các phép toán theo lane. Tuy nhiên, khi các lane có nhánh xử lý quá khác nhau, số lane bị loại bỏ có thể lớn và lợi ích SIMD giảm.

## 9. Reduction và khác biệt số học dấu phẩy động

Một phép toán lane-wise tạo ra vector mới; một số bài toán cần gom các lane thành một scalar, ví dụ tính tổng hoặc giá trị lớn nhất. Vector API cung cấp các phương thức như `reduceLanes(VectorOperators.ADD)`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;

// vector là một IntVector đã được nạp dữ liệu.
int total = vector.reduceLanes(VectorOperators.ADD);
```

Với phép cộng số nguyên, phép cộng từng lane có cùng quy tắc tràn số của Java. Với `float` và `double`, thứ tự cộng có thể ảnh hưởng kết quả vì phép cộng dấu phẩy động không có tính kết hợp tuyệt đối do làm tròn. Reduction được phép cộng theo thứ tự khác với vòng lặp scalar tuần tự; kết quả có thể chênh lệch vài bit hoặc vài đơn vị sai số cuối.

Nếu ứng dụng yêu cầu kết quả dấu phẩy động có thể tái lập bit-for-bit, hãy xác định thứ tự cộng và thuật toán reduction rõ ràng. Không thay thế một phép cộng scalar tuần tự bằng reduction vector rồi giả định kết quả luôn giống hệt.

## 10. Khả năng phần cứng và scalar fallback

Vector API được thiết kế để hỗ trợ nhiều kiến trúc SIMD. Trong JDK 27, tài liệu triển khai nêu các nền tảng được tối ưu tốt gồm Intel x64 có AVX2 đến AVX-512 và ARM AArch64 có NEON. API vẫn hoạt động đúng trên nền tảng không có phần cứng SIMD chuyên dụng, nhưng không nhất thiết đem lại lợi ích hiệu năng.

Nếu shape của vector không được nền tảng hỗ trợ, JIT có thể dùng scalar implementation mặc định. Điều này giúp mã giữ được tính đúng và tính di động, nhưng không bảo đảm mã máy sẽ có lệnh SIMD. Với các operation mà JDK chưa có triển khai vector tối ưu, như một số phép toán transcendental, không nên kỳ vọng tăng tốc chỉ vì đã dùng `Vector`.

Hãy coi vector width và tập lệnh CPU là chi tiết runtime. Dùng `SPECIES_PREFERRED`, kiểm tra kết quả trên các máy mục tiêu và không hard-code giả định rằng một vector luôn có cùng số lane trên mọi máy.

## 11. Cấu hình sử dụng Vector API trên JDK 27

Vector API là incubator module. Với ví dụ classpath, biên dịch và chạy như sau:

```bash
javac --add-modules jdk.incubator.vector VectorAddDemo.java
java --add-modules jdk.incubator.vector VectorAddDemo
```

Compiler/runtime sẽ phát cảnh báo về việc sử dụng incubator module. Đây là trạng thái dự kiến của API, không phải lỗi cần xử lý bằng `--enable-preview`.

Với dự án dùng Java Module System, khai báo module trong `module-info.java`:

```java
module com.example.vector {
    requires jdk.incubator.vector;
}
```

Hãy build và chạy bằng JDK có cung cấp phiên bản Vector API mà dự án đang dùng. Khi nâng JDK, cần đọc lại Javadoc và release notes vì incubator API có thể đổi tên, chữ ký hoặc hành vi giữa các phiên bản. Không đưa `Vector`, `VectorSpecies` hay các kiểu incubator vào API công khai lâu dài nếu chưa chấp nhận chi phí tương thích.

## 12. Đo hiệu năng scalar và vector một cách công bằng

Không kết luận SIMD nhanh hơn chỉ từ số lane. Cần benchmark cả ba trường hợp: scalar source, scalar source sau JIT tối ưu và Vector API. JIT có thể tự vector hóa scalar loop, còn Vector API có chi phí khởi tạo, load/store, mask và tail.

Khi đo, nên:

1. Dùng JMH hoặc harness benchmark có warm-up, nhiều iteration và fork riêng để tránh đo chủ yếu thời gian khởi động/JIT.
2. Dùng cùng dữ liệu, cùng semantics và cùng cách tiêu thụ kết quả cho hai phiên bản.
3. Thử nhiều kích thước mảng: nhỏ, vừa và lớn; thử dữ liệu phù hợp workload thật.
4. Đo trên các CPU mục tiêu và các JDK mục tiêu, vì species và lệnh SIMD khác nhau theo nền tảng.
5. Tránh dead-code elimination bằng cách tiêu thụ kết quả benchmark đúng cách.
6. Kiểm tra độ chính xác, overflow, NaN và sai số floating-point nếu phép toán liên quan số thực.
7. Đo cả throughput và latency; một workload xử lý lô lớn có thể hưởng lợi trong khi một lời gọi nhỏ không hưởng lợi.

Benchmark cần được chạy sau khi JIT đã ổn định. Không dùng một lần đo `System.nanoTime()` trên một mảng nhỏ làm bằng chứng về tốc độ SIMD.

## 13. Những lỗi thường gặp

- **Cho rằng SIMD tự động tạo nhiều thread:** Vector API xử lý nhiều lane trong một thread; nó không thay thế executor hoặc parallel stream.
- **Hard-code vector shape:** CPU khác nhau hỗ trợ width khác nhau; dùng `SPECIES_PREFERRED` để tăng tính di động.
- **Quên phần tử tail:** nếu số phần tử không chia hết cho lane count, cần scalar tail hoặc mask.
- **Giả định mọi operation đều có lệnh SIMD:** JIT có scalar fallback khi phần cứng hoặc operation không được hỗ trợ tối ưu.
- **Nhầm số lane với mức tăng tốc thực tế:** `VLENGTH` chỉ gợi ý lượng phép toán được biểu diễn trong vector; memory bandwidth, latency và instruction throughput vẫn giới hạn hiệu năng.
- **Bỏ qua auto-vectorization:** scalar loop có thể đã được JIT chuyển thành SIMD; cần benchmark cả hai cách.
- **Giả định reduction float/double giống thứ tự scalar:** thứ tự cộng có thể thay đổi và dẫn đến sai khác làm tròn.
- **Dùng Vector API như API ổn định:** module vẫn incubator ở JDK 27; cần cô lập dependency và sẵn sàng điều chỉnh khi nâng JDK.
- **Dùng `--enable-preview` cho incubator module:** Vector API yêu cầu `--add-modules jdk.incubator.vector`, không phải cờ preview.

## 14. Quy trình quyết định có nên vector hóa

1. Xác định vòng lặp có cùng phép toán trên nhiều phần tử độc lập hay không.
2. Viết scalar implementation rõ ràng làm baseline và xác định chính xác semantics.
3. Kiểm tra HotSpot có thể tối ưu vòng lặp scalar hay không bằng benchmark và profiling.
4. Nếu cần điều khiển SIMD tường minh, thử Vector API với `SPECIES_PREFERRED`.
5. Xử lý tail bằng `loopBound()` và scalar loop, hoặc dùng mask khi phù hợp.
6. Kiểm tra các phép reduction và sai số số học, đặc biệt với `float`/`double`.
7. Benchmark trên dữ liệu và CPU thực tế; chỉ giữ phiên bản vector nếu lợi ích đủ lớn để bù độ phức tạp và rủi ro incubator.
8. Cô lập module `jdk.incubator.vector` để có thể thay đổi hoặc quay lại scalar implementation khi API tiến hóa.

SIMD là cách thực thi nhiều phép tính vô hướng độc lập trên các lane dữ liệu bằng lệnh vector. Java Vector API giúp biểu diễn ý định đó rõ ràng, nhưng không biến mọi vòng lặp thành nhanh hơn và cũng không bảo đảm mọi nền tảng đều có lệnh SIMD tương ứng. Scalar code vẫn là nền tảng quan trọng: dễ đọc, có thể được JIT auto-vectorize và là phương án dự phòng khi phần cứng hoặc API incubator không phù hợp. Hãy xem Vector API là công cụ tối ưu có mục tiêu, đo lường được và cần quản lý vòng đời incubator.

## Tài liệu tham khảo

- [Vector API — Java SE 27 Package Summary](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — khái niệm SIMD, lane-wise operations, masks, ví dụ tail và performance notes.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — vector lanes, shape, operation semantics, reduction và giới hạn phần cứng.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `SPECIES_PREFERRED`, `length()`, `loopBound()` và `indexInRange()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — vector primitive `int` và các species.
- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — Vector API trong JDK 27.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — đề xuất incubator tiếp theo, bao gồm `Float16`.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — trạng thái và mục đích của incubator module.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/) — công cụ benchmark JVM có warm-up và fork.
