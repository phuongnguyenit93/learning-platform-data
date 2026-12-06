# MathContext.UNLIMITED, DECIMAL32, DECIMAL64 và DECIMAL128

## 1. MathContext kiểm soát độ chính xác của phép toán BigDecimal

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý. Khi tính toán, ứng dụng có thể cần giới hạn số chữ số có nghĩa và quy định cách làm tròn. `MathContext` đóng vai trò cấu hình cho việc đó.

Một MathContext gồm hai thông tin:

- **precision:** số chữ số có nghĩa tối đa trong kết quả.
- **roundingMode:** quy tắc làm tròn khi kết quả có nhiều chữ số có nghĩa hơn precision cho phép.

Java cung cấp bốn context dựng sẵn:

- `MathContext.UNLIMITED`: precision bằng 0, phép toán không làm tròn theo precision.
- `MathContext.DECIMAL32`: 7 chữ số có nghĩa, `RoundingMode.HALF_EVEN`.
- `MathContext.DECIMAL64`: 16 chữ số có nghĩa, `RoundingMode.HALF_EVEN`.
- `MathContext.DECIMAL128`: 34 chữ số có nghĩa, `RoundingMode.HALF_EVEN`.

Bài thuộc chương **Số thập phân** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào cách chọn context, phân biệt precision với scale, hành vi của phép chia chính xác và phép chia vô hạn, truyền MathContext vào phép toán BigDecimal, thời điểm làm tròn và những giới hạn cần hiểu khi dùng các tên DECIMAL32/64/128 trong Java hiện đại.

## 2. Precision là chữ số có nghĩa, không phải số chữ số sau dấu phẩy

Precision của MathContext là số chữ số có nghĩa tối đa. Nó không quy định có bao nhiêu chữ số sau dấu thập phân.

Ví dụ với precision bằng 3:

~~~java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

System.out.println(new BigDecimal("12345.6789").round(mc));
System.out.println(new BigDecimal("0.00123456").round(mc));
~~~

Kết quả:

~~~text
1.23E+4
0.00123
~~~

Ở số thứ nhất, ba chữ số có nghĩa là 1, 2, 3; ở số thứ hai, các số 0 đứng trước chữ số khác 0 không được tính là chữ số có nghĩa.

Precision giới hạn số chữ số có nghĩa của kết quả. Nó có thể làm BigDecimal biểu diễn kết quả ở dạng scientific notation khi in bằng `toString()`, nhưng giá trị số vẫn được giữ theo quy tắc BigDecimal.

Đừng hiểu `new MathContext(2, ...)` là “giữ hai chữ số sau dấu phẩy”. Muốn giới hạn số chữ số thập phân, dùng `setScale(2, roundingMode)`.

## 3. Phân biệt precision và scale của BigDecimal

`BigDecimal` lưu giá trị theo unscaled value và scale. Có thể hình dung giá trị là:

\[
value = unscaledValue \times 10^{-scale}
\]

Ví dụ:

~~~java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
~~~

`123.4500` có bảy chữ số trong unscaled value và bốn chữ số ở bên phải dấu thập phân.

Hai khái niệm có mục đích khác nhau:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| Precision | Số chữ số trong unscaled value, dùng để giới hạn chữ số có nghĩa khi áp dụng MathContext | `123.4500` có precision 7 |
| Scale | Số chữ số thập phân theo biểu diễn BigDecimal | `123.4500` có scale 4 |
| `setScale(2, ...)` | Làm tròn/điều chỉnh số chữ số sau dấu thập phân | `123.45` |
| `round(MathContext)` | Làm tròn theo số chữ số có nghĩa | Precision 3 có thể cho `1.23E+2` |

Scale có thể âm. Ví dụ kết quả `1.23E+4` có giá trị 12300 và scale âm. Vì thế không dùng scale như một phép đếm chữ số có nghĩa.

Một BigDecimal có thể biểu diễn cùng giá trị số với nhiều scale khác nhau, ví dụ `2.0` và `2.00`. `compareTo()` xem chúng bằng nhau về giá trị, còn `equals()` phân biệt scale. MathContext không thay đổi quy tắc so sánh này.

