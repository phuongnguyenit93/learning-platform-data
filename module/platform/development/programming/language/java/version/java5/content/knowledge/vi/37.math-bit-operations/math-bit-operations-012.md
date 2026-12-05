# Kiểm thử NaN, vô cực, số không có dấu và các giá trị biên

## 1. Vì sao cần kiểm thử các giá trị đặc biệt?

Kiểu `double` của Java tuân theo số học dấu phẩy động IEEE 754. Ngoài các số hữu hạn thông thường, nó còn biểu diễn NaN (Not-a-Number), dương vô cực, âm vô cực, +0.0 và -0.0. Miền hữu hạn cũng có các ranh giới quan trọng như số chuẩn nhỏ nhất, số dưới chuẩn nhỏ nhất và giá trị hữu hạn lớn nhất.

Các giá trị này thường xuất hiện trong tính toán khoa học, xử lý tín hiệu, thống kê, mô hình tài chính, hình học và thuật toán tối ưu. Chúng cũng có thể phát sinh từ phép chia cho zero, overflow, underflow hoặc dữ liệu đầu vào.

Một bộ kiểm thử chỉ dùng các số dương bình thường có thể bỏ sót lỗi nghiêm trọng. Cần kiểm tra riêng:

- NaN và cách nó lan truyền qua phép toán.
- Positive/negative infinity và overflow.
- Signed zero và ảnh hưởng đến phép chia, so sánh.
- Subnormal values và ranh giới normal/subnormal.
- Giá trị ngay trước, tại và ngay sau các ranh giới biểu diễn.
- Khác biệt giữa phép so sánh số học, thứ tự sắp xếp và equality của wrapper.

## 2. Các nhóm giá trị của double

Một `double` là số dấu phẩy động nhị phân 64 bit. Các nhóm giá trị chính:

| Nhóm | Ví dụ/API | Ý nghĩa |
| --- | --- | --- |
| Số hữu hạn bình thường | `1.25`, `-42.0` | Có giá trị hữu hạn |
| Số dưới chuẩn (subnormal) | `Double.MIN_VALUE` | Dương nhỏ nhất khác 0; độ chính xác tương đối giảm gần zero |
| Zero dương | `+0.0` | Zero có bit dấu dương |
| Zero âm | `-0.0` | Zero có bit dấu âm |
| Dương vô cực | `Double.POSITIVE_INFINITY` | Kết quả vượt giới hạn theo hướng dương hoặc phép chia tương ứng |
| Âm vô cực | `Double.NEGATIVE_INFINITY` | Kết quả vượt giới hạn theo hướng âm hoặc phép chia tương ứng |
| NaN | `Double.NaN` | Kết quả không phải số, chẳng hạn 0/0 |

Không gom tất cả giá trị “không phải số bình thường” thành một nhóm. Zero có dấu, infinity và NaN có semantics khác nhau; chúng cần assertion và xử lý riêng.

## 3. Tạo và nhận diện NaN

Có thể dùng hằng `Double.NaN` hoặc tạo NaN từ một phép toán không xác định:

~~~java
double nan1 = Double.NaN;
double nan2 = 0.0 / 0.0;

System.out.println(Double.isNaN(nan1)); // true
System.out.println(Double.isNaN(nan2)); // true
~~~

Dùng `Double.isNaN(value)` để kiểm tra. Không kiểm tra bằng `value == Double.NaN`, vì mọi phép so sánh bằng với NaN đều trả false, kể cả so sánh một biến NaN với chính nó.

~~~java
double value = Double.NaN;

System.out.println(value == Double.NaN); // false
System.out.println(value != Double.NaN); // true
System.out.println(value == value);      // false
~~~

Đây là quy tắc IEEE 754 và là nguồn gây lỗi phổ biến khi viết validation hoặc assertion.

## 4. NaN lan truyền qua phép toán

Nhiều phép toán số học với NaN tiếp tục cho kết quả NaN:

~~~java
double nan = Double.NaN;

System.out.println(nan + 1.0);       // NaN
System.out.println(nan * 2.0);       // NaN
System.out.println(Math.sqrt(nan));  // NaN
System.out.println(Math.sin(nan));   // NaN
~~~

