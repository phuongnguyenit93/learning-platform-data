# Math.hypot và việc kiểm soát sai số trung gian

Khi tính độ dài vector hai chiều hoặc khoảng cách Euclid, công thức quen thuộc là `sqrt(x * x + y * y)`. Với số thực dấu phẩy động kiểu `double`, công thức này có thể cho kết quả sai nghiêm trọng nếu phép bình phương bị tràn thành vô cực hoặc hụt về zero trước khi gọi căn bậc hai. Java cung cấp `Math.hypot(x, y)` để tính `sqrt(x² + y²)` mà không bị tràn hoặc hụt số ở các phép toán trung gian.

`Math.hypot()` không làm cho mọi phép tính trước và sau nó trở nên chính xác tuyệt đối. Nó xử lý ổn định phần tính norm từ hai đối số đã nhận; sai số đã có trong dữ liệu đầu vào, phép trừ tọa độ hoặc các bước biến đổi trước đó vẫn còn. Cần hiểu đúng ranh giới này khi dùng trong đồ họa, hình học, mô phỏng, xử lý tín hiệu và các phép tính số học khác.

Bài thuộc chương **Toán học và bit** của module `JAVA_VERSION_JAVA5`. Module tập trung vào các nền tảng Java 5 còn thiết thực trong Java hiện đại; `Math.hypot()` là API chuẩn từ Java 5 và vẫn có trong Java SE hiện hành.

## 1. Công thức độ dài vector hai chiều

Với vector có hai thành phần `x` và `y`, độ dài Euclid là:

\[
\operatorname{norm}(x,y)=\sqrt{x^2+y^2}
\]

Trong Java, cách viết trực tiếp là:

```java
double x = 3.0;
double y = 4.0;

double length = Math.sqrt(x * x + y * y);
System.out.println(length); // 5.0
```

Với giá trị thông thường, biểu thức này hoạt động như mong đợi. Vấn đề xuất hiện khi `x` hoặc `y` có độ lớn rất lớn hoặc rất nhỏ: bình phương có thể vượt phạm vi biểu diễn của `double` hoặc bị làm tròn về zero.

## 2. Math.hypot() giải quyết vấn đề nào?

`Math.hypot(x, y)` trả về `sqrt(x² + y²)` mà không để phép bình phương trung gian gây overflow hoặc underflow. API được thiết kế cho phép tính norm hai chiều ổn định hơn biểu thức tự nhân rồi lấy căn.

Chữ ký API là `static double hypot(double x, double y)`. Method nhận hai `double` và trả về `double`; nếu truyền hai giá trị `float`, Java mở rộng chúng sang `double` trước khi gọi. `Math.hypot()` có từ Java 5.

```java
double x = 3.0;
double y = 4.0;

double length = Math.hypot(x, y);
System.out.println(length); // 5.0
```

Kết quả luôn không âm. Theo hợp đồng API, kết quả tính toán nằm trong phạm vi sai lệch tối đa 1 ulp so với kết quả chính xác. ULP (unit in the last place) là khoảng cách giữa các giá trị dấu phẩy động kề nhau tại độ lớn đang xét.

Không nên tự triển khai lại thuật toán chỉ để tránh overflow/underflow nếu `Math.hypot()` đáp ứng yêu cầu. Thư viện chuẩn xử lý cả các trường hợp biên của số dấu phẩy động.

## 3. Overflow khi bình phương số rất lớn

Giá trị `double` có giới hạn hữu hạn. Một số có thể biểu diễn được, nhưng bình phương của nó có thể lớn hơn `Double.MAX_VALUE` và trở thành dương vô cực.

```java
double x = 1.0e308;
double y = 1.0e308;

double naive = Math.sqrt(x * x + y * y);
double stable = Math.hypot(x, y);

System.out.println(naive);  // Infinity
System.out.println(stable); // khoảng 1.4142135623730951E308
```

