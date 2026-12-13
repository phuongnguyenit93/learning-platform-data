# Sai số số thực và thay đổi thứ tự thực hiện phép tính

Một hệ thống mô phỏng cập nhật vị trí của hàng triệu thực thể, một công cụ phân tích cộng hàng triệu chỉ số, hoặc một pipeline học máy tính tích vô hướng trên các mảng lớn. Để tăng tốc, người lập trình chia dữ liệu thành nhiều lô, sắp xếp lại thứ tự duyệt, chạy nhiều worker, hoặc tận dụng SIMD. Tất cả phần tử đầu vào vẫn giữ nguyên, công thức toán học trông vẫn giống nhau, nhưng **kết quả số thực có thể thay đổi**.

Đây không nhất thiết là lỗi của CPU hay JVM. Với số thực dấu phẩy động (*floating-point*), phần lớn phép toán được **làm tròn về một tập hữu hạn các giá trị biểu diễn được**. Phép cộng số thực trên máy vì thế thường **không có tính kết hợp** như phép cộng số thực lý tưởng trong toán học. Khi thay đổi thứ tự tính tổng, chia reduction thành nhiều phần, hợp nhất các partial sums hoặc dùng phép **fused multiply-add (FMA)**, vị trí và số lần làm tròn có thể khác đi.

Bài thuộc chương **Vòng lặp và SIMD**, trong module **DATA_ORIENTED_PROGRAMMING**. Theo tinh thần **Data Oriented Programming (DOP)**, ta sẽ phát biểu hợp đồng số học rõ ràng trước khi tối ưu bố trí bộ nhớ, batch processing, ECS hoặc SIMD: cần sai số ở mức nào, kết quả có phải lặp lại đúng từng bit không, phép toán nào được phép thay đổi thứ tự, và điều gì phải được kiểm thử. Ví dụ tập trung vào **Java 17**, nhưng các nguyên tắc áp dụng rộng rãi cho CPU, GPU và hệ thống song song.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `float` và `double` biểu diễn hữu hạn và nhiều số thập phân không được lưu chính xác.
2. Phân biệt **sai số làm tròn**, **sai số biểu diễn**, **hủy chữ số có nghĩa** (*catastrophic cancellation*), tràn và mất độ chính xác.
3. Chứng minh bằng ví dụ rằng `(a + b) + c` có thể khác `a + (b + c)` với `double`.
4. Phân tích vì sao đổi thứ tự vòng lặp, SIMD reduction, chia batch hoặc chạy nhiều worker có thể làm đổi kết quả.
5. Phân biệt thay đổi thứ tự thực hiện phép tính với đổi cách bố trí dữ liệu AoS/SoA; không đồng nhất hai việc.
6. Hiểu tác động của `Math.fma`, `float`/`double`, NaN, vô cực và số không có dấu.
7. Cài đặt Java 17 so sánh **tổng tuần tự**, **tổng nhiều accumulator**, **pairwise sum**, **Neumaier compensated sum** và **giá trị tham chiếu chính xác từ các số double đã lưu**.
8. Đặt điều kiện chấp nhận kết quả bằng sai số tuyệt đối/tương đối, bitwise reproducibility hoặc invariant của ứng dụng.
9. Thiết kế chiến lược giảm sai số và bảo đảm tính tái lập phù hợp với throughput, latency, memory và tính đúng đắn.
10. Đề xuất kiểm thử và benchmark trước khi áp dụng tối ưu SIMD, parallelism hay thay đổi layout.

## 2. Phân biệt toán học lý tưởng và số thực trên máy

Trong số học thực lý tưởng, phép cộng có tính kết hợp:

\[
(a+b)+c=a+(b+c)
\]

Trong nhiều phép tính `float`/`double`, mỗi bước cho kết quả kiểu:

\[
\operatorname{fl}(a+b)
\]

Ký hiệu `fl` chỉ **làm tròn kết quả thực của một phép toán về giá trị có thể biểu diễn** trong định dạng đã chọn. Vì làm tròn xảy ra ở những thời điểm khác nhau, ta có thể gặp:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\ne
\operatorname{fl}(a+\operatorname{fl}(b+c))
\]

Vì thế hai đoạn mã có vẻ tương đương về đại số **không nhất thiết tương đương về kết quả bitwise**.

### 2.1. Ví dụ trực tiếp

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left  = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Giải thích:

- `a + b` bằng `0` chính xác; sau đó cộng `1` được `1`.
- `b + c` quá gần `-1e16` so với khoảng cách giữa các số `double` liền kề tại độ lớn ấy; `+1` bị làm tròn mất, nên `b + c` cho `-1e16`.
- Cộng tiếp `a` được `0`.

Với **cùng ba số**, chỉ thay cách đặt ngoặc đã đổi kết quả từ `1` thành `0`.

### 2.2. Đây là vấn đề đặc biệt của reduction

Một phép reduce/tính tổng thường chứa nhiều phép cộng:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

Về mặt toán học, đây là tổng \(\sum_i x_i\). Nhưng cách thực thi là một chuỗi phép cộng có làm tròn:

```text
t0 = 0
t1 = round(t0 + x0)
t2 = round(t1 + x1)
t3 = round(t2 + x2)
...
```

Nếu chuyển thành nhiều tổng con rồi ghép lại, **cây các phép cộng** thay đổi. Đó là nguyên nhân trọng tâm của bài.

## 3. Định dạng binary32 và binary64

Java có hai kiểu dấu phẩy động nguyên thủy được dùng phổ biến:

| Kiểu | Định dạng thường dùng | Độ chính xác phần trị | Số chữ số thập phân có nghĩa xấp xỉ |
| --- | --- | --- | --- |
| `float` | IEEE 754 binary32 | 24 bit significand | 6–9 |
| `double` | IEEE 754 binary64 | 53 bit significand | 15–17 |

Số bit significand ở đây gồm **bit dẫn đầu ngầm định** đối với giá trị normal. Số chữ số thập phân là cách ước lượng khả năng biểu diễn/trả về giá trị, không phải giới hạn số chữ số in ra trong mọi trường hợp.

Không phải mọi giá trị thập phân đều có biểu diễn nhị phân hữu hạn. Ví dụ số thập phân `0.1` được lưu dưới dạng một giá trị nhị phân gần nhất trong `double`.

```java
double x = 0.1;
double y = 0.2;

System.out.println(x + y);          // 0.30000000000000004
System.out.println(x + y == 0.3);   // false
```

Không nên dựa trên `==` để xác nhận hai phép tính số thực độc lập cho cùng một kết quả toán học, trừ khi hợp đồng thực sự đòi **đúng cùng biểu diễn**.

### 3.1. Khoảng cách giữa các số biểu diễn được

Khoảng cách giữa hai giá trị `double` kề nhau **thay đổi theo độ lớn**. Khi độ lớn tăng, độ phân giải tuyệt đối thường thô hơn.

Trong Java:

```java
System.out.println(Math.ulp(1.0));
// 2.220446049250313E-16

System.out.println(Math.ulp(1e16));
// 2.0
```

`ulp` là đơn vị bước cuối (*unit in the last place*) theo định nghĩa của API. Ở vùng `1e16`, bước 2 có nghĩa là phép cộng `1.0` không đủ để tạo ra một giá trị biểu diễn mới trong tình huống đang xét.

### 3.2. Ví dụ với `float`

```java
float big = 16_777_216.0f; // 2^24

System.out.println(big + 1.0f == big); // true
System.out.println(big + 2.0f);        // 1.6777218E7
```

Ở vùng \(2^{24}\), kiểu `float` không còn phân biệt được **mọi số nguyên liên tiếp**. Khi một đại lượng lớn và một hiệu chỉnh nhỏ cộng với nhau, hiệu chỉnh có thể mất.

Kiểu `double` có nhiều bit chính xác hơn, nhưng không loại bỏ hiện tượng đó; nó chỉ đẩy ngưỡng sang một vùng lớn hơn.

## 4. Sai số biểu diễn, làm tròn và hủy chữ số có nghĩa

Nên phân biệt ba hiện tượng:

**Sai số biểu diễn:** đầu vào thập phân hoặc kết quả thực không có biểu diễn nhị phân chính xác. Ví dụ `0.1` trong `double`.

**Sai số làm tròn phép toán:** kết quả thực của `a+b` không đúng một số `double` nên phải làm tròn về giá trị gần nhất theo quy tắc của phép toán.

