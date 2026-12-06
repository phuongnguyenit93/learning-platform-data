# Math.log10 và căn bậc ba bằng Math.cbrt

## 1. Hai phép toán và bài toán thực tế

`Math.log10(double)` và `Math.cbrt(double)` là hai hàm toán học chuẩn của Java, được bổ sung từ Java 5 và vẫn được dùng trong Java hiện đại.

- `Math.log10(x)` tính logarithm cơ số 10 của một giá trị double. Hàm này hữu ích khi làm việc với thang đo logarit, bậc độ lớn, tỷ lệ tăng giảm hoặc decibel.
- `Math.cbrt(x)` tính căn bậc ba thực của một giá trị double. Hàm này hữu ích khi suy ra cạnh từ thể tích hình lập phương hoặc giải bài toán có lũy thừa bậc ba.

Hai hàm nhận và trả về `double`. Chúng xử lý các giá trị đặc biệt theo quy tắc floating-point của Java; vì thế cần hiểu miền xác định, NaN, vô cực, signed zero và sai số trước khi đưa kết quả vào logic nghiệp vụ.

## 2. Math.log10 tính logarithm cơ số 10

Với số thực dương $x$, logarithm cơ số 10 là số $y$ thỏa mãn:

\[
10^y = x
\]

Trong Java:

```java
double result = Math.log10(1000.0);
System.out.println(result); // 3.0
```

Một số giá trị tham chiếu:

| x | log10(x) về mặt toán học |
|---:|---:|
| 1 | 0 |
| 10 | 1 |
| 100 | 2 |
| 1,000 | 3 |
| 0.1 | -1 |
| 0.01 | -2 |

Với $x > 1$, kết quả dương; với $0 < x < 1$, kết quả âm. Khi $x = 1$, kết quả là dương zero.

Logarithm cơ số 10 không xác định trong tập số thực với số âm. Java biểu diễn trường hợp này bằng `NaN` theo quy tắc floating-point.

## 3. Miền xác định và các giá trị đặc biệt của Math.log10

`Math.log10` có các hành vi quan trọng sau:

| Đầu vào | Kết quả |
|---|---|
| NaN | NaN |
| Giá trị âm, kể cả âm vô cực | NaN |
| +0.0 hoặc -0.0 | -Infinity |
| 1.0 | +0.0 |
| +Infinity | +Infinity |
| Số hữu hạn dương | Logarithm cơ số 10 của số đó |

Ví dụ:

```java
System.out.println(Math.log10(0.0));                      // -Infinity
System.out.println(Math.log10(-0.0));                     // -Infinity
System.out.println(Math.log10(-5.0));                     // NaN
System.out.println(Math.log10(Double.POSITIVE_INFINITY)); // Infinity
System.out.println(Math.log10(Double.NaN));               // NaN
```

Điểm dễ nhầm: zero không tạo ra NaN. Khi tiến dần về 0 từ phía dương, logarithm giảm không giới hạn; Java trả về âm vô cực cho cả +0.0 và -0.0.

Nếu ứng dụng yêu cầu đầu vào là số dương hữu hạn, cần kiểm tra điều kiện đó trước khi dùng kết quả. Không nên để -Infinity hoặc NaN âm thầm đi vào bước tính tiếp theo.

## 4. Math.cbrt tính căn bậc ba thực

Căn bậc ba của $x$ là số $y$ thỏa mãn:

\[
y^3 = x
\]

Khác căn bậc hai trong tập số thực, căn bậc ba tồn tại với cả số âm:

```java
System.out.println(Math.cbrt(8.0));    // 2.0
System.out.println(Math.cbrt(27.0));   // 3.0
System.out.println(Math.cbrt(-8.0));   // -2.0
System.out.println(Math.cbrt(0.0));    // 0.0
```

`Math.cbrt` trả về căn bậc ba thực, giữ dấu của đầu vào. Đây là lựa chọn trực tiếp và rõ nghĩa cho phép toán căn bậc ba trên double.

## 5. Các giá trị đặc biệt của Math.cbrt