Một giá trị NaN có thể làm hỏng chuỗi tính toán nếu ứng dụng không phát hiện sớm. Khi nhận dữ liệu từ bên ngoài hoặc trước khi lưu kết quả quan trọng, hãy xác định NaN có được phép hay không.

Không thay NaN bằng zero một cách âm thầm. NaN có thể biểu thị dữ liệu thiếu, phép toán không xác định hoặc lỗi miền đầu vào; cách xử lý phải theo hợp đồng nghiệp vụ.

## 5. Các phép so sánh với NaN

Theo toán tử so sánh primitive:

- `NaN == x` luôn false, kể cả khi x cũng là NaN.
- `NaN != x` luôn true.
- `NaN < x`, `NaN <= x`, `NaN > x`, `NaN >= x` đều false.

Ví dụ:

~~~java
double nan = Double.NaN;

System.out.println(nan < 0.0);   // false
System.out.println(nan > 0.0);   // false
System.out.println(nan <= 0.0);  // false
System.out.println(nan >= 0.0);  // false
System.out.println(nan != 0.0);  // true
~~~

Vì mọi phép so sánh thứ tự đều false, điều kiện dạng `if (value < 0) ... else ...` có thể đưa NaN vào nhánh else như thể nó là số không âm. Nếu NaN không hợp lệ, kiểm tra `Double.isNaN` trước khi phân nhánh.

## 6. Nhận diện infinity và số hữu hạn

Java cung cấp:

- `Double.isInfinite(value)`: true với positive hoặc negative infinity.
- `Double.isNaN(value)`: true với NaN.
- `Double.isFinite(value)`: true khi giá trị không phải NaN và không phải infinity; API này có từ Java 8.

~~~java
double[] values = {
    1.0,
    Double.NaN,
    Double.POSITIVE_INFINITY,
    Double.NEGATIVE_INFINITY
};

for (int i = 0; i < values.length; i++) {
    double value = values[i];
    boolean finite = !Double.isNaN(value)
            && !Double.isInfinite(value);
    System.out.println("finite=" + finite);
}
~~~

Trong code tương thích Java 5, có thể kiểm tra hữu hạn bằng `!Double.isNaN(value) && !Double.isInfinite(value)`. Với JDK 8+, `Double.isFinite(value)` diễn đạt trực tiếp ý định.

Không nhầm “finite” với “normal”: số subnormal vẫn hữu hạn. Cũng không nhầm infinity với NaN; infinity có thứ tự số học, còn NaN có quy tắc so sánh riêng.

## 7. Positive infinity và negative infinity

Có thể lấy infinity từ hằng của Double hoặc từ phép toán:

~~~java
double positive = Double.POSITIVE_INFINITY;
double negative = Double.NEGATIVE_INFINITY;

System.out.println(Double.isInfinite(positive)); // true
System.out.println(Double.isInfinite(negative)); // true
System.out.println(positive > 1.0);               // true
System.out.println(negative < -1.0);              // true
~~~

Infinity có dấu và tham gia một số phép so sánh theo thứ tự:

- Positive infinity lớn hơn mọi số hữu hạn.
- Negative infinity nhỏ hơn mọi số hữu hạn.
- Hai infinity cùng dấu bằng nhau khi dùng toán tử `==`.
- Positive infinity khác negative infinity.

Một giá trị infinity có thể là kết quả hợp lệ của phép toán IEEE 754 nhưng không phù hợp với miền dữ liệu nghiệp vụ. Ứng dụng cần quyết định có chấp nhận, giới hạn hay báo lỗi.

## 8. Các phép toán tạo ra infinity hoặc NaN

Một số trường hợp điển hình:

| Phép toán | Kết quả |
| --- | --- |
| `1.0 / +0.0` | Positive infinity |
| `-1.0 / +0.0` | Negative infinity |
| `1.0 / -0.0` | Negative infinity |
| `0.0 / 0.0` | NaN |
| `Infinity / Infinity` | NaN |
| `Infinity - Infinity` | NaN |
| `0.0 * Infinity` | NaN |
| Số hữu hạn rất lớn nhân thêm hệ số lớn | Có thể overflow thành infinity |

~~~java
System.out.println(1.0 / 0.0); // Infinity
System.out.println(1.0 / -0.0); // -Infinity
System.out.println(0.0 / 0.0); // NaN
System.out.println(Double.POSITIVE_INFINITY
        - Double.POSITIVE_INFINITY); // NaN