**Hủy chữ số có nghĩa (cancellation):** trừ hai số gần nhau về độ lớn có thể khiến những chữ số chính xác có ích bị mất, làm sai số tương đối của hiệu tăng mạnh nếu dữ liệu đầu vào đã có sai số.

### 4.1. Cancellation không phải lúc nào phép trừ cũng sai

Xét biểu thức toán học:

\[
(x+\delta)-x=\delta
\]

Với `x=1e16` và `delta=1.0`:

```java
double x = 1e16;
double delta = 1.0;

double result = (x + delta) - x;
System.out.println(result); // 0.0
```

Sai số xuất hiện vì **bước cộng đầu đã làm mất `delta`**; phép trừ cuối chỉ trừ hai số `double` đã được làm tròn.

Đừng diễn giải rằng mọi phép trừ hai số gần nhau tự động gây sai số. Trong một số phạm vi, phép trừ hai số dấu phẩy động gần nhau thậm chí có thể thực hiện chính xác theo định dạng; vấn đề quan trọng là **chất lượng các toán hạng và kết quả trung gian**.

### 4.2. Điều kiện của bài toán quyết định độ nhạy

Nếu tính tổng các số có dấu trái nhau và gần triệt tiêu, kết quả toán học có thể rất nhỏ so với độ lớn các số được cộng. Khi đó sai số tuyệt đối nhỏ so với từng toán hạng có thể trở thành **sai số tương đối rất lớn so với tổng**.

Ví dụ:

```text
Giá trị lớn dương:  +10^16
Giá trị lớn âm:    -10^16
Hiệu chỉnh nhỏ:         +1

Tổng toán học:           1
```

Thứ tự cộng không hợp lý có thể làm mất hiệu chỉnh nhỏ, dẫn tới `0.0` — sai số tuyệt đối chỉ bằng 1 nhưng **sai số tương đối 100%** so với kết quả mong muốn.

## 5. Một mô hình sai số hữu ích cho tổng

Với số học dấu phẩy động chuẩn, làm tròn gần nhất và trong những điều kiện thích hợp (không tràn, không có NaN/vô cực, không có những ngoại lệ làm mất hiệu lực mô hình), ta thường dùng **unit roundoff** của binary64:

\[
u=2^{-53}\approx 1{,}11\times10^{-16}
\]

Với tổng tuần tự \(n\) số đã được biểu diễn bằng `double`, một dạng cận sai số tuyệt đối thường gặp là:

\[
\left|\operatorname{flsum}(x_1,\ldots,x_n)
-\sum_{i=1}^n x_i\right|
\le
\gamma_{n-1}\sum_{i=1}^n|x_i|
\]

trong đó:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

Đây là **cận lý thuyết trong mô hình tính toán xác định**, không phải mức sai số quan sát luôn đạt được. Trong các bài toán thực tế, cận có thể khá bảo thủ; cũng cần xét sai số của **đầu vào** chứ không chỉ sai số khi cộng những số đã lưu.

### 5.1. Số điều kiện của phép tổng

Khi tổng khác không, định nghĩa một chỉ số nhạy cảm:

\[
\kappa_{\mathrm{sum}}
=
\frac{\sum_i |x_i|}{|\sum_i x_i|}
\]

Nếu các số có dấu cùng chiều, tỷ số thường gần 1. Nếu số dương và âm triệt tiêu, mẫu số nhỏ, \(\kappa\) có thể rất lớn. Khi đó không nên chỉ yêu cầu “sai số tương đối rất nhỏ” rồi mặc định một thuật toán tổng bất kỳ sẽ đáp ứng.

Nếu tổng toán học bằng 0, sai số tương đối kiểu \(|a-b|/|b|\) **không xác định**. Khi kiểm thử, cần dùng sai số tuyệt đối hoặc một chuẩn tỷ lệ phù hợp với miền nghiệp vụ.

### 5.2. Pairwise sum thay đổi chiều sâu cộng

Một tổng tuần tự cộng từng giá trị vào một accumulator, có chiều sâu phụ thuộc \(n\). Một reduction theo cây cân bằng gom từng cặp:

```text
x0   x1   x2   x3   x4   x5   x6   x7
 \   /     \   /     \   /     \   /
  s01       s23       s45       s67
    \       /           \       /
      s0123               s4567
            \             /
                 total
```

Với dữ liệu và các giả định phù hợp, pairwise sum có thể cho **cận sai số tăng theo log n** thay vì theo n như cách tuần tự cơ bản. Nhưng **không được khẳng định pairwise luôn chính xác hơn cho mọi vector**; dữ liệu cụ thể và cách nhóm quyết định kết quả.

## 6. Thay đổi thứ tự trong vòng lặp

Một tối ưu thường gặp là sử dụng nhiều accumulator để giảm phụ thuộc tuần tự giữa các phép cộng:

```java
double a0 = 0.0;
double a1 = 0.0;
double a2 = 0.0;
double a3 = 0.0;

for (int i = 0; i + 3 < values.length; i += 4) {
    a0 += values[i];
    a1 += values[i + 1];
    a2 += values[i + 2];
    a3 += values[i + 3];
}

double total = (a0 + a1) + (a2 + a3);
```

Mỗi accumulator giữ một **dãy phần tử khác nhau**. Cây các phép cộng khác với:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

Một implementation thực tế còn phải xử lý các phần tử còn lại khi chiều dài không chia hết cho 4; ví dụ Java đầy đủ sẽ làm điều đó.

### 6.1. Nhiều accumulator không đồng nghĩa có SIMD

Tách thành bốn accumulator có thể cải thiện **instruction-level parallelism** và tạo cơ hội cho CPU thực hiện phép cộng độc lập. Nhưng:

- JVM có thể vẫn sinh mã scalar.
- Auto-vectorization chịu ràng buộc về ngữ nghĩa và khả năng của JIT.
- Một reduction cần kết hợp các lane ở cuối; cây kết hợp ảnh hưởng kết quả.
- Mỗi lần đổi số lane hoặc chiến lược gom có thể tạo giá trị khác.

Vì vậy **đừng đồng nhất unrolling, nhiều accumulator và SIMD**. Đây là những kỹ thuật liên quan nhưng không giống nhau.

## 7. SIMD reduction: lane nào cộng với lane nào?

SIMD (*Single Instruction, Multiple Data*) thường tính nhiều phần tử theo các lane. Với phép cộng độc lập theo phần tử:

```text
out[i] = left[i] + right[i]
```

mỗi output chỉ dùng hai toán hạng cùng chỉ số. Nếu các phép cộng đều theo đúng semantics đã quy định, chuyển từ loop scalar sang thao tác vector theo từng lane **không bắt buộc** làm đổi kết quả.

Nhưng với **reduction**:

```text
total = x0 + x1 + x2 + ... + xN
```

SIMD thường tạo tổng từng lane rồi **horizontal reduction** để hợp nhất. Trật tự cộng này có thể khác tổng scalar theo thứ tự từ trái sang phải.

### 7.1. Một thứ tự tính tổng minh họa

```text
Dữ liệu: [a, b, c, d, e, f, g, h]

Scalar:
(((((((a+b)+c)+d)+e)+f)+g)+h)

Bốn accumulator:
lane0 = a + e
lane1 = b + f
lane2 = c + g
lane3 = d + h

total = (lane0 + lane1) + (lane2 + lane3)
```

Hai cách bằng nhau trên số thực lý tưởng, nhưng không nhất thiết bằng nhau trên `double`.

### 7.2. Không thể nhìn mã Java rồi khẳng định đã đổi thứ tự

Java 17 có **ngữ nghĩa dấu phẩy động luôn nghiêm ngặt** theo đặc tả ngôn ngữ. Compiler/JIT không được tùy ý thay thế biểu thức có thứ tự quan sát được bằng một biểu thức cho kết quả khác chỉ vì một phép tối ưu đại số. Trong nhiều môi trường khác, compiler có thể có những cờ tối ưu cho phép tái kết hợp phép toán.

Cách an toàn là phân biệt:

- **Chương trình thực sự viết lại thuật toán reduction** thành nhiều lane/cây: kết quả có thể khác do mã mới.
- **Compiler tối ưu nhưng vẫn phải giữ semantics của chương trình**: không tự động được phép thay đổi kết quả ngoài giới hạn hợp đồng.
- **Thuật toán/thư viện song song hoặc API vector**: thứ tự gom có thể là một phần hợp đồng riêng hoặc không cố định.

