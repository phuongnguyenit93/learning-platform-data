# Math.ulp, signum và giới hạn độ chính xác

## 1. Vì sao cần hiểu ULP và signum?

Java cung cấp `Math.ulp()` để quan sát khoảng cách giữa các giá trị biểu diễn được của kiểu dấu phẩy động tại một độ lớn cụ thể, và `Math.signum()` để lấy dấu của một giá trị. Hai hàm này hữu ích khi phân tích sai số số thực, kiểm tra kết quả gần nhau, xác định hướng của một giá trị hoặc xử lý thuật toán số.

Tuy nhiên, chúng không loại bỏ giới hạn của số dấu phẩy động:

- `float` và `double` chỉ biểu diễn chính xác một tập hữu hạn các giá trị nhị phân.
- Khoảng cách giữa hai giá trị biểu diễn liên tiếp thay đổi theo độ lớn của số.
- Phép toán có thể làm tròn, mất chữ số có nghĩa hoặc tràn/underflow.
- Một số thập phân quen thuộc như 0.1 không có biểu diễn nhị phân hữu hạn chính xác.

Hiểu ULP giúp định lượng độ phân giải cục bộ của kiểu số. Hiểu `signum()` giúp xử lý dấu, kể cả các trường hợp đặc biệt như âm không và NaN. Cả hai cần được dùng trong bối cảnh của thuật toán và miền dữ liệu.

## 2. ULP là gì?

ULP là viết tắt của *unit in the last place*. Với một giá trị dấu phẩy động, `Math.ulp(x)` trả về kích thước của một đơn vị ở vị trí bit cuối cùng có nghĩa của giá trị đó. Có thể hiểu thực tế là khoảng cách biểu diễn cục bộ giữa giá trị và giá trị dấu phẩy động kế tiếp lớn hơn về độ lớn.

Khác với một epsilon cố định, ULP phụ thuộc vào exponent:

- Số càng lớn thì khoảng cách tuyệt đối giữa các giá trị biểu diễn liên tiếp thường càng lớn.
- Số càng nhỏ thì khoảng cách tuyệt đối thường càng nhỏ, cho đến vùng subnormal.
- Trong cùng một khoảng exponent, khoảng cách biểu diễn là cố định.

Ví dụ với double:

```java
System.out.println(Math.ulp(1.0));
System.out.println(Math.ulp(2.0));
System.out.println(Math.ulp(0.5));
```

Các giá trị tương ứng là:

- `Math.ulp(1.0)` = 2⁻⁵².
- `Math.ulp(2.0)` = 2⁻⁵¹.
- `Math.ulp(0.5)` = 2⁻⁵³.

Khi độ lớn tăng gấp đôi qua một ranh giới exponent, ULP cũng tăng gấp đôi. Đây là lý do một sai số tuyệt đối có thể rất nhỏ ở scale này nhưng lại không còn nhỏ ở scale khác.

## 3. Math.ulp với float và double

Java có overload cho cả hai kiểu:

| Phương thức | Kiểu kết quả | Kiểu đầu vào |
| --- | --- | --- |
| `Math.ulp(double x)` | `double` | `double` |
| `Math.ulp(float x)` | `float` | `float` |

Ví dụ:

```java
float floatUlp = Math.ulp(1.0f);
double doubleUlp = Math.ulp(1.0);

System.out.println(floatUlp);  // 2^-23
System.out.println(doubleUlp); // 2^-52
```

`float` có 24 bit precision trong significand (bao gồm bit ẩn của số chuẩn hóa); `double` có 53 bit. Vì vậy độ phân giải tương đối của double tốt hơn float trong cùng vùng số chuẩn hóa.

Không ép mọi kết quả sang double rồi cho rằng độ chính xác nguồn đã tăng. Nếu phép toán trước đó được thực hiện bằng float, thông tin đã mất do làm tròn float không thể khôi phục bằng cách chuyển kết quả sang double.

## 4. ULP thay đổi theo exponent

Với số chuẩn hóa, khoảng cách biểu diễn tăng theo exponent. Một ví dụ dễ quan sát là quanh 1.0:

```java
double one = 1.0;
double above = Math.nextUp(one);
double below = Math.nextDown(one);

System.out.println(above - one); // 2^-52
System.out.println(one - below); // 2^-53
System.out.println(Math.ulp(one)); // 2^-52
System.out.println(Math.ulp(below)); // 2^-53
```

Khoảng cách phía trên và phía dưới 1.0 không bằng nhau vì 1.0 nằm đúng ranh giới giữa hai vùng exponent. `Math.ulp(1.0)` mô tả độ phân giải theo phía lớn hơn về độ lớn; nó không phải một bán kính đối xứng quanh 1.0.

Do đó, khi cần biết giá trị biểu diễn kế tiếp, `Math.nextUp()` và `Math.nextDown()` có thể hữu ích hơn việc suy ra cả hai phía chỉ từ một ULP.

## 5. Số subnormal, zero và các giá trị đặc biệt

IEEE 754 có vùng subnormal để biểu diễn các số dương rất nhỏ dưới ngưỡng số chuẩn hóa. Khoảng cách giữa các giá trị subnormal liền kề là hằng số nhỏ nhất dương của kiểu tương ứng.

| Hằng số | Ý nghĩa |
| --- | --- |
| `Double.MIN_VALUE` | Số double dương nhỏ nhất khác zero, là subnormal |
| `Double.MIN_NORMAL` | Số double dương nhỏ nhất thuộc vùng normal |
| `Float.MIN_VALUE` | Số float dương nhỏ nhất khác zero |
| `Float.MIN_NORMAL` | Số float dương nhỏ nhất thuộc vùng normal |

Lưu ý `MIN_VALUE` không phải số âm nhỏ nhất hay giá trị có độ lớn lớn nhất. Nó là số dương nhỏ nhất khác zero.

Các trường hợp đặc biệt của `Math.ulp(double)`:

| Đầu vào | Kết quả |
| --- | --- |
| `+0.0` hoặc `-0.0` | `Double.MIN_VALUE` |
| `Double.MIN_VALUE` | `Double.MIN_VALUE` |
| `Double.MIN_NORMAL` | `Double.MIN_VALUE` |
| `NaN` | `NaN` |
| `+Infinity` hoặc `-Infinity` | `+Infinity` |

Overload float có hành vi tương ứng với `Float.MIN_VALUE` và các giá trị đặc biệt của float.

Ví dụ:

```java
System.out.println(Math.ulp(0.0)); // Double.MIN_VALUE
System.out.println(Math.ulp(-0.0)); // Double.MIN_VALUE
System.out.println(Math.ulp(Double.MIN_NORMAL)); // Double.MIN_VALUE
System.out.println(Math.ulp(Double.NaN)); // NaN
System.out.println(Math.ulp(Double.POSITIVE_INFINITY)); // Infinity
```

Ở vùng subnormal, khoảng cách tuyệt đối không tiếp tục giảm theo exponent. Nó giữ ở mức nhỏ nhất dương có thể biểu diễn.

## 6. ULP không phải sai số của toàn bộ phép tính

`Math.ulp(x)` mô tả độ phân giải biểu diễn quanh `x`. Nó không cho biết trực tiếp sai số của một thuật toán hoặc số chữ số kết quả chắc chắn chính xác.

Ví dụ, một phép tính có thể:

- Làm tròn một kết quả lý tưởng sang giá trị biểu diễn gần nhất.
- Tích lũy sai số qua nhiều phép toán.
- Mất chữ số có nghĩa khi trừ hai số gần bằng nhau (catastrophic cancellation).
- Tràn thành infinity hoặc underflow thành zero/subnormal.
- Khuếch đại sai số đầu vào qua một hàm nhạy với dữ liệu.

Một kết quả lệch một ULP ở phép toán đơn giản không có nghĩa mọi thuật toán chỉ sai tối đa một ULP. Sai số toàn cục phụ thuộc chuỗi phép toán, dữ liệu và tính ổn định số của thuật toán.

Khi phân tích thuật toán, cần phân biệt:

- **Representation error:** giá trị lý tưởng không biểu diễn chính xác được.
- **Rounding error:** sai số do làm tròn trong phép toán.
- **Cancellation:** mất chữ số có nghĩa khi kết hợp các giá trị gần nhau.
- **Conditioning:** mức độ đầu ra nhạy với thay đổi nhỏ của đầu vào.
- **Algorithmic stability:** thuật toán có kiểm soát được việc khuếch đại sai số hay không.