~~~

Khác với phép chia số nguyên, phép chia double cho zero không ném `ArithmeticException`; nó tuân theo quy tắc floating-point. Vì vậy, nếu ứng dụng không muốn infinity hoặc NaN, cần kiểm tra mẫu số và kết quả rõ ràng.

## 9. Signed zero: +0.0 và -0.0

IEEE 754 có hai biểu diễn zero khác nhau về bit dấu. Trong Java, cả hai đều so sánh bằng nhau bằng toán tử `==`:

~~~java
double positiveZero = +0.0;
double negativeZero = -0.0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(positiveZero < negativeZero);  // false
System.out.println(negativeZero < positiveZero);  // false
~~~

Dù so sánh bằng nhau, signed zero có thể tạo kết quả khác khi dùng làm mẫu số:

~~~java
System.out.println(1.0 / positiveZero); // Infinity
System.out.println(1.0 / negativeZero); // -Infinity
~~~

Do đó, không được mặc định +0.0 và -0.0 có thể thay thế cho nhau trong mọi thuật toán. Nếu dấu zero mang ý nghĩa, hãy kiểm tra nó bằng bit representation hoặc API phù hợp.

## 10. Phát hiện zero âm

Có thể dùng `Double.doubleToRawLongBits` để đọc bit pattern nguyên thủy:

~~~java
double value = -0.0;

boolean negativeZero =
        Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0);

System.out.println(negativeZero); // true
~~~

Có thể dùng `Double.doubleToLongBits` cho zero vì phương thức này vẫn giữ bit dấu. Khác biệt giữa hai API chủ yếu quan trọng với NaN: `doubleToLongBits` canonicalize NaN, còn `doubleToRawLongBits` cố giữ payload bit.

Một cách khác là kiểm tra zero và reciprocal, nhưng phép reciprocal có thể không phù hợp nếu thuật toán muốn tránh phép chia. Kiểm tra bit diễn đạt trực tiếp mục tiêu nhận diện signed zero.

## 11. So sánh primitive, Double.compare và Double.equals

Ba cách so sánh có semantics khác nhau:

| Trường hợp | Primitive `==` | `Double.compare(a,b)` | `Double.equals` |
| --- | --- | --- | --- |
| Hai NaN | false | 0 | true |
| +0.0 và -0.0 | true | khác nhau; -0.0 đứng trước +0.0 | false |
| Hai số hữu hạn cùng giá trị | true | 0 | true nếu cùng biểu diễn giá trị theo quy tắc Double |
| Hai infinity cùng dấu | true | 0 | true |

`Double.compare` cung cấp thứ tự toàn phần cho mục đích sắp xếp: NaN được xếp sau các giá trị số, và -0.0 được phân biệt với +0.0. `Double.equals` phù hợp với equality của wrapper, trong đó tất cả NaN được xem là bằng nhau còn hai signed zero khác nhau.

Chọn phép so sánh theo mục tiêu. So sánh số học, equality của object và thứ tự sort không phải cùng một hợp đồng.

## 12. NaN trong collection và sorting

Khi dùng `Double` làm key hoặc phần tử collection, semantics wrapper có thể khác primitive:

~~~java
Double positiveZero = Double.valueOf(+0.0);
Double negativeZero = Double.valueOf(-0.0);
Double nanA = Double.valueOf(Double.NaN);
Double nanB = Double.valueOf(0.0 / 0.0);

System.out.println(positiveZero.equals(negativeZero)); // false
System.out.println(nanA.equals(nanB));                 // true
~~~

Một `HashSet<Double>` có thể chứa cả +0.0 và -0.0 như hai key khác nhau, nhưng nhiều biểu diễn NaN được canonicalize trong equality/hash của wrapper và được xem như cùng một giá trị key.

Khi sort bằng natural ordering của Double, thứ tự tuân theo `Double.compareTo`: negative infinity, số hữu hạn, -0.0, +0.0, positive infinity rồi NaN. Nếu nghiệp vụ cần loại NaN hoặc gom hai signed zero, hãy chuẩn hóa dữ liệu hoặc cung cấp Comparator riêng.

## 13. NaN payload và raw bit pattern

IEEE 754 cho phép nhiều bit pattern NaN. Java có hai phép chuyển đổi liên quan:

