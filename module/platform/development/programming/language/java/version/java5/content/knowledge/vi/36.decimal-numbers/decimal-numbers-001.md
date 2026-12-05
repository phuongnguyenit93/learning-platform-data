# MathContext và tính toán theo độ chính xác chỉ định

## 1. Bối cảnh và mục tiêu

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý. Trong nhiều phép tính, ta không muốn giữ toàn bộ chữ số của kết quả trung gian mà cần giới hạn số chữ số có nghĩa và quy định cách làm tròn. Java cung cấp `MathContext` để mô tả hai chính sách đó:

- `precision`: số chữ số có nghĩa được giữ lại.
- `roundingMode`: quy tắc chọn kết quả khi phải bỏ bớt chữ số.

`MathContext` được đưa vào Java 5 cùng với các API số thập phân hiện đại của nền tảng và vẫn là công cụ cốt lõi khi tính toán bằng `BigDecimal`. Nó được truyền trực tiếp vào các phép toán như `add`, `subtract`, `multiply`, `divide`, `pow` và `round`; context không phải cấu hình toàn cục của JVM.

Điểm quan trọng là precision của `MathContext` đếm chữ số có nghĩa, không phải số chữ số sau dấu thập phân. Khi cần cố định số lẻ cho tiền tệ hoặc định dạng, đó là bài toán scale và `setScale`, có quy tắc riêng.

Sau bài học, bạn có thể:

- Phân biệt precision với scale của `BigDecimal`.
- Tạo `MathContext` bằng precision và `RoundingMode`.
- Dự đoán kết quả làm tròn theo chữ số có nghĩa.
- Chọn giữa phép toán chính xác và phép toán có context.
- Xử lý phép chia tuần hoàn và context `UNLIMITED`.
- Phân biệt `MathContext` với `setScale` trong tính toán tiền tệ.
- Thiết kế điểm làm tròn và kiểm thử kết quả số thập phân.

## 2. MathContext gồm precision và rounding mode

Ví dụ tạo context có bốn chữ số có nghĩa, làm tròn theo HALF_EVEN:

~~~java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext context =
        new MathContext(4, RoundingMode.HALF_EVEN);
~~~

Hai thuộc tính có thể đọc qua:

~~~java
int precision = context.getPrecision();
RoundingMode mode = context.getRoundingMode();
~~~

`MathContext` là object bất biến. Muốn thay precision hoặc rounding mode, tạo một context khác rồi truyền vào phép toán tiếp theo.

### 2.1. Precision là số chữ số có nghĩa

Với precision bằng 4, kết quả được giữ tối đa bốn chữ số có nghĩa:

| Giá trị đầu vào | Precision 4 | Giải thích |
| --- | --- | --- |
| `12345.678` | `1.235E+4` | Bốn chữ số có nghĩa: 1, 2, 3, 5. |
| `0.001234567` | `0.001235` | Các số 0 đứng trước chữ số khác 0 không tính là chữ số có nghĩa. |
| `98.7654` | `98.77` | Bốn chữ số có nghĩa. |
| `12.3` | `12.3` | Chỉ có ba chữ số có nghĩa nên không cần bỏ chữ số. |

Precision không có nghĩa “giữ bốn số sau dấu thập phân”. Ví dụ `12345.678` được làm tròn tới hàng chục khi giữ bốn chữ số có nghĩa, trong khi `0.001234567` được làm tròn ở vị trí thập phân khác.

### 2.2. Precision khác scale

Với `BigDecimal`, có thể hiểu:

- **Precision:** số chữ số có nghĩa trong biểu diễn số.
- **Scale:** số chữ số nằm bên phải dấu thập phân theo biểu diễn hiện tại.

Ví dụ:

~~~java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
~~~

`MathContext(3, ...)` giới hạn số chữ số có nghĩa khi thực hiện phép toán. `setScale(2, ...)` yêu cầu kết quả có scale bằng 2, tức hai chữ số sau dấu thập phân. Hai thao tác giải quyết hai yêu cầu khác nhau.

## 3. Áp dụng MathContext cho BigDecimal

Các phép toán có overload nhận `MathContext`. Ví dụ:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("12.345");
BigDecimal b = new BigDecimal("6.789");

BigDecimal sum = a.add(b, mc);
BigDecimal difference = a.subtract(b, mc);
BigDecimal product = a.multiply(b, mc);
BigDecimal quotient = a.divide(b, mc);
~~~

