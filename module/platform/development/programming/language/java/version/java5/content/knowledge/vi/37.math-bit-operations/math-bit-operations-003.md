# Math.expm1 và log1p cho giá trị gần không

## 1. Vì sao có hai phương thức chuyên biệt?

Trong tính toán số thực dấu phẩy động, các biểu thức `Math.exp(x) - 1` và `Math.log(1 + x)` có thể mất độ chính xác khi `x` rất gần zero. Nguyên nhân là phép tính trung gian tạo ra hai số rất gần nhau rồi trừ nhau, hoặc làm tròn `1 + x` về đúng 1 trước khi lấy logarit.

Java cung cấp `Math.expm1(x)` để tính `eˣ − 1` và `Math.log1p(x)` để tính `ln(1 + x)` với độ chính xác tốt hơn ở vùng giá trị gần zero. Hai phương thức này có từ Java 5 và vẫn hữu ích trong các phép tính khoa học, xác suất, tài chính định lượng và mô hình tăng trưởng.

Điểm cần nhớ:

- Dùng `expm1(x)` thay cho `exp(x) - 1` khi `x` có thể rất nhỏ.
- Dùng `log1p(x)` thay cho `log(1 + x)` khi `x` có thể rất nhỏ.
- Hai phương thức vẫn làm việc trên `double` và chịu giới hạn của số thực dấu phẩy động.
- `log1p(x)` chỉ có miền giá trị thực khi `x ≥ -1`; tại `x = -1` kết quả là âm vô cực.

## 2. Mất độ chính xác khi trừ hai số gần nhau

`double` có số bit hữu hạn để biểu diễn giá trị. Quanh số 1, khoảng cách giữa hai giá trị double liên tiếp là hữu hạn. Một giá trị nhỏ cộng vào 1 có thể bị làm tròn thành đúng 1.

Ví dụ:

```java
double x = 1e-16;

double naive = Math.exp(x) - 1.0;
double stable = Math.expm1(x);

System.out.printf("naive  = %.17g%n", naive);
System.out.printf("stable = %.17g%n", stable);
```

Với giá trị rất nhỏ này, `Math.exp(x)` có thể được làm tròn thành 1.0 trong biểu diễn double. Khi trừ 1.0, kết quả ngây thơ có thể thành 0.0 dù giá trị toán học của `eˣ − 1` vẫn dương. `Math.expm1(x)` được thiết kế để giữ thông tin có ý nghĩa ở vùng gần zero.

Đây là một dạng *catastrophic cancellation*: phép trừ hai giá trị gần bằng nhau làm mất nhiều chữ số có nghĩa của kết quả. Vấn đề nằm ở cách tính trung gian, không phải do biểu thức toán học sai.

## 3. Math.expm1(x): tính e mũ x trừ 1

`Math.expm1(double x)` trả về giá trị gần với `eˣ − 1`, đặc biệt hữu ích khi `x` gần zero.

### 3.1. So sánh với Math.exp(x) - 1

```java
double[] values = {1e-16, 1e-12, 1e-8, 0.1};

for (double x : values) {
    double direct = Math.exp(x) - 1.0;
    double accurate = Math.expm1(x);

    System.out.printf(
            "x=%g direct=%.17g expm1=%.17g%n",
            x, direct, accurate);
}
```

Khi `x` nhỏ, phép tính trực tiếp có thể mất chữ số có nghĩa hoặc trả về zero. `expm1()` tính biểu thức theo thuật toán phù hợp hơn cho vùng này. Khi `x` không gần zero, hai cách thường cho kết quả gần nhau, nhưng vẫn nên dùng hàm có ý nghĩa trực tiếp với bài toán.

### 3.2. Hành vi ở các giá trị đặc biệt

| Đầu vào `x` | Kết quả của `Math.expm1(x)` |
| --- | --- |
| `+0.0` | `+0.0` |
| `-0.0` | `-0.0` |
| `+∞` | `+∞` |
| `-∞` | `-1.0` |
| `NaN` | `NaN` |
| Giá trị dương rất lớn | Có thể tràn thành `+∞` |
| Giá trị âm rất lớn | Tiến gần `-1.0` |

Với số âm có độ lớn rất lớn, `eˣ` tiến về zero nên `eˣ − 1` tiến về -1. Giá trị double cuối cùng có thể được làm tròn thành đúng -1.0.

### 3.3. Ví dụ tăng trưởng liên tục

Nếu một đại lượng tăng theo lãi suất liên tục `r` trong thời gian `t`, hệ số tăng là `e^(r t)`. Mức tăng tương đối so với ban đầu là `e^(r t) − 1`. Dùng `expm1()` để tính trực tiếp mức tăng:

```java
double continuousRate = 0.025;
double years = 0.01;

double relativeGrowth = Math.expm1(continuousRate * years);
double percentageGrowth = relativeGrowth * 100.0;

System.out.printf("Growth: %.10f%%%n", percentageGrowth);
```

Khi tích `r * t` nhỏ, `expm1(r * t)` giúp tránh mất độ chính xác trong phép trừ một khỏi hệ số tăng gần 1.