- `Double.doubleToLongBits(value)`: canonicalize mọi NaN thành một biểu diễn NaN chuẩn.
- `Double.doubleToRawLongBits(value)`: trả raw bit pattern, có thể giữ payload NaN hiện có.

~~~java
long bits = 0x7ff8000000000001L;
double nan = Double.longBitsToDouble(bits);

long raw = Double.doubleToRawLongBits(nan);
long canonical = Double.doubleToLongBits(nan);

System.out.printf("raw=%016X%n", raw);
System.out.printf("canonical=%016X%n", canonical);
~~~

Không dựa vào NaN payload để lưu metadata nghiệp vụ qua phép toán. JVM hoặc phép tính có thể quiet/canonicalize NaN; các thao tác số học không bảo đảm giữ payload theo cách ứng dụng mong muốn.

Raw bits hữu ích cho chẩn đoán, serialization định dạng nhị phân đặc biệt hoặc kiểm thử representation. Với logic ứng dụng thông thường, dùng `Double.isNaN`.

## 14. Ranh giới normal và subnormal

Double có số normal và số subnormal. Subnormal lấp khoảng cách giữa zero và số normal dương nhỏ nhất, giúp biểu diễn các giá trị rất nhỏ với độ chính xác tương đối giảm dần.

Các hằng quan trọng:

- `Double.MIN_VALUE`: số double dương nhỏ nhất khác 0; đây là subnormal nhỏ nhất, không phải độ lớn nhỏ nhất theo nghĩa trị tuyệt đối.
- `Double.MIN_NORMAL`: số normal dương nhỏ nhất; có từ Java 6.
- `Double.MAX_VALUE`: số hữu hạn dương lớn nhất.

~~~java
System.out.println(Double.MIN_VALUE);
System.out.println(Double.MIN_NORMAL);
System.out.println(Double.MAX_VALUE);
~~~

Với Java 5, `Double.MIN_NORMAL` chưa có; có thể dùng giá trị theo đặc tả hoặc chỉ dùng `Double.MIN_VALUE` và các API đã có. Trong code hiện đại, `MIN_NORMAL` giúp phân biệt rõ ranh giới normal/subnormal.

Đừng nhầm `Double.MIN_VALUE` với số âm nhỏ nhất. Nó là số dương gần zero nhất khác 0; `-Double.MAX_VALUE` mới là đầu hữu hạn âm có độ lớn lớn nhất.

## 15. Kiểm thử các giá trị sát ranh giới bằng nextAfter

`Math.nextAfter(start, direction)` trả về giá trị floating-point kế tiếp từ start theo hướng direction. API này có từ Java 6 (không có ở Java 5) và hữu ích để tạo test ngay trước/sau một ranh giới biểu diễn.

~~~java
double belowOne = Math.nextAfter(1.0, 0.0);
double aboveOne = Math.nextAfter(1.0, Double.POSITIVE_INFINITY);

System.out.println(belowOne < 1.0); // true
System.out.println(aboveOne > 1.0); // true
~~~

Có thể tạo giá trị kế tiếp trên hai phía của zero, MIN_NORMAL hoặc MAX_VALUE. Đây là cách chính xác hơn việc tự cộng một epsilon tùy ý, vì khoảng cách giữa các số double thay đổi theo độ lớn.

`Math.nextAfter` giúp kiểm thử ranh giới biểu diễn, không thay thế quy tắc epsilon của thuật toán nghiệp vụ.

## 16. ULP và độ chính xác gần một giá trị

ULP (unit in the last place) mô tả khoảng cách giữa các giá trị floating-point liên tiếp quanh một số. `Math.ulp(x)` trả về độ lớn một ULP tại x; API có từ Java 5.

~~~java
double x = 1.0;

System.out.println(Math.ulp(x));
System.out.println(Math.ulp(1000000.0));
System.out.println(Math.ulp(0.0)); // Double.MIN_VALUE
~~~

Khoảng cách biểu diễn thường tăng theo độ lớn của số. Vì vậy, một epsilon tuyệt đối cố định có thể quá lớn ở gần zero và quá nhỏ ở giá trị rất lớn.