## 4. MathContext.UNLIMITED: không giới hạn precision

`MathContext.UNLIMITED` có precision bằng 0. Điều này có nghĩa phép toán không làm tròn kết quả theo số chữ số có nghĩa.

~~~java
BigDecimal a = new BigDecimal("1.25");
BigDecimal b = new BigDecimal("2.75");

BigDecimal sum = a.add(b, MathContext.UNLIMITED);
BigDecimal product = a.multiply(b, MathContext.UNLIMITED);

System.out.println(sum);     // 4.00
System.out.println(product); // 3.4375
~~~

Với phép cộng và nhân có kết quả thập phân hữu hạn, BigDecimal có thể giữ kết quả chính xác.

`MathContext.UNLIMITED` có rounding mode là `HALF_UP` trong cấu hình của hằng số, nhưng rounding mode không được dùng khi precision bằng 0 vì không có giới hạn precision để làm tròn.

### Phép chia là trường hợp cần chú ý

Không phải mọi phép chia thập phân đều có biểu diễn hữu hạn. Ví dụ:

- `1 / 2 = 0.5` có biểu diễn thập phân hữu hạn.
- `1 / 8 = 0.125` có biểu diễn thập phân hữu hạn.
- `1 / 3 = 0.3333...` có vô hạn chữ số thập phân.

Với context unlimited:

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal eight = new BigDecimal("8");

System.out.println(
    one.divide(eight, MathContext.UNLIMITED)
); // 0.125
~~~

Nhưng phép chia `1 / 3` không thể trả về một BigDecimal hữu hạn chính xác:

~~~java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    MathContext.UNLIMITED
); // ArithmeticException
~~~

Đây là hành vi đúng: unlimited precision yêu cầu kết quả chính xác, trong khi `1/3` không có biểu diễn thập phân hữu hạn. Khi cần kết quả gần đúng có kiểm soát, chọn context precision hữu hạn hoặc overload chia có scale và rounding mode.

## 5. DECIMAL32, DECIMAL64 và DECIMAL128

Ba context dựng sẵn tương ứng các mức precision thập phân thường gặp:

| Context | Precision | Rounding mode |
|---|---:|---|
| `MathContext.DECIMAL32` | 7 chữ số có nghĩa | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 chữ số có nghĩa | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 chữ số có nghĩa | `HALF_EVEN` |

Ví dụ phép chia `1 / 3`:

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

System.out.println(one.divide(three, MathContext.DECIMAL32));
System.out.println(one.divide(three, MathContext.DECIMAL64));
System.out.println(one.divide(three, MathContext.DECIMAL128));
~~~

Kết quả lần lượt có 7, 16 và 34 chữ số có nghĩa:

~~~text
0.3333333
0.3333333333333333
0.3333333333333333333333333333333333
~~~

Context có precision lớn hơn giữ được nhiều chữ số hơn trong phép toán. Điều đó không có nghĩa kết quả tự động “đúng hơn” theo nghiệp vụ; ứng dụng vẫn cần chọn precision và rounding phù hợp với sai số cho phép, đơn vị đo và quy tắc domain.

## 6. Tên DECIMAL32/64/128 không biến BigDecimal thành kiểu IEEE decimal

Tên DECIMAL32, DECIMAL64 và DECIMAL128 gắn với các mức precision và rounding mode theo định dạng số thập phân của IEEE 754. Tuy nhiên, các hằng số trong `MathContext` chỉ là cấu hình precision và rounding cho phép toán BigDecimal.

Chúng không biến `BigDecimal` thành kiểu lưu trữ decimal32, decimal64 hoặc decimal128 có giới hạn exponent và encoding bit tương ứng.

Phân biệt:

| Thành phần | Vai trò |
|---|---|
| `MathContext.DECIMAL32` | Giới hạn phép toán BigDecimal ở 7 chữ số có nghĩa, `HALF_EVEN` |
| `MathContext.DECIMAL64` | Giới hạn phép toán BigDecimal ở 16 chữ số có nghĩa, `HALF_EVEN` |
| `MathContext.DECIMAL128` | Giới hạn phép toán BigDecimal ở 34 chữ số có nghĩa, `HALF_EVEN` |
| `BigDecimal` | Biểu diễn số thập phân với precision/scale linh hoạt |
| Decimal floating-point format IEEE 754 | Định dạng số có quy tắc biểu diễn và miền giá trị riêng |