Khi có context, kết quả được làm tròn theo precision và rounding mode đã cấu hình. Các object `BigDecimal` đầu vào không bị thay đổi; phép toán trả về một object mới.

### 3.1. Làm tròn một BigDecimal hiện có

Có thể dùng `round(MathContext)` khi đã có giá trị và muốn giới hạn chữ số có nghĩa:

~~~java
BigDecimal raw = new BigDecimal("12345.678");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal rounded = raw.round(mc);
System.out.println(rounded); // 1.235E+4
~~~

`round` không thay đổi object `raw`. Nếu cần giữ kết quả, phải gán giá trị trả về cho biến.

### 3.2. Làm tròn ngay trong phép tính

Truyền context trực tiếp vào phép toán:

~~~java
MathContext mc = new MathContext(4, RoundingMode.HALF_EVEN);

BigDecimal left = new BigDecimal("12.345");
BigDecimal right = new BigDecimal("6.789");

BigDecimal result = left.multiply(right, mc);
System.out.println(result); // 83.81
~~~

Tích chính xác là `83.810205`; context giữ bốn chữ số có nghĩa và trả `83.81`.

## 4. Các rounding mode và cách chọn

`RoundingMode` là enum quy định cách xử lý chữ số bị loại bỏ. Các giá trị hiện hành:

| RoundingMode | Quy tắc |
| --- | --- |
| `UP` | Làm tròn ra xa 0; bỏ chữ số khác 0 thì tăng trị tuyệt đối của kết quả. |
| `DOWN` | Cắt về phía 0; không tăng trị tuyệt đối. |
| `CEILING` | Làm tròn về phía dương vô cùng. |
| `FLOOR` | Làm tròn về phía âm vô cùng. |
| `HALF_UP` | Gần nhất; trường hợp đúng nửa thì làm tròn ra xa 0. |
| `HALF_DOWN` | Gần nhất; trường hợp đúng nửa thì làm tròn về phía 0. |
| `HALF_EVEN` | Gần nhất; trường hợp đúng nửa thì chọn chữ số cuối cùng chẵn. |
| `UNNECESSARY` | Yêu cầu không có làm tròn; nếu phải bỏ chữ số khác 0 thì ném `ArithmeticException`. |

Ví dụ các trường hợp đúng nửa ở scale 0:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN |
| --- | ---: | ---: | ---: |
| `2.5` | `3` | `2` | `2` |
| `3.5` | `4` | `3` | `4` |
| `-2.5` | `-3` | `-2` | `-2` |
| `-3.5` | `-4` | `-3` | `-4` |

`HALF_EVEN` giảm thiên lệch tích lũy khi nhiều phép làm tròn có phân bố phù hợp, nhưng không tự động là quy tắc đúng cho mọi nghiệp vụ. Chính sách kế toán, thuế, hợp đồng hoặc hệ thống thanh toán có thể yêu cầu `HALF_UP` hay một quy tắc khác. Hãy lấy quy tắc từ yêu cầu nghiệp vụ và áp dụng nhất quán.

### 4.1. Kiểm tra bằng ví dụ Java

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("2.5");

BigDecimal halfUp = value.round(
        new MathContext(1, RoundingMode.HALF_UP));
BigDecimal halfEven = value.round(
        new MathContext(1, RoundingMode.HALF_EVEN));
~~~

Ở ví dụ này precision bằng 1 giữ một chữ số có nghĩa. Với giá trị `2.5`, HALF_UP cho `3` và HALF_EVEN cho `2`.

### 4.2. UNNECESSARY để phát hiện việc phải làm tròn

`UNNECESSARY` hữu ích khi dữ liệu phải chính xác ở precision đã công bố:

~~~java
MathContext exactThreeDigits =
        new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal accepted =
        new BigDecimal("12.3").round(exactThreeDigits);

BigDecimal rejected =
        new BigDecimal("12.345").round(exactThreeDigits);
// Ném ArithmeticException vì phải bỏ chữ số khác 0.
~~~

Đây là cách biến một giả định về độ chính xác thành kiểm tra thực thi. Không bắt và bỏ qua `ArithmeticException`; nếu precision không đủ, cần quyết định rõ tăng precision, từ chối input hay báo lỗi nghiệp vụ.

## 5. Các context dựng sẵn

Java cung cấp các hằng số `MathContext`:

| Context | Precision | Rounding mode |
| --- | ---: | --- |
| `MathContext.UNLIMITED` | 0 (không giới hạn) | `HALF_UP` |
| `MathContext.DECIMAL32` | 7 | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 | `HALF_EVEN` |

`DECIMAL32`, `DECIMAL64` và `DECIMAL128` có tên theo các định dạng số thập phân trong IEEE 754 và cung cấp precision/rounding tương ứng. `BigDecimal` vẫn là kiểu số thập phân có độ chính xác tùy ý; dùng các context này không biến nó thành kiểu floating-point thập phân có phạm vi và biểu diễn cố định.

Ví dụ:

~~~java
BigDecimal value = new BigDecimal("1").divide(
        new BigDecimal("7"),
        MathContext.DECIMAL32);

System.out.println(value); // khoảng 0.1428571
~~~

Các context dựng sẵn tiện dụng khi hợp đồng tính toán cần số chữ số có nghĩa xác định. Với nghiệp vụ riêng, tạo `MathContext` với precision và rounding mode được quy định cụ thể.

## 6. Phép chia: chính xác hay làm tròn?

Phép chia là nơi `MathContext` đặc biệt hữu ích. Một số thương có biểu diễn thập phân hữu hạn, ví dụ 1/8 = 0.125. Một số khác có chu kỳ vô hạn, ví dụ 1/3 = 0.3333...

### 6.1. Chia không truyền context yêu cầu kết quả chính xác

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal exact = one.divide(eight); // 0.125
~~~

Nếu kết quả không có biểu diễn thập phân hữu hạn, overload `divide(divisor)` ném `ArithmeticException` vì không thể trả kết quả chính xác:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(three);
// Ném ArithmeticException: decimal expansion không kết thúc.
~~~

### 6.2. Chia có context để giới hạn precision

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");
MathContext mc = new MathContext(6, RoundingMode.HALF_UP);

BigDecimal result = one.divide(three, mc);
System.out.println(result); // 0.333333
~~~

Context cho phép phép chia tuần hoàn tạo kết quả gần đúng với sáu chữ số có nghĩa. Độ chính xác và cách làm tròn đã được công bố rõ trong code.

### 6.3. UNLIMITED không giải quyết được phép chia tuần hoàn

`MathContext.UNLIMITED` có precision 0, nghĩa là yêu cầu phép toán chính xác. Nó không tự chọn số chữ số lẻ vô hạn để biểu diễn 1/3. Vì vậy, chia tuần hoàn không có kết quả thập phân hữu hạn vẫn ném `ArithmeticException`.

Nếu cần kết quả hữu hạn, hãy chọn precision hoặc scale và rounding mode theo yêu cầu nghiệp vụ:

- Dùng `divide(divisor, MathContext)` khi giới hạn theo chữ số có nghĩa.
- Dùng `divide(divisor, scale, roundingMode)` khi cần số chữ số sau dấu thập phân cố định.

Không nhầm hai overload này: một bên giới hạn significant digits, bên còn lại giới hạn scale.

## 7. MathContext khác setScale

Hai yêu cầu thường bị nhầm:

1. Giữ tối đa 5 chữ số có nghĩa trong mọi độ lớn số.
2. Giữ đúng 2 chữ số sau dấu thập phân để hiển thị hoặc ghi nhận tiền.

Yêu cầu thứ nhất phù hợp với `MathContext`; yêu cầu thứ hai phù hợp với `setScale`.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("1234.5678");

BigDecimal significant = value.round(
        new MathContext(5, RoundingMode.HALF_UP));

BigDecimal twoDecimals = value.setScale(
        2, RoundingMode.HALF_UP);
~~~

Kết quả:

- `significant` giữ 5 chữ số có nghĩa.
- `twoDecimals` có scale bằng 2 và biểu diễn `1234.57`.

### 7.1. Ví dụ tiền tệ

Với số tiền, quy tắc làm tròn thường gắn với đơn vị tiền hoặc nghiệp vụ. Không nên mặc định dùng precision của `MathContext` để quy định số lẻ tiền tệ:

~~~java
BigDecimal price = new BigDecimal("19.995");
BigDecimal payable = price.setScale(2, RoundingMode.HALF_UP);
~~~