Khi kiểm thử sai số, cần chọn tolerance dựa trên scale của dữ liệu và yêu cầu thuật toán. Có thể dùng absolute tolerance gần zero, relative tolerance ở miền giá trị lớn hoặc ULP-based comparison cho trường hợp cần đánh giá khoảng cách biểu diễn.

## 17. Overflow và underflow

Overflow xảy ra khi kết quả có độ lớn vượt miền biểu diễn hữu hạn của double; kết quả có thể thành positive hoặc negative infinity. Underflow xảy ra khi kết quả quá nhỏ để giữ độ chính xác bình thường; nó có thể trở thành subnormal hoặc zero.

~~~java
double overflow = Double.MAX_VALUE * 2.0;
double underflow = Double.MIN_VALUE / 2.0;

System.out.println(overflow);  // Infinity
System.out.println(underflow); // thường là 0.0 do làm tròn
~~~

Không phải mọi kết quả nhỏ đều lập tức thành zero: subnormal cho phép biểu diễn một vùng giá trị dưới MIN_NORMAL. Khi nhỏ hơn nửa giá trị subnormal nhỏ nhất, kết quả có thể làm tròn về zero.

Kiểm thử cần có giá trị ngay trên/dưới ranh giới để phát hiện thuật toán nhạy với overflow/underflow. Không chỉ kiểm tra một số rất lớn hoặc rất nhỏ tùy ý.

## 18. Math.min và Math.max với NaN và signed zero

`Math.min` và `Math.max` có quy tắc đặc biệt:

- Nếu một đối số là NaN, kết quả là NaN.
- Nếu các đối số là +0.0 và -0.0, `Math.min` trả -0.0.
- Với cùng cặp zero, `Math.max` trả +0.0.

~~~java
System.out.println(Math.min(Double.NaN, 1.0)); // NaN
System.out.println(Math.max(1.0, Double.NaN)); // NaN

double minZero = Math.min(+0.0, -0.0);
double maxZero = Math.max(+0.0, -0.0);

System.out.println(
        Double.doubleToRawLongBits(minZero)
        == Double.doubleToRawLongBits(-0.0)); // true
System.out.println(
        Double.doubleToRawLongBits(maxZero)
        == Double.doubleToRawLongBits(+0.0)); // true
~~~

Nếu muốn bỏ qua NaN hoặc chuẩn hóa signed zero, hãy viết policy rõ ràng thay vì giả định min/max tự làm sạch dữ liệu.

## 19. Thiết kế assertion cho giá trị đặc biệt

Không nên dùng cùng một assertion cho mọi loại double. Chọn assertion theo semantics:

| Điều cần xác minh | Cách kiểm tra |
| --- | --- |
| Kết quả phải là NaN | `Double.isNaN(actual)` |
| Kết quả phải là infinity | `Double.isInfinite(actual)` và kiểm tra dấu |
| Kết quả phải hữu hạn | `Double.isFinite(actual)` trên Java 8+, hoặc kiểm tra tương đương |
| Kết quả là +0.0 hay -0.0 | So sánh raw bits hoặc dùng reciprocal khi phù hợp |
| Kết quả số gần expected | Absolute/relative tolerance |
| Biểu diễn bit phải giống hệt | So sánh `doubleToRawLongBits` theo hợp đồng |

Ví dụ helper cho giá trị hữu hạn:

Helper dưới đây yêu cầu hai tolerance hữu hạn và không âm; relative tolerance được giới hạn tối đa 1.0 để ngưỡng tương đối không vượt quá scale so sánh. Đây là hợp đồng của helper minh họa, ứng dụng có thể chọn giới hạn khác theo miền dữ liệu.

~~~java
static boolean nearlyEqual(double actual,
                           double expected,
                           double absoluteTolerance,
                           double relativeTolerance) {
    if (Double.isNaN(absoluteTolerance)
            || Double.isInfinite(absoluteTolerance)
            || absoluteTolerance < 0.0
            || Double.isNaN(relativeTolerance)
            || Double.isInfinite(relativeTolerance)
            || relativeTolerance < 0.0
            || relativeTolerance > 1.0) {
        throw new IllegalArgumentException("Invalid tolerance");
    }
    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return false;
    }
    if (actual == expected) {
        return true; // Bao gồm cùng infinity và hai signed zero theo số học.
    }
    if (Double.isInfinite(actual) || Double.isInfinite(expected)) {
        return false;
    }

    double scale = Math.max(Math.abs(actual), Math.abs(expected));
    double tolerance = Math.max(
            absoluteTolerance, relativeTolerance * scale);
    return Math.abs(actual - expected) <= tolerance;
}
~~~