Mỗi đầu vào đều là số hữu hạn. Nhưng `x * x` và `y * y` tràn thành `Infinity`, nên biểu thức căn bậc hai cũng trả về vô cực. Norm thực tế xấp xỉ `1.4142 × 10^308` và vẫn nằm trong phạm vi biểu diễn của double. `Math.hypot()` tránh tạo các bình phương trung gian quá lớn và trả kết quả hữu hạn.

## 4. Underflow khi bình phương số rất nhỏ

Trường hợp ngược lại xảy ra khi bình phương một số rất nhỏ. Kết quả trung gian có thể nhỏ hơn mức biểu diễn dương nhỏ nhất và bị làm tròn thành zero:

```java
double x = 1.0e-300;
double y = 1.0e-300;

double naive = Math.sqrt(x * x + y * y);
double stable = Math.hypot(x, y);

System.out.println(naive);  // 0.0
System.out.println(stable); // khoảng 1.4142135623730952E-300
```

Các đầu vào khác zero nhưng phép bình phương có thể hụt về zero. Khi đó biểu thức ngây thơ đánh mất hoàn toàn độ lớn của vector. `Math.hypot()` tránh underflow trung gian và giữ được kết quả khác zero trong ví dụ này.

## 5. Vì sao tính theo cách scale ổn định hơn?

Một cách nhìn khái niệm là lấy độ lớn lớn nhất làm thang đo:

\[
m=\max(|x|,|y|),\quad n=\min(|x|,|y|)
\]

Với `m` khác zero và hữu hạn:

\[
\sqrt{x^2+y^2}=m\sqrt{1+(n/m)^2}
\]

Tỷ lệ `n/m` nằm trong khoảng từ 0 đến 1, vì vậy bình phương tỷ lệ không gây overflow. Phép nhân với `m` chỉ xảy ra sau khi căn của một giá trị trong khoảng từ 1 đến 2 đã được tính.

Đây là cách giải thích vì sao scale có thể tránh bình phương số quá lớn hoặc quá nhỏ. Nó không phải lời khuyên để tự thay thế `Math.hypot()` bằng một công thức viết tay: việc xử lý signed zero, subnormal, vô cực, NaN và độ chính xác đòi hỏi nhiều chi tiết hơn.

## 6. Dùng để tính khoảng cách hai điểm trong mặt phẳng

Khoảng cách Euclid giữa hai điểm `(x1, y1)` và `(x2, y2)` là norm của vector hiệu:

\[
d=\sqrt{(x_2-x_1)^2+(y_2-y_1)^2}
\]

Trong Java:

```java
static double distance2D(
        double x1, double y1,
        double x2, double y2) {
    double dx = x2 - x1;
    double dy = y2 - y1;
    return Math.hypot(dx, dy);
}
```

Ví dụ:

```java
double distance = distance2D(1.0, 2.0, 4.0, 6.0);
System.out.println(distance); // 5.0
```

`Math.hypot()` giúp phép tính norm ổn định hơn sau khi `dx` và `dy` đã được tính. Nó không thể khôi phục thông tin bị mất nếu phép trừ tọa độ đã mất độ chính xác.

## 7. Sai số có thể xuất hiện trước khi gọi hypot()

Số dấu phẩy động có độ chính xác hữu hạn. Nếu hai tọa độ rất lớn nhưng chênh lệch rất nhỏ, phép trừ có thể không giữ được phần chênh lệch đó:

```java
double x1 = 1.0e16;
double x2 = x1 + 1.0;
double dx = x2 - x1;

System.out.println(x1 == x2); // true trên double
System.out.println(dx);       // 0.0
System.out.println(Math.hypot(dx, 0.0)); // 0.0
```

Ở độ lớn `1.0e16`, khoảng cách giữa các giá trị double kề nhau lớn hơn 1. Việc cộng 1.0 không làm thay đổi giá trị được lưu; sau đó `hypot()` chỉ nhận được `dx = 0`. Nó không thể biết hai tọa độ ban đầu mà chương trình mong muốn khác nhau.