Không dùng các context này để giả định BigDecimal có cùng giới hạn exponent, miền giá trị hoặc cách lưu bit như decimal floating-point hardware/format.

## 7. RoundingMode.HALF_EVEN hoạt động như thế nào?

Các context DECIMAL32/64/128 dùng `RoundingMode.HALF_EVEN`. Khi giá trị nằm đúng giữa hai kết quả có thể làm tròn, HALF_EVEN chọn kết quả có chữ số cuối cùng được giữ là số chẵn.

Ví dụ với precision một chữ số:

~~~java
MathContext mc = new MathContext(1, RoundingMode.HALF_EVEN);

System.out.println(new BigDecimal("2.5").round(mc)); // 2
System.out.println(new BigDecimal("3.5").round(mc)); // 4
~~~

`2.5` nằm giữa 2 và 3; chọn 2 vì chữ số cuối được giữ là chẵn. `3.5` nằm giữa 3 và 4; chọn 4.

So sánh với `HALF_UP`:

~~~java
MathContext halfUp = new MathContext(1, RoundingMode.HALF_UP);

System.out.println(new BigDecimal("2.5").round(halfUp)); // 3
System.out.println(new BigDecimal("3.5").round(halfUp)); // 4
~~~

HALF_UP làm tròn trường hợp đúng giữa theo hướng tăng độ lớn tuyệt đối. HALF_EVEN giúp giảm thiên lệch tích lũy trong một số chuỗi phép tính, nhưng không phải quy tắc bắt buộc cho mọi nghiệp vụ tài chính.

Chọn rounding mode theo hợp đồng nghiệp vụ, quy định kế toán, chuẩn đo lường hoặc giao thức. Không mặc định HALF_EVEN luôn phù hợp chỉ vì DECIMAL32/64/128 dùng nó.

## 8. Tạo MathContext tùy chỉnh

Ngoài các hằng số dựng sẵn, có thể tạo context theo precision và rounding mode:

~~~java
MathContext calculationContext =
    new MathContext(20, RoundingMode.HALF_EVEN);

MathContext displayContext =
    new MathContext(8, RoundingMode.HALF_UP);
~~~

Constructor nhận precision và rounding mode. Precision phải không âm; precision bằng 0 tương đương không giới hạn precision. Rounding mode không được null.

Có thể đọc lại cấu hình:

~~~java
System.out.println(calculationContext.getPrecision());    // 20
System.out.println(calculationContext.getRoundingMode()); // HALF_EVEN
~~~

`MathContext` là immutable. Sau khi tạo, cấu hình không thay đổi; có thể tái sử dụng một instance cho nhiều phép tính và chia sẻ giữa các thread.

Nên đặt tên context theo mục đích như `calculationContext`, `reportContext` hoặc `measurementContext`, thay vì tạo các context ẩn rải rác trong code. Điều đó làm rõ quy tắc precision và rounding mà domain đang áp dụng.

## 9. Truyền MathContext vào các phép toán BigDecimal

Nhiều phép toán BigDecimal có overload nhận MathContext. Context được truyền vào quyết định precision và rounding của kết quả:

~~~java
MathContext mc = MathContext.DECIMAL64;

BigDecimal price = new BigDecimal("19.995");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = price.multiply(quantity, mc);

System.out.println(total);
~~~

Các nhóm phép toán thường có overload nhận context gồm:

- `add` và `subtract`.
- `multiply`.
- `divide`.
- `pow` với các điều kiện theo hợp đồng phương thức.
- `round(MathContext)` để làm tròn một BigDecimal hiện có.

Không có context toàn cục tự động áp dụng cho mọi phép toán BigDecimal. Nếu muốn một phép toán được làm tròn theo context, truyền context vào overload tương ứng.

Các đối tượng BigDecimal là immutable. Phép toán trả về một BigDecimal mới; nó không sửa operand ban đầu.