ULP là một công cụ đo cục bộ, không thay thế phân tích sai số.

## 7. Giới hạn độ chính xác của float và double

`float` dùng định dạng binary32, có 24 bit significand precision. `double` dùng binary64, có 53 bit significand precision. Điều này giới hạn số chữ số nhị phân có thể giữ chính xác.

Với số nguyên:

- float biểu diễn chính xác mọi số nguyên liên tiếp trong khoảng từ −2²⁴ đến 2²⁴.
- double biểu diễn chính xác mọi số nguyên liên tiếp trong khoảng từ −2⁵³ đến 2⁵³.

Sau các ngưỡng này, không phải mọi số nguyên liên tiếp đều còn biểu diễn được:

```java
float f = 16_777_216f; // 2^24
System.out.println(f + 1f == f); // true

double d = 9_007_199_254_740_992d; // 2^53
System.out.println(d + 1.0 == d); // true
```

Ở các độ lớn đó, ULP đã lớn hơn 1. Phép cộng thêm 1 không nhất thiết làm giá trị thay đổi vì kết quả lý tưởng nằm giữa các giá trị biểu diễn được và được làm tròn về một giá trị lân cận.

Nếu cần số nguyên lớn chính xác, dùng `long` trong miền phù hợp hoặc `BigInteger` khi vượt giới hạn 64 bit; không dùng double làm kiểu lưu ID, số đếm lớn hoặc khóa cần chính xác từng đơn vị.

## 8. Vì sao 0.1 + 0.2 không bằng chính xác 0.3?

Các số dấu phẩy động nhị phân biểu diễn chính xác các phân số có mẫu số là lũy thừa của 2 trong giới hạn precision. Phân số thập phân 0.1 có biểu diễn nhị phân tuần hoàn, nên được làm tròn thành giá trị double gần nhất.

```java
double result = 0.1 + 0.2;
System.out.println(result); // thường hiển thị 0.30000000000000004
System.out.println(result == 0.3); // false
```

Kết quả không phải lỗi của Java. Đây là hệ quả của biểu diễn số dấu phẩy động hữu hạn.

Không nên sửa bằng cách luôn làm tròn về hai chữ số thập phân sau mọi phép tính. Số chữ số cần giữ phụ thuộc miền nghiệp vụ và quy tắc tính toán; làm tròn quá sớm có thể tích lũy sai số.

## 9. So sánh số thực với tolerance

So sánh bằng `==` phù hợp khi cần kiểm tra hai giá trị biểu diễn có đúng bằng nhau theo semantics của kiểu. Với kết quả tính toán, nếu yêu cầu là “đủ gần nhau”, hãy định nghĩa tolerance theo miền bài toán.

Một cách thường dùng kết hợp:

- **Absolute tolerance:** giới hạn sai khác tuyệt đối ở gần zero.
- **Relative tolerance:** giới hạn sai khác theo scale của hai giá trị.

Ví dụ:

```java
static boolean nearlyEqual(
        double a,
        double b,
        double absoluteTolerance,
        double relativeTolerance) {

    if (!Double.isFinite(absoluteTolerance)
            || absoluteTolerance < 0.0
            || !Double.isFinite(relativeTolerance)
            || relativeTolerance < 0.0
            || relativeTolerance > 1.0) {
        throw new IllegalArgumentException("Invalid tolerance");
    }

    if (Double.isNaN(a) || Double.isNaN(b)) {
        return false;
    }
    if (a == b) {
        return true; // Bao gồm hai infinity cùng dấu và +0.0/-0.0.
    }
    if (!Double.isFinite(a) || !Double.isFinite(b)) {
        return false;
    }

    double difference = Math.abs(a - b);
    double scale = Math.max(Math.abs(a), Math.abs(b));
    double allowed = Math.max(
            absoluteTolerance,
            relativeTolerance * scale);
    return difference <= allowed;
}
```

Hàm này minh họa một chính sách, không phải tolerance phổ quát. Ứng dụng phải chọn hai ngưỡng theo đơn vị đo, độ chính xác đầu vào và sai số thuật toán chấp nhận được.