Khi tọa độ có độ lớn rất lớn nhưng chênh lệch cần đo rất nhỏ, hãy cân nhắc biểu diễn dữ liệu có độ chính xác phù hợp, đổi gốc tọa độ gần vùng làm việc hoặc dùng số học chính xác hơn trước khi tính khoảng cách.

## 8. Math.hypot() không bảo đảm kết quả luôn hữu hạn

API tránh overflow trung gian, nhưng kết quả toán học cuối cùng vẫn có thể vượt phạm vi `double`:

```java
double result = Math.hypot(
    Double.MAX_VALUE,
    Double.MAX_VALUE
);
System.out.println(result); // Infinity
```

Độ dài chính xác là `sqrt(2) × Double.MAX_VALUE`, lớn hơn giá trị hữu hạn lớn nhất của double. Trả về `Infinity` trong trường hợp này là phù hợp với phạm vi kiểu dữ liệu, không phải lỗi do bình phương trung gian.

Ngược lại, nếu một thành phần bằng zero:

```java
System.out.println(Math.hypot(Double.MAX_VALUE, 0.0));
// Double.MAX_VALUE
```

Kết quả vẫn biểu diễn được vì norm bằng chính thành phần lớn nhất.

## 9. Quy tắc xử lý NaN và vô cực

`Math.hypot()` có quy tắc đặc biệt cho các giá trị không hữu hạn:

| Đầu vào | Kết quả |
| --- | --- |
| Một trong hai đối số là `+Infinity` hoặc `-Infinity` | `+Infinity` |
| Có `NaN` và không có vô cực | `NaN` |
| Một đối số vô cực, đối số còn lại `NaN` | `+Infinity` |
| Cả hai đối số là zero | `+0.0` |
| Hai đối số hữu hạn | Norm không âm; có thể thành vô cực nếu kết quả chính xác vượt phạm vi double |

Ví dụ:

```java
System.out.println(Math.hypot(Double.NaN, 1.0)); // NaN
System.out.println(Math.hypot(Double.POSITIVE_INFINITY, Double.NaN));
// Infinity
System.out.println(Math.hypot(-0.0, 0.0)); // 0.0
```

Quy tắc ưu tiên vô cực có ý nghĩa: nếu một thành phần có độ lớn vô hạn, norm cũng vô hạn bất kể thành phần còn lại là NaN.

## 10. Kiểm tra đầu vào trước khi dùng

Trong nhiều ứng dụng, `NaN` và vô cực có thể biểu thị lỗi dữ liệu, phép chia cho zero ở bước trước hoặc trạng thái không hợp lệ. Nếu nghiệp vụ chỉ chấp nhận tọa độ hữu hạn, hãy kiểm tra trước:

```java
static double distance2D(
        double x1, double y1,
        double x2, double y2) {
    if (!Double.isFinite(x1) || !Double.isFinite(y1)
            || !Double.isFinite(x2) || !Double.isFinite(y2)) {
        throw new IllegalArgumentException("Coordinates must be finite");
    }

    return Math.hypot(x2 - x1, y2 - y1);
}
```

`Double.isFinite()` kiểm tra giá trị không phải NaN và không phải vô cực. Đây là validation theo hợp đồng ứng dụng; `Math.hypot()` vẫn có semantics riêng cho các giá trị đặc biệt như mục trước.

`Double.isFinite()` được bổ sung từ Java 8 và vẫn là API chuẩn hiện hành. Nó hữu ích khi ứng dụng cần từ chối mọi tọa độ không hữu hạn; đây là quyết định validation của miền dữ liệu, không phải điều kiện bắt buộc của `Math.hypot()`.

Nếu ứng dụng chủ ý dùng vô cực để mô hình hóa giới hạn hoặc trạng thái không bị chặn, không nên loại bỏ chúng một cách máy móc. Hãy quyết định từ miền dữ liệu.

## 11. Tính norm ba chiều bằng cách lồng hypot()