## 10. Làm tròn khi tạo BigDecimal hoặc gọi round()

Có thể áp dụng context ngay khi tạo BigDecimal từ chuỗi:

~~~java
MathContext mc = new MathContext(5, RoundingMode.HALF_UP);

BigDecimal exact = new BigDecimal("12345.6789");
BigDecimal roundedAtCreation =
    new BigDecimal("12345.6789", mc);

System.out.println(exact);             // 12345.6789
System.out.println(roundedAtCreation); // 12346
~~~

Constructor có MathContext làm tròn giá trị được tạo theo context. Constructor không có context giữ giá trị thập phân được viết trong chuỗi.

Cũng có thể làm tròn một giá trị đã có:

~~~java
BigDecimal exact = new BigDecimal("12345.6789");

BigDecimal rounded = exact.round(
    new MathContext(5, RoundingMode.HALF_UP)
);

System.out.println(rounded); // 12346
~~~

Hãy quyết định rõ điểm làm tròn. Nếu dữ liệu đầu vào cần được giữ nguyên để tính toán hoặc audit, tạo BigDecimal chính xác trước rồi áp dụng context ở bước tính toán phù hợp.

## 11. MathContext và setScale giải quyết hai nhu cầu khác nhau

MathContext giới hạn chữ số có nghĩa; `setScale` điều chỉnh số chữ số sau dấu thập phân.

~~~java
BigDecimal value = new BigDecimal("123.456789");

BigDecimal significant = value.round(
    new MathContext(4, RoundingMode.HALF_UP)
);

BigDecimal twoDecimals = value.setScale(
    2,
    RoundingMode.HALF_UP
);

System.out.println(significant); // 123.5
System.out.println(twoDecimals); // 123.46
~~~

Với số `123.456789`:

- Precision 4 giữ bốn chữ số có nghĩa: `123.5`.
- Scale 2 giữ hai chữ số sau dấu thập phân: `123.46`.

Với số rất nhỏ như `0.00123456`, precision 3 cho `0.00123`, trong khi scale 3 cho `0.001`.

Không thay thế `setScale(2, ...)` bằng `MathContext(2, ...)` khi nghiệp vụ yêu cầu số tiền có đúng hai chữ số thập phân. Hai thao tác có mục tiêu khác nhau.

## 12. Chọn context cho phép chia

Phép chia là nơi context thể hiện rõ nhất:

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient32 =
    numerator.divide(denominator, MathContext.DECIMAL32);

BigDecimal quotient128 =
    numerator.divide(denominator, MathContext.DECIMAL128);
~~~

`DECIMAL32` cho 7 chữ số có nghĩa; `DECIMAL128` cho 34 chữ số có nghĩa. Cả hai đều trả kết quả hữu hạn theo precision đã chọn.

Nếu cần một số chữ số sau dấu thập phân cụ thể, dùng overload nhận scale và rounding mode:

~~~java
BigDecimal quotient = numerator.divide(
    denominator,
    4,
    RoundingMode.HALF_UP
);

System.out.println(quotient); // 3.3333
~~~

Dùng MathContext khi giới hạn số chữ số có nghĩa là yêu cầu chính. Dùng scale khi cần số chữ số cố định sau dấu thập phân, ví dụ định dạng tiền tệ hoặc một trường dữ liệu có scale quy định.

## 13. Chọn UNLIMITED hay precision hữu hạn?

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Giữ phép cộng/nhân chính xác khi kết quả hữu hạn | `UNLIMITED` hoặc phép toán không truyền context |
| Tính tỷ lệ có khai triển thập phân vô hạn | Context hữu hạn như `DECIMAL64`, `DECIMAL128` hoặc context domain |
| Tính toán khoa học cần giới hạn sai số/độ dài | Context precision được chọn theo sai số cho phép |
| Giữ nhiều chữ số trung gian rồi làm tròn ở cuối | Tính chính xác khi có thể, làm tròn tại boundary nghiệp vụ |
| Hiển thị tiền với hai chữ số thập phân | `setScale(2, roundingMode)` |
| Mô phỏng precision 7/16/34 chữ số có nghĩa | `DECIMAL32`, `DECIMAL64`, `DECIMAL128` |