Muốn kiểm tra JVM đã vector hóa gì, phải sử dụng công cụ quan sát phù hợp với phiên bản/runtime thực tế; không suy ra từ số lane viết trong mã nguồn.

## 8. Parallel reduction và batch processing

Khi tổng được chia thành nhiều lô:

```text
Batch 0: x0 ... x999
Batch 1: x1000 ... x1999
Batch 2: x2000 ... x2999
...
```

mỗi worker tính partial sum, rồi hệ gộp kết quả.

Về mặt số học:

\[
S = \sum_{b=1}^{m}\left(\sum_{i\in B_b}x_i\right)
\]

Nếu dùng số thực trên máy, cần biết:

1. **Bên trong batch** cộng theo thứ tự nào?
2. **Các partial sums** được gộp theo thứ tự nào?
3. Số worker, batch size và thứ tự scheduling có làm đổi cây reduction không?
4. Có dùng `float` hay `double` cho partial sum?
5. Có phép FMA hoặc phép biến đổi khác được dùng không?

### 8.1. Chạy xong trước chưa chắc được cộng trước

Một implementation cộng partial sum ngay khi worker hoàn tất:

```text
Worker B hoàn thành trước -> cộng partial B
Worker A hoàn thành sau   -> cộng partial A
Worker C hoàn thành cuối  -> cộng partial C
```

Thứ tự này có thể thay đổi giữa các lần chạy vì scheduler và tốc độ xử lý, khiến kết quả **không tái lập bitwise**, ngay cả khi dữ liệu đầu vào giống hệt.

**Giải pháp khi cần tái lập:** gán ID batch ổn định, lưu từng partial theo vị trí, rồi reduce theo một cây và thứ tự **cố định**. Việc này giảm một nguồn không xác định nhưng vẫn cần thống nhất định dạng, công thức và môi trường thực thi.

### 8.2. Đổi batch size có thể đổi kết quả

Một hệ thống thử batch sizes 128, 256, 1024 để tối ưu cache. Nếu mỗi batch tạo một partial sum, cách phân nhóm phép cộng thay đổi. Với dữ liệu nhạy về số học, hệ có thể trả ra các giá trị hơi khác dù **mọi item được xử lý đúng một lần**.

Đây không phải lý do cấm batching; đây là lý do phải mô tả **tolerance và reproducibility** trong hợp đồng dữ liệu.

## 9. Java 17 hoàn chỉnh: năm cách nhìn một phép tổng

Ví dụ sau có:

- Tổng tuần tự trái sang phải.
- Tổng theo bốn accumulator.
- Tổng theo cây pairwise.
- Tổng bù theo thuật toán **Neumaier**.
- Giá trị tham chiếu từ **chính các `double` đã lưu**, tính bằng `BigDecimal`.

Nó cũng trình bày sự khác nhau giữa `(a+b)+c` và `a+(b+c)`, `Math.ulp`, `Math.fma` và kiểm tra tính hữu hạn.

Lưu thành **`NumericalOrderingDemo.java`**, biên dịch/chạy bằng Java 17 trở lên:

```java
import java.math.BigDecimal;
import java.util.Arrays;

public final class NumericalOrderingDemo {
    private NumericalOrderingDemo() {}

    public static double sequentialSum(double[] values) {
        double sum = 0.0;
        for (double x : values) {
            sum += x;
        }
        return sum;
    }

    // Bốn accumulator độc lập và xử lý phần dư.
    public static double fourLaneSum(double[] values) {
        double s0 = 0.0;
        double s1 = 0.0;
        double s2 = 0.0;
        double s3 = 0.0;

        int i = 0;
        for (; i <= values.length - 4; i += 4) {
            s0 += values[i];
            s1 += values[i + 1];
            s2 += values[i + 2];
            s3 += values[i + 3];
        }

        for (; i < values.length; i++) {
            s0 += values[i];
        }

        return (s0 + s1) + (s2 + s3);
    }

    public static double pairwiseSum(double[] values) {
        return pairwise(values, 0, values.length);
    }

    private static double pairwise(
            double[] values, int from, int to
    ) {
        int count = to - from;

        if (count == 0) return 0.0;
        if (count == 1) return values[from];

        int mid = from + count / 2;
        return pairwise(values, from, mid)
                + pairwise(values, mid, to);
    }

    // Neumaier compensation: giữ phần sai số nhỏ
    // mà một phép cộng lớn có thể làm tròn mất.
    public static double neumaierSum(double[] values) {
        double sum = 0.0;
        double correction = 0.0;

        for (double x : values) {
            double next = sum + x;

            if (Math.abs(sum) >= Math.abs(x)) {
                correction += (sum - next) + x;
            } else {
                correction += (x - next) + sum;
            }

            sum = next;
        }
        return sum + correction;
    }

    // Tham chiếu toán học cho đúng các số double
    // đã được lưu: new BigDecimal(double) chuyển
    // chính xác giá trị nhị phân hữu hạn sang thập phân.
    public static BigDecimal exactStoredDoubleSum(
            double[] values
    ) {
        BigDecimal total = BigDecimal.ZERO;

        for (double x : values) {
            if (!Double.isFinite(x)) {
                throw new IllegalArgumentException(
                        "Không chấp nhận NaN/Infinity"
                );
            }
            total = total.add(new BigDecimal(x));
        }
        return total;
    }

    private static void printResult(
            String name, double result
    ) {
        System.out.printf(
                "%-14s = %-20s hex=%s%n",
                name,
                Double.toString(result),
                Double.toHexString(result)
        );
    }

    public static void main(String[] args) {
        double a = 1e16;
        double b = -1e16;
        double c = 1.0;

        printResult("left", (a + b) + c);
        printResult("right", a + (b + c));

        double[] values = {
                1e16, 1.0, -1e16, 1.0,
                1.0, 1.0, 1.0, 1.0
        };

        // Tổng toán học của các giá trị đã lưu là 6.
        printResult(
                "sequential",
                sequentialSum(values)
        );
        printResult(
                "four lanes",
                fourLaneSum(values)
        );
        printResult(
                "pairwise",
                pairwiseSum(values)
        );
        printResult(
                "Neumaier",
                neumaierSum(values)
        );

        System.out.println(
                "Exact stored = "
                        + exactStoredDoubleSum(values)
        );

        double mulA = Math.nextUp(1.0);
        double mulB = Math.nextDown(1.0);
        double addC = -1.0;

        printResult(
                "multiply+add",
                mulA * mulB + addC
        );
        printResult(
                "Math.fma",
                Math.fma(mulA, mulB, addC)
        );

        System.out.println(
                "ULP near 1e16 = " + Math.ulp(1e16)
        );

        // Cùng dữ liệu, đổi thứ tự nhập có thể đổi kết quả.
        double[] reordered = values.clone();
        Arrays.sort(reordered);

        printResult(
                "sorted asc",
                sequentialSum(reordered)
        );

        if (sequentialSum(values) != 5.0
                || pairwiseSum(values) != 4.0
                || neumaierSum(values) != 6.0
                || exactStoredDoubleSum(values)
                        .compareTo(
                                BigDecimal.valueOf(6)
                        ) != 0) {
            throw new AssertionError(
                    "Kết quả minh họa không như mong đợi"
            );
        }
    }
}
```

### 9.1. Kết quả trọng tâm

Đối với vector:

```text
[1e16, 1, -1e16, 1, 1, 1, 1, 1]
```

ta kỳ vọng từ các hàm trong ví dụ:

| Phương pháp | Tổng thu được | Giải thích ngắn |
| --- | ---: | --- |
| Tuần tự | `5.0` | Số `1` đầu tiên bị mất trước khi `1e16` triệt tiêu |
| Bốn accumulator | `4.0` | Phân nhóm thay đổi các lần làm tròn |
| Pairwise | `4.0` | Cây cân bằng ở vector này vẫn mất hai số nhỏ ở các nhánh |
| Neumaier | `6.0` | Giữ thêm phần bù trong trường hợp cụ thể này |
| `BigDecimal` từ `double` đã lưu | `6` | Cộng chính xác những giá trị nhị phân đầu vào đã có |

Với `1e16`, `-1e16` và `1`, tất cả là số nguyên được biểu diễn chính xác trong `double`, nên tổng tham chiếu chính xác là `6`. Với một bộ dữ liệu thập phân khác, đầu vào `double` **có thể đã khác số thập phân gốc trước khi bắt đầu cộng**.

