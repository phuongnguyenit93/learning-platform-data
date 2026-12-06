# Lựa chọn Math hoặc StrictMath theo yêu cầu tái lập kết quả

## 1. Vì sao Java có cả Math và StrictMath?

Java cung cấp hai lớp tiện ích toán học có nhiều phương thức tương ứng:

- `Math` hướng đến các phép toán số học phổ biến và cho phép implementation tận dụng tối ưu của nền tảng khi hợp đồng API cho phép.
- `StrictMath` đặt trọng tâm vào kết quả có tính tái lập giữa các implementation Java. Các hàm toán học được đặc tả theo thuật toán tương thích fdlibm để cùng đầu vào cho cùng kết quả được quy định.

Cả hai đều là API chuẩn, vẫn được sử dụng trong Java hiện đại. Việc chọn lớp nào phụ thuộc vào yêu cầu của ứng dụng:

- Chọn `Math` làm lựa chọn mặc định cho tính toán thông thường khi không cần kết quả hàm toán học giống bit-for-bit giữa các nền tảng.
- Chọn `StrictMath` khi kết quả của các hàm toán học cần tái lập giữa các implementation Java, ví dụ mô phỏng, kiểm thử tham chiếu hoặc quy trình khoa học cần đối chiếu kết quả.
- Chọn `BigDecimal` cùng quy tắc làm tròn khi yêu cầu là số thập phân chính xác theo nghiệp vụ, chẳng hạn tiền tệ. `StrictMath` không biến số dấu phẩy động thành số thập phân chính xác.

Bài thuộc chương **Toán học và bit** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào khác biệt về hợp đồng kết quả, phạm vi của tính tái lập, cách kiểm thử kết quả floating-point và lựa chọn API theo mục tiêu. Ví dụ dùng cú pháp Java 5, không dựa vào API được thêm ở các phiên bản ngôn ngữ mới hơn.

## 2. Điểm chung của Math và StrictMath

`Math` và `StrictMath` cung cấp các phép toán toán học thông dụng như:

- Trị tuyệt đối: `abs`.
- Cực đại và cực tiểu: `max`, `min`.
- Căn bậc hai: `sqrt`.
- Lũy thừa và logarit: `pow`, `exp`, `log`, `log10`.
- Lượng giác: `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`.
- Làm tròn: `ceil`, `floor`, `rint`, `round`.
- Các hàm liên quan đến số mũ và dấu phẩy động.

Cách gọi giống nhau, chỉ thay tên lớp:

```java
double angle = 0.75;

double fastPath = Math.sin(angle);
double reproduciblePath = StrictMath.sin(angle);

System.out.println(fastPath);
System.out.println(reproduciblePath);
```

Không cần tạo instance vì các phương thức là static. Cả hai lớp đều có các hằng số toán học như `PI` và `E`.

### 2.1. Khác biệt nằm ở hợp đồng kết quả của từng phương thức

Không nên hiểu rằng mọi phương thức `Math` đều cho kết quả khác `StrictMath`. Nhiều phép toán có hợp đồng kết quả giống nhau hoặc được đặc tả đủ chặt để kết quả trùng nhau. Khác biệt đáng chú ý xuất hiện ở những hàm mà `Math` được phép dùng implementation tối ưu riêng, còn `StrictMath` yêu cầu kết quả có tính tái lập theo đặc tả của lớp.

Ví dụ các hàm siêu việt như `sin`, `cos`, `exp`, `log` và `pow` là nhóm cần đọc kỹ đặc tả khi ứng dụng cần đối chiếu kết quả giữa các implementation. Với từng phương thức, Java API quy định độ chính xác, sai số tối đa theo ulp và tính đơn điệu theo hợp đồng tương ứng.

Không suy ra rằng `StrictMath` luôn chính xác tuyệt đối về mặt toán học. Tính tái lập có nghĩa kết quả được quy định nhất quán; nó không có nghĩa mọi hàm đều trả về giá trị toán học chính xác vô hạn.