`Math.cbrt` xử lý giá trị đặc biệt như sau:

| Đầu vào | Kết quả |
|---|---|
| NaN | NaN |
| +Infinity | +Infinity |
| -Infinity | -Infinity |
| +0.0 | +0.0 |
| -0.0 | -0.0 |
| Số hữu hạn dương | Căn bậc ba dương |
| Số hữu hạn âm | Căn bậc ba âm |

Ví dụ:

```java
System.out.println(Math.cbrt(Double.NaN));                // NaN
System.out.println(Math.cbrt(Double.POSITIVE_INFINITY));  // Infinity
System.out.println(Math.cbrt(Double.NEGATIVE_INFINITY));  // -Infinity
System.out.println(Math.cbrt(-0.0));                      // -0.0
```

Với đầu vào hữu hạn, căn bậc ba vẫn hữu hạn. Hàm cũng xử lý được các giá trị rất nhỏ và rất lớn trong miền double mà không cần tự nhân đầu vào ba lần.

Signed zero có thể quan sát bằng `Double.doubleToRawLongBits` nếu chương trình thực sự cần phân biệt dấu của zero. Trong đa số nghiệp vụ, +0.0 và -0.0 được xem là cùng giá trị số.

## 6. Vì sao không thay Math.cbrt bằng Math.pow(x, 1.0 / 3.0)?

Cách viết `Math.pow(x, 1.0 / 3.0)` có vẻ tương đương về mặt đại số, nhưng không có cùng semantics với căn bậc ba thực cho mọi đầu vào.

```java
double x = -8.0;

System.out.println(Math.cbrt(x));          // -2.0
System.out.println(Math.pow(x, 1.0 / 3.0)); // NaN
```

`Math.pow` xử lý số mũ phân số theo quy tắc lũy thừa double. Một cơ số âm với số mũ không nguyên thường cho NaN, trong khi căn bậc ba thực của số âm là số âm.

Ngay cả với đầu vào dương, phép tính `1.0 / 3.0` chỉ là số double gần đúng; phép pow không nhất thiết cho cùng kết quả hoặc sai số như hàm chuyên dụng.

Dùng `Math.cbrt` khi ý định là căn bậc ba. Dùng `Math.pow` cho lũy thừa tổng quát theo semantics của API.

## 7. Không nhầm Math.cbrt với Math.sqrt

`Math.sqrt` tính căn bậc hai, còn `Math.cbrt` tính căn bậc ba:

```java
double value = 64.0;

System.out.println(Math.sqrt(value)); // 8.0
System.out.println(Math.cbrt(value)); // 4.0
```

Với số âm, `Math.sqrt` trả NaN trong số học double thực, còn `Math.cbrt` trả căn bậc ba âm:

```java
System.out.println(Math.sqrt(-64.0)); // NaN
System.out.println(Math.cbrt(-64.0)); // -4.0
```

Hãy chọn hàm theo bậc căn của bài toán. Không dùng sqrt hoặc pow với số mũ phân số để mô phỏng cbrt khi API chuyên dụng đã có.

## 8. Đổi logarithm sang cơ số khác

Java cung cấp `Math.log` cho logarithm tự nhiên (cơ số e) và `Math.log10` cho cơ số 10. Không có một overload tổng quát nhận cơ số; có thể dùng công thức đổi cơ số:

$log_b(x) = ln(x) / ln(b)$

Ví dụ:

```java
public final class LogBaseExample {
    static double logBase(double value, double base) {
        if (Double.isNaN(value) || Double.isInfinite(value) || value <= 0.0
                || Double.isNaN(base) || Double.isInfinite(base)
                || base <= 0.0 || base == 1.0) {
            throw new IllegalArgumentException("Invalid logarithm input");
        }

        return Math.log(value) / Math.log(base);
    }

    public static void main(String[] args) {
        System.out.println(logBase(8.0, 2.0));     // gần 3.0
        System.out.println(logBase(100.0, 10.0));  // gần 2.0
    }
}
```