## 4. Math.log1p(x): tính logarit tự nhiên của 1 cộng x

`Math.log1p(double x)` trả về logarit tự nhiên `ln(1 + x)` và được thiết kế để duy trì độ chính xác tốt khi `x` gần zero.

### 4.1. So sánh với Math.log(1 + x)

```java
double x = 1e-16;

double naive = Math.log(1.0 + x);
double stable = Math.log1p(x);

System.out.printf("naive  = %.17g%n", naive);
System.out.printf("stable = %.17g%n", stable);
```

Trong phép tính trực tiếp, `1.0 + x` có thể được làm tròn thành 1.0 vì `x` nhỏ hơn nửa khoảng cách biểu diễn quanh 1. Khi đó `Math.log(1.0)` trả về zero, làm mất hoàn toàn thông tin về thay đổi nhỏ. `log1p(x)` tránh bước cộng dễ mất thông tin này.

### 4.2. Miền xác định và các giá trị đặc biệt

Với logarit tự nhiên của `1 + x`:

- `x > -1`: kết quả hữu hạn hoặc có thể là dương vô cực nếu đầu vào là dương vô cực.
- `x = -1`: kết quả là `-∞`.
- `x < -1`: kết quả là `NaN` trong phép tính số thực.

Một số trường hợp đặc biệt:

| Đầu vào `x` | Kết quả của `Math.log1p(x)` |
| --- | --- |
| `+0.0` | `+0.0` |
| `-0.0` | `-0.0` |
| `-1.0` | `-∞` |
| Nhỏ hơn `-1.0` | `NaN` |
| `+∞` | `+∞` |
| `NaN` | `NaN` |

Không nên bỏ qua miền xác định khi `x` đến từ dữ liệu bên ngoài. Nếu công thức nghiệp vụ yêu cầu `1 + x` dương, cần xác thực `x > -1` trước khi tính.

### 4.3. Ví dụ log return

Với simple return `r`, log return tương ứng là `ln(1 + r)`. Khi `r` gần zero, dùng `log1p(r)`:

```java
double simpleReturn = 0.00000001;
double logReturn = Math.log1p(simpleReturn);

System.out.printf("simple return = %.12g%n", simpleReturn);
System.out.printf("log return    = %.12g%n", logReturn);
```

Điều kiện toán học là `r > -1`. Mức lợi suất -100% có `1 + r = 0` nên log return là âm vô cực; lợi suất nhỏ hơn -100% không hợp lệ trong mô hình này.

## 5. Quan hệ giữa expm1 và log1p

Hai hàm là cặp biến đổi nghịch đảo về mặt toán học trên miền phù hợp:

- `expm1(x) = eˣ − 1`.
- `log1p(y) = ln(1 + y)`.
- Với `y > -1`, `expm1(log1p(y))` bằng `y` về mặt toán học.
- Với mọi `x` hữu hạn, `log1p(expm1(x))` bằng `x` về mặt toán học.

Trong số học double, kết quả có thể sai khác vài đơn vị ở chữ số cuối do làm tròn:

```java
double x = 1e-12;
double roundTrip = Math.log1p(Math.expm1(x));

System.out.printf("x          = %.17g%n", x);
System.out.printf("round trip = %.17g%n", roundTrip);
```

Không dùng phép round-trip này để kiểm tra hai giá trị bằng nhau tuyệt đối. Với phép tính dấu phẩy động, nên so sánh theo sai số cho phép phù hợp với miền và độ lớn của dữ liệu.

## 6. Ứng dụng khi cộng dồn thay đổi nhỏ

Giả sử mỗi kỳ có một simple return `r_i`. Log return của kỳ đó là `log1p(r_i)`. Tổng log return có thể cộng qua nhiều kỳ; chuyển ngược thành cumulative simple return bằng `expm1()`:

```java
double[] returns = {
        0.001,
        -0.0004,
        0.002
};

double cumulativeLogReturn = 0.0;
for (double periodReturn : returns) {
    if (periodReturn <= -1.0) {
        throw new IllegalArgumentException(
                "Each return must be greater than -1");
    }
    cumulativeLogReturn += Math.log1p(periodReturn);
}

double cumulativeReturn = Math.expm1(cumulativeLogReturn);
System.out.printf("Cumulative return: %.8f%n", cumulativeReturn);
```

Phép biến đổi này dựa trên tính chất nhân các hệ số tăng trưởng:

`(1 + r_1)(1 + r_2) ... (1 + r_n)`

Lấy log biến tích thành tổng. `expm1()` chuyển tổng log return về mức tăng tương đối. Ví dụ chỉ minh họa kỹ thuật số học; hệ thống tài chính thực tế còn cần xác định cách xử lý phí, dòng tiền, thời điểm định giá và dữ liệu thiếu.

## 7. Vì sao không thay thế bằng phép tính BigDecimal?

`Math.expm1()` và `Math.log1p()` nhận `double` và trả `double`. Chúng cải thiện độ ổn định của hai biểu thức đặc thù nhưng không biến phép tính thành số học thập phân chính xác tùy ý.