Không có context tốt nhất cho mọi bài toán. Precision cao làm giảm sai số làm tròn nhưng tăng kích thước kết quả và chi phí xử lý. Precision thấp có thể phù hợp với hợp đồng dữ liệu hoặc mô hình đo lường đã xác định.

Hãy ghi rõ lý do chọn precision và rounding mode trong tài liệu domain, nhất là khi kết quả được lưu, gửi sang hệ thống khác hoặc dùng để ra quyết định.

## 14. Không tạo BigDecimal từ double nếu cần giữ số thập phân đầu vào

MathContext kiểm soát kết quả phép toán; nó không sửa được sai lệch đã xuất hiện khi tạo giá trị đầu vào từ binary floating point.

~~~java
BigDecimal a = new BigDecimal(0.1);
BigDecimal b = new BigDecimal("0.1");
BigDecimal c = BigDecimal.valueOf(0.1);

System.out.println(a);
System.out.println(b);
System.out.println(c);
~~~

`new BigDecimal(0.1)` chuyển chính xác giá trị double nhị phân sang BigDecimal, nên có thể tạo ra nhiều chữ số ngoài dự kiến. Constructor chuỗi giữ đúng giá trị thập phân được viết. `BigDecimal.valueOf(double)` dùng biểu diễn chuỗi chuẩn của double và thường phù hợp hơn constructor double trực tiếp, nhưng nếu đầu vào vốn là chuỗi thập phân thì hãy tạo trực tiếp từ chuỗi đó.

Không dùng DECIMAL128 với kỳ vọng nó sẽ biến một đầu vào double đã sai lệch thành số thập phân ban đầu. Hãy chọn kiểu dữ liệu đầu vào chính xác trước, rồi mới chọn MathContext cho các phép tính.

## 15. RoundingMode.UNNECESSARY để phát hiện việc phải làm tròn

`RoundingMode.UNNECESSARY` yêu cầu phép toán không được làm tròn. Nếu kết quả cần bỏ chữ số hoặc làm tròn để phù hợp precision, Java ném `ArithmeticException`.

~~~java
MathContext exactThreeDigits =
    new MathContext(3, RoundingMode.UNNECESSARY);

System.out.println(
    new BigDecimal("123").round(exactThreeDigits)
); // 123

System.out.println(
    new BigDecimal("1234").round(exactThreeDigits)
); // ArithmeticException
~~~

Chế độ này hữu ích khi domain yêu cầu dữ liệu phải vừa precision mà không mất thông tin. Ví dụ, một trường lưu trữ có precision cố định có thể từ chối giá trị vượt giới hạn thay vì tự làm tròn.

Không dùng UNNECESSARY nếu nghiệp vụ chấp nhận rounding. Trong trường hợp đó, chọn rounding mode được phép.

## 16. Làm tròn từng bước có thể làm thay đổi kết quả cuối

Nếu truyền context vào mỗi phép toán, kết quả trung gian được làm tròn ngay tại bước đó. Việc làm tròn nhiều lần có thể tạo kết quả khác với cách giữ precision cao hơn rồi làm tròn một lần ở cuối.

Ví dụ:

~~~java
MathContext shortContext =
    new MathContext(3, RoundingMode.HALF_UP);

BigDecimal first = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    shortContext
);

BigDecimal afterEachStep = first.multiply(
    new BigDecimal("3"),
    shortContext
);

BigDecimal morePrecision = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    MathContext.DECIMAL128
).multiply(
    new BigDecimal("3"),
    MathContext.DECIMAL128
);

System.out.println(afterEachStep);
System.out.println(morePrecision);
~~~

Kết quả trung gian ở precision 3 là `0.333`; nhân lại với 3 không thể khôi phục chính xác giá trị 1. Context DECIMAL128 giữ nhiều chữ số hơn, nhưng vẫn là precision hữu hạn.

Trong quy trình tính toán, hãy xác định điểm làm tròn theo domain. Có thể giữ precision đủ lớn trong các bước trung gian và chỉ làm tròn khi ghi sổ, tạo báo cáo hoặc trả kết quả theo hợp đồng.