### 2.2. StrictMath và fdlibm

`StrictMath` được đặc tả theo thuật toán tương thích với thư viện toán học fdlibm cho các hàm liên quan. Mục tiêu là để các implementation Java khác nhau tạo cùng kết quả cho cùng đầu vào theo hợp đồng API.

Điều này hữu ích khi:

- Chạy cùng một phép tính trên nhiều JVM hoặc hệ điều hành.
- So sánh kết quả tính toán giữa các node trong một hệ thống phân tán.
- Dùng kết quả hàm toán học làm dữ liệu tham chiếu trong test.
- Muốn giảm khác biệt do thư viện toán học native của từng nền tảng.

Tuy nhiên, `StrictMath` chỉ giải quyết phần hợp đồng của các hàm mà nó cung cấp. Nó không tự làm toàn bộ thuật toán ứng dụng trở nên deterministic.

## 3. Math: lựa chọn mặc định cho tính toán thông thường

`Math` thường là lựa chọn phù hợp khi ứng dụng cần hàm toán học chuẩn và không có yêu cầu kết quả phải giống bit-for-bit giữa mọi implementation.

Ví dụ:

```java
double radius = 4.5;
double area = Math.PI * radius * radius;
double distance = Math.sqrt(3.0 * 3.0 + 4.0 * 4.0);

System.out.println("area=" + area);
System.out.println("distance=" + distance);
```

Các trường hợp thường dùng `Math`:

- Tính toán giao diện và đồ họa.
- Chuyển đổi góc, tọa độ hoặc khoảng cách.
- Tính thống kê, xếp hạng hoặc điểm số khi sai số floating-point nằm trong giới hạn chấp nhận được.
- Thuật toán số học không cần so khớp bit-for-bit giữa nhiều nền tảng.
- Ứng dụng thông thường muốn dùng implementation mà JDK có thể tối ưu.

### 3.1. Không mặc định Math luôn nhanh hơn

Tên lớp `Math` không phải cam kết rằng mọi lời gọi đều nhanh hơn `StrictMath`. JIT compiler có thể tối ưu hoặc intrinsic một số phương thức; implementation cụ thể còn phụ thuộc JDK, CPU và nền tảng.

Nếu hiệu năng là lý do chọn API:

1. Đo trên JDK và phần cứng thực tế.
2. Dùng dữ liệu đầu vào đại diện cho workload.
3. Đo cả chi phí tổng thể của thuật toán, không chỉ một lời gọi đơn.
4. Kiểm tra kết quả vẫn đáp ứng sai số mà nghiệp vụ chấp nhận.

Không thay đổi từ `StrictMath` sang `Math` chỉ dựa trên giả định rằng tên lớp nói lên tốc độ.

## 4. StrictMath: khi cần kết quả hàm toán học tái lập

`StrictMath` phù hợp khi kết quả của hàm toán học cần nhất quán giữa các implementation Java theo hợp đồng của API.

Ví dụ một phép tính mô phỏng cần cùng đầu vào tạo cùng giá trị hàm lượng giác:

```java
double phase = 1.2345;

double signal = StrictMath.sin(phase);
double envelope = StrictMath.exp(-0.25 * phase);
double response = signal * envelope;

System.out.println(response);
```

Các trường hợp có thể cân nhắc `StrictMath`:

- Mô phỏng cần đối chiếu kết quả giữa các máy.
- Bộ kiểm thử dùng giá trị tham chiếu ổn định cho các hàm siêu việt.
- Tính toán khoa học hoặc kỹ thuật cần giảm sai khác do implementation hàm toán học.
- Hệ thống phân tán cần các node dùng cùng hợp đồng hàm toán học.
- Công cụ tái hiện lỗi cần kết quả hàm toán học có thể lặp lại.

`StrictMath` không thay thế việc xác định sai số, đơn vị đo, thứ tự phép tính và quy tắc xử lý dữ liệu đầu vào.