Helper này dành cho so sánh gần đúng của số hữu hạn và coi hai signed zero là bằng nhau theo toán học. Nếu cần phân biệt dấu zero hoặc yêu cầu bitwise equality, hãy dùng assertion riêng. Kiểm tra NaN/infinity trước giúp tránh để tolerance vô tình che giấu special value.

## 20. Double.isFinite và tương thích phiên bản Java

`Double.isFinite(double)` được bổ sung từ Java 8. Nó trả true khi giá trị hữu hạn, bao gồm cả zero và subnormal.

~~~java
double[] values = {
    0.0,
    -0.0,
    Double.MIN_VALUE,
    Double.MAX_VALUE,
    Double.POSITIVE_INFINITY,
    Double.NaN
};

for (int i = 0; i < values.length; i++) {
    System.out.println(Double.isFinite(values[i]));
}
~~~

Nếu module cần tương thích Java 5, thay lời gọi trên bằng:

~~~java
static boolean isFiniteCompat(double value) {
    return !Double.isNaN(value) && !Double.isInfinite(value);
}
~~~

Đây là ví dụ về việc kiểm tra phiên bản API khi học lịch sử Java. Hãy ghi rõ baseline JDK của dự án; không dùng API Java 8+ trong code cần biên dịch bằng Java 5.

## 21. Bộ test biên nên có những nhóm nào?

Một bộ test cho thuật toán double thường nên bao gồm:

| Nhóm | Giá trị gợi ý | Mục tiêu |
| --- | --- | --- |
| Zero | +0.0, -0.0 | Phân biệt dấu và phép chia |
| NaN | Double.NaN, 0.0/0.0 | Kiểm tra propagation và validation |
| Infinity | ±Infinity | Kiểm tra dấu, thứ tự và overflow |
| Normal nhỏ | Double.MIN_NORMAL (Java 6+) | Ranh giới normal/subnormal |
| Subnormal | Double.MIN_VALUE | Giá trị dương khác zero nhỏ nhất |
| Hữu hạn lớn | Double.MAX_VALUE | Overflow và độ chính xác |
| Sát một ranh giới | Math.nextAfter(x, direction) (Java 6+) | Kiểm tra hai phía của giá trị |
| Giá trị gần nhau | x và x + Math.ulp(x) | Kiểm tra tolerance/ULP |
| Input sai miền | Giá trị làm sqrt/log không xác định | Kiểm tra NaN và lỗi nghiệp vụ |

Ngoài danh sách cố định, hãy sinh test theo miền dữ liệu thật của thuật toán. Ví dụ thuật toán chuẩn hóa vector cần test vector zero; phép chia cần test denominator zero và gần zero; phép căn bậc hai cần test âm nhỏ do sai số.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| So sánh NaN bằng == | Luôn false, kể cả với chính nó | Dùng Double.isNaN |
| Nghĩ NaN lớn hơn mọi số | Các phép <, > đều false | Kiểm tra NaN trước khi sắp thứ tự |
| Nghĩ infinity là NaN | Xử lý sai giá trị overflow | Dùng isInfinite và kiểm tra dấu |
| Gộp +0.0 và -0.0 trong mọi ngữ cảnh | Mất dấu ảnh hưởng phép chia | Kiểm tra raw bits nếu dấu quan trọng |
| Dùng Double.MIN_VALUE làm normal nhỏ nhất | Hiểu sai vùng dưới chuẩn | Phân biệt MIN_VALUE và MIN_NORMAL |
| Chỉ test số hữu hạn thông thường | Bỏ sót overflow/underflow và NaN | Bổ sung test đặc biệt và sát ranh giới |
| Dùng epsilon cố định cho mọi độ lớn | Tolerance quá lỏng hoặc quá chặt | Dùng absolute/relative hoặc ULP theo miền |
| So sánh wrapper Double như primitive | Sai semantics equality của collection | Phân biệt ==, Double.compare và equals |
| Dựa vào NaN payload sau phép toán | Payload có thể bị canonicalize/quiet | Chỉ dùng raw bits khi hợp đồng yêu cầu |
| Dùng Double.isFinite trong code Java 5 | Không biên dịch trên baseline cũ | Dùng isNaN/isInfinite hoặc nâng baseline |
| Nghĩ phép chia double cho zero ném exception | Bỏ sót Infinity/NaN | Kiểm tra kết quả theo IEEE 754 |
| Chỉ kiểm tra kết quả cuối | Không tìm được bước đầu tiên sinh special value | Kiểm tra invariant ở các ranh giới tính toán |