Chọn công cụ theo loại bài toán:

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Tính `eˣ − 1` ổn định gần zero | `Math.expm1(x)` |
| Tính `ln(1 + x)` ổn định gần zero | `Math.log1p(x)` |
| Cộng, nhân, chia số thập phân nghiệp vụ với quy tắc scale/rounding rõ ràng | `BigDecimal` |
| Tính logarit hoặc hàm mũ trong mô hình số thực | `Math` hoặc thư viện số học chuyên dụng |

`BigDecimal` có các phép toán thập phân chính xác nhưng không cung cấp sẵn cặp phương thức chuẩn tương đương `expm1()` và `log1p()`. Nếu cần hàm mũ/logarit với độ chính xác cao hơn double, cần lựa chọn thư viện số học phù hợp và xác định rõ yêu cầu sai số.

## 8. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng `Math.exp(x) - 1` khi `x` rất nhỏ | Phép trừ hai số gần nhau làm mất chữ số có nghĩa | Dùng `Math.expm1(x)` |
| Dùng `Math.log(1 + x)` khi `x` rất nhỏ | `1 + x` có thể bị làm tròn thành 1 | Dùng `Math.log1p(x)` |
| Dùng `log1p(x)` với `x < -1` | Đối số logarit không dương | Xác thực miền đầu vào |
| Nghĩ `log1p(-1)` trả về exception | Theo semantics Math, kết quả là âm vô cực | Kiểm tra và xử lý `-∞` theo nghiệp vụ |
| Nghĩ `expm1(x)` luôn trả kết quả hữu hạn | Giá trị dương rất lớn có thể overflow | Kiểm tra giá trị hữu hạn khi cần |
| So sánh round-trip bằng dấu bằng tuyệt đối | Phép toán double có làm tròn | Dùng tolerance có cơ sở |
| Nghĩ expm1/log1p tạo độ chính xác tùy ý | Hai hàm vẫn dùng double | Chọn thư viện số học khác nếu cần độ chính xác cao hơn |
| Dùng log return khi simple return nhỏ hơn hoặc bằng -1 | `ln(1 + r)` không có giá trị thực hữu hạn ở miền đó | Xác thực `r > -1` và xử lý trường hợp mất toàn bộ vốn riêng |

## 9. Bài tập tự kiểm tra

1. Giải thích vì sao `Math.exp(1e-16) - 1` có thể mất thông tin về giá trị khác zero.
2. So sánh `Math.exp(x) - 1` với `Math.expm1(x)` cho `x = 1e-16`.
3. Giải thích vì sao `Math.log(1.0 + 1e-16)` có thể trả về zero.
4. So sánh `Math.log(1 + x)` với `Math.log1p(x)` cho giá trị x gần zero.
5. Nêu miền xác định của `Math.log1p(x)` và kết quả tại x bằng -1.
6. Nêu kết quả đặc biệt của `Math.expm1(x)` khi x là dương vô cực và âm vô cực.
7. Tính mức tăng tương đối của mô hình tăng trưởng liên tục bằng `Math.expm1(rate * time)`.
8. Chuyển một simple return nhỏ thành log return bằng `Math.log1p()`.
9. Cộng nhiều log return rồi chuyển về cumulative simple return bằng `Math.expm1()`.
10. Vì sao không nên dùng phép bằng tuyệt đối để kiểm tra round-trip expm1/log1p?
11. Khi nào nên dùng BigDecimal thay vì Math.expm1() hoặc Math.log1p()?

## 10. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `Math.expm1(x)` cho `eˣ − 1` khi x có thể gần zero.
- Dùng `Math.log1p(x)` cho `ln(1 + x)` khi x có thể gần zero.
- Hiểu đây là cách giảm mất mát độ chính xác do phép tính trung gian, không phải số học độ chính xác tùy ý.
- Xác thực miền `x > -1` khi cần logarit thực hữu hạn; xử lý riêng trường hợp `x = -1`.
- Kiểm tra overflow, infinity và NaN khi dữ liệu có thể nằm ngoài miền kỳ vọng.
- Dùng `log1p(simpleReturn)` cho log return khi simple return lớn hơn -1; dùng `expm1(tổng log return)` để chuyển ngược.
- So sánh kết quả double theo sai số cho phép phù hợp thay vì yêu cầu bằng tuyệt đối.
- Dùng BigDecimal cho quy tắc thập phân nghiệp vụ; dùng Math cho các hàm mũ/logarit trên số thực.

## Tài liệu tham khảo

- [Java SE 25 API – Math.expm1(double)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#expm1(double)) — tính e mũ x trừ 1.
- [Java SE 25 API – Math.log1p(double)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#log1p(double)) — tính logarit tự nhiên của 1 cộng x.
- [Java SE 25 API – Math](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html) — semantics số thực, giá trị đặc biệt và các hàm toán học.
- [The Java Language Specification – Floating-Point Types, Formats, and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2) — biểu diễn và giới hạn của kiểu số thực dấu phẩy động.