### 4.1. Kết quả tái lập không đồng nghĩa độ chính xác tuyệt đối

Một hàm có thể được đặc tả để trả kết quả trong giới hạn một hoặc hai ulp. Kết quả đó có thể tái lập nhưng vẫn khác giá trị toán học chính xác do phép tính hữu hạn và làm tròn.

Ví dụ, `StrictMath.sin(x)` trả về một giá trị double hữu hạn. Giá trị này là kết quả floating-point theo hợp đồng API, không phải biểu diễn chính xác vô hạn của sin(x).

Nếu ứng dụng cần sai số nhỏ hơn một ngưỡng, hãy phân tích sai số của thuật toán và miền đầu vào. Không chỉ đổi lớp sang `StrictMath` rồi kết luận sai số đã được giải quyết.

## 5. Tái lập kết quả có phạm vi đến đâu?

Cần phân biệt ba lớp:

1. **Hàm thư viện:** `StrictMath` quy định kết quả nhất quán cho các hàm được đặc tả.
2. **Phép toán floating-point cơ bản:** phép cộng, trừ, nhân, chia và chuyển đổi tuân theo ngữ nghĩa số dấu phẩy động của Java.
3. **Thuật toán tổng thể:** thứ tự phép tính, dữ liệu đầu vào, xử lý NaN/infinity, luồng dữ liệu và các nhánh nghiệp vụ vẫn do ứng dụng quyết định.

Chọn `StrictMath` không tự bảo đảm hai chương trình khác nhau cho cùng kết quả nếu chúng thực hiện các bước theo thứ tự khác nhau.

### 5.1. Phép toán floating-point không có tính kết hợp

Số dấu phẩy động có độ chính xác hữu hạn. Vì vậy, thay đổi thứ tự cộng có thể thay đổi kết quả:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double first = (a + b) + c;
double second = a + (b + c);

System.out.println(first);  // 1.0
System.out.println(second); // 0.0
```

Hai biểu thức toán học có cùng tổng thực, nhưng quá trình làm tròn sau từng phép cộng tạo kết quả floating-point khác nhau.

Để cải thiện khả năng tái lập:

- Giữ thứ tự phép toán ổn định.
- Không phân phối lại phép tính giữa các worker theo cách làm thay đổi thứ tự cộng nếu cần so khớp chính xác.
- Quy định cách tổng hợp kết quả song song.
- Ghi lại phiên bản thuật toán và cấu hình tính toán khi cần tái hiện kết quả.

### 5.2. Ngữ nghĩa floating-point trên JDK hiện đại

Từ Java 17, các phép toán floating-point của Java luôn dùng ngữ nghĩa strict theo chuẩn ngôn ngữ; modifier `strictfp` trở nên dư thừa trong JDK hiện đại. Vì vậy, khi phát triển ứng dụng mới trên JDK hiện hành, không cần thêm `strictfp` chỉ để yêu cầu phép toán cơ bản tuân thủ ngữ nghĩa floating-point của Java.

Điều này không làm `Math` và `StrictMath` trở thành hai lớp giống hệt nhau. Khác biệt về hợp đồng kết quả của các hàm thư viện vẫn cần được xem xét theo từng API.

Với mã chạy trên runtime cũ, quy tắc floating-point lịch sử có thể khác; nội dung module ưu tiên hành vi và API còn phù hợp trên Java hiện đại.

## 6. Ví dụ chọn API theo mục tiêu

### 6.1. Ứng dụng thông thường

Khi chỉ cần tính khoảng cách hoặc góc cho giao diện:

```java
double x = 3.0;
double y = 4.0;

double distance = Math.sqrt(x * x + y * y);
double angle = Math.atan2(y, x);

System.out.println("distance=" + distance);
System.out.println("angle=" + angle);
```

`Math` là lựa chọn tự nhiên vì ứng dụng không yêu cầu kết quả hàm phải giống bit-for-bit trên mọi implementation Java.

### 6.2. Mô phỏng cần đối chiếu giữa nhiều máy

Khi kết quả hàm lượng giác là một phần của trạng thái mô phỏng được so sánh giữa nhiều JVM:

```java
double phase = 0.75;
double amplitude = 2.0;