Các lưu ý:

- Gần zero, relative tolerance đơn thuần thường quá nghiêm; absolute tolerance giúp đặt ngưỡng theo đơn vị nghiệp vụ.
- Với giá trị lớn, relative tolerance giúp ngưỡng tăng theo scale.
- NaN không bằng chính nó; hàm trên chủ động xem mọi so sánh với NaN là false.
- Hai infinity cùng dấu được xem là bằng nhau bởi nhánh `a == b`; infinity khác dấu không bằng nhau.
- `+0.0 == -0.0` là true. Nếu cần phân biệt dấu zero, phải kiểm tra raw bits hoặc dùng `Double.compare`.

Không chọn tolerance chỉ bằng cách lấy `Math.ulp(1.0)` rồi áp dụng cho mọi dữ liệu. ULP thay đổi theo exponent và đơn vị nghiệp vụ có thể không tương ứng với một ULP.

## 10. Khi nào dùng tolerance theo ULP?

Trong kiểm thử thuật toán số, đôi khi cần giới hạn sai khác theo số bước biểu diễn (ULP distance). Ý tưởng là đo xem hai giá trị cách nhau bao nhiêu giá trị dấu phẩy động biểu diễn được.

ULP-based comparison hữu ích khi:

- Đánh giá implementation của phép toán dấu phẩy động.
- So sánh kết quả giữa hai thuật toán có cùng đặc tính số.
- Kiểm thử thư viện toán học hoặc code tối ưu hóa.

Nhưng không nên thay mọi so sánh nghiệp vụ bằng một ngưỡng ULP cố định:

- 1 ULP ở gần zero khác rất xa về ý nghĩa tuyệt đối so với 1 ULP ở giá trị rất lớn.
- Giá trị âm, signed zero, subnormal, NaN và infinity cần quy tắc rõ ràng.
- Khoảng cách ULP không nói lên sai số chấp nhận được của miền nghiệp vụ.
- Phép tính có điều kiện kém vẫn có thể sai nhiều ULP dù code dùng đúng kiểu.

Nếu thật sự cần ULP distance, định nghĩa rõ cách sắp thứ tự bit pattern và cách xử lý các giá trị đặc biệt; dùng thư viện kiểm thử số đã được kiểm chứng nếu có. Đối với kiểm tra kết quả ứng dụng, absolute + relative tolerance thường dễ diễn giải hơn.

## 11. Math.signum() trả về điều gì?

`Math.signum(x)` trả về dấu của đối số:

| Đầu vào | Kết quả |
| --- | --- |
| Số âm hữu hạn | −1.0 |
| Số dương hữu hạn | +1.0 |
| `+0.0` | `+0.0` |
| `-0.0` | `-0.0` |
| `NaN` | `NaN` |
| `+Infinity` | +1.0 |
| `-Infinity` | −1.0 |

Java có overload float và double:

```java
double direction = Math.signum(-42.5); // -1.0
float positive = Math.signum(3.0f);    // 1.0f
double zero = Math.signum(0.0);        // +0.0
double negativeZero = Math.signum(-0.0); // -0.0
```

Khác với cách tự viết điều kiện trả về −1, 0 hoặc +1, `Math.signum` giữ dấu của zero. Đây là chi tiết quan trọng trong các phép toán nhạy với signed zero.

## 12. Signed zero và NaN với signum

Trong IEEE 754 có hai giá trị zero: dương zero và âm zero. Chúng so sánh bằng nhau bằng toán tử `==`, nhưng có sign bit khác nhau và có thể tạo kết quả khác trong phép toán tiếp theo:

```java
double positiveZero = Math.signum(0.0);
double negativeZero = Math.signum(-0.0);

System.out.println(positiveZero == negativeZero); // true
System.out.println(Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
System.out.println(1.0 / positiveZero); // +Infinity
System.out.println(1.0 / negativeZero); // -Infinity
```

Nếu nghiệp vụ muốn chuẩn hóa cả hai zero thành một giá trị zero dương, hãy làm rõ điều đó trong code:

```java
static double normalizeZero(double value) {
    return value == 0.0 ? 0.0 : value;
}
```