**Không được kết luận Neumaier sẽ luôn trả kết quả chính xác hoặc pairwise luôn kém hơn.** Bảng phản ánh **một bộ dữ liệu**, giúp nhìn rõ hiện tượng đổi thứ tự.

### 9.2. Vì sao dùng `new BigDecimal(x)` ở đây?

Hai cách khởi tạo có mục đích khác nhau:

```java
new BigDecimal(0.1)
BigDecimal.valueOf(0.1)
new BigDecimal("0.1")
```

- `new BigDecimal(0.1)` phản ánh **chính xác giá trị binary64 đã lưu** của literal `0.1`; số thập phân trong kết quả có thể rất dài.
- `BigDecimal.valueOf(0.1)` dựa trên biểu diễn thập phân canonical của `Double.toString(0.1)` và cho giá trị decimal `0.1`.
- `new BigDecimal("0.1")` biểu diễn chính xác **chuỗi số thập phân** `0.1`.

Trong ví dụ, muốn tính **tổng toán học chính xác của các giá trị `double` đầu vào**, nên dùng `new BigDecimal(x)` cho các giá trị hữu hạn. Nếu bài toán bắt đầu bằng **tiền tệ hoặc số thập phân kinh doanh**, nên biểu diễn ngay đầu vào bằng string/decimal theo hợp đồng, không đi vòng qua `double`.

### 9.3. Chương trình này không phải benchmark SIMD

`fourLaneSum` là mã scalar nhiều accumulator, không gọi một API SIMD cụ thể. Bài dùng nó để minh họa **cây phép cộng khác nhau**. Muốn kết luận phương pháp nào nhanh hơn phải đo trên JDK/CPU, với dữ liệu và kích thước thích hợp.

### 9.4. Vì sao cần phần dư khi chia theo lane?

Một input có 10 phần tử không chia hết cho bốn. Nếu bỏ hai phần tử cuối, thuật toán không chỉ khác sai số mà đã **sai ngữ nghĩa** vì mất dữ liệu. Đoạn `for (; i < values.length; i++)` xử lý phần dư, dù bổ sung chúng vào `s0` cũng ảnh hưởng thứ tự tính tổng.

Trong SIMD thực tế, tail có thể được xử lý bằng scalar code hoặc mask, tùy API/phần cứng. Mask sai có thể đọc hoặc ghi phần tử ngoài phạm vi hợp lệ, hoặc làm những lane dư đóng góp sai giá trị.

## 10. Phép nhân-cộng hợp nhất (FMA)

Với biểu thức:

\[
a\times b+c
\]

có ít nhất hai cách số học:

**Hai phép riêng:**

\[
r_{\text{separate}}
=
\operatorname{fl}(\operatorname{fl}(a b)+c)
\]

**Fused multiply-add:**

\[
r_{\text{fma}}
=
\operatorname{fl}(a b+c)
\]

FMA tính tích và tổng như một thao tác làm tròn cuối duy nhất theo semantics tương ứng. Vì vậy **kết quả có thể khác** và FMA thường giảm một nguồn làm tròn trung gian.

### 10.1. Java 17 dùng `Math.fma`

```java
double a = Math.nextUp(1.0);
double b = Math.nextDown(1.0);
double c = -1.0;

double separate = a * b + c;
double fused = Math.fma(a, b, c);

System.out.println(separate); // 0.0
System.out.println(fused);    // giá trị dương rất nhỏ
```

Trong trường hợp trên, tích chính xác của `a` và `b` hơi lớn hơn `1`, nhưng phép nhân riêng được làm tròn về `1.0`, sau đó trừ 1 bằng 0. Với `Math.fma`, hiệu chỉnh nhỏ có thể được giữ lại qua một lần làm tròn duy nhất.

**Điểm quan trọng:** dùng FMA có thể tăng độ chính xác của biểu thức `a*b+c` so với tính riêng, nhưng **đổi kết quả bitwise của thuật toán cũ**. Một hệ cần tái lập bitwise phải quy định FMA có được dùng hay không.

### 10.2. Java 17 và `strictfp`

Kể từ Java 17, ngôn ngữ sử dụng semantics dấu phẩy động nghiêm ngặt theo hướng nhất quán; modifier `strictfp` không còn cần để yêu cầu bộ semantics này. Điều đó **không có nghĩa các cách viết lại thuật toán** (nhiều accumulator, pairwise, API vector, parallel reduction) sẽ cho cùng kết quả.

Sự khác biệt cần giữ rõ:

- **Thay đổi expression/cây tính toán** có thể làm đổi kết quả.
- **Yêu cầu `Math.fma`** có semantics làm tròn riêng của FMA.
- **Các API và runtime khác nhau** có thể có chính sách số học khác; phải xác nhận contract trước khi so kết quả.

Không dựa vào một câu “compiler luôn tự dùng FMA” hoặc “SIMD luôn đổi kết quả”. Cả hai khẳng định đều quá rộng.

## 11. Pairwise summation: chia đôi, tính theo cây

Pairwise summation chia đoạn thành hai phần rồi cộng kết quả. Ví dụ:

```text
sum[0..7]
   |
   +--> sum[0..3]
   |        +--> sum[0..1]
   |        +--> sum[2..3]
   |
   +--> sum[4..7]
            +--> sum[4..5]
            +--> sum[6..7]
```

Ưu điểm:

- Cây có chiều sâu theo \(\log_2 n\) khi cân đối.
- Có thể phù hợp với xử lý theo chunk và reduction song song.
- Nếu partition/cây cố định, dễ thiết kế kết quả tái lập hơn kiểu gộp theo thứ tự worker hoàn thành.

Hạn chế:

- Cần định nghĩa thứ tự và hình dạng cây.
- Không tự bảo đảm số đúng trong mọi bài toán.
- Đệ quy trên từng phần tử có thể tăng overhead so với vòng lặp được JIT tối ưu.
- Parallelization/merging thay đổi thứ tự cộng so với baseline.

Trong sản phẩm, có thể dùng pairwise trên **block**: cộng một đoạn nhỏ tuần tự, rồi reduce các block theo một cây cố định. Kích thước block cũng là một tham số ảnh hưởng kết quả và hiệu năng.

## 12. Compensated summation: Kahan và Neumaier

Một kỹ thuật tăng độ chính xác của tổng là giữ **phần bù** cho những lượng nhỏ bị làm tròn mất.

### 12.1. Kahan summation

Mẫu thuật toán Kahan:

```java
static double kahan(double[] values) {
    double sum = 0.0;
    double compensation = 0.0;

    for (double x : values) {
        double y = x - compensation;
        double t = sum + y;
        compensation = (t - sum) - y;
        sum = t;
    }
    return sum;
}
```

Nó có thể giảm sai số trong nhiều chuỗi cộng, nhưng **không phải phép cộng chính xác tùy ý**. Khi có số cực lớn và cực nhỏ đối dấu, Kahan đơn giản vẫn có thể trả kết quả kém kỳ vọng vì các phép cộng/trừ trung gian mất thông tin.

### 12.2. Neumaier summation

Neumaier bổ sung một nhánh để tính phần bù theo toán hạng có độ lớn lớn hơn:

```java
static double neumaier(double[] values) {
    double sum = 0.0;
    double c = 0.0;

    for (double x : values) {
        double t = sum + x;
        if (Math.abs(sum) >= Math.abs(x)) {
            c += (sum - t) + x;
        } else {
            c += (x - t) + sum;
        }
        sum = t;
    }
    return sum + c;
}
```

Với vector có `1e16`, `1.0` và `-1e16`, thuật toán có thể khôi phục phần nhỏ mà tổng tuần tự mất. Tuy nhiên, bản thân **phần bù cũng là `double`**, vẫn có giới hạn làm tròn/tràn và không cho phép kết luận luôn chính xác.

### 12.3. Tại sao kỹ thuật chính xác hơn có thể chậm hơn?

Compensated summation thêm các phép cộng/trừ và có thể có nhánh điều kiện. Điều này có thể:

- Tăng số instruction.
- Tạo phụ thuộc tuần tự giữa các bước, hạn chế throughput.
- Làm auto-vectorization khó hơn.
- Tăng độ phức tạp nếu chia reduction qua worker.

Hãy chọn dựa trên **ngưỡng sai số thực sự cần** và benchmark. Nếu sai số naive sum đã thấp hơn tolerance ứng dụng với biên an toàn, thêm compensated sum không nhất thiết đem lại lợi ích.

## 13. Sắp xếp dữ liệu trước khi cộng có giúp không?