double x = amplitude * StrictMath.cos(phase);
double y = amplitude * StrictMath.sin(phase);

System.out.println("x=" + x);
System.out.println("y=" + y);
```

Dùng `StrictMath` cho các hàm toán học liên quan giúp các implementation tuân theo cùng hợp đồng kết quả. Vẫn phải giữ ổn định thứ tự các phép nhân, cộng và chuyển đổi dữ liệu.

### 6.3. Một ứng dụng có thể dùng cả hai

Không có quy tắc yêu cầu một ứng dụng chỉ dùng một lớp. Có thể dùng `StrictMath` ở phần cần tái lập và `Math` ở phần tiện ích không có yêu cầu đó:

```java
double simulationValue = StrictMath.exp(-time) * StrictMath.sin(angle);

double displayMagnitude = Math.abs(simulationValue);

System.out.println(displayMagnitude);
```

Hãy ghi rõ ranh giới yêu cầu tái lập. Nếu giá trị cuối được so sánh bit-for-bit giữa các máy, cần đánh giá cả các phép toán sau lời gọi StrictMath và cách serialize kết quả.

## 7. Sai số floating-point và kiểm thử

Không phải mọi phép kiểm thử số học đều nên dùng so sánh bằng tuyệt đối. Cách so sánh phụ thuộc yêu cầu:

- Nếu hợp đồng yêu cầu kết quả bit-for-bit, so sánh biểu diễn bit của giá trị.
- Nếu hợp đồng cho phép sai số, dùng tolerance tuyệt đối và tương đối.
- Nếu đang kiểm tra NaN hoặc infinity, xử lý riêng thay vì áp dụng công thức sai số thông thường.

### 7.1. So sánh bit khi cần kết quả chính xác như nhau

Với kết quả hữu hạn đã được quy định phải giống bit:

```java
double expected = 0.8414709848078965;
double actual = StrictMath.sin(1.0);

boolean sameBits =
        Double.doubleToLongBits(expected)
        == Double.doubleToLongBits(actual);

System.out.println(sameBits);
```

`Double.doubleToLongBits` chuẩn hóa các biểu diễn NaN về một dạng NaN canonical. Nếu bài toán cần phân biệt payload NaN, dùng `Double.doubleToRawLongBits`; đa số ứng dụng không cần kiểm tra payload này.

So sánh bit phân biệt +0.0 và -0.0. Nếu nghiệp vụ coi hai giá trị zero là tương đương về số học, dùng phép so sánh số học hoặc quy tắc riêng thay vì so bit.

### 7.2. So sánh theo tolerance

Với thuật toán chấp nhận sai số, có thể kết hợp tolerance tuyệt đối và tương đối:

```java
static boolean nearlyEqual(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(expected) || Double.isNaN(actual)) {
        return false;
    }

    if (Double.isInfinite(expected) || Double.isInfinite(actual)) {
        return expected == actual;
    }

    if (expected == actual) {
        return true;
    }

    double difference = Math.abs(expected - actual);
    double scale = Math.max(
            Math.abs(expected),
            Math.abs(actual)
    );

    double tolerance = Math.max(
            absoluteTolerance,
            relativeTolerance * scale
    );

    return difference <= tolerance;
}
```

Tolerance tuyệt đối giúp xử lý vùng gần zero; tolerance tương đối mở rộng ngưỡng theo độ lớn của giá trị. Chọn hai ngưỡng theo đơn vị đo và sai số được phép của thuật toán, không lấy một hằng số tùy tiện cho mọi bài toán.

Ví dụ trên giả định các tolerance là số hữu hạn không âm. Trong code production, nên xác thực cấu hình tolerance trước khi dùng.

### 7.3. Kiểm thử giá trị biên

Bộ test nên có các trường hợp:

- Giá trị zero dương và zero âm.
- Giá trị rất lớn và rất nhỏ.
- Subnormal values nếu miền đầu vào có thể tạo ra chúng.
- NaN và positive/negative infinity.
- Đầu vào gần điểm đổi dấu hoặc điểm cực trị.
- Đầu vào ở biên miền mà thuật toán hỗ trợ.
- Giá trị âm nếu hàm nhận miền âm.
- Các giá trị khiến phép tính trung gian dễ overflow hoặc underflow.

Không chỉ kiểm thử một giá trị thông thường rồi suy ra hàm luôn an toàn.

## 8. Math.hypot và StrictMath.hypot

`hypot(x, y)` tính độ dài cạnh huyền:

```text
sqrt(x × x + y × y)
```

Cả `Math` và `StrictMath` đều có `hypot`. API này được bổ sung từ Java 5 và vẫn hữu ích trong tính khoảng cách hai chiều.

`hypot` được thiết kế để tính ổn định hơn biểu thức tự viết `sqrt(x * x + y * y)`, tránh một số trường hợp bình phương trung gian overflow hoặc underflow không cần thiết.

Ví dụ:

```java
double x = 1.0e200;
double y = 1.0e200;