Cần kiểm tra miền đầu vào: `value` phải dương và `base` phải dương, khác 1. Nếu cần cơ số 10, ưu tiên `Math.log10(value)` thay vì tự tính `Math.log(value) / Math.log(10)`. Hàm chuyên dụng thể hiện ý định rõ và có thể có đặc tính độ chính xác tốt hơn.

## 9. Tính log10 của tỷ lệ và đại lượng có đơn vị

Logarithm chỉ áp dụng cho đại lượng không thứ nguyên. Khi tính logarithm của tỷ lệ, hãy chia cho giá trị tham chiếu cùng đơn vị trước:

```java
double measuredPower = 50.0;
double referencePower = 1.0;

double ratio = measuredPower / referencePower;
double decibels = 10.0 * Math.log10(ratio);

System.out.println(decibels); // khoảng 16.9897 dB
```

Với tỷ lệ công suất, hệ số thường là 10; với tỷ lệ biên độ trong điều kiện phù hợp, công thức thường dùng hệ số 20. Công thức cụ thể phụ thuộc định nghĩa đại lượng và giả định vật lý.

Không gọi `Math.log10` trực tiếp trên một số đo có đơn vị rồi diễn giải kết quả như một đại lượng vật lý. Hãy chuẩn hóa thành tỷ lệ với giá trị tham chiếu trước.

## 10. Ứng dụng log10 cho bậc độ lớn

Logarithm cơ số 10 giúp biểu diễn các giá trị trải trên nhiều bậc độ lớn:

```java
double bytes = 1_000_000.0;
double decimalOrder = Math.log10(bytes);

System.out.println(decimalOrder); // 6.0
```

Nếu cần xác định số bậc 10 gần đúng, log10 là phép biến đổi phù hợp. Tuy nhiên, không nên ép kết quả về int bằng cách cast nếu cần quy tắc làm tròn rõ ràng.

Ví dụ, `Math.floor(Math.log10(x))` có thể dùng để tìm số mũ nguyên của lũy thừa 10 nhỏ nhất không vượt quá x, với điều kiện x dương hữu hạn và xử lý các biên số thực cẩn thận.

Không dùng log10 để đếm chữ số của một số nguyên lớn khi có nguy cơ sai lệch sát lũy thừa 10; với số nguyên, có thể dùng phép chia nguyên hoặc biểu diễn chuỗi theo yêu cầu.

## 11. Căn bậc ba trong bài toán thể tích

Nếu một khối lập phương có thể tích $V$, độ dài cạnh $a$ thỏa mãn $a^3 = V$. Do đó:

\[
a = \sqrt[3]{V}
\]

Ví dụ:

```java
double volume = 125.0;
double side = Math.cbrt(volume);

System.out.println(side); // 5.0
```

Trong mô hình toán học, căn bậc ba của thể tích âm vẫn được tính, nhưng một thể tích hình học vật lý thường phải không âm. Hãy kiểm tra điều kiện nghiệp vụ riêng thay vì dựa vào việc Math.cbrt có thể xử lý số âm.

## 12. Tránh tự nhân ba lần để kiểm tra căn bậc ba

Có thể kiểm tra sơ bộ kết quả bằng cách lập phương lại:

```java
double value = 125.0;
double root = Math.cbrt(value);
double reconstructed = root * root * root;

System.out.println(root);
System.out.println(reconstructed);
```

Tuy nhiên, phép nhân lại cũng có sai số floating-point. Với giá trị lớn, phép lập phương có thể overflow; với giá trị rất nhỏ, phép nhân có thể underflow về zero.

Không yêu cầu `reconstructed == value` cho mọi double. Nếu cần kiểm tra gần đúng, hãy dùng tolerance phù hợp với miền dữ liệu hoặc so sánh theo ulp trong bài toán số học đã xác định.

## 13. Độ chính xác và sai số của Math.log10, Math.cbrt

Hai hàm trả về `double` nên kết quả thường là xấp xỉ biểu diễn toán học thực. Theo hợp đồng API Java, kết quả của các hàm này nằm trong phạm vi sai số tối đa một ulp so với kết quả chính xác; kết quả cũng phải có tính bán đơn điệu theo đặc tả.

