# Math.sinh, cosh và tanh

## 1. Ba hàm hyperbolic trong Java

Java cung cấp ba hàm hyperbolic cơ bản trong lớp `Math`:

- `Math.sinh(x)`: hyperbolic sine.
- `Math.cosh(x)`: hyperbolic cosine.
- `Math.tanh(x)`: hyperbolic tangent.

Cả ba nhận một `double` và trả về `double`. Các phương thức này được đưa vào từ Java 5 và vẫn có trong Java hiện đại. Chúng hữu ích trong toán học, mô hình vật lý, hình học, xử lý tín hiệu và một số thuật toán học máy.

Tên gọi có vẻ giống `sin`, `cos`, `tan`, nhưng đây là các hàm hyperbolic, không phải hàm lượng giác tròn. Miền giá trị, đồ thị và các đồng nhất thức của chúng khác nhau.

## 2. Định nghĩa bằng hàm mũ

Ba hàm được định nghĩa theo hàm mũ:

[
\sinh(x)=\frac{e^x-e^{-x}}{2}
]

[
\cosh(x)=\frac{e^x+e^{-x}}{2}
]

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
=\frac{e^x-e^{-x}}{e^x+e^{-x}}
]

Các công thức này hữu ích để hiểu toán học và suy ra tính chất. Trong code Java, nên gọi trực tiếp các phương thức `Math` thay vì tự ghép `Math.exp` theo công thức. Cách tính trực tiếp có thể gặp mất chính xác do triệt tiêu số gần nhau hoặc overflow ở miền giá trị lớn.

## 3. Cách gọi các phương thức Math

Các phương thức là static, nên gọi trực tiếp qua lớp `Math`:

~~~java
double x = 1.25;

double sinh = Math.sinh(x);
double cosh = Math.cosh(x);
double tanh = Math.tanh(x);

System.out.println("sinh = " + sinh);
System.out.println("cosh = " + cosh);
System.out.println("tanh = " + tanh);
~~~

Không cần tạo object `Math` và cũng không cần import vì `java.lang` được import tự động.

Nếu biến đầu vào là `int`, `long` hoặc `float`, Java có thể widening conversion sang `double` khi gọi phương thức. Kết quả vẫn là double. Các phương thức này không nhận trực tiếp `BigDecimal`; nếu ứng dụng dùng số thập phân chính xác tùy ý, cần xác định cách chuyển đổi và sai số trước khi gọi hàm double.

## 4. Đồ thị và tính chất của sinh(x)

Hyperbolic sine có công thức:

[
\sinh(x)=\frac{e^x-e^{-x}}{2}
]

Các tính chất quan trọng:

- Hàm lẻ: `sinh(-x) = -sinh(x)`.
- `sinh(0) = 0`.
- Tăng đơn điệu trên toàn trục số thực.
- Giá trị âm khi x âm và dương khi x dương.
- Khi x tăng lớn, sinh(x) tăng rất nhanh và có thể vượt miền biểu diễn của double.

Ví dụ:

~~~java
double positive = Math.sinh(2.0);
double negative = Math.sinh(-2.0);

System.out.println(positive > 0.0); // true
System.out.println(negative < 0.0); // true
double oddSymmetryError = Math.abs(negative + positive);
System.out.println(oddSymmetryError); // gần 0.0
~~~

Phép tính sai số minh họa tính lẻ mà không giả định hai kết quả double phải bằng tuyệt đối. Trong kiểm thử số thực tổng quát, nên dùng sai số dung sai thay vì dựa vào phép bằng tuyệt đối nếu phép tính có nhiều bước.

## 5. Đồ thị và tính chất của cosh(x)

Hyperbolic cosine có công thức:

[
\cosh(x)=\frac{e^x+e^{-x}}{2}
]

Các tính chất:

- Hàm chẵn: `cosh(-x) = cosh(x)`.
- `cosh(0) = 1`.
- Luôn không nhỏ hơn 1 trong toán học thực.
- Có giá trị nhỏ nhất tại x = 0.
- Giảm khi x tiến từ âm vô cùng về 0 và tăng khi x đi từ 0 đến dương vô cùng.
- Tăng rất nhanh theo độ lớn của x; với đầu vào đủ lớn, kết quả có thể overflow thành dương vô cùng.