Một chiến lược thường được đề xuất là cộng các số nhỏ trước:

```text
[1e16, 1, 1, 1, -1e16]
         |
         v
[1, 1, 1, 1, 1e16, -1e16]
```

Ở một số bộ dữ liệu, sắp theo độ lớn có thể giảm mất các hiệu chỉnh nhỏ. Nhưng:

1. **Không có quy tắc sort duy nhất luôn tối ưu** cho tổng của mọi dấu/phân bố.
2. Sort tốn thời gian và bộ nhớ, nhất là khi chỉ cần tổng một lần.
3. Nếu dữ liệu nhiều cột SoA, sort một cột riêng có thể **phá liên kết theo row**.
4. Nếu thứ tự có ý nghĩa nghiệp vụ, reorder có thể không được phép.
5. Với dòng dữ liệu streaming, không phải lúc nào có thể giữ tất cả item để sort.

Cần phân biệt:

- **Reorder giá trị chỉ để tính một tổng giao hoán về ngữ nghĩa**, khi business contract cho phép.
- **Reorder bản ghi vật lý**, phải áp dụng **một hoán vị chung** cho mọi cột và cập nhật ID-to-index.

Tổng đơn giản của dữ liệu độc lập về mặt toán học không có thứ tự, nhưng pipeline có thể có những quy tắc khác ngoài phép cộng.

## 14. Dot product và tính toán vector

Trong DOP, các system thường dùng dot product:

\[
a\cdot b = \sum_i a_i b_i
\]

Ví dụ:

```java
double dot = 0.0;

for (int i = 0; i < size; i++) {
    dot += xs[i] * ys[i];
}
```

Có ít nhất hai nguồn sai số:

1. Tích `xs[i] * ys[i]` được làm tròn.
2. Tổng các tích được làm tròn ở mỗi bước.

Nếu dùng:

```java
dot = Math.fma(xs[i], ys[i], dot);
```

ta thay **hai phép làm tròn tiềm năng** của phép nhân cộng riêng bằng **một phép FMA** cho từng phần tử. Điều này có thể cho kết quả khác, đôi khi chính xác hơn so với lý tưởng toán học, nhưng vẫn là một tổng tuần tự theo thứ tự đã viết.

### 14.1. Vector reduction theo nhiều lane

Một phiên bản SIMD hoặc nhiều accumulator có thể tạo các partial dot-products, rồi hợp nhất. Khi đó **thứ tự các tích và thứ tự cộng partial sums** đều cần xem xét.

Các câu hỏi kiểm thử:

- Sai số chấp nhận là tuyệt đối, tương đối, ULP hay trên đại lượng suy ra?
- Có giá trị cực lớn hoặc cực nhỏ không?
- Hai vector có nhiều tích dương/âm triệt tiêu không?
- Kết quả gần 0 có mang ý nghĩa quyết định nhánh nghiệp vụ không?
- Có cần bitwise reproducibility giữa CPU và GPU không?

**Không chỉ so sánh một dot product với dữ liệu toàn số dương nhỏ** rồi kết luận thuật toán đã ổn định số học.

## 15. Ma trận, vòng lặp lồng và phép đổi thứ tự

Nhân ma trận là ví dụ quan trọng vì locality và SIMD khuyến khích **loop reordering**.

Công thức toán học:

\[
C_{ij}=\sum_k A_{ik}B_{kj}
\]

Hai vòng lặp có thể tính cùng công thức nhưng cộng các tích theo thứ tự khác nhau:

```java
// Mỗi C[i][j] được tính trọn theo k.
for (int i = 0; i < rows; i++) {
    for (int j = 0; j < cols; j++) {
        double sum = 0.0;
        for (int k = 0; k < shared; k++) {
            sum += a[i][k] * b[k][j];
        }
        c[i][j] = sum;
    }
}
```

Một implementation khác **tích lũy theo block k**, hoặc cập nhật `c[i][j]` qua các tile có thứ tự xử lý khác, có thể làm thay đổi cây cộng:

```text
C[i][j] =
    partial(k 0..63)
  + partial(k 64..127)
  + partial(k 128..191)
  + ...
```

Tiling có thể tăng locality đáng kể, nhưng cần đánh giá ngữ nghĩa số học nếu so kết quả với implementation không tile.

### 15.1. Không phải mọi loop interchange đều làm đổi kết quả

Nếu đổi thứ tự duyệt **các cặp (i,j) độc lập** mà vẫn giữ đúng thứ tự k bên trong từng output, phép tính của mỗi output có thể giữ nguyên thứ tự cộng. Khi đó đổi layout scheduling không bắt buộc làm đổi số học.

Điểm cần nhận diện là: **thứ tự phép cộng/nhân bên trong một kết quả đã đổi hay chưa**, không phải chỉ nhìn thấy hai vòng `for` được hoán đổi trong source.

### 15.2. Tham chiếu chồng lấn và data races

Nếu nhiều worker ghi vào cùng `C[i][j]` mà không có đồng bộ, kết quả có thể sai vì **data race** hoặc mất update, không chỉ vì làm tròn. Phải phân biệt lỗi concurrency với sai khác hợp lệ do reduction order.

## 16. Xử lý AoS/SoA và ECS không tự buộc thay phép toán

Một thiết kế **Array of Structures (AoS)**:

```text
Particle(x, y, vx, vy)
Particle(x, y, vx, vy)
...
```

Có thể chuyển thành **Structure of Arrays (SoA)**:

```text
xs[]  ys[]  vxs[]  vys[]
```

Nếu update từng entity:

```java
xs[i] = xs[i] + vxs[i] * dt;
```

và giữ nguyên các phép toán với từng entity, **chỉ thay đổi bố trí dữ liệu** không nhất thiết làm đổi kết quả. Nhưng nếu nhân tiện đổi thành:

```java
xs[i] = Math.fma(vxs[i], dt, xs[i]);
```

hoặc nhóm các cập nhật có tương tác giữa entity theo thứ tự khác, kết quả có thể thay đổi.

### 16.1. ECS và thứ tự system

Trong **Entity–Component–System (ECS)**, có thể có:

```text
MovementSystem -> CollisionSystem -> DamageSystem
```

Nếu thứ tự system bị đảo, trạng thái có thể thay đổi vì **logic và phụ thuộc dữ liệu**, không chỉ sai số floating-point. Ngay trong một system, nếu nhiều entity cùng đóng góp vào một accumulator chung:

```java
totalImpulse += impulseForEntity(i);
```

thứ tự duyệt entity sau swap-remove, sort theo archetype hoặc chia batch có thể làm thay đổi thứ tự cộng.

Vì vậy cần hai loại kiểm thử:

- **Kiểm thử ngữ nghĩa:** entity nào được xử lý, quan hệ và thứ tự nghiệp vụ có đúng không?
- **Kiểm thử số học:** tổng, vị trí, vận tốc và năng lượng có sai khác trong tolerance đã chọn không?

### 16.2. Đồng bộ ID-to-index khi sort

Nếu để tăng locality ta sort các entity theo archetype hoặc cell, mọi cột SoA phải áp dụng **cùng permutation**, và `idToIndex` phải được cập nhật. Nếu `xs[i]` bị gắn với velocity của entity khác, đó là **lỗi alignment**, không thể coi là sai số số thực bình thường.

## 17. NaN, vô cực và số không có dấu

IEEE 754 còn có những giá trị đặc biệt có thể làm việc đổi thứ tự hoặc so sánh trở nên khó hiểu.

### 17.1. NaN

```java
double x = Double.NaN;

System.out.println(x == x);          // false
System.out.println(Double.isNaN(x));  // true
```

Một NaN đi vào reduction thường khiến kết quả trở thành NaN, nhưng các phép lọc, min/max hoặc chính sách xử lý giá trị thiếu có thể tạo ngữ nghĩa khác. **Đừng tự quy NaN là 0** nếu hợp đồng dữ liệu không cho phép.

### 17.2. Vô cực

```java
double x = Double.POSITIVE_INFINITY;
double y = Double.NEGATIVE_INFINITY;

System.out.println(x + y); // NaN
```

Đầu vào hữu hạn cũng có thể làm phép tính **overflow** ra vô cực:

```java
double huge = Double.MAX_VALUE;
System.out.println(huge + huge); // Infinity
```

Nếu algorithm yêu cầu kết quả luôn hữu hạn, cần kiểm tra `Double.isFinite`, scale dữ liệu hoặc dùng dạng biểu diễn phù hợp; không hy vọng đổi thứ tự cộng sẽ luôn tránh overflow.