## 23. Bài tập thực hành

**Bài tập 1 — NaN.** Tạo NaN từ Double.NaN và 0.0/0.0. Kiểm tra ==, !=, <, > và Double.isNaN. Giải thích vì sao không thể dùng == để nhận diện NaN.

**Bài tập 2 — Infinity.** Tính 1.0/+0.0, 1.0/-0.0, -1.0/+0.0 và Double.MAX_VALUE*2.0. Kiểm tra dấu và phân biệt infinity với NaN.

**Bài tập 3 — Signed zero.** So sánh +0.0 và -0.0 bằng ==, Double.compare, Double.equals và raw bits. Kiểm tra reciprocal của từng giá trị.

**Bài tập 4 — NaN payload.** Tạo NaN bằng Double.longBitsToDouble với một bit pattern, so sánh doubleToRawLongBits và doubleToLongBits. Không giả định phép toán sau đó giữ nguyên payload.

**Bài tập 5 — Normal và subnormal.** In Double.MIN_VALUE, Double.MIN_NORMAL và Double.MAX_VALUE. Dùng Math.nextAfter để kiểm tra giá trị sát ranh giới normal/subnormal.

**Bài tập 6 — ULP.** Tính Math.ulp tại 1.0, 1_000_000.0 và 0.0. So sánh khoảng cách biểu diễn và thiết kế tolerance phù hợp.

**Bài tập 7 — Overflow/underflow.** Tạo phép nhân gây overflow và phép chia gây underflow. Phân biệt subnormal với zero và kiểm tra Double.isFinite.

**Bài tập 8 — Collection semantics.** Đưa +0.0, -0.0 và nhiều NaN vào HashSet<Double>. Giải thích equality/hash của wrapper và thứ tự natural ordering.

**Bài tập 9 — Math.min/max.** Kiểm tra min/max với NaN và hai signed zero. Xác minh bit dấu của kết quả.

**Bài tập 10 — Test helper.** Viết helper absolute/relative tolerance cho số hữu hạn; bổ sung assertion riêng cho NaN, infinity và signed zero. Chạy test với giá trị gần zero và rất lớn.

## 24. Ghi nhớ

- `double` có số hữu hạn, subnormal, +0.0, -0.0, positive/negative infinity và NaN.
- Dùng `Double.isNaN` để nhận diện NaN; không dùng toán tử == vì NaN không bằng chính nó.
- Dùng `Double.isInfinite` để nhận diện infinity; phân biệt dấu và không gộp infinity với NaN.
- +0.0 và -0.0 bằng nhau theo toán tử == nhưng có bit dấu khác và có thể tạo kết quả phép chia khác nhau.
- `Double.compare`, `Double.equals` và primitive comparison có semantics khác nhau với NaN và signed zero.
- `doubleToLongBits` canonicalize NaN; `doubleToRawLongBits` phục vụ kiểm tra raw representation.
- `Double.MIN_VALUE` là subnormal dương nhỏ nhất; `Double.MIN_NORMAL` là normal dương nhỏ nhất (Java 6+).
- `Math.nextAfter` (Java 6+) và `Math.ulp` (Java 5+) hữu ích để tạo test sát ranh giới và đánh giá khoảng cách biểu diễn.
- Overflow có thể tạo infinity; underflow có thể tạo subnormal hoặc zero.
- Dùng assertion riêng cho NaN, infinity, signed zero, bit pattern và so sánh gần đúng; không dùng một tolerance cho mọi loại giá trị.
- `Double.isFinite` có từ Java 8; với baseline Java 5, dùng `!Double.isNaN(x) && !Double.isInfinite(x)`.
- Thiết kế test từ miền dữ liệu thực tế, bao gồm special values, giá trị sát ranh giới và các phép toán có nguy cơ sinh NaN/infinity.