Ví dụ:

~~~java
double left = Math.cosh(-1.5);
double right = Math.cosh(1.5);

System.out.println(left);
System.out.println(right);
System.out.println(Math.cosh(0.0)); // 1.0
~~~

Trong số học dấu phẩy động, giá trị tại x rất gần 0 có thể được làm tròn thành đúng 1.0. Điều đó phù hợp với độ chính xác hữu hạn của double; không nên kỳ vọng mọi x khác 0 đều tạo ra một biểu diễn double lớn hơn 1.

## 6. Đồ thị và tính chất của tanh(x)

Hyperbolic tangent là tỷ số giữa sinh và cosh:

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
]

Các tính chất:

- Hàm lẻ: `tanh(-x) = -tanh(x)`.
- `tanh(0) = 0`.
- Tăng đơn điệu trên trục số thực.
- Nằm trong khoảng mở (-1, 1) theo toán học với đầu vào hữu hạn.
- Tiến gần -1 khi x tiến về âm vô cùng và tiến gần 1 khi x tiến về dương vô cùng.
- Trong double, với đầu vào hữu hạn đủ lớn, kết quả có thể được làm tròn thành đúng -1.0 hoặc 1.0.

~~~java
double small = Math.tanh(0.5);
double large = Math.tanh(10.0);

System.out.println(small); // khoảng 0.462...
System.out.println(large); // gần 1.0
~~~

Tanh thường được dùng như một hàm nén giá trị về vùng giới hạn. Khi đầu vào có độ lớn lớn, đạo hàm tiến gần 0 nên thay đổi nhỏ ở đầu vào tạo thay đổi rất nhỏ ở đầu ra.

## 7. Miền xác định và miền giá trị

Cả ba hàm đều nhận mọi giá trị double, kể cả NaN và vô cực; nhưng cần phân biệt miền số thực trong toán học với các giá trị đặc biệt của IEEE 754.

| Hàm | Miền xác định toán học | Miền giá trị toán học |
| --- | --- | --- |
| sinh(x) | Mọi số thực | Mọi số thực |
| cosh(x) | Mọi số thực | [1, +∞) |
| tanh(x) | Mọi số thực | (-1, 1) |

Trong Java, đầu vào là một double. Kết quả có thể là hữu hạn, vô cực hoặc NaN tùy đầu vào và độ lớn. Với tanh, giá trị ±1 có thể xuất hiện do làm tròn dấu phẩy động dù đầu vào hữu hạn; không nên dùng điều đó để kết luận đầu vào là vô cực.

## 8. Tính chẵn lẻ và đối xứng

Tính đối xứng giúp kiểm tra và đơn giản hóa biểu thức:

| Hàm | Tính chất | Hệ quả |
| --- | --- | --- |
| `sinh` | Lẻ | `sinh(-x) = -sinh(x)` |
| `cosh` | Chẵn | `cosh(-x) = cosh(x)` |
| `tanh` | Lẻ | `tanh(-x) = -tanh(x)` |

Ví dụ:

~~~java
double x = 0.75;

double sinhError = Math.abs(Math.sinh(-x) + Math.sinh(x));
double coshError = Math.abs(Math.cosh(-x) - Math.cosh(x));
double tanhError = Math.abs(Math.tanh(-x) + Math.tanh(x));

System.out.println(sinhError);
System.out.println(coshError);
System.out.println(tanhError);
~~~

Sai số không nhất thiết bằng 0 tuyệt đối do kết quả được làm tròn thành double. Có thể kiểm tra sai số nằm dưới tolerance đã chọn cho miền dữ liệu của ứng dụng.

## 9. Đồng nhất thức hyperbolic cơ bản

Các đồng nhất thức thường dùng:

[
\cosh^2(x)-\sinh^2(x)=1
]

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
]

[
1-\tanh^2(x)=\frac{1}{\cosh^2(x)}
]

Chúng hữu ích để biến đổi biểu thức và xây dựng kiểm thử. Tuy nhiên, không nên kiểm tra bằng phép bằng chính xác trên double.