Với vector ba chiều `(x, y, z)`:

\[
\operatorname{norm}(x,y,z)=\sqrt{x^2+y^2+z^2}
\]

Có thể tính bằng cách lồng norm hai chiều:

```java
static double norm3D(double x, double y, double z) {
    return Math.hypot(Math.hypot(x, y), z);
}
```

Mỗi bước kết hợp hai thành phần bằng phép tính norm ổn định. Với vector nhiều chiều, có thể tiếp tục kết hợp theo cách này, nhưng kết quả vẫn chịu sai số làm tròn của từng bước và thứ tự kết hợp.

Nếu cần xử lý vector nhiều chiều lớn, hãy chọn thư viện số học phù hợp hoặc thuật toán norm có phân tích sai số theo yêu cầu; không giả định lồng hypot tạo kết quả chính xác tuyệt đối.

## 12. Chuẩn hóa vector

Chuẩn hóa vector hai chiều thường chia mỗi thành phần cho độ dài:

```java
static double[] normalize(double x, double y) {
    double length = Math.hypot(x, y);
    if (length == 0.0) {
        throw new IllegalArgumentException("Zero vector has no direction");
    }
    return new double[] { x / length, y / length };
}
```

`Math.hypot()` giúp tính norm ổn định hơn. Tuy nhiên, ứng dụng vẫn phải xử lý vector zero vì không thể chia cho độ dài zero để tạo hướng đơn vị.

Với dữ liệu NaN hoặc vô cực, cần có chính sách riêng. Ví dụ kiểm tra hữu hạn trước khi chuẩn hóa nếu vector phải đại diện cho một hướng hình học thông thường.

## 13. hypot() và khoảng cách Euclid khác khoảng cách địa lý

`Math.hypot(dx, dy)` tính norm Euclid trong mặt phẳng theo cùng đơn vị của hai thành phần. Nó phù hợp cho tọa độ pixel, tọa độ Cartesian, vector vận tốc hoặc khoảng cách trong mặt phẳng đã được chiếu.

Nó không tự tính khoảng cách trên bề mặt Trái Đất từ kinh độ/vĩ độ. Với tọa độ địa lý, cần mô hình hình học cầu hoặc ellipsoid và công thức địa trắc phù hợp; đưa trực tiếp độ chênh kinh độ/vĩ độ vào `hypot()` không tạo ra khoảng cách mét chính xác.

## 14. Đơn vị và tỷ lệ của đầu vào

Hai đối số phải dùng cùng đơn vị nếu kết quả được diễn giải là độ dài:

- Không kết hợp mét với centimet mà chưa quy đổi.
- Không kết hợp pixel với tọa độ world-space nếu chưa đổi hệ tọa độ.
- Không trộn độ với radian trong cùng một norm.
- Nếu dữ liệu được scale để tránh mất độ chính xác, phải quy đổi kết quả về đơn vị ban đầu.

Ví dụ đổi centimet sang mét trước khi tính:

```java
double dxMeters = dxCentimeters / 100.0;
double dyMeters = dyCentimeters / 100.0;
double distanceMeters = Math.hypot(dxMeters, dyMeters);
```

`Math.hypot()` chỉ xử lý phép tính số học; nó không kiểm tra ý nghĩa đơn vị của các đối số.

## 15. So sánh với sqrt(x*x + y*y)

| Tiêu chí | `Math.sqrt(x*x + y*y)` | `Math.hypot(x, y)` |
| --- | --- | --- |
| Công thức toán học | Norm hai chiều | Norm hai chiều |
| Bình phương trung gian | Có thể overflow/underflow | Tránh overflow/underflow trung gian |
| Giá trị rất lớn | Có thể thành Infinity dù norm còn biểu diễn được | Có thể trả kết quả hữu hạn |
| Giá trị rất nhỏ | Có thể thành zero do underflow | Giữ được norm khi kết quả còn biểu diễn được |
| NaN/vô cực | Theo quy tắc từng phép toán | Có semantics đặc biệt được API quy định |
| Độ rõ ý định | Phải đọc công thức | Nêu trực tiếp ý định tính hypotenuse/norm |