double stable = Math.hypot(x, y);
double reproducible = StrictMath.hypot(x, y);

System.out.println(stable);
System.out.println(reproducible);
```

Chọn `Math.hypot` khi cần phép tính ổn định và không có yêu cầu tái lập bit-for-bit. Chọn `StrictMath.hypot` khi cần kết quả theo hợp đồng tái lập của StrictMath.

### 8.1. Xử lý infinity và NaN

Theo hợp đồng của `hypot`:

- Nếu một đối số là infinity, kết quả là positive infinity, kể cả đối số còn lại là NaN.
- Nếu không có infinity nhưng có NaN, kết quả là NaN.
- Hai zero cho kết quả positive zero.

Đừng tự thay thế `hypot` bằng phép bình phương rồi căn nếu miền dữ liệu có số rất lớn hoặc rất nhỏ. Với khoảng cách nhiều chiều, cần chọn thuật toán norm ổn định phù hợp thay vì cộng bình phương trực tiếp một cách thiếu kiểm soát.

## 9. StrictMath không thay thế BigDecimal

`StrictMath` làm cho các hàm toán học được đặc tả có kết quả tái lập; nó không thay đổi bản chất biểu diễn binary floating-point của `float` và `double`.

Ví dụ:

```java
double decimalFraction = 0.1 + 0.2;

System.out.println(decimalFraction == 0.3); // false
```

Chuyển từ `Math` sang `StrictMath` không sửa vấn đề này. Nếu cần biểu diễn thập phân chính xác:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal sum = a.add(b);

System.out.println(sum); // 0.3
```

Chọn công cụ theo loại dữ liệu:

| Nhu cầu | Công cụ |
| --- | --- |
| Lượng giác, logarit, căn bậc hai thông thường | `Math` |
| Hàm toán học cần kết quả tái lập giữa implementation | `StrictMath` |
| Tiền tệ, decimal chính xác và quy tắc scale | `BigDecimal` |
| So sánh kết quả gần đúng | Tolerance được xác định theo đơn vị và miền giá trị |
| So sánh biểu diễn binary chính xác | So sánh bit khi hợp đồng yêu cầu |

## 10. Các giới hạn cần nhớ khi yêu cầu tái lập

Dùng `StrictMath` là một phần của thiết kế tái lập, không phải giải pháp duy nhất. Để hai lần chạy có thể so sánh được, cần kiểm soát thêm:

1. **Đầu vào:** cùng giá trị binary, cùng thứ tự dữ liệu và cùng cách chuyển đổi.
2. **Thuật toán:** cùng công thức và thứ tự phép toán.
3. **Tổng hợp song song:** cùng cách phân nhóm và gộp kết quả.
4. **Làm tròn:** cùng scale, precision và rounding mode nếu dùng BigDecimal.
5. **Giá trị đặc biệt:** cùng chính sách cho NaN, infinity và signed zero.
6. **Định dạng:** cùng cách serialize số, không phụ thuộc locale ngầm định.
7. **Phiên bản:** ghi nhận JDK và phiên bản thuật toán khi cần tái hiện kết quả lịch sử.

Nếu hệ thống phân tán yêu cầu các node quyết định giống nhau, hãy kiểm tra toàn bộ pipeline. Một hàm StrictMath giống nhau không bù được khác biệt do node nhận input khác, xử lý bản ghi khác thứ tự hoặc áp dụng quy tắc làm tròn khác nhau.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ mọi phương thức Math đều khác StrictMath | Chọn API sai vì hiểu quá mức khác biệt | Đọc hợp đồng từng phương thức |
| Nghĩ StrictMath cho kết quả toán học chính xác tuyệt đối | Bỏ qua sai số floating-point | Phân tích ulp, miền đầu vào và sai số thuật toán |
| Dùng Math rồi yêu cầu bit-for-bit giữa mọi JVM | Kết quả hàm có thể khác trong giới hạn API | Dùng StrictMath ở phần cần tái lập |
| Nghĩ StrictMath làm toàn bộ chương trình deterministic | Thứ tự phép toán hoặc dữ liệu đầu vào vẫn có thể khác | Kiểm soát toàn bộ pipeline |
| Nghĩ Math luôn nhanh hơn | Có thể tối ưu sai dựa trên tên lớp | Benchmark trên JDK và phần cứng thực tế |
| Dùng StrictMath để sửa 0.1 + 0.2 | Vẫn gặp biểu diễn binary floating-point | Dùng BigDecimal khi cần decimal chính xác |
| So sánh double bằng một epsilon cố định cho mọi miền | Sai ở số rất lớn hoặc rất gần zero | Kết hợp absolute và relative tolerance |
| Dùng tolerance mà không xử lý infinity | Công thức sai số có thể chấp nhận nhầm giá trị | Xử lý NaN/infinity trước |
| Cộng song song theo thứ tự thay đổi | Kết quả floating-point có thể thay đổi | Cố định chiến lược reduction |
| Tự viết sqrt(x*x+y*y) cho số cực lớn | Bình phương trung gian có thể overflow | Dùng hypot |
| Đổi Math/StrictMath mà không kiểm thử biên | Bỏ sót NaN, infinity, signed zero hoặc subnormal | Thêm test giá trị biên |
| Dùng toString theo locale mặc định làm giao thức | Dữ liệu trao đổi có thể không ổn định | Định nghĩa format máy đọc và locale rõ ràng |

## 12. Checklist lựa chọn Math hoặc StrictMath

Trước khi chọn API, hãy trả lời:

1. Kết quả có phải giống bit-for-bit giữa các implementation Java không?
2. Hàm được gọi có hợp đồng kết quả giống nhau giữa Math và StrictMath không?
3. Ứng dụng có cần tái lập mô phỏng hoặc test tham chiếu không?
4. Sai số tối đa theo ulp của phương thức có đáp ứng nghiệp vụ không?
5. Thuật toán có thay đổi thứ tự phép toán giữa các lần chạy không?
6. Có tổng hợp kết quả song song với thứ tự không cố định không?
7. Dữ liệu có thể chứa NaN, infinity hoặc signed zero không?
8. Có cần BigDecimal thay cho double không?
9. So sánh test cần bit equality hay tolerance?
10. Hiệu năng đã được benchmark trên JDK mục tiêu chưa?
11. Charset, locale và định dạng serialize có ổn định không?
12. Có ghi nhận JDK và cấu hình cần thiết để tái hiện kết quả không?

## 13. Bài tập tự kiểm tra