~~~java
double x = 0.8;
double sinh = Math.sinh(x);
double cosh = Math.cosh(x);
double tanh = Math.tanh(x);

double identity1 = cosh * cosh - sinh * sinh;
double identity2 = sinh / cosh;

System.out.println(identity1); // gần 1.0
System.out.println(identity2); // gần tanh
~~~

Với x lớn, phép bình phương cosh hoặc sinh có thể overflow; phép trừ hai giá trị lớn gần nhau còn có thể mất nhiều chữ số có nghĩa. Chọn miền kiểm thử phù hợp hoặc dùng biểu thức ổn định hơn cho mục đích tính toán cụ thể.

## 10. Đạo hàm và ý nghĩa trong tính toán

Các đạo hàm cơ bản:

[
\frac{d}{dx}\sinh(x)=\cosh(x)
]

[
\frac{d}{dx}\cosh(x)=\sinh(x)
]

[
\frac{d}{dx}\tanh(x)=\operatorname{sech}^2(x)
=1-\tanh^2(x)
]

Trong tối ưu số và học máy, đạo hàm của tanh thường được tính từ đầu ra:

~~~java
double z = 0.7;
double y = Math.tanh(z);
double derivative = 1.0 - y * y;
~~~

Công thức này thuận tiện khi y đã được tính. Với đầu vào lớn, y có thể làm tròn thành ±1, khiến đạo hàm tính theo biểu thức trên bằng 0. Đó là hệ quả saturation trong double; nếu ứng dụng nhạy với gradient rất nhỏ, cần xem xét độ ổn định số và cách biểu diễn toàn bộ mô hình.

## 11. So sánh với sin, cos và tan

Các hàm lượng giác tròn và hyperbolic có một số quan hệ hình thức nhưng hành vi khác nhau:

| Hàm tròn | Hàm hyperbolic | Khác biệt đáng chú ý |
| --- | --- | --- |
| `sin(x)` | `sinh(x)` | sin bị chặn [-1,1], sinh không bị chặn |
| `cos(x)` | `cosh(x)` | cos dao động, cosh luôn ≥ 1 |
| `tan(x)` | `tanh(x)` | tan có tiệm cận đứng, tanh bị chặn trong (-1,1) |

Đồng nhất thức lượng giác là `cos²(x) + sin²(x) = 1`, trong khi đồng nhất thức hyperbolic là `cosh²(x) - sinh²(x) = 1`. Dấu trừ là điểm cần nhớ.

Không thay `Math.sin` bằng `Math.sinh` chỉ vì tên gần giống. Chúng mô tả các mô hình toán học khác nhau.

## 12. Giá trị đặc biệt: zero, vô cực và NaN

Các phương thức Math tuân theo quy tắc IEEE 754 cho những giá trị đặc biệt:

| Đầu vào x | `Math.sinh(x)` | `Math.cosh(x)` | `Math.tanh(x)` |
| --- | --- | --- | --- |
| +0.0 | +0.0 | 1.0 | +0.0 |
| -0.0 | -0.0 | 1.0 | -0.0 |
| +Infinity | +Infinity | +Infinity | 1.0 |
| -Infinity | -Infinity | +Infinity | -1.0 |
| NaN | NaN | NaN | NaN |

Signed zero có thể quan trọng trong một số phép toán dấu phẩy động. Ví dụ `Math.tanh(-0.0)` giữ dấu âm của zero. Nếu ứng dụng chỉ quan tâm giá trị toán học bằng 0, có thể không cần phân biệt; nếu logic dựa vào dấu, hãy kiểm tra rõ.

## 13. Overflow với sinh và cosh

Sinh và cosh tăng theo cấp số mũ khi độ lớn đầu vào tăng. double có miền hữu hạn, nên với đầu vào đủ lớn, kết quả không thể biểu diễn hữu hạn và sẽ thành vô cực.

~~~java
double x = 1000.0;

System.out.println(Math.sinh(x)); // Infinity
System.out.println(Math.cosh(x)); // Infinity
~~~