### 17.3. `+0.0` và `-0.0`

```java
double positiveZero = 0.0;
double negativeZero = -0.0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(1.0 / positiveZero);           // Infinity
System.out.println(1.0 / negativeZero);           // -Infinity
```

Hai số không bằng nhau theo `==` nhưng **khác bit và có thể dẫn tới kết quả phép toán khác**. Khi nói “hai kết quả bằng nhau”, cần xác định **bằng theo số học**, **bằng gần đúng** hay **bằng từng bit**.

### 17.4. Subnormal và underflow

Ở gần 0, một số kết quả được biểu diễn bằng **subnormal** để mở rộng khả năng biểu diễn các giá trị rất nhỏ, với độ chính xác tương đối có thể giảm. Nếu giá trị nhỏ hơn mức có thể biểu diễn, phép toán có thể underflow về 0 hoặc giá trị subnormal.

Các môi trường phần cứng và runtime khác nhau có thể có chính sách đặc biệt với subnormal; Java 17 có contract floating-point riêng cần được tuân theo. Khi so CPU/GPU/native libraries, đừng mặc định mọi hệ dùng hoàn toàn cùng một chính sách.

## 18. Tính tái lập: cần mức bảo đảm nào?

Có nhiều mức yêu cầu.

### 18.1. Bitwise reproducibility

Cùng input, cùng cấu hình cần **cùng bit output**.

Phù hợp với:

- Snapshot checksum.
- Replay cần so trạng thái chính xác.
- Một số bài toán kiểm thử hồi quy yêu cầu đối chiếu kết quả bitwise.
- Giao thức xác minh đồng nhất giữa nhiều node.

Chi phí có thể gồm:

- Cố định thuật toán và cây reduction.
- Cố định cách partition, input order và phương pháp FMA.
- Kiểm soát phiên bản thư viện/JVM/hardware khi cần.
- Giới hạn nguồn không xác định từ concurrency.
- Kiểm tra đặc biệt với NaN payload và signed zero.

**Một cây reduction cố định là điều kiện hữu ích, không phải bảo đảm duy nhất** nếu những thành phần khác của pipeline khác nhau.

### 18.2. Numerical reproducibility trong tolerance

Yêu cầu hai kết quả nằm trong một khoảng sai số hợp lệ:

\[
|a-b|\le \epsilon_{\text{abs}}
+\epsilon_{\text{rel}}\max(|a|,|b|)
\]

Phương pháp này phù hợp với nhiều tính toán khoa học/kỹ thuật, nhưng **ngưỡng phải bắt nguồn từ miền ứng dụng và phân tích độ nhạy**, không chọn tùy tiện cho mọi đại lượng.

### 18.3. Invariant hoặc hành vi nghiệp vụ

Có thể không cần số cuối cùng giống nhau từng bit, nhưng cần:

- Năng lượng không âm trong phạm vi mô hình.
- Tiến độ nằm trong `[0,1]`.
- Tổng xác suất hợp lệ theo tolerance.
- Kết quả phân loại không vượt ngưỡng sai quyết định.
- Các entity giữ đúng ID và quan hệ.
- Không có NaN/vô cực không được phép.

Một sai số rất nhỏ nhưng **đúng gần ranh giới quyết định** có thể làm hệ rẽ nhánh khác nhau về sau. Trong mô phỏng phi tuyến/chaotic, sai khác ban đầu nhỏ có thể tích lũy thành quỹ đạo khác hẳn. Khi đó cần kiểm thử **đại lượng thống kê hoặc invariant dài hạn**, không chỉ tọa độ cuối tại một thời điểm.

## 19. So sánh số thực trong kiểm thử

### 19.1. `==` dùng khi nào?

`==` phù hợp khi hợp đồng bảo đảm kết quả chính xác theo biểu diễn, ví dụ so một giá trị được gán nguyên vẹn, một số integer nhỏ biểu diễn chính xác, hoặc test yêu cầu cùng một thao tác/thứ tự tính.

Không nên thay tất cả `==` bằng tolerance một cách máy móc. Một số test **cần** phát hiện đúng sự khác biệt bitwise.

### 19.2. Sai số tuyệt đối và tương đối

Một helper minh họa:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absTolerance,
        double relTolerance
) {
    if (absTolerance < 0 || relTolerance < 0
            || !Double.isFinite(absTolerance)
            || !Double.isFinite(relTolerance)) {
        throw new IllegalArgumentException("Tolerance sai");
    }

    if (!Double.isFinite(expected)
            || !Double.isFinite(actual)) {
        return false;
    }

    double difference = Math.abs(expected - actual);
    double scale = Math.max(
            Math.abs(expected),
            Math.abs(actual)
    );

    return difference <= absTolerance
            + relTolerance * scale;
}
```

Đây là công thức thực dụng cho **khoảng giá trị hữu hạn có độ lớn được kiểm soát**. Với số cực lớn, `expected - actual` hoặc phép tính tolerance có thể overflow; với dữ liệu sát subnormal hoặc trường hợp cần đo ULP, cần helper được thiết kế kỹ hơn. Trường hợp `expected=actual=0` nên dùng absolute tolerance.

**Không chọn một epsilon toàn cục cho mọi đại lượng.** Sai số cho tọa độ tính bằng mét, tổng doanh thu, xác suất hoặc tích vô hướng có quy mô khác nhau.

### 19.3. So sánh từng bit

```java
boolean sameBits =
        Double.doubleToRawLongBits(expected)
                == Double.doubleToRawLongBits(actual);
```

`doubleToRawLongBits` giữ nguyên bit pattern, kể cả payload của NaN nếu có. `Double.doubleToLongBits` có xử lý canonical NaN; cần biết muốn so kiểu nào. Với yêu cầu bitwise, `-0.0` và `+0.0` là khác nhau.

Đối với nhiều kết quả hợp lệ về số học, so từng bit là quá chặt. Đối với một giao thức replay cần bitwise, chỉ so tolerance lại là quá lỏng.

## 20. Số nguyên, fixed-point và BigDecimal

Nếu đại lượng có tính **rời rạc/chính xác** như số lượt hoàn thành, tiền tệ theo đơn vị nhỏ nhất, số item hoặc tồn kho, không nên mặc định dùng `double`.

### 20.1. Dùng số nguyên cho count

```java
long totalItems = 0L;
totalItems = Math.addExact(totalItems, batchCount);
```

Trong miền không overflow, cộng số nguyên có tính kết hợp theo toán học. `Math.addExact` phát hiện overflow thay vì để kết quả wrap im lặng. Khi đổi cách phân nhóm, **điểm phát hiện overflow** có thể khác nếu dữ liệu có dấu đối nhau và intermediate sum vượt miền mặc dù tổng cuối hợp lệ; phải thiết kế miền và loại dữ liệu đủ rộng.

### 20.2. Fixed-point cho dữ liệu tiền tệ

Nếu tiền được tính bằng đồng nhỏ nhất/cents, có thể lưu số nguyên:

```text
priceCents = 1299
quantity   = 3
```

Phải kiểm soát overflow, quy tắc làm tròn khi tỷ lệ/thuế không phải integer và giới hạn miền. Không phải mọi phép tính tài chính có thể biểu diễn bằng một thang fixed-point duy nhất mà không cần rounding.

### 20.3. `BigDecimal` và quy tắc decimal

Trong Java:

```java
BigDecimal amount =
        new BigDecimal("0.10")
                .add(new BigDecimal("0.20"));