`setScale(2, ...)` biểu đạt rõ yêu cầu hai chữ số sau dấu thập phân. Nếu tính tỷ lệ, thuế hoặc phân bổ trước bước này, có thể cần precision trung gian lớn hơn rồi mới áp dụng scale tại ranh giới nghiệp vụ đã xác định.

## 8. Chọn precision và thời điểm làm tròn

`BigDecimal` cho phép giữ kết quả chính xác của nhiều phép cộng, trừ và nhân. Truyền `MathContext` vào từng phép toán sẽ làm tròn ngay sau mỗi bước; làm vậy có thể tạo sai khác so với việc giữ thêm chữ số trung gian rồi làm tròn một lần ở cuối.

Ví dụ:

~~~java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("1.234");
BigDecimal b = new BigDecimal("0.005");
BigDecimal c = new BigDecimal("0.005");

BigDecimal roundedEachStep = a.add(b, mc).add(c, mc);
BigDecimal roundedAtEnd = a.add(b).add(c).round(mc);
~~~

Hai chiến lược có thể cho kết quả khác nhau. Không có quy tắc “luôn làm tròn từng bước” hoặc “luôn chỉ làm tròn cuối cùng” đúng cho mọi lĩnh vực. Cần xác định:

- Precision làm việc của từng phép toán.
- Có cần guard digits cho các bước trung gian không.
- Điểm nào trong nghiệp vụ bắt buộc ghi nhận kết quả đã làm tròn.
- Quy tắc làm tròn cho kết quả trung gian và kết quả cuối.

Với dữ liệu minh họa ở trên và precision 3/HALF_UP, làm tròn từng bước cho `1.25`, còn cộng chính xác rồi làm tròn cuối cho `1.24`. Chênh lệch xuất hiện vì bước cộng đầu tiên đã làm tròn `1.239` thành `1.24`; chữ số bị loại bỏ ở bước đó ảnh hưởng kết quả tiếp theo.

Với thuật toán có nhiều phép chia hoặc phép tính nhạy với sai số, cần phân tích độ chính xác và kiểm thử bằng dữ liệu biên. Không chọn precision tùy tiện chỉ để kết quả in ra trông gọn.

## 9. Khởi tạo BigDecimal đúng cách

`MathContext` không sửa được sai số đã có trong dữ liệu đầu vào. Với số thập phân được nhập từ văn bản, nên tạo `BigDecimal` từ chuỗi:

~~~java
BigDecimal correct = new BigDecimal("0.1");
BigDecimal binaryApproximation = new BigDecimal(0.1);
BigDecimal fromCanonicalDouble = BigDecimal.valueOf(0.1);
~~~

- `new BigDecimal("0.1")` biểu diễn chính xác decimal 0.1.
- `new BigDecimal(0.1)` chuyển chính xác giá trị nhị phân `double` sang BigDecimal; giá trị đó không phải decimal 0.1 chính xác.
- `BigDecimal.valueOf(0.1)` dùng biểu diễn chuỗi chuẩn của double và thường cho kết quả mong muốn hơn constructor double trực tiếp, nhưng không khôi phục độ chính xác đã mất trước đó nếu double được tính từ dữ liệu khác.

Nếu dữ liệu nguồn là decimal, giữ nó ở dạng chuỗi hoặc BigDecimal ngay từ đầu.

## 10. So sánh BigDecimal sau tính toán

`BigDecimal.equals()` xét cả giá trị và scale, trong khi `compareTo()` so sánh giá trị số:

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
~~~

Các phép toán có `MathContext` có thể trả kết quả với precision và scale khác với phép toán chính xác. Khi kiểm tra kết quả số học theo giá trị, dùng `compareTo()` hoặc chuẩn hóa scale theo hợp đồng trước khi dùng `equals()`.