Không nên dựa vào một ngưỡng hard-code mà không xét kiểu dữ liệu và hợp đồng của phép tính. Nếu kết quả có thể lớn, hãy kiểm tra `Double.isInfinite` hoặc `Double.isFinite` (từ Java 8) trước khi dùng tiếp. Trên Java 5, có thể kết hợp `Double.isInfinite` và `Double.isNaN`.

Overflow không nhất thiết có nghĩa đầu vào không hợp lệ. Nó có thể đơn giản cho biết kết quả toán học nằm ngoài miền double. Ứng dụng cần quyết định báo lỗi, giới hạn miền đầu vào hay dùng một phương pháp số khác.

## 14. Tanh bão hòa gần ±1

Tanh bị chặn về mặt toán học. Khi |x| tăng, kết quả tiến gần ±1. Với double, một đầu vào hữu hạn đủ lớn có thể cho kết quả đúng bằng ±1 sau làm tròn.

~~~java
double positive = Math.tanh(100.0);
double negative = Math.tanh(-100.0);

System.out.println(positive); // 1.0 trên double
System.out.println(negative); // -1.0 trên double
~~~

Đây không phải overflow. Tanh vẫn trả một giá trị hữu hạn trong miền double; độ chính xác hữu hạn khiến phần khác biệt với 1 nhỏ hơn mức có thể biểu diễn.

Nếu tanh được dùng trong mô hình cần gradient, saturation có thể khiến gradient tính bằng `1 - y*y` trở thành 0. Hãy xem xét chuẩn hóa đầu vào, lựa chọn hàm kích hoạt và độ ổn định của thuật toán.

## 15. Vì sao không tự tính bằng Math.exp?

Có thể viết công thức trực tiếp:

~~~java
double x = 2.0;
double sinh = (Math.exp(x) - Math.exp(-x)) / 2.0;
double cosh = (Math.exp(x) + Math.exp(-x)) / 2.0;
double tanh = (Math.exp(x) - Math.exp(-x))
        / (Math.exp(x) + Math.exp(-x));
~~~

Nhưng cách này không nên thay thế `Math.sinh`, `Math.cosh`, `Math.tanh` trong code thông thường:

- Với x gần 0, hiệu hai số gần nhau có thể bị cancellation.
- Với x lớn, `Math.exp(x)` có thể overflow trước khi phép chia sau đó có cơ hội đưa kết quả về miền hữu hạn.
- Công thức tanh tự viết có thể gặp Infinity/Infinity thành NaN dù tanh toán học bị chặn.
- Việc xử lý signed zero, infinities và NaN dễ không khớp hợp đồng của API chuẩn.

Dùng hàm chuyên biệt để runtime áp dụng thuật toán phù hợp cho miền đầu vào.

## 16. Cancellation ở đầu vào gần zero

Khi x rất gần 0, exp(x) và exp(-x) đều gần 1. Phép trừ hai giá trị gần bằng nhau làm mất các chữ số có nghĩa trong kết quả trung gian. Đây là hiện tượng catastrophic cancellation.

Tương tự, công thức cosh(x) - 1 có thể mất độ chính xác khi x nhỏ vì cosh(x) rất gần 1. Nếu cần tính biểu thức này cho x nhỏ, không nên mặc định phép trừ trực tiếp luôn giữ được độ chính xác mong muốn.

Các API `Math.sinh`, `Math.cosh`, `Math.tanh` được thiết kế để tính các hàm tương ứng tốt hơn công thức ghép exp đơn giản. Với biểu thức tổ hợp đặc biệt như `cosh(x) - 1`, cần tìm công thức ổn định theo miền đầu vào hoặc dùng thư viện số chuyên dụng nếu yêu cầu độ chính xác cao.

## 17. Math và StrictMath

Java có cả `Math` và `StrictMath` cho các hàm hyperbolic:

~~~java
double x = 1.25;

double fastChoice = Math.sinh(x);
double reproducibleChoice = StrictMath.sinh(x);
~~~

`Math` cho phép runtime dùng implementation tối ưu phù hợp nền tảng, trong khi `StrictMath` quy định kết quả theo đặc tả chặt chẽ hơn để tăng tính nhất quán giữa các implementation Java.