`ulp` (unit in the last place) là khoảng cách giữa một giá trị floating-point và giá trị biểu diễn kế tiếp ở độ lớn tương ứng.

Điều đó không có nghĩa kết quả luôn chính xác tuyệt đối hoặc phép tính ghép nhiều bước không tích lũy sai số. Ví dụ, lấy log10 rồi nhân/chia tiếp vẫn có thể làm sai số tổng tăng.

Với kiểm thử số học:

- Không mặc định so sánh double bằng `==` cho mọi đầu vào.
- Chọn sai số tuyệt đối và tương đối theo miền giá trị.
- Kiểm tra riêng NaN, vô cực, zero và giá trị biên.
- Với yêu cầu tái lập kết quả giữa nền tảng, cân nhắc StrictMath.

## 14. So sánh gần đúng bằng tolerance

Một mẫu kiểm tra phổ biến kết hợp sai số tuyệt đối và tương đối:

```java
static boolean nearlyEqual(
        double actual,
        double expected,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return false;
    }

    if (actual == expected) {
        return true; // Bao gồm hai vô cực cùng dấu và signed zero.
    }

    if (Double.isInfinite(actual) || Double.isInfinite(expected)) {
        return false;
    }

    double difference = Math.abs(actual - expected);
    double scale = Math.max(Math.abs(actual), Math.abs(expected));

    return difference <= absoluteTolerance
            + relativeTolerance * scale;
}
```

Sai số tuyệt đối giúp kiểm tra vùng gần zero; sai số tương đối giúp kiểm tra giá trị lớn. Các ngưỡng phải xuất phát từ yêu cầu của ứng dụng, không lấy một epsilon tùy tiện áp dụng cho mọi đại lượng.

Đối với NaN, phép so sánh gần đúng luôn trả false theo chính sách trong ví dụ. Nếu nghiệp vụ cần coi hai NaN là cùng trạng thái thiếu/không hợp lệ, hãy xử lý trạng thái đó riêng.

## 15. StrictMath khi cần kết quả tái lập

`Math` được tối ưu cho hiệu năng và độ chính xác theo hợp đồng API. `StrictMath` cung cấp các hàm tương ứng với yêu cầu kết quả có thể tái lập bit-for-bit giữa các triển khai Java theo đặc tả của lớp này.

Ví dụ:

```java
double value = 123.456;

double fastLog = Math.log10(value);
double reproducibleLog = StrictMath.log10(value);

double fastRoot = Math.cbrt(value);
double reproducibleRoot = StrictMath.cbrt(value);
```

Trong đa số ứng dụng thông thường, `Math` là lựa chọn phù hợp. Dùng `StrictMath` khi kết quả phải tái lập giữa môi trường chạy, ví dụ kiểm thử tham chiếu, thuật toán cần tính nhất quán xuyên nền tảng hoặc dữ liệu kết quả được so sánh bit-level.

Không giả định Math và StrictMath luôn trả cùng bit pattern cho mọi đầu vào; mục đích của StrictMath là cung cấp hợp đồng tái lập mạnh hơn.

## 16. Giá trị rất nhỏ, rất lớn và subnormal

`double` có miền biểu diễn hữu hạn. Các giá trị dương rất nhỏ có thể là subnormal; các giá trị lớn gần giới hạn có thể tiến tới vô cực khi phép tính vượt miền.

`Math.log10` nhận số dương hữu hạn, kể cả số subnormal dương. Giá trị logarit của chúng là số âm hữu hạn, không phải tự động thành NaN.

`Math.cbrt` có thể tính căn bậc ba của số rất nhỏ hoặc rất lớn mà không cần nhân đầu vào với chính nó. Căn bậc ba làm giảm độ lớn theo lũy thừa ba nên kết quả của một double hữu hạn vẫn nằm trong miền hữu hạn.

Ví dụ khảo sát:

```java
double tiny = Double.MIN_VALUE;
double large = Double.MAX_VALUE;

System.out.println(Math.log10(tiny));
System.out.println(Math.cbrt(tiny));

System.out.println(Math.log10(large));
System.out.println(Math.cbrt(large));
```

Không hard-code các kết quả in ra với số chữ số cố định nếu không có yêu cầu độ chính xác cụ thể. Chú ý rằng `Double.MIN_VALUE` là số dương khác zero nhỏ nhất có thể biểu diễn, không phải giá trị âm nhỏ nhất.

## 17. Phân biệt Double.MIN_VALUE và Double.MIN_NORMAL

Hai hằng số này có ý nghĩa khác nhau:

- `Double.MIN_VALUE` là số dương khác zero nhỏ nhất (subnormal).
- `Double.MIN_NORMAL` là số dương nhỏ nhất ở miền normal. Hằng số này có từ Java 6; `Double.MIN_VALUE` có từ các phiên bản Java đầu tiên.

```java
System.out.println(Double.MIN_VALUE);
System.out.println(Double.MIN_NORMAL);

System.out.println(Math.log10(Double.MIN_VALUE));
System.out.println(Math.log10(Double.MIN_NORMAL));
```

Nhầm hai hằng số có thể khiến kiểm thử biên của log10 và cbrt không đúng. Khi cần kiểm tra giá trị rất nhỏ, hãy xác định đang quan tâm subnormal hay normal.

## 18. Kiểm tra input trước khi gọi Math.log10

Nếu nghiệp vụ yêu cầu logarit của một số dương hữu hạn, hãy kiểm tra điều kiện đó tường minh.

```java
static double safeLog10(double value) {
    if (Double.isNaN(value)
            || Double.isInfinite(value)
            || value <= 0.0) {
        throw new IllegalArgumentException(
                "Value must be positive and finite");
    }

    return Math.log10(value);
}
```

`Double.isFinite` có từ Java 8; trong code tương thích Java 5–7, điều kiện `!Double.isNaN(value) && !Double.isInfinite(value)` thể hiện kiểm tra finite.

Đừng chỉ kiểm tra `value < 0` vì zero cũng không thuộc miền logarit hữu hạn. Cũng đừng chỉ kiểm tra NaN; dương vô cực là một trường hợp đặc biệt khác.

## 19. Kiểm tra input căn bậc ba theo nghiệp vụ

Về toán học, `Math.cbrt` chấp nhận mọi double, kể cả số âm. Không cần từ chối số âm nếu bài toán cho phép căn bậc ba thực của chúng.

Nếu nghiệp vụ chỉ cho phép đại lượng không âm và hữu hạn, kiểm tra riêng:

```java
static double safeVolumeRoot(double volume) {
    if (Double.isNaN(volume)
            || Double.isInfinite(volume)
            || volume < 0.0) {
        throw new IllegalArgumentException(
                "Volume must be non-negative and finite");
    }

    return Math.cbrt(volume);
}
```

Điều kiện `volume < 0.0` không từ chối -0.0 vì so sánh -0.0 với 0.0 là false. Nếu hợp đồng cần loại cả negative zero, kiểm tra raw sign bit riêng; đa số bài toán thể tích không cần phân biệt hai dạng zero.

## 20. Định dạng kết quả để hiển thị

Kết quả Math là double; cách hiển thị nên tách khỏi phép tính. Có thể dùng `String.format` với Locale xác định:

```java
import java.util.Locale;

double value = Math.log10(250.0);

String display = String.format(Locale.ROOT, "%.6f", value);
System.out.println(display);
```

`Locale.ROOT` (có từ Java 6) giúp dấu thập phân ổn định khi output dùng cho log hoặc test không phụ thuộc locale máy. Nếu hiển thị cho người dùng, chọn locale giao diện phù hợp.

Đừng dùng chuỗi đã làm tròn để tiếp tục tính toán. Giữ giá trị double gốc cho các phép toán tiếp theo và chỉ format ở tầng hiển thị.