Với bài toán đúng là norm hai chiều, ưu tiên `Math.hypot()`. Biểu thức tự viết chỉ phù hợp khi có lý do số học cụ thể và đã phân tích các trường hợp biên.

## 16. Độ chính xác và ULP

`double` dùng biểu diễn dấu phẩy động hữu hạn nên nhiều kết quả toán học không thể biểu diễn chính xác tuyệt đối. `Math.hypot()` có hợp đồng sai số tối đa 1 ulp so với kết quả chính xác.

ULP phụ thuộc độ lớn của kết quả. Vì vậy, không nên dùng một epsilon tuyệt đối duy nhất cho mọi miền giá trị khi kiểm thử. Có thể chọn một trong các cách:

- So sánh chính xác khi kết quả mong đợi là giá trị biểu diễn chính xác và API bảo đảm phù hợp.
- So sánh sai số tuyệt đối khi miền giá trị có scale ổn định.
- So sánh sai số tương đối khi giá trị có độ lớn thay đổi nhiều.
- Dùng ULP-based assertion khi cần kiểm tra sát đặc tính dấu phẩy động.

Sai số của `Math.hypot()` không bao gồm sai số đã phát sinh khi đọc dữ liệu, chuyển kiểu, trừ tọa độ hoặc chuẩn hóa đơn vị.

## 17. Kiểm thử các trường hợp quan trọng

Một bộ kiểm thử nên bao gồm:

1. Bộ 3-4-5 để kiểm tra kết quả cơ bản.
2. Hai đầu vào rất lớn nhưng norm vẫn hữu hạn.
3. Hai đầu vào rất nhỏ mà bình phương ngây thơ bị underflow.
4. Một đối số zero và một đối số hữu hạn.
5. Hai đối số zero, gồm cả signed zero.
6. NaN, dương vô cực và âm vô cực.
7. Kết quả toán học vượt `Double.MAX_VALUE`.
8. Đầu vào hữu hạn nhưng phép trừ tọa độ đã mất độ chính xác.
9. Tính đối xứng: `hypot(x, y)` và `hypot(y, x)`.
10. Vector có thành phần âm để xác nhận norm luôn không âm.

Ví dụ kiểm tra cơ bản:

```java
if (Math.hypot(3.0, 4.0) != 5.0) {
    throw new AssertionError("3-4-5 norm failed");
}

if (!Double.isFinite(Math.hypot(1.0e308, 1.0e308))) {
    throw new AssertionError("Expected finite result");
}

if (Math.hypot(1.0e-300, 1.0e-300) == 0.0) {
    throw new AssertionError("Unexpected underflow to zero");
}
```

Với kiểm thử số thực tổng quát, dùng tolerance hoặc so sánh ULP phù hợp thay vì luôn dùng toán tử `==`.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bình phương trực tiếp hai số rất lớn | Trung gian thành Infinity | Dùng `Math.hypot()` |
| Bình phương hai số rất nhỏ | Trung gian hụt về zero | Dùng `Math.hypot()` |
| Nghĩ `hypot()` luôn trả số hữu hạn | Kết quả thật có thể vượt phạm vi double | Kiểm tra `Double.isFinite()` nếu hợp đồng yêu cầu |
| Nghĩ `hypot()` sửa được sai số của tọa độ | Sai số phép trừ trước đó vẫn còn | Xử lý độ chính xác ở bước tạo dx/dy |
| Trộn đơn vị ở hai thành phần | Norm không có ý nghĩa vật lý | Quy đổi về cùng đơn vị |
| Dùng hypot cho kinh độ/vĩ độ như Cartesian | Khoảng cách địa lý sai | Dùng mô hình địa trắc phù hợp |
| Chuẩn hóa vector zero | Chia cho zero, tạo NaN | Kiểm tra norm bằng zero trước |
| So sánh mọi kết quả double bằng epsilon cố định | Bỏ sót hoặc báo sai theo scale | Chọn absolute, relative hoặc ULP tolerance |
| Tự viết thuật toán scale nhưng quên NaN/Infinity | Lỗi ở trường hợp biên | Ưu tiên API chuẩn đã xử lý special values |