Chọn `StrictMath` khi khả năng tái lập kết quả giữa các nền tảng là yêu cầu quan trọng. Chọn `Math` cho nhu cầu tính toán thông thường nếu không có yêu cầu bit-for-bit cross-platform. Không mặc định một API luôn nhanh hơn trong mọi JVM; nếu hiệu năng quan trọng, hãy benchmark trên runtime và workload thực tế.

## 18. Ứng dụng: đường cong dây xích (catenary)

Một dây mềm đồng chất treo giữa hai điểm dưới trọng lực, trong mô hình lý tưởng với tải phân bố đều theo chiều dài ngang, có dạng catenary:

[
y=a\cosh\left(\frac{x}{a}\right)
]

Trong đó a là tham số dương phụ thuộc lực căng và tải trọng. Hàm cosh mô tả hình dạng võng của dây.

~~~java
static double catenaryHeight(double x, double a) {
    if (!(a > 0.0)) {
        throw new IllegalArgumentException("a must be positive");
    }
    return a * Math.cosh(x / a);
}
~~~

Đây là mô hình lý tưởng. Bài toán kỹ thuật thực tế còn cần điều kiện biên, đơn vị đo, phân bố tải và giới hạn số học. Nếu x/a lớn, cosh có thể overflow; cần xác định miền vật lý hợp lệ trước khi tính.

## 19. Ứng dụng: tanh trong mô hình nén giá trị

Tanh ánh xạ đầu vào thực về vùng giới hạn, thường được dùng trong một số mô hình học máy và xử lý tín hiệu:

[
y=\tanh(x)
]

Đầu ra đối xứng quanh 0, thuận tiện khi cần tín hiệu có cả giá trị âm và dương nhưng bị chặn biên.

~~~java
static double activation(double weightedSum) {
    return Math.tanh(weightedSum);
}
~~~

Tanh không phải phép chuẩn hóa dữ liệu theo thống kê và cũng không tự giải quyết vấn đề scale đầu vào. Với |x| lớn, đầu ra bão hòa gần ±1; điều này có thể làm gradient nhỏ. Cần chọn hàm theo kiến trúc và đặc tính dữ liệu, không chỉ vì đầu ra nằm trong một khoảng đẹp.

## 20. Kiểm thử và so sánh kết quả double

Các hàm siêu việt trả về double gần đúng. Kiểm thử nên tập trung vào:

- Các giá trị 0, -0.0 và hai phía gần 0.
- Giá trị dương/âm vừa phải để kiểm tra tính chẵn lẻ.
- Đầu vào lớn gây overflow cho sinh/cosh.
- Đầu vào lớn làm tanh bão hòa.
- NaN và ±Infinity.
- Các đồng nhất thức trong miền mà phép tính trung gian không overflow.

Ví dụ kiểm tra với tolerance:

~~~java
static boolean nearlyEqual(double actual,
                           double expected,
                           double tolerance) {
    return Math.abs(actual - expected) <= tolerance;
}

double x = 0.8;
double lhs = Math.cosh(x) * Math.cosh(x)
        - Math.sinh(x) * Math.sinh(x);

System.out.println(nearlyEqual(lhs, 1.0, 1.0e-12));
~~~

Tolerance phải dựa trên miền đầu vào, độ nhạy thuật toán và sai số tích lũy. Với kết quả rất lớn hoặc rất nhỏ, có thể cần so sánh tương đối hoặc ULP-aware thay vì một tolerance tuyệt đối duy nhất.