## 21. Không dùng Math.log10 để thay thế phép tính số nguyên chính xác

Logarithm là phép toán floating-point. Nếu mục tiêu là xác định số chữ số thập phân của một số nguyên lớn, dùng log10 có thể gặp sai số sát lũy thừa 10.

Với số nguyên kiểu long, có thể đếm chữ số bằng cách chuyển sang String hoặc dùng phép chia nguyên theo quy tắc rõ ràng. Với BigInteger, dùng biểu diễn thập phân hoặc thuật toán số nguyên phù hợp.

Tương tự, `Math.cbrt` trả về double và không phải phép lấy căn bậc ba nguyên chính xác. Nếu cần căn bậc ba nguyên của BigInteger hoặc số nguyên lớn, cần thuật toán số nguyên và kiểm tra điều kiện lập phương.

## 22. Ứng dụng kết hợp log10 và cbrt

Hai hàm có thể xuất hiện trong cùng một pipeline phân tích:

```java
double volume = 512.0;
double side = Math.cbrt(volume);

double sideMagnitude = Math.log10(side);

System.out.println("side=" + side);
System.out.println("log10(side)=" + sideMagnitude);
```

Ví dụ này suy ra kích thước cạnh từ thể tích rồi biểu diễn bậc độ lớn của cạnh theo logarit cơ số 10. Trong ứng dụng thực tế, cần thống nhất đơn vị và chỉ lấy logarithm của tỷ lệ không thứ nguyên nếu diễn giải kết quả theo vật lý.

Tách từng bước thành biến có tên giúp dễ kiểm tra miền giá trị và xác định bước nào sinh NaN hoặc vô cực.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi `Math.log10(0)` rồi mong nhận 0 | Nhận -Infinity | Kiểm tra x > 0 trước nếu cần kết quả hữu hạn |
| Gọi `Math.log10(x)` với x âm | Nhận NaN | Xác thực miền dương |
| Chỉ kiểm tra x < 0 | Bỏ sót zero và NaN | Kiểm tra positive finite |
| Dùng `Math.pow(x, 1.0 / 3.0)` cho x âm | Có thể nhận NaN | Dùng `Math.cbrt(x)` |
| Dùng `Math.sqrt` thay cbrt | Tính sai bậc căn | Chọn đúng hàm |
| So sánh kết quả double bằng `==` trong mọi trường hợp | Test mong manh do sai số | Dùng tolerance theo miền dữ liệu |
| Tự lập phương lại root để kiểm tra bằng tuyệt đối | Phép nhân lại cũng có sai số/overflow | Dùng tolerance và kiểm tra miền |
| Dùng `Math.log(x) / Math.log(10)` khi cần log10 | Tự ghép thêm phép tính và sai số | Ưu tiên `Math.log10(x)` |
| Dùng log10 cho số nguyên lớn để đếm chữ số | Có thể sai sát lũy thừa 10 | Dùng xử lý số nguyên/chuỗi |
| Nhầm `Double.MIN_VALUE` với `MIN_NORMAL` | Kiểm thử biên sai | Hiểu subnormal và normal |
| Dùng Math khi cần kết quả tái lập bit-level | Có thể khác bit giữa triển khai | Cân nhắc `StrictMath` |
| Format kết quả rồi dùng chuỗi đã làm tròn để tính tiếp | Mất độ chính xác | Chỉ format tại tầng hiển thị |

## 24. Bài thực hành

**Bối cảnh:** Xây một tiện ích phân tích số đo có thang độ lớn rộng và một công cụ suy ra kích thước từ thể tích. Dữ liệu có thể chứa zero, số âm, subnormal, vô cực hoặc NaN.

### Bài A — Logarithm cơ số 10

1. Tính log10 cho 1, 10, 100, 0.1 và 0.01.
2. Thử zero dương và zero âm.
3. Thử số âm, NaN và positive infinity.
4. Viết hàm safeLog10 chỉ chấp nhận số dương hữu hạn.
5. Giải thích kết quả tại x = 1 và x tiến về 0 từ phía dương.