Không trì hoãn rounding vô hạn một cách máy móc: precision cần có căn cứ từ sai số tối đa và giới hạn dữ liệu của ứng dụng.

## 17. Các thuộc tính và cách so sánh MathContext

Có thể kiểm tra cấu hình context bằng getter:

~~~java
MathContext mc = MathContext.DECIMAL128;

System.out.println(mc.getPrecision());    // 34
System.out.println(mc.getRoundingMode()); // HALF_EVEN
~~~

Hai MathContext bằng nhau khi precision và rounding mode bằng nhau:

~~~java
MathContext a = new MathContext(10, RoundingMode.HALF_EVEN);
MathContext b = new MathContext(10, RoundingMode.HALF_EVEN);

System.out.println(a.equals(b)); // true
~~~

`MathContext` immutable nên có thể dùng như cấu hình dùng chung. Tránh tạo lại cùng một context ở nhiều nơi nếu domain đã có một chính sách precision rõ ràng.

Không nhầm việc hai context bằng nhau với việc hai kết quả BigDecimal bằng nhau theo `equals()`. Context là cấu hình phép toán; BigDecimal còn có giá trị và scale riêng.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ precision là số chữ số sau dấu phẩy | Làm tròn sai mục tiêu | Dùng `setScale` cho số chữ số thập phân |
| Dùng UNLIMITED cho `1 / 3` | `ArithmeticException` do kết quả không có khai triển hữu hạn | Chọn precision hữu hạn hoặc scale/rounding |
| Nghĩ DECIMAL128 là BigDecimal có giới hạn 34 chữ số lưu trữ | Hiểu sai mô hình dữ liệu và miền giá trị | Đây là context làm tròn phép toán |
| Nghĩ HALF_EVEN luôn là quy tắc nghiệp vụ | Kết quả có thể không phù hợp chính sách tài chính | Chọn rounding mode theo domain |
| Tạo BigDecimal từ double rồi mới áp dụng context | Sai lệch đầu vào vẫn tồn tại | Dùng String hoặc `BigDecimal.valueOf` phù hợp |
| Làm tròn từng phép toán không có chủ đích | Sai số tích lũy | Xác định boundary làm tròn |
| Dùng context 2 chữ số để giữ 2 số lẻ | Kết quả có thể mất phần thập phân mong muốn | Phân biệt precision và scale |
| Nghĩ MathContext tự áp dụng toàn cục | Một số phép toán không được làm tròn theo ý định | Truyền context vào overload cần dùng |
| Dùng UNNECESSARY khi dữ liệu cần rounding | `ArithmeticException` | Chọn rounding mode được phép |
| Bỏ qua scale khi so sánh BigDecimal | `equals` và `compareTo` cho kết quả khác nhau | Chọn phép so sánh theo mục tiêu |

## 19. Ví dụ thực hành: tính tỷ lệ và làm tròn số tiền ở bước hiển thị

Ví dụ sau dùng precision cao cho phép chia, sau đó quy định riêng scale hiển thị:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

public final class DecimalContextExample {

    public static void main(String[] args) {
        MathContext calculation = MathContext.DECIMAL128;

        BigDecimal numerator = new BigDecimal("10");
        BigDecimal denominator = new BigDecimal("3");

        BigDecimal ratio = numerator.divide(
            denominator,
            calculation
        );

        BigDecimal displayRatio = ratio.setScale(
            4,
            RoundingMode.HALF_UP
        );

        BigDecimal unitPrice = new BigDecimal("19.995");
        BigDecimal quantity = new BigDecimal("3");

        BigDecimal total = unitPrice.multiply(
            quantity,
            MathContext.DECIMAL64
        );

        BigDecimal currencyTotal = total.setScale(
            2,
            RoundingMode.HALF_UP
        );

        System.out.println("ratio=" + displayRatio);
        System.out.println("total=" + currencyTotal);
    }
}
~~~

Kết quả:

~~~text
ratio=3.3333
total=59.99
~~~

Ví dụ tách hai quyết định:

- DECIMAL128 giữ precision cao cho phép tính tỷ lệ.
- `setScale(4, HALF_UP)` định dạng tỷ lệ với bốn chữ số sau dấu thập phân.
- DECIMAL64 đặt precision cho phép nhân giá với số lượng.
- `setScale(2, HALF_UP)` tạo số tiền hiển thị có hai chữ số thập phân.

Trong hệ thống tài chính thực tế, rounding mode và thời điểm làm tròn phải theo quy định nghiệp vụ, loại tiền, đơn vị nhỏ nhất và hợp đồng với hệ thống kế toán. Ví dụ này minh họa kỹ thuật BigDecimal, không thay thế chính sách đó.

## 20. Bài tập tự kiểm tra

### Bài 1 — Precision của DECIMAL32

`MathContext.DECIMAL32` giới hạn bao nhiêu chữ số có nghĩa và dùng rounding mode nào?

**Đáp án:** 7 chữ số có nghĩa, `HALF_EVEN`.

### Bài 2 — Precision của DECIMAL64 và DECIMAL128

Hai context này có precision bao nhiêu?

**Đáp án:** DECIMAL64 có 16 chữ số có nghĩa; DECIMAL128 có 34 chữ số có nghĩa. Cả hai dùng `HALF_EVEN`.

### Bài 3 — UNLIMITED

Vì sao `BigDecimal.ONE.divide(new BigDecimal("3"), MathContext.UNLIMITED)` ném ArithmeticException?

**Đáp án:** Vì 1/3 có khai triển thập phân vô hạn; unlimited precision yêu cầu kết quả chính xác và không thể biểu diễn bằng BigDecimal hữu hạn.

### Bài 4 — Precision và scale

Precision 3 có tương đương giữ ba chữ số sau dấu phẩy không?

**Đáp án:** Không. Precision là chữ số có nghĩa; scale liên quan số chữ số sau dấu thập phân.

### Bài 5 — HALF_EVEN

Với precision 1, `2.5` được làm tròn bằng HALF_EVEN thành bao nhiêu?

**Đáp án:** 2, vì ở điểm giữa, chữ số cuối được giữ là số chẵn.

### Bài 6 — Context tùy chỉnh

Tạo context có 12 chữ số có nghĩa và rounding mode HALF_UP như thế nào?

**Đáp án:** `new MathContext(12, RoundingMode.HALF_UP)`.

### Bài 7 — Làm tròn theo scale

Muốn kết quả có đúng hai chữ số sau dấu thập phân, nên dùng MathContext precision 2 hay `setScale(2, ...)`?

**Đáp án:** Dùng `setScale(2, roundingMode)`.

### Bài 8 — BigDecimal từ double

Vì sao dùng MathContext sau khi tạo `new BigDecimal(0.1)` không khôi phục chắc chắn giá trị thập phân `0.1` ban đầu?

**Đáp án:** Constructor đã nhận giá trị double nhị phân và chuyển biểu diễn đó sang BigDecimal. Context chỉ kiểm soát rounding kết quả; nó không khôi phục chuỗi thập phân ban đầu.

## 21. Ghi nhớ khi áp dụng trong Java hiện đại

**MathContext kiểm soát số chữ số có nghĩa và quy tắc làm tròn của phép toán BigDecimal.** UNLIMITED có precision 0, không làm tròn theo precision và chỉ dùng được khi kết quả có biểu diễn thập phân hữu hạn; phép chia như 1/3 sẽ ném ArithmeticException. DECIMAL32, DECIMAL64 và DECIMAL128 lần lượt dùng 7, 16 và 34 chữ số có nghĩa với HALF_EVEN.

Precision khác scale: dùng MathContext khi cần giới hạn chữ số có nghĩa; dùng `setScale` khi cần số chữ số sau dấu thập phân cố định. Truyền context tường minh vào phép toán cần kiểm soát, xác định điểm làm tròn theo domain và tạo BigDecimal từ chuỗi thập phân khi cần giữ chính xác đầu vào. Các context DECIMAL mô tả chính sách precision/rounding cho BigDecimal, không biến nó thành kiểu lưu trữ IEEE decimal có giới hạn exponent riêng.