NaN là giá trị không phải số. `Math.signum(Double.NaN)` trả về NaN, không phải 0 hoặc một dấu tùy ý. Nếu cần xử lý NaN, kiểm tra riêng bằng `Double.isNaN`.

Không dùng `signum()` thay cho validation số hữu hạn. Kiểm tra `Double.isFinite(value)` khi miền nghiệp vụ không chấp nhận NaN hoặc infinity.

## 13. Dùng signum đúng mục đích

`signum()` hữu ích khi cần phân loại hướng hoặc dấu của một giá trị:

```java
static String classify(double value) {
    if (Double.isNaN(value)) {
        return "UNDEFINED";
    }
    if (value == 0.0) {
        return "ZERO";
    }
    return Math.signum(value) > 0.0 ? "POSITIVE" : "NEGATIVE";
}
```

Nếu cần phân biệt âm zero với dương zero, phải kiểm tra raw sign bit trước khi nhánh `value == 0.0` gộp chúng lại.

Không nên viết `Math.signum(a - b)` chỉ để thay `a < b ? -1 : ...`:

- Hiệu `a - b` có thể overflow thành infinity dù cả hai đầu vào hữu hạn.
- Hiệu có thể underflow thành signed zero.
- NaN lan truyền thành kết quả NaN.
- Nếu cần thứ tự, phép so sánh trực tiếp hoặc `Double.compare(a, b)` diễn đạt rõ hơn.

Ví dụ:

```java
int order = Double.compare(a, b);
if (order < 0) {
    // a đứng trước b theo thứ tự Double.compare
} else if (order > 0) {
    // a đứng sau b
} else {
    // Hai giá trị bằng nhau theo quy tắc Double.compare
}
```

Lưu ý `Double.compare` có quy tắc thứ tự riêng cho NaN và phân biệt `-0.0` với `+0.0`. Nếu nghiệp vụ có semantics khác, định nghĩa comparator tương ứng.

## 14. Khi cần số thập phân chính xác

Nếu bài toán yêu cầu số thập phân chính xác theo chữ số, chẳng hạn tiền tệ hoặc số đo theo quy tắc kế toán, `float`/`double` thường không phải kiểu lưu trữ thích hợp. Dùng `BigDecimal` với quy tắc scale và rounding rõ ràng.

Khởi tạo từ chuỗi:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("0.10");
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal total = price.multiply(BigDecimal.ONE.add(taxRate));