### Bài B — Căn bậc ba

1. Tính cbrt cho 8, 27, 125 và các số âm tương ứng.
2. So sánh cbrt(-8) với pow(-8, 1.0 / 3.0).
3. Thử ±0.0, NaN và ±Infinity.
4. Viết hàm kiểm tra thể tích không âm hữu hạn.
5. Giải thích vì sao căn bậc ba của số âm vẫn có nghiệm thực.

### Bài C — Sai số floating-point

1. Tính log10 và cbrt cho giá trị không phải lũy thừa hoàn hảo.
2. Viết helper so sánh gần đúng bằng absolute/relative tolerance.
3. Thử các giá trị rất nhỏ và rất lớn.
4. Kiểm tra không dùng phép so sánh == tùy tiện.
5. Giải thích ulp và giới hạn độ chính xác của double.

### Bài D — Đổi cơ số và ứng dụng

1. Viết hàm logBase bằng Math.log.
2. Kiểm tra điều kiện cơ số dương và khác 1.
3. So sánh logBase(x, 10) với Math.log10(x).
4. Tính decibel từ tỷ lệ công suất và giá trị tham chiếu.
5. Nêu lý do logarithm cần áp dụng cho tỷ lệ không thứ nguyên.

### Bài E — Math và StrictMath

1. Tính cùng tập đầu vào bằng Math.log10 và StrictMath.log10.
2. Tính cùng tập đầu vào bằng Math.cbrt và StrictMath.cbrt.
3. So sánh giá trị và raw bits trên các runtime mục tiêu.
4. Xác định trường hợp ứng dụng cần tính tái lập xuyên nền tảng.
5. Chọn API phù hợp với yêu cầu hiệu năng và reproducibility.

**Tiêu chí hoàn thành:** chọn đúng log10/cbrt, giải thích miền xác định và giá trị đặc biệt, phân biệt cbrt với pow, xử lý sai số double, kiểm tra đầu vào theo nghiệp vụ và biết khi nào cần StrictMath.

## 25. Ghi nhớ trọng tâm

- `Math.log10(x)` tính logarithm cơ số 10; miền số thực hữu hạn yêu cầu x dương.
- `Math.log10(0.0)` và `Math.log10(-0.0)` trả -Infinity; đầu vào âm hoặc NaN trả NaN; +Infinity trả +Infinity.
- `Math.log10(1.0)` trả +0.0; giá trị trong khoảng 0 đến 1 cho kết quả âm.
- `Math.cbrt(x)` tính căn bậc ba thực và giữ dấu của số âm.
- `Math.cbrt(-8.0)` trả -2.0; không thay bằng `Math.pow(x, 1.0 / 3.0)` khi cần hỗ trợ số âm.
- `Math.cbrt` giữ signed zero và dấu của vô cực; NaN được truyền thành NaN.
- `Math.log10` và `Math.cbrt` trả double với sai số được giới hạn theo hợp đồng API; không mặc định kết quả tuyệt đối chính xác.
- Dùng tolerance phù hợp khi kiểm thử số thực; kiểm tra riêng NaN, Infinity và zero.
- Dùng `Math.log10` trực tiếp khi cần cơ số 10; đổi cơ số tổng quát bằng ln(x) / ln(base).
- Chỉ lấy logarit của tỷ lệ không thứ nguyên khi diễn giải đại lượng vật lý.
- Dùng `StrictMath` khi cần kết quả tái lập bit-for-bit theo đặc tả.
- `Double.MIN_VALUE` là số dương subnormal nhỏ nhất; `Double.MIN_NORMAL` là số dương normal nhỏ nhất.
- `Math.log10` và `Math.cbrt` là API từ Java 5, vẫn áp dụng trong Java hiện đại.

### Tài liệu tham khảo chuẩn

- [Java SE API — Math.log10](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#log10(double))
- [Java SE API — Math.cbrt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#cbrt(double))
- [Java SE API — StrictMath](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html)
- [Java SE API — Double](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html)
- [Java SE API — Math.ulp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#ulp(double))