## 19. Bài thực hành

### Bài 1: Overflow trung gian

```java
double x = 1.0e308;
double y = 1.0e308;
```

**Câu hỏi:** Vì sao `sqrt(x*x + y*y)` trả Infinity nhưng `Math.hypot(x, y)` vẫn có thể trả số hữu hạn?

**Đáp án:** Bình phương từng thành phần bị overflow, trong khi norm chính xác xấp xỉ 1.4142e308 và vẫn nhỏ hơn `Double.MAX_VALUE`. `Math.hypot()` tránh overflow ở bước trung gian.

### Bài 2: Underflow trung gian

```java
double x = 1.0e-300;
double y = 1.0e-300;
```

**Câu hỏi:** Vì sao biểu thức bình phương có thể trả zero?

**Đáp án:** `x*x` và `y*y` quá nhỏ nên bị underflow thành zero. `Math.hypot()` tránh underflow trung gian.

### Bài 3: Sai số trước hypot

Hai tọa độ double có độ lớn 1.0e16 nhưng chênh lệch mong muốn là 1.0.

**Câu hỏi:** Vì sao `Math.hypot(x2 - x1, 0)` không thể khôi phục khoảng cách 1?

**Đáp án:** `x1 + 1.0` có thể được làm tròn về chính `x1` do độ phân giải double ở độ lớn đó. Thông tin mất trước khi gọi hypot.

### Bài 4: Special values

**Câu hỏi:** Kết quả của `Math.hypot(Double.POSITIVE_INFINITY, Double.NaN)` là gì?

**Đáp án:** Dương vô cực. Nếu một đối số là vô cực, kết quả là dương vô cực ngay cả khi đối số kia là NaN.

### Bài 5: Khoảng cách hai điểm

Hai điểm là (1, 2) và (4, 6).

**Gợi ý:** Tính dx = 3, dy = 4 rồi gọi `Math.hypot(dx, dy)`. Kết quả là 5.

## 20. Quy tắc áp dụng trong Java hiện đại

1. Dùng `Math.hypot(x, y)` cho norm hai chiều và khoảng cách Euclid trong mặt phẳng.
2. Tránh `sqrt(x*x + y*y)` khi đầu vào có thể rất lớn hoặc rất nhỏ.
3. Hiểu `hypot()` tránh overflow/underflow trung gian, nhưng kết quả cuối vẫn có thể vô cực nếu vượt phạm vi double.
4. Nhớ sai số đã có trong đầu vào hoặc phép trừ tọa độ không được hypot khôi phục.
5. Kiểm tra NaN và vô cực theo hợp đồng dữ liệu của ứng dụng.
6. Dùng cùng đơn vị và cùng hệ tọa độ cho hai thành phần.
7. Kiểm tra vector zero trước khi chuẩn hóa.
8. Không dùng norm Euclid phẳng thay cho khoảng cách địa lý trên mặt cầu/ellipsoid.
9. Kiểm thử số rất lớn, rất nhỏ, signed zero, NaN, vô cực và kết quả vượt phạm vi.
10. Dùng tolerance hoặc ULP phù hợp khi so sánh kết quả dấu phẩy động.

`Math.hypot()` thể hiện đúng ý định tính độ dài và bảo vệ phép tính khỏi các bình phương trung gian gây overflow hoặc underflow. Khi kết hợp nó với việc kiểm soát sai số đầu vào, đơn vị đo và miền giá trị, các phép tính khoảng cách và norm trong Java trở nên đáng tin cậy hơn.

## Tài liệu API tham khảo

- [Math.hypot — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#hypot(double,double))
- [Double — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html)