BigDecimal rounded = total.setScale(2, RoundingMode.HALF_UP);
System.out.println(rounded); // 0.11
```

Nếu đầu vào vốn là double nhưng cần chuyển sang BigDecimal theo biểu diễn thập phân chuẩn của double đó, `BigDecimal.valueOf(double)` thường dễ dự đoán hơn `new BigDecimal(double)`. Với dữ liệu tiền tệ nhận từ người dùng hoặc file, ưu tiên parse trực tiếp chuỗi decimal.

`BigDecimal` không tự chọn quy tắc làm tròn nghiệp vụ. Ứng dụng phải quy định scale, rounding mode và cách so sánh (`compareTo` nếu muốn bỏ qua khác biệt scale như 1.0 và 1.00).

## 15. Các lỗi thường gặp

| Lỗi/ngộ nhận | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Xem `Math.ulp(1.0)` là epsilon cho mọi số | Ngưỡng sai theo scale và exponent | Dùng ULP tại giá trị liên quan hoặc tolerance theo miền |
| Xem ULP là sai số toàn bộ thuật toán | Bỏ qua tích lũy sai số và conditioning | Phân tích sai số của chuỗi phép toán |
| Nghĩ `Double.MIN_VALUE` là số âm nhỏ nhất | Hiểu sai hằng số | Đây là số dương nhỏ nhất khác zero |
| Nghĩ double giữ mọi số nguyên lớn chính xác | ID/số đếm có thể bị làm tròn | Dùng long hoặc BigInteger |
| So sánh kết quả tính toán bằng `==` trong mọi trường hợp | Bỏ qua sai số làm tròn hợp lệ | Chọn absolute/relative tolerance phù hợp |
| Dùng một absolute epsilon cho mọi scale | Quá rộng ở số nhỏ hoặc quá hẹp ở số lớn | Kết hợp absolute và relative tolerance |
| Cho rằng `signum(-0.0)` trả +0.0 | Mất dấu zero trong thuật toán | Nhớ signum giữ signed zero |
| Dùng signum để kiểm tra NaN | NaN không thuộc ba trạng thái âm/zero/dương thông thường | Kiểm tra `Double.isNaN` |
| Dùng `signum(a - b)` làm comparator | Hiệu có thể overflow/underflow | Dùng so sánh trực tiếp hoặc `Double.compare` |
| Dùng double cho tiền tệ | Sai số nhị phân ảnh hưởng phép tính decimal | Dùng BigDecimal và rounding policy |

## 16. Bài tập tự kiểm tra

### Bài 1: ULP quanh 1.0

`Math.ulp(1.0)` của double bằng bao nhiêu theo lũy thừa của 2?

**Đáp án:** 2⁻⁵². Đây là khoảng cách biểu diễn cục bộ phía trên 1.0.

### Bài 2: ULP phụ thuộc scale

Vì sao `Math.ulp(2.0)` lớn gấp đôi `Math.ulp(1.0)`?

**Đáp án:** Khi exponent tăng một đơn vị, khoảng cách giữa các giá trị binary64 liền kề trong vùng đó tăng gấp đôi.

### Bài 3: Zero và subnormal

`Math.ulp(0.0)` trả về gì?

**Đáp án:** `Double.MIN_VALUE`, tức số double dương nhỏ nhất khác zero.

### Bài 4: Giới hạn số nguyên

Vì sao `9_007_199_254_740_992d + 1.0 == 9_007_199_254_740_992d` có thể là true?

**Đáp án:** Đây là 2⁵³; tại độ lớn này ULP của double là 2. Giá trị 2⁵³ + 1 không biểu diễn được và phép cộng được làm tròn về một giá trị biểu diễn lân cận.

### Bài 5: Signed zero

`Math.signum(-0.0)` trả về gì? Làm sao xác nhận dấu?

**Đáp án:** Trả về -0.0. Có thể kiểm tra bằng `Double.doubleToRawLongBits` hoặc quan sát `1.0 / result` cho ra negative infinity.

### Bài 6: NaN

`Math.signum(Double.NaN)` có trả về 0.0 không?

**Đáp án:** Không. Kết quả là NaN. Dùng `Double.isNaN` để xử lý riêng.

### Bài 7: So sánh gần bằng

Vì sao tolerance nên kết hợp absolute và relative?

**Đáp án:** Absolute tolerance xử lý vùng gần zero; relative tolerance điều chỉnh theo độ lớn của giá trị để một ngưỡng cố định không áp sai cho mọi scale.

### Bài 8: Tiền tệ

Vì sao không nên dựa vào `Math.ulp()` để sửa sai số khi tính tiền?

**Đáp án:** ULP chỉ mô tả khoảng cách biểu diễn nhị phân cục bộ. Tiền tệ thường cần quy tắc decimal và làm tròn nghiệp vụ; dùng BigDecimal với scale/rounding rõ ràng.

## 17. Tài liệu đối chiếu

- [Java SE 25 API — Math.ulp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#ulp(double)): kích thước ULP và các trường hợp đặc biệt.
- [Java SE 25 API — Math.signum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#signum(double)): dấu của giá trị float/double, signed zero và NaN.
- [Java SE 25 API — Math.nextUp / nextDown](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): giá trị dấu phẩy động kế tiếp theo hướng tăng/giảm.
- [Java SE 25 API — Double](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html): giới hạn binary64, MIN_VALUE, MIN_NORMAL, NaN và infinity.
- [Java SE 25 API — Float](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Float.html): giới hạn binary32 và các giá trị đặc biệt.
- [Java SE 25 API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): số thập phân chính xác theo scale và rounding mode.

**Ghi nhớ:** ULP mô tả độ phân giải cục bộ, thay đổi theo exponent và có vùng subnormal; nó không phải sai số tổng của thuật toán. signum() trả dấu nhưng giữ -0.0 và truyền NaN. Khi so sánh kết quả tính toán, chọn tolerance theo scale và miền nghiệp vụ; khi cần decimal chính xác, dùng BigDecimal với quy tắc làm tròn rõ ràng.