System.out.println(amount); // 0.30
```

`BigDecimal` tránh sai số **biểu diễn nhị phân của số thập phân đầu vào** nếu đầu vào được dựng đúng, nhưng các phép chia và làm tròn vẫn cần `MathContext` hoặc `RoundingMode` theo nghiệp vụ. Đồng thời nó có chi phí CPU/memory lớn hơn phép toán primitive.

**Đừng dùng `new BigDecimal(0.1)` nếu muốn biểu diễn đúng số thập phân `0.1` từ hợp đồng đầu vào.** Constructor đó biểu diễn đúng giá trị binary64 đã lưu, khác với mục tiêu decimal ban đầu.

## 21. SIMD, vector API và hợp đồng hiệu năng

Một vòng xử lý số:

```java
for (int i = 0; i < n; i++) {
    result[i] = left[i] + right[i];
}
```

có các phép toán độc lập theo phần tử; SoA giúp truy cập liên tiếp, có thể thuận lợi cho SIMD.

Một reduction:

```java
double sum = 0.0;
for (int i = 0; i < n; i++) {
    sum += values[i];
}
```

có một accumulator mang phụ thuộc qua các iteration. Việc tái cấu trúc thành nhiều lane hoặc cây để khai thác song song có thể làm đổi thứ tự tính toán.

### 21.1. Java Vector API không phải mặc định của mọi dự án

JDK có các API vector chuyên biệt ở những trạng thái phát triển khác nhau qua các phiên bản. **Không được giả định** một mã Java 17 bình thường có sẵn một API Vector ổn định mà không cần module/cấu hình tương ứng. Bài này dùng Java 17 tiêu chuẩn để minh họa ngữ nghĩa số học, không dựa trên Vector API incubator.

Nếu dự án dùng một API SIMD cụ thể, phải xem tài liệu **đúng phiên bản đang triển khai**, đặc biệt semantics của reduction, mask, NaN, signed zero và FMA. Các chi tiết này có thể khác giữa API/runtimes.

### 21.2. Đừng hi sinh tính đúng đắn chỉ vì lane lớn

Một kernel nhanh hơn nhưng cho kết quả vượt tolerance hoặc vi phạm invariant không phải tối ưu thành công. Ngược lại, nếu contract cho phép tolerance rõ ràng, có thể chấp nhận thay đổi thứ tự tính để đạt throughput tốt.

**Tối ưu phải gắn với hợp đồng đầu ra.** Đây là bước kết nối giữa tư duy dữ liệu và quyết định dùng SIMD.

## 22. Quy trình thiết kế một reduction ổn định và có thể đo

Một quy trình thực hành:

**Bước 1 — Phát biểu đầu vào.** Miền giá trị? Có số âm, NaN, vô cực, subnormal, số rất lớn/nhỏ? Dữ liệu có thể bị sửa trong lúc tính không?

**Bước 2 — Phát biểu kết quả.** Cần số gần đúng, tolerance, bitwise reproducibility hay kết quả nghiệp vụ theo invariant?

**Bước 3 — Chọn baseline rõ ràng.** Ví dụ tổng tuần tự `double` theo thứ tự xác định, với chính sách lỗi dữ liệu.

**Bước 4 — Chuẩn bị bộ tham chiếu.** Với các `double` hữu hạn đã có, có thể dùng `BigDecimal` exact conversion làm oracle trên tập test nhỏ; hoặc dùng thuật toán độ chính xác cao khi quy mô lớn.

**Bước 5 — Thử biến thể.** Pairwise, compensated, bốn accumulator, partition cố định, FMA, vector kernel nếu môi trường hỗ trợ.

**Bước 6 — Đo sai số.** Trên dữ liệu phân bố thực và adversarial; dùng absolute/relative error, ULP khi phù hợp, số lần vi phạm invariant.

**Bước 7 — Đo hiệu năng.** Throughput, latency, allocations, cache behavior, memory peak và phần chi phí chuẩn bị batch/reorder.

**Bước 8 — Thử reproducibility.** Chạy nhiều lần, đổi thread count, batch size, thứ tự dữ liệu và phần cứng nếu yêu cầu sản phẩm.

**Bước 9 — Đưa lựa chọn vào contract.** Tài liệu hóa thuật toán, tolerance, xử lý giá trị đặc biệt, phiên bản và điều kiện đổi implementation.

### 22.1. Không chỉ benchmark tính tổng trên mảng nhỏ

Một benchmark có thể bị lệch khi:

- Dữ liệu đủ nhỏ để vừa hoàn toàn trong cache.
- JIT loại bỏ phép tính vì kết quả không được dùng.
- Mọi giá trị là số dương nhỏ nên các thuật toán ít khác nhau.
- Chỉ đo hot kernel, bỏ qua sort, copy hoặc tạo batch.
- Tập số có cấu trúc lặp dễ dự đoán hơn dữ liệu sản phẩm.
- Dùng một lần `System.nanoTime()` mà không warmup.

**JMH** phù hợp để đo các microbenchmark Java, nếu dự án có môi trường xây dựng và cấu hình đúng. Nên đo nhiều iteration, fork, input size và phân bố dữ liệu; tiêu thụ kết quả để tránh dead-code elimination.

### 22.2. Benchmark cần báo cả sai số lẫn tốc độ

| Phương án | Items/s | P95 latency | Max absolute error | Vi phạm invariant | Bitwise ổn định |
| --- | --- | --- | --- | --- | --- |
| Sequential baseline | Đo | Đo | Đo | Đo | Kiểm chứng |
| Four accumulators | Đo | Đo | Đo | Đo | Kiểm chứng |
| Pairwise | Đo | Đo | Đo | Đo | Kiểm chứng |
| Neumaier | Đo | Đo | Đo | Đo | Kiểm chứng |
| Parallel fixed tree | Đo | Đo | Đo | Đo | Kiểm chứng |
| SIMD/vector-specific | Đo | Đo | Đo | Đo | Kiểm chứng |

Không tự điền “nhanh hơn” hoặc “chính xác hơn” khi chưa có phép đo. Một lựa chọn tốt có thể không phải lựa chọn throughput cao nhất, mà là lựa chọn **đáp ứng tất cả điều kiện đầu ra với chi phí hợp lý nhất**.

## 23. Sai lầm thường gặp

**1. Coi cộng `double` là kết hợp.** `(a+b)+c` và `a+(b+c)` có thể khác.

**2. Kết luận JVM tự ý re-associate mọi reduction.** Java 17 có semantics chặt; cần xác định việc thay đổi đến từ source, thư viện hay một API khác.

**3. Đánh đồng SIMD và nhiều accumulator.** Unrolling/lane scalar có thể chưa dùng vector instruction.

**4. Nghĩ đổi AoS sang SoA luôn đổi kết quả số học.** Nếu mỗi entity vẫn thực hiện cùng phép toán và thứ tự, kết quả có thể giữ nguyên.

**5. Nghĩ chuyển sang SoA không bao giờ đổi kết quả.** Nếu đồng thời sort/reorder/parallelize hoặc thay bằng FMA, số học có thể khác.

**6. Chỉ kiểm tra số thực bằng `==` nhưng contract là gần đúng.** Dễ tạo test sai thất bại khi thuật toán hợp lệ đổi thứ tự.

**7. Dùng một epsilon chung cho mọi đại lượng.** Sai số cần quy mô và ý nghĩa nghiệp vụ.

**8. Chỉ dùng sai số tương đối khi kết quả gần 0.** Tỷ lệ có thể rất lớn hoặc không xác định.

**9. Cho rằng pairwise hoặc Kahan luôn cho kết quả chính xác.** Đây là chiến lược giảm sai số, không phải phép tính vô hạn độ chính xác.

**10. Cho rằng FMA luôn bitwise giống phép nhân cộng riêng.** FMA làm tròn theo một bước khác.

**11. Tạo `BigDecimal` từ `double` khi muốn giá trị decimal gốc.** Phải phân biệt tham chiếu binary và hợp đồng decimal.

**12. Bỏ qua NaN/vô cực/signed zero.** Có thể làm hỏng invariant và so sánh.

**13. Chia batch rồi reduce theo worker hoàn thành.** Scheduling có thể tạo thứ tự gộp không xác định.

**14. Reorder một cột SoA mà quên cột khác.** Đây là lỗi alignment dữ liệu, không phải sai số floating-point.

**15. Chỉ đo tốc độ, không đo sai số.** Một thuật toán nhanh nhưng sai contract không thể được chọn.

**16. Kiểm thử chỉ với số dương nhỏ.** Không phát hiện cancellation và dữ liệu adversarial.

**17. Dùng tổng số thực cho count hoặc tiền tệ mà bỏ qua yêu cầu chính xác.** Cân nhắc integer, fixed-point hoặc decimal.

**18. Giả định GPU/CPU/native có cùng phép làm tròn và chế độ subnormal.** Phải kiểm chứng contract của mỗi runtime.

## 24. Bài tập thực hành

### 24.1. Bài 1 — Chứng minh không kết hợp

Cho:

```text
a = 1e16
b = -1e16
c = 1.0
```

1. Tính `(a+b)+c` và `a+(b+c)` theo `double`.
2. Xác định chính xác bước nào làm mất giá trị nhỏ.
3. Dùng `Math.ulp(1e16)` để giải thích.
4. Nếu thay `double` bằng `float`, hiện tượng xảy ra ở độ lớn nào?

**Gợi ý:** `Math.ulp(1e16)` là `2.0`. Với `float`, có thể dùng ví dụ gần `2^24`.

### 24.2. Bài 2 — So sánh các reduction

Chạy `NumericalOrderingDemo` với:

```text
[1e16, 1, -1e16, 1, 1, 1, 1, 1]
```

Ghi:

- Sequential.
- Four-lane.
- Pairwise.
- Neumaier.
- `exactStoredDoubleSum`.

Sau đó đảo thứ tự dữ liệu, thử `Arrays.sort` và so kết quả. **Không giả định một thuật toán luôn tốt nhất**; tìm thêm ít nhất hai vector khiến sai số thay đổi.

**Gợi ý:** bộ dữ liệu tham chiếu có tổng chính xác bằng 6.

### 24.3. Bài 3 — Đổi batch size

Cho 16 giá trị gồm những số lớn dương/âm triệt tiêu và nhiều hiệu chỉnh nhỏ:

```text
[1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1,
 1e16, 1, -1e16, 1]