1. Điểm khác biệt chính giữa Math và StrictMath là gì?
2. Vì sao không thể kết luận mọi phương thức Math đều khác StrictMath?
3. StrictMath hướng đến bảo đảm nào giữa các implementation Java?
4. Tính tái lập có đồng nghĩa với độ chính xác toán học tuyệt đối không?
5. Vì sao Math thường là lựa chọn mặc định cho ứng dụng thông thường?
6. Vì sao không nên mặc định Math luôn nhanh hơn StrictMath?
7. StrictMath có tự làm toàn bộ chương trình deterministic không?
8. Vì sao phép tính (a + b) + c có thể khác a + (b + c) với double?
9. Từ Java 17, strict floating-point semantics ảnh hưởng thế nào đến nhu cầu dùng strictfp?
10. Khi nào nên so sánh kết quả bằng bit?
11. Khi nào nên dùng absolute và relative tolerance?
12. Vì sao cần xử lý NaN và infinity trước công thức tolerance?
13. Math.hypot khác biểu thức sqrt(x*x+y*y) ở mục tiêu nào?
14. Math.hypot và StrictMath.hypot được bổ sung từ phiên bản nào?
15. Vì sao StrictMath không sửa được sai số 0.1 + 0.2?
16. Khi nào nên dùng BigDecimal thay cho Math hoặc StrictMath?

**Gợi ý đáp án:**

1. StrictMath ưu tiên kết quả hàm toán học tái lập; Math cho phép tối ưu nền tảng khi hợp đồng API cho phép.
2. Vì nhiều phương thức có cùng hợp đồng hoặc được đặc tả đủ chặt để kết quả trùng nhau.
3. Kết quả nhất quán theo đặc tả của StrictMath, tương thích thuật toán fdlibm ở các hàm liên quan.
4. Không. Kết quả vẫn là floating-point hữu hạn với sai số theo hợp đồng.
5. Khi không cần bit-for-bit giữa các implementation và muốn dùng API toán học chuẩn.
6. Vì JIT và intrinsic có thể tối ưu cả hai; phải benchmark.
7. Không. Input, thứ tự phép toán và logic tổng hợp vẫn ảnh hưởng kết quả.
8. Vì mỗi bước làm tròn floating-point hữu hạn có thể làm mất phần nhỏ khác nhau.
9. Các phép toán floating-point đã strict mặc định trên JDK hiện đại; strictfp dư thừa từ Java 17.
10. Khi hợp đồng yêu cầu cùng biểu diễn binary chính xác.
11. Khi thuật toán chấp nhận sai số theo cả độ lớn tuyệt đối và tương đối.
12. Vì NaN/infinity không tuân theo cách diễn giải tolerance hữu hạn thông thường.
13. hypot tránh một số overflow/underflow trung gian và tính norm ổn định hơn.
14. Java 5.
15. Vì cả hai lớp vẫn dùng double binary; StrictMath không đổi kiểu biểu diễn.
16. Khi nghiệp vụ cần số thập phân chính xác và quy tắc scale/làm tròn rõ ràng.

## 14. Tài liệu tham khảo

- [Java SE API — Math](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): hợp đồng độ chính xác và các phép toán toán học.
- [Java SE API — StrictMath](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html): các bảo đảm tái lập và thuật toán tương thích fdlibm.
- [Java Language Specification — Floating-Point Types, Formats, and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): kiểu floating-point và ngữ nghĩa giá trị.
- [Java Language Specification — Floating-Point Operations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): ngữ nghĩa các phép toán floating-point.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): số thập phân chính xác và quy tắc làm tròn.

**Ghi nhớ:** Dùng Math cho tính toán thông thường; dùng StrictMath khi hợp đồng cần kết quả hàm toán học tái lập giữa các implementation Java; dùng BigDecimal cho decimal chính xác theo nghiệp vụ. StrictMath không thay thế phân tích sai số, kiểm soát thứ tự phép toán hoặc kiểm thử dữ liệu biên. Hãy chọn API theo yêu cầu có thể kiểm chứng, rồi cố định đầu vào, thuật toán, làm tròn và cách so sánh kết quả.