## 21. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm sinh/cosh/tanh với sin/cos/tan | Dùng sai mô hình toán học | Phân biệt hàm tròn và hyperbolic |
| Tự tính bằng exp(x) và exp(-x) | Cancellation hoặc overflow sớm | Gọi Math.sinh/cosh/tanh |
| Nghĩ cosh là hàm lẻ | Sai dấu và đối xứng | cosh là hàm chẵn |
| Nghĩ sinh luôn dương | Sai với đầu vào âm | sinh là hàm lẻ |
| Nghĩ tanh có thể vượt ±1 | Diễn giải sai miền giá trị | Tanh bị chặn; double hữu hạn có thể làm tròn thành ±1 |
| Coi tanh bằng 1 là đầu vào vô cực | Nhầm saturation với infinity | Kiểm tra đầu vào riêng bằng Double.isInfinite |
| Dùng cosh² - sinh² = 1 để kiểm tra với x rất lớn | Trung gian có thể overflow/cancellation | Chọn miền test ổn định |
| So sánh double bằng == trong mọi trường hợp | Test dễ thất bại do sai số | Dùng tolerance phù hợp |
| Quên signed zero | Mất thông tin dấu trong một số thuật toán | Kiểm thử +0.0 và -0.0 nếu dấu quan trọng |
| Chọn Math/StrictMath theo phỏng đoán tốc độ | Quyết định không có số đo | Chọn theo yêu cầu reproducibility và benchmark |

## 22. Bài tập thực hành

**Bài tập 1 — Tính ba hàm.** Tính sinh, cosh và tanh cho -2, -1, 0, 1 và 2. Nhận xét dấu và đối xứng của từng hàm.

**Bài tập 2 — Kiểm tra chẵn lẻ.** Viết kiểm thử cho `sinh(-x) = -sinh(x)`, `cosh(-x) = cosh(x)` và `tanh(-x) = -tanh(x)` với tolerance.

**Bài tập 3 — Đồng nhất thức.** Kiểm tra `cosh²(x) - sinh²(x) ≈ 1` trong miền x vừa phải. Tăng x để quan sát overflow ở các phép bình phương.

**Bài tập 4 — Special values.** Gọi ba hàm với +0.0, -0.0, NaN, +Infinity và -Infinity. Ghi lại kết quả và giải thích signed zero.

**Bài tập 5 — Overflow và saturation.** Tăng dần độ lớn đầu vào. Xác định khi sinh/cosh trả infinity và khi tanh được làm tròn thành ±1 trên JDK đang dùng.

**Bài tập 6 — So sánh công thức exp.** So sánh công thức exp tự viết với Math.sinh/cosh/tanh gần zero và ở đầu vào lớn. Giải thích cancellation và overflow.

**Bài tập 7 — Math và StrictMath.** Chạy hai nhóm phương thức trên các đầu vào đại diện. Xác định yêu cầu của ứng dụng về reproducibility và đo hiệu năng nếu đó là yếu tố quyết định.

**Bài tập 8 — Mô hình catenary.** Viết hàm tính chiều cao dây xích với a dương. Kiểm tra đối xứng quanh x = 0 và xử lý đầu vào có thể làm cosh overflow.

**Bài tập 9 — Tanh activation.** Tính đạo hàm `1 - tanh(x)^2` cho đầu vào nhỏ, vừa và lớn. Quan sát saturation và giải thích tác động với gradient.

## 23. Ghi nhớ

- `Math.sinh`, `Math.cosh` và `Math.tanh` là API Java 5+ nhận double và trả double.
- `sinh(x)` là hàm lẻ, tăng đơn điệu và không bị chặn; `cosh(x)` là hàm chẵn, có giá trị nhỏ nhất 1 tại 0.
- `tanh(x)` là hàm lẻ, tăng đơn điệu và bị chặn về mặt toán học trong (-1, 1).
- Đồng nhất thức hyperbolic là `cosh²(x) - sinh²(x) = 1`; không nhầm dấu với đồng nhất thức lượng giác tròn.
- Signed zero, NaN và infinities có kết quả được xác định; cần kiểm thử nếu ứng dụng phụ thuộc các giá trị đặc biệt.
- Sinh/cosh có thể overflow với đầu vào hữu hạn lớn; tanh có thể bão hòa thành ±1 do làm tròn double.
- Không tự ghép công thức bằng Math.exp cho code thông thường vì có thể gặp cancellation và overflow.
- Dùng Math cho tính toán thông thường; dùng StrictMath khi cần tính nhất quán kết quả chặt chẽ giữa các implementation Java.
- So sánh kết quả double bằng tolerance hoặc phương pháp phù hợp độ lớn, không mặc định dùng phép bằng tuyệt đối.
- Chọn hàm theo mô hình toán học và chính sách miền đầu vào; kiểm thử ở zero, gần zero, giá trị lớn và special values.