```

Hãy:

1. Tính tổng toán học của các giá trị đã lưu.
2. Chia thành batch size 2, 4, 8, 16.
3. Cộng tuần tự trong mỗi batch rồi cộng partial sums từ trái sang phải.
4. So kết quả giữa các batch size.
5. Thiết kế một cây gộp cố định để tái lập kết quả.

**Gợi ý:** tổng toán học là 8; một số cách nhóm có thể làm mất các số 1.

### 24.4. Bài 4 — Dot product và FMA

Viết hai hàm:

```java
static double dotSeparate(double[] a, double[] b)
static double dotFma(double[] a, double[] b)
```

Trong bản FMA dùng `Math.fma(a[i], b[i], sum)`.

Kiểm thử:

- Hai vector nhỏ có tích dương.
- Các tích dương/âm gần triệt tiêu.
- Một tích có độ lớn rất lớn và một hiệu chỉnh nhỏ.
- Input chứa NaN hoặc Infinity theo chính sách bạn chọn.

So với oracle độ chính xác cao trên vector hữu hạn ngắn. Ghi rõ **khi nào phép FMA đổi kết quả** và vì sao kết quả khác không tự đồng nghĩa với bug.

### 24.5. Bài 5 — Xây hàm so sánh theo tolerance

Viết helper:

```text
nearlyEqual(expected, actual, absTol, relTol)
```

Định nghĩa riêng cho:

- Kết quả gần 0.
- Kết quả rất lớn.
- NaN.
- Positive/negative infinity.
- Positive/negative zero.

Hãy giải thích vì sao `Double.doubleToRawLongBits` phục vụ mục tiêu khác với `nearlyEqual`.

### 24.6. Bài 6 — ECS và thứ tự thực thi

Một physics system có:

```text
entityId -> impulse
totalImpulse = sum(impulse)
```

Sau swap-remove và sort theo archetype, thứ tự entity thay đổi.

1. Tính tổng trước/sau với những impulse có dấu trái nhau.
2. Kiểm tra **mọi entity ID vẫn liên kết với impulse đúng**.
3. Phân biệt lỗi alignment và sai khác do rounding.
4. Chọn chính sách reduction nếu replay phải bitwise.
5. Nếu system có thao tác phụ thuộc entity trước, reorder có còn hợp lệ không?

### 24.7. Bài 7 — Ma trận và tile

Một thuật toán nhân ma trận thực hiện `C[i][j] += A[i][k] * B[k][j]`.

1. Chọn ba tile size để benchmark.
2. Phân biệt thay thứ tự cặp `(i,j)` độc lập với thay thứ tự k của mỗi output.
3. Đo sai số từng phần tử so với tham chiếu.
4. Thử dữ liệu có cancellation mạnh.
5. Theo dõi throughput, memory traffic và sai số tối đa.

**Gợi ý:** một tối ưu locality có thể giữ nguyên thứ tự k, hoặc có thể thay cây cộng nếu tích lũy partial theo block.

### 24.8. Bài 8 — Chính sách số học trong API

Thiết kế contract cho API tổng hợp điểm học viên từ các worker:

```json
{
  "courseId": 501,
  "metric": "averageScore",
  "value": 0.0,
  "asOf": "2026-01-01T00:00:00Z"
}
```

Xác định:

1. Input score hợp lệ thuộc miền nào?
2. Có cho phép NaN/Infinity không?
3. Tổng/average dùng decimal, integer hay double?
4. Kết quả có cần bitwise reproducible qua nhiều worker không?
5. Tolerance hoặc rounding khi hiển thị là gì?
6. Lưu `count`, `sum` và version để đối soát thế nào?

**Gợi ý:** đối với count, dùng số nguyên; đối với average, mô tả rõ cách chia/làm tròn và nguồn dữ liệu.

## 25. Câu hỏi tự kiểm tra

1. Vì sao nhiều số thập phân không có biểu diễn chính xác trong binary64?
2. `float` và `double` khác nhau bao nhiêu bit significand?
3. `Math.ulp(1e16)` nói gì về phép cộng thêm `1.0`?
4. Vì sao `(a+b)+c` có thể khác `a+(b+c)`?
5. Sai số biểu diễn khác sai số làm tròn như thế nào?
6. Cancellation có nguy hiểm hơn khi tổng thực gần 0 không?
7. Số điều kiện của phép tổng phản ánh tính nhạy ra sao?
8. Thay đổi số accumulator có thể làm đổi kết quả reduction vì sao?
9. SIMD elementwise addition và SIMD horizontal reduction khác nhau ở điều gì?
10. Vì sao không được khẳng định JVM luôn tự ý reorder phép cộng?
11. Pairwise sum có luôn chính xác hơn sequential không?
12. Kahan và Neumaier giảm sai số bằng ý tưởng gì?
13. `Math.fma` khác `a*b+c` ở số lần làm tròn ra sao?
14. `new BigDecimal(0.1)` khác `BigDecimal.valueOf(0.1)` ở mục đích nào?
15. Vì sao `Double.NaN == Double.NaN` trả false?
16. `+0.0` và `-0.0` có thể tạo hệ quả gì?
17. Đổi batch size ảnh hưởng cây reduction thế nào?
18. Cần làm gì để giảm tính không xác định khi gộp partial theo nhiều worker?
19. Khi sort SoA, điều gì phải đúng ngoài tolerance số học?
20. Khi nào nên chọn bitwise reproducibility thay vì tolerance?
21. Vì sao tolerance tuyệt đối quan trọng khi kết quả gần 0?
22. Có nên dùng `double` để đếm số event hoặc lưu số tiền cần chính xác không?
23. Tại sao CPU tile size và transport batch size có thể khác nhau?
24. Một benchmark chọn reduction nên báo những chỉ số nào ngoài tốc độ?

## 26. Tổng kết

**Sai số số thực và thay đổi thứ tự thực hiện phép tính** là một vấn đề thiết kế quan trọng trong vòng lặp, batch và SIMD. `float`/`double` có độ chính xác hữu hạn, phép toán được làm tròn, và phép cộng thường **không kết hợp**. Đổi cách đặt ngoặc, chia thành các partial sums, dùng nhiều accumulator, thay thứ tự gộp worker hoặc dùng FMA đều có thể khiến kết quả khác, dù công thức toán học vẫn cùng một tổng.

Không có một thuật toán tổng nào luôn tối ưu cho mọi dữ liệu. **Sequential, pairwise, compensated summation, FMA và decimal arithmetic** có những đánh đổi khác nhau về sai số, độ phức tạp, throughput và khả năng tái lập. Cần phân biệt lỗi làm tròn hợp lệ với lỗi dữ liệu bị gắn nhầm ID, bỏ sót phần tử, race condition hoặc vi phạm invariant nghiệp vụ.

Theo tư duy **Data Oriented Programming**, hãy định nghĩa **hợp đồng số học, quyền sở hữu dữ liệu và ranh giới xử lý** trước khi tối ưu layout, ECS, locality, xử lý theo lô hay SIMD. Kiểm thử trên dữ liệu thông thường lẫn adversarial, đo cả **sai số, tính tái lập và tốc độ toàn pipeline**, rồi chỉ áp dụng phép biến đổi đạt ngưỡng chất lượng đã đặt ra. **Kết quả nhanh hơn chỉ có ý nghĩa khi vẫn đúng theo hợp đồng đầu ra.**