Trong test, có thể kiểm tra cả giá trị và scale nếu scale là một phần của yêu cầu đầu ra; nếu chỉ kiểm tra giá trị số, so sánh bằng `compareTo() == 0` rõ ràng hơn.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Precision là số chữ số sau dấu thập phân. | Precision đếm chữ số có nghĩa; scale mới mô tả số chữ số bên phải dấu thập phân. |
| `new MathContext(4)` giữ bốn chữ số lẻ. | Nó giữ bốn chữ số có nghĩa và mặc định dùng HALF_UP. |
| `MathContext` thay đổi BigDecimal gốc. | BigDecimal bất biến; phép toán trả object mới. |
| `UNLIMITED` tự xử lý 1/3 bằng vô hạn chữ số. | Phép chia không kết thúc vẫn ném ArithmeticException nếu yêu cầu chính xác. |
| `divide(divisor, mc)` và `divide(divisor, scale, mode)` giống nhau. | Một overload giới hạn precision; overload kia giới hạn scale. |
| `HALF_UP` và `HALF_EVEN` giống nhau. | Chúng khác nhau ở trường hợp đúng nửa; HALF_EVEN chọn chữ số cuối chẵn. |
| Truyền context vào mọi bước luôn tốt hơn. | Làm tròn từng bước có thể tích lũy sai khác; cần chọn điểm làm tròn theo nghiệp vụ. |
| `MathContext.DECIMAL128` biến BigDecimal thành kiểu decimal floating-point cố định. | Nó chỉ cung cấp precision và rounding policy cho phép toán BigDecimal. |
| `setScale(2)` tương đương `MathContext(2)`. | Một bên đặt hai chữ số lẻ; bên kia giữ hai chữ số có nghĩa. |
| Constructor `BigDecimal(double)` giữ đúng decimal người dùng nhập. | Nó giữ chính xác giá trị double nhị phân, có thể khác decimal dự định. |
| `equals()` và `compareTo()` có cùng quy tắc. | equals xét scale; compareTo xét giá trị số. |

## 12. Bài tập tự kiểm tra

**Câu 1.** `new MathContext(4, HALF_UP)` giới hạn điều gì?

**Đáp án:** Giữ tối đa bốn chữ số có nghĩa và làm tròn HALF_UP khi phải bỏ chữ số.

**Câu 2.** Vì sao `12345.678` với precision 4 có thể được hiển thị dạng `1.235E+4`?

**Đáp án:** Vì bốn chữ số có nghĩa được giữ; chữ số ở hàng tiếp theo làm tròn 1234 thành 1235 ở độ lớn tương ứng.

**Câu 3.** Khi nào dùng `setScale(2, mode)` thay vì `MathContext(2, mode)`?

**Đáp án:** Khi yêu cầu đúng hai chữ số sau dấu thập phân; MathContext(2) chỉ giữ hai chữ số có nghĩa.

**Câu 4.** Vì sao `BigDecimal.ONE.divide(new BigDecimal("3"))` ném exception?

**Đáp án:** Kết quả thập phân tuần hoàn không thể biểu diễn chính xác bằng số chữ số hữu hạn; overload không context yêu cầu kết quả chính xác.

**Câu 5.** `MathContext.UNLIMITED` có giúp phép chia tuần hoàn không?

**Đáp án:** Không. Precision bằng 0 yêu cầu phép toán chính xác; thương không kết thúc vẫn ném ArithmeticException.

**Câu 6.** Khác biệt giữa HALF_UP và HALF_EVEN ở `2.5` là gì?

**Đáp án:** HALF_UP cho 3; HALF_EVEN cho 2 vì 2 là số nguyên chẵn gần nhất ở trường hợp đúng nửa.

**Câu 7.** Vì sao không nên tạo BigDecimal từ double khi input ban đầu là chuỗi decimal?

**Đáp án:** Double có thể đã mang giá trị nhị phân gần đúng; constructor BigDecimal(double) giữ chính xác giá trị double đó chứ không khôi phục decimal ban đầu.

**Câu 8.** Nên dùng equals hay compareTo để kiểm tra hai BigDecimal có cùng giá trị số nhưng scale khác?

**Đáp án:** Dùng compareTo() == 0; equals() còn xét scale.

## Ghi nhớ

MathContext đặt precision theo chữ số có nghĩa và rounding mode cho các phép toán BigDecimal. Nó khác scale: dùng MathContext khi cần giới hạn significant digits, dùng setScale khi cần số chữ số sau dấu thập phân cố định. Các phép chia tuần hoàn cần precision/scale hữu hạn và rounding mode; MathContext.UNLIMITED không thể tạo thương thập phân vô hạn chính xác. Hãy chọn thời điểm làm tròn theo quy tắc nghiệp vụ, giữ dữ liệu decimal từ chuỗi hoặc BigDecimal, và dùng compareTo khi chỉ cần so sánh giá trị số.

### Tài liệu tham khảo

- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision, rounding mode và các context dựng sẵn.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): quy tắc làm tròn và xử lý UNNECESSARY.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): phép toán có MathContext, divide, round, scale và precision.
