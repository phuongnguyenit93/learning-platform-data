# Chia không hữu hạn và lựa chọn chính sách làm tròn

## 1. Vì sao phép chia BigDecimal cần chính sách làm tròn?

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý, phù hợp cho tiền tệ, thuế, tỷ lệ và các phép tính cần kiểm soát chữ số thập phân. Tuy nhiên, không phải kết quả phép chia nào cũng có biểu diễn thập phân hữu hạn.

Ví dụ:

- 1 chia 8 có kết quả hữu hạn là 0.125.
- 1 chia 3 có khai triển thập phân lặp vô hạn là 0.3333...
- 10 chia 6 cũng có khai triển thập phân lặp vô hạn.

Khi gọi `divide(BigDecimal)` mà thương không có biểu diễn thập phân hữu hạn chính xác, BigDecimal ném `ArithmeticException`. Đây là hành vi có chủ đích: API không tự đoán số chữ số cần giữ hoặc quy tắc làm tròn thay cho ứng dụng.

Muốn thực hiện phép chia có kết quả vô hạn, chương trình phải chọn chính sách phù hợp:

- Chỉ định scale (số chữ số sau dấu thập phân) cùng `RoundingMode`.
- Hoặc chỉ định `MathContext` để giới hạn precision (số chữ số có nghĩa) cùng quy tắc làm tròn.

Các API này thuộc nền tảng Java 5 và vẫn áp dụng trong Java hiện đại. Bài học tập trung vào cách chọn chính sách làm tròn có thể giải thích, kiểm thử và kiểm toán; không sử dụng các hằng số rounding kiểu int đã lỗi thời.

Sau bài học, bạn có thể:

- Giải thích vì sao phép chia BigDecimal có thể ném ArithmeticException.
- Phân biệt scale với precision.
- Chọn overload divide theo yêu cầu nghiệp vụ.
- Hiểu đầy đủ các giá trị RoundingMode, kể cả khi làm tròn số âm.
- Phân biệt làm tròn theo số chữ số thập phân với số chữ số có nghĩa.
- Xác định thời điểm làm tròn trong một chuỗi tính toán.
- Xây dựng chính sách làm tròn cho tiền tệ, thuế và tỷ lệ.
- Kiểm tra phép tính cần chính xác tuyệt đối bằng UNNECESSARY.

## 2. Phép chia chính xác và khai triển thập phân vô hạn

Một số hữu tỉ có biểu diễn thập phân hữu hạn khi mẫu số tối giản chỉ chứa thừa số nguyên tố 2 và 5. Các trường hợp khác có khai triển thập phân lặp vô hạn.

| Phép chia | Kết quả | Có biểu diễn thập phân hữu hạn? |
| --- | --- | --- |
| 1 / 2 | 0.5 | Có |
| 1 / 8 | 0.125 | Có |
| 1 / 20 | 0.05 | Có |
| 1 / 3 | 0.3333... | Không |
| 1 / 6 | 0.1666... | Không |
| 7 / 12 | 0.58333... | Không |

BigDecimal lưu giá trị thập phân hữu hạn, vì vậy nó có thể biểu diễn chính xác 0.125 hoặc 0.05. Nó không thể lưu toàn bộ chữ số của một khai triển vô hạn trong một số BigDecimal hữu hạn.

Điều này không có nghĩa BigDecimal có giới hạn precision cố định như float hoặc double. Nó có thể lưu nhiều chữ số thập phân tùy nhu cầu, nhưng một chuỗi chữ số lặp vô hạn vẫn cần quy tắc cắt/làm tròn khi phải lưu thành giá trị hữu hạn.

## 3. divide không chỉ định làm tròn yêu cầu kết quả chính xác

Overload `divide(BigDecimal divisor)` thực hiện phép chia chính xác. Nếu thương có biểu diễn thập phân hữu hạn, method trả về kết quả chính xác. Nếu thương có khai triển vô hạn, method ném ArithmeticException thay vì tự chọn scale.

~~~java
import java.math.BigDecimal;

BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal three = new BigDecimal("3");

BigDecimal finite = one.divide(eight);
System.out.println(finite); // 0.125

BigDecimal repeating = one.divide(three); // ArithmeticException
~~~

Đừng coi ArithmeticException ở phép chia 1/3 là lỗi ngẫu nhiên của thư viện. Nó cho biết code đang yêu cầu kết quả chính xác nhưng bài toán không có biểu diễn thập phân hữu hạn.

Phép chia cho số 0 cũng ném ArithmeticException. Hai trường hợp cần được phân biệt trong xử lý lỗi: mẫu số bằng zero là dữ liệu hoặc điều kiện phép tính không hợp lệ; thương vô hạn cần một chính sách scale/precision nếu nghiệp vụ cho phép làm tròn.

## 4. Chỉ định scale và RoundingMode cho divide

Khi nghiệp vụ quy định số chữ số sau dấu thập phân, dùng overload `divide(divisor, scale, roundingMode)`.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(
        three, 2, RoundingMode.HALF_UP);

System.out.println(result); // 0.33
~~~

Trong ví dụ, scale bằng 2 nên kết quả có hai chữ số sau dấu thập phân. HALF_UP chọn giá trị gần nhất; nếu phần bị bỏ đúng giữa hai lựa chọn thì làm tròn ra xa zero.

Cần hiểu scale là số chữ số ở bên phải dấu thập phân, không phải tổng số chữ số của kết quả. Ví dụ 123.456 làm tròn scale 2 thành 123.46; 0.00123 làm tròn scale 2 thành 0.00 theo HALF_UP.

Đối với tiền tệ, scale thường gắn với đơn vị tiền và quy tắc nghiệp vụ. Không mặc định mọi currency đều có hai chữ số thập phân; hãy lấy scale từ hợp đồng nghiệp vụ hoặc cấu hình tiền tệ của hệ thống.

## 5. divide với RoundingMode nhưng không truyền scale tường minh

BigDecimal cũng có overload `divide(divisor, roundingMode)`. Overload này dùng scale của BigDecimal ở vế trái làm scale kết quả.

~~~java
BigDecimal amount = new BigDecimal("10.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal result = amount.divide(
        divisor, RoundingMode.HALF_UP);

System.out.println(result); // 3.33
~~~

Vì amount có scale 2, kết quả được làm tròn về scale 2. Điều này tiện trong một số trường hợp, nhưng scale của toán hạng trái có thể không phải scale mà nghiệp vụ muốn áp dụng.

Nếu quy tắc cần rõ ràng, đặc biệt khi code được tái sử dụng với các BigDecimal có scale đầu vào khác nhau, ưu tiên overload có scale tường minh:

~~~java
BigDecimal result = amount.divide(
        divisor, 4, RoundingMode.HALF_EVEN);
~~~

Overload có scale tường minh giúp người đọc thấy trực tiếp số chữ số thập phân cần giữ. Không dựa vào scale tình cờ của toán hạng để ngầm quyết định chính sách nghiệp vụ.

## 6. Scale và precision là hai đại lượng khác nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Scale | Số chữ số nằm bên phải dấu thập phân trong biểu diễn BigDecimal | 12.340 có scale 3 |
| Precision | Tổng số chữ số có nghĩa | 12.340 có precision 5 |

Với BigDecimal:

- `scale()` trả scale.
- `precision()` trả số chữ số có nghĩa.
- `setScale(n, mode)` điều chỉnh số chữ số sau dấu thập phân.
- `MathContext` giới hạn precision có nghĩa trong phép toán.

Ví dụ:

~~~java
BigDecimal value = new BigDecimal("123.456");

System.out.println(value.scale());     // 3
System.out.println(value.precision()); // 6

BigDecimal byScale = value.setScale(
        2, RoundingMode.HALF_UP);       // 123.46
~~~

Scale phù hợp khi cần kết quả có số chữ số thập phân cụ thể, như đơn giá hiển thị hoặc số tiền ghi sổ. Precision phù hợp khi cần kiểm soát số chữ số có nghĩa trong một phép tính khoa học hoặc tỷ lệ trung gian.

Không dùng từ "precision" như từ đồng nghĩa với "số chữ số sau dấu phẩy". Đây là hai chính sách khác nhau và có thể tạo kết quả khác nhau.

## 7. Dùng MathContext khi giới hạn số chữ số có nghĩa

`MathContext` chứa precision và RoundingMode. Khi truyền MathContext vào divide, precision là số chữ số có nghĩa tối đa trong kết quả, không phải số chữ số sau dấu thập phân.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal seven = new BigDecimal("7");

MathContext context = new MathContext(
        4, RoundingMode.HALF_UP);

BigDecimal result = one.divide(seven, context);

System.out.println(result); // 0.1429
System.out.println(result.precision()); // 4
~~~

Kết quả 0.1429 có bốn chữ số có nghĩa. Số chữ số sau dấu thập phân là bốn trong ví dụ này, nhưng với số lớn hoặc nhỏ, scale có thể khác đáng kể.

~~~java
BigDecimal large = new BigDecimal("123456");
BigDecimal rounded = large.round(
        new MathContext(3, RoundingMode.HALF_UP));

System.out.println(rounded); // 1.23E+5
~~~

MathContext kiểm soát độ chính xác có nghĩa. Nếu hợp đồng cần luôn có đúng hai chữ số sau dấu thập phân, dùng scale thay vì chỉ dùng MathContext.

## 8. Chọn giữa scale và MathContext

| Yêu cầu | Công cụ phù hợp | Lý do |
| --- | --- | --- |
| Giá tiền có hai chữ số thập phân | divide(divisor, 2, mode) | Scale là quy tắc của đơn vị tiền |
| Tỷ lệ cần 8 chữ số có nghĩa | divide(divisor, MathContext) | Precision có nghĩa được giới hạn |
| Tính trung gian với độ chính xác hữu hạn | MathContext | Kiểm soát số chữ số có nghĩa trong phép toán |
| Kiểm tra kết quả phải chính xác, không được làm tròn | divide(divisor) hoặc UNNECESSARY | Phát hiện khi kết quả cần làm tròn |
| Định dạng hiển thị tiền tệ | setScale theo policy và formatter phù hợp | Phân biệt giá trị tính toán với cách hiển thị |

Có thể dùng MathContext trong các phép tính trung gian rồi áp dụng setScale ở ranh giới nghiệp vụ. Cần xác định rõ mỗi bước làm tròn có ý nghĩa gì; không áp dụng MathContext tùy tiện ở mọi phép toán vì làm tròn sớm có thể tích lũy sai số.
## 9. Các RoundingMode và hướng làm tròn

`RoundingMode` xác định cách xử lý phần chữ số bị bỏ. Các mode không chỉ khác nhau ở trường hợp đúng giữa hai giá trị; hướng làm tròn cũng quan trọng với số âm.

| Mode | Quy tắc | Ví dụ làm tròn scale 0 |
| --- | --- | --- |
| `UP` | Ra xa zero nếu phải bỏ chữ số khác 0 | 2.1 → 3; -2.1 → -3 |
| `DOWN` | Về phía zero | 2.9 → 2; -2.9 → -2 |
| `CEILING` | Về phía dương vô cùng | 2.1 → 3; -2.1 → -2 |
| `FLOOR` | Về phía âm vô cùng | 2.1 → 2; -2.1 → -3 |
| `HALF_UP` | Gần nhất; trường hợp giữa thì ra xa zero | 2.5 → 3; -2.5 → -3 |
| `HALF_DOWN` | Gần nhất; trường hợp giữa thì về zero | 2.5 → 2; -2.5 → -2 |
| `HALF_EVEN` | Gần nhất; trường hợp giữa chọn chữ số cuối chẵn | 2.5 → 2; 3.5 → 4 |
| `UNNECESSARY` | Không cho phép làm tròn | Ném ArithmeticException nếu phải bỏ chữ số khác 0 |

Các điểm cần nhớ:

- UP không có nghĩa là luôn tăng giá trị số; với số âm, ra xa zero làm giá trị âm hơn.
- CEILING luôn hướng về dương vô cùng; FLOOR luôn hướng về âm vô cùng.
- DOWN luôn hướng về zero, không giống FLOOR khi xử lý số âm.
- Các mode HALF chỉ khác nhau ở trường hợp đúng giữa hai kết quả gần nhất; nếu không phải tie, chúng chọn kết quả gần nhất.
- UNNECESSARY là một kiểm tra hợp đồng: nếu phép tính cần làm tròn, chương trình phải báo lỗi.

## 10. So sánh UP, DOWN, CEILING và FLOOR với số âm

Đừng chọn mode chỉ bằng cách thử với số dương. Bốn mode định hướng cho kết quả khác nhau khi giá trị âm.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal positive = new BigDecimal("1.21");
BigDecimal negative = new BigDecimal("-1.21");

System.out.println(positive.setScale(1, RoundingMode.UP));       // 1.3
System.out.println(negative.setScale(1, RoundingMode.UP));       // -1.3

System.out.println(positive.setScale(1, RoundingMode.DOWN));     // 1.2
System.out.println(negative.setScale(1, RoundingMode.DOWN));     // -1.2

System.out.println(positive.setScale(1, RoundingMode.CEILING));  // 1.3
System.out.println(negative.setScale(1, RoundingMode.CEILING));  // -1.2

System.out.println(positive.setScale(1, RoundingMode.FLOOR));    // 1.2
System.out.println(negative.setScale(1, RoundingMode.FLOOR));    // -1.3
~~~

Ví dụ cho thấy CEILING và FLOOR không phải "làm tròn lên" và "làm tròn xuống" theo độ lớn tuyệt đối. Chúng có hướng theo trục số thực. Với số âm, CEILING có thể làm trị tuyệt đối nhỏ hơn; FLOOR có thể làm trị tuyệt đối lớn hơn.

Nếu ứng dụng xử lý hoàn tiền, số dư âm, điều chỉnh kế toán hoặc chênh lệch, phải kiểm tra cả hai dấu của giá trị trong test.

## 11. HALF_UP, HALF_DOWN và HALF_EVEN ở điểm giữa

Khi phần bị bỏ đúng bằng nửa đơn vị của chữ số cuối được giữ, ba mode HALF cho kết quả khác nhau.

~~~java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");
BigDecimal c = new BigDecimal("-2.5");
BigDecimal d = new BigDecimal("-3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(a.setScale(0, RoundingMode.HALF_DOWN)); // 2
System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2

System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
System.out.println(c.setScale(0, RoundingMode.HALF_EVEN)); // -2
System.out.println(d.setScale(0, RoundingMode.HALF_EVEN)); // -4
~~~

HALF_EVEN chọn kết quả có chữ số cuối cùng được giữ là số chẵn. Cách này giảm xu hướng thiên lệch tích lũy khi có nhiều phép làm tròn tie trong một tập dữ liệu lớn, nhưng không tự động là chính sách phù hợp cho mọi nghiệp vụ.

HALF_UP thường dễ giải thích và được dùng trong một số quy tắc hiển thị/tính tiền; HALF_EVEN có thể được yêu cầu bởi quy định kế toán hoặc quy trình thống kê. Hãy căn cứ hợp đồng dữ liệu, chuẩn ngành và quy định áp dụng thay vì chọn mode theo thói quen.

## 12. UNNECESSARY để phát hiện phép tính cần làm tròn

`RoundingMode.UNNECESSARY` yêu cầu phép toán không được loại bỏ chữ số khác 0. Nếu kết quả không thể biểu diễn chính xác ở scale/precision đã chọn, BigDecimal ném ArithmeticException.

~~~java
BigDecimal exact = new BigDecimal("12.340");

System.out.println(exact.setScale(
        2, RoundingMode.UNNECESSARY)); // 12.34

BigDecimal needsRounding = new BigDecimal("12.345");

System.out.println(needsRounding.setScale(
        2, RoundingMode.UNNECESSARY)); // ArithmeticException
~~~

Mode này hữu ích khi dữ liệu đầu vào được cam kết đã có scale hợp lệ hoặc khi một bước xử lý bắt buộc không được làm mất thông tin. Nó biến giả định "không cần làm tròn" thành điều kiện có thể kiểm tra.

Có thể dùng tương tự với phép chia:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal three = new BigDecimal("3");

BigDecimal exact = one.divide(
        eight, 3, RoundingMode.UNNECESSARY); // 0.125

BigDecimal invalid = one.divide(
        three, 2, RoundingMode.UNNECESSARY); // ArithmeticException
~~~

UNNECESSARY không có nghĩa "bỏ qua làm tròn". Nó có nghĩa chỉ chấp nhận nếu không cần làm tròn.

## 13. setScale và divide giải quyết hai bước khác nhau

`divide()` thực hiện phép chia; `setScale()` điều chỉnh số chữ số thập phân của một giá trị đã có. Hai bước có thể được kết hợp, nhưng cần hiểu mỗi bước đang làm gì.

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient = numerator.divide(
        denominator, 8, RoundingMode.HALF_EVEN);

BigDecimal amountForDisplay = quotient.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(quotient);          // 3.33333333
System.out.println(amountForDisplay);  // 3.33
~~~

Ở đây, phép chia trung gian giữ 8 chữ số thập phân theo HALF_EVEN. Sau đó kết quả được làm tròn thành hai chữ số để hiển thị theo HALF_UP. Đây chỉ là ví dụ kỹ thuật; nghiệp vụ thật phải xác định có cho phép hai lần làm tròn hay cần làm tròn trực tiếp tại một ranh giới.

Nếu gọi `setScale(newScale)` mà việc giảm scale phải bỏ chữ số khác 0, BigDecimal ném ArithmeticException vì không có mode để chọn. Hãy dùng overload nhận RoundingMode khi việc làm tròn là chủ đích.

## 14. Chọn scale theo đơn vị nghiệp vụ

Scale phải xuất phát từ ý nghĩa của đại lượng, không phải một con số mặc định cho mọi BigDecimal.

| Đại lượng | Câu hỏi cần trả lời | Ví dụ lựa chọn |
| --- | --- | --- |
| Số tiền ghi sổ | Đơn vị tiền có bao nhiêu chữ số thập phân? | Scale theo currency và quy tắc kế toán |
| Đơn giá | Đơn giá có cần độ chính xác cao hơn số tiền thanh toán? | Có thể giữ nhiều chữ số trung gian |
| Thuế | Làm tròn theo từng dòng hay tổng hóa đơn? | Theo quy tắc thuế áp dụng |
| Tỷ lệ chiết khấu | Cần bao nhiêu chữ số có nghĩa hoặc chữ số thập phân? | Xác định theo hợp đồng |
| Lãi suất | Công bố theo phần trăm hay dùng trong tính lãi? | Tách precision tính toán và scale hiển thị |
| Số lượng đo lường | Đơn vị đo có độ phân giải nào? | Theo độ chính xác thiết bị/quy trình |

Không suy ra scale từ số chữ số đang có của một đầu vào. Ví dụ BigDecimal("10.0") và BigDecimal("10.00") có cùng giá trị số nhưng scale khác nhau. Nếu dùng overload divide lấy scale từ toán hạng trái, kết quả có thể khác về số chữ số thập phân.

## 15. Làm tròn ở từng dòng hay sau khi cộng tổng?

Làm tròn ở các giai đoạn khác nhau có thể cho kết quả khác nhau. Phép làm tròn không có tính phân phối và không thể tùy ý đổi thứ tự.

Ví dụ ba dòng đều có giá trị 0.005, làm tròn scale 2 bằng HALF_UP:

~~~java
BigDecimal line = new BigDecimal("0.005");

BigDecimal roundedLine = line.setScale(
        2, RoundingMode.HALF_UP);

BigDecimal sumOfRoundedLines =
        roundedLine.add(roundedLine).add(roundedLine);

BigDecimal rawTotal = line.add(line).add(line);
BigDecimal roundedTotal = rawTotal.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(sumOfRoundedLines); // 0.03
System.out.println(roundedTotal);      // 0.02
~~~

Hai kết quả khác nhau:

- Làm tròn từng dòng rồi cộng: 0.01 + 0.01 + 0.01 = 0.03.
- Cộng giá trị chính xác rồi làm tròn tổng: 0.015 thành 0.02.

Không có lựa chọn nào tự động đúng cho mọi hệ thống. Hợp đồng nghiệp vụ hoặc quy định áp dụng phải xác định điểm làm tròn: từng dòng, từng nhóm thuế, từng hóa đơn, hay chỉ tại bước ghi sổ/thanh toán.

Ghi nhận rõ điểm làm tròn giúp hệ thống giải thích được vì sao tổng tiền khác với tổng các giá trị đã hiển thị trên từng dòng.

## 16. Phân biệt giá trị tính toán và giá trị trình bày

Không nên ép mọi giá trị trung gian về scale hiển thị ngay sau mỗi phép toán. Có thể giữ độ chính xác cần thiết trong quá trình tính và chỉ làm tròn ở ranh giới nghiệp vụ đã xác định.

Ví dụ một đơn giá có thể được lưu với nhiều chữ số để nhân số lượng; tổng thanh toán cuối cùng được làm tròn theo scale của currency. Tuy nhiên, nếu quy tắc yêu cầu từng dòng thuế được làm tròn riêng, phải áp dụng tại từng dòng.

Thiết kế tốt thường tách:

- Giá trị đầu vào và scale hợp lệ.
- Precision dùng trong tính toán trung gian.
- Scale và RoundingMode tại từng ranh giới nghiệp vụ.
- Giá trị đã làm tròn dùng để ghi sổ hoặc trình bày.
- Chuỗi hiển thị theo locale, tách khỏi giá trị BigDecimal.

Không dùng format hiển thị làm nguồn dữ liệu để tính tiếp. Giữ BigDecimal cho phép toán và chỉ chuyển sang String ở tầng trình bày.
## 17. MathContext trong chuỗi phép toán

MathContext có thể được truyền vào các phép toán BigDecimal hỗ trợ overload tương ứng, chẳng hạn add, subtract, multiply, divide và round. Khi truyền context, kết quả được làm tròn theo precision và RoundingMode của context.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext calculationContext = new MathContext(
        12, RoundingMode.HALF_EVEN);

BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("7");

BigDecimal subtotal = unitPrice.multiply(
        quantity, calculationContext);

BigDecimal allocation = subtotal.divide(
        new BigDecimal("6"), calculationContext);

System.out.println(subtotal);
System.out.println(allocation);
~~~

Context giới hạn số chữ số có nghĩa ở mỗi phép toán được truyền context. Nếu làm tròn nhiều lần trong chuỗi tính toán, sai lệch có thể tích lũy. Hãy chọn precision đủ cho miền giá trị và độ chính xác cần thiết, rồi xác định điểm làm tròn nghiệp vụ cuối cùng.

Các phép toán BigDecimal không nhận MathContext thường cố gắng giữ kết quả chính xác theo toán hạng. Riêng phép chia có thể không biểu diễn được chính xác và ném ArithmeticException nếu không có scale hoặc context phù hợp.

## 18. Phần nguyên và phần dư không thay thế chính sách làm tròn

Nếu bài toán cần thương nguyên và số dư, BigDecimal có `divideToIntegralValue()` và `remainder()`. Đây là phép phân rã số học, không phải cách làm tròn thương đến một số chữ số thập phân.

~~~java
BigDecimal value = new BigDecimal("10");
BigDecimal divisor = new BigDecimal("3");

BigDecimal integralPart = value.divideToIntegralValue(divisor);
BigDecimal remainder = value.remainder(divisor);

System.out.println(integralPart); // 3
System.out.println(remainder);    // 1
~~~

Thương nguyên là phần nguyên của phép chia theo hướng về zero; phần dư thỏa quan hệ giá trị ban đầu = thương nguyên nhân divisor cộng remainder. Với số âm, cần kiểm thử dấu và ý nghĩa nghiệp vụ thay vì suy luận theo cách chia số nguyên của một ngôn ngữ khác.

Nếu mục tiêu là phân bổ số tiền đến đơn vị nhỏ nhất, chia thành phần nguyên và số dư có thể là một bước của thuật toán phân bổ; vẫn cần chính sách xác định phần dư được gán cho đối tượng nào để tổng cuối cùng bảo toàn.

## 19. Tạo BigDecimal từ dữ liệu thập phân đúng cách

Chính sách làm tròn chỉ đáng tin nếu giá trị đầu vào được tạo đúng. Với dữ liệu thập phân như tiền hoặc tỷ lệ nhập từ người dùng, ưu tiên chuỗi thập phân:

~~~java
BigDecimal fromText = new BigDecimal("0.1");
BigDecimal another = new BigDecimal("12.345");

System.out.println(fromText); // 0.1
~~~

Tránh tạo BigDecimal từ literal double khi mục tiêu là giữ đúng số thập phân đã viết:

~~~java
BigDecimal binaryArtifact = new BigDecimal(0.1);
BigDecimal decimalValue = BigDecimal.valueOf(0.1);

System.out.println(binaryArtifact);
System.out.println(decimalValue); // 0.1
~~~

`new BigDecimal(0.1)` chuyển chính xác giá trị nhị phân double đã được lưu; giá trị nhị phân đó không biểu diễn chính xác 0.1 thập phân. `BigDecimal.valueOf(double)` dùng biểu diễn thập phân chuẩn của double trước khi tạo BigDecimal, nhưng nếu dữ liệu ban đầu là chuỗi hoặc decimal từ hệ thống ngoài, dùng chuỗi vẫn thể hiện ý định rõ nhất.

Không dùng double làm tầng lưu trữ tiền tệ rồi hy vọng làm tròn cuối cùng sẽ khôi phục mọi chữ số thập phân ban đầu. Một khi dữ liệu đã mất độ chính xác ở bước chuyển đổi, RoundingMode không thể khôi phục thông tin đó.

## 20. Xử lý mẫu số bằng zero và điều kiện dữ liệu

Mọi phép chia BigDecimal cho zero đều ném ArithmeticException, kể cả khi đã truyền scale hoặc MathContext.

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = BigDecimal.ZERO;

if (denominator.compareTo(BigDecimal.ZERO) == 0) {
    throw new IllegalArgumentException("denominator must not be zero");
}

BigDecimal result = numerator.divide(
        denominator, 2, RoundingMode.HALF_EVEN);
~~~

Ví dụ kiểm tra trước để tạo lỗi nghiệp vụ có ý nghĩa. Nếu ứng dụng vẫn chọn để BigDecimal ném ArithmeticException, hãy bảo đảm lớp gọi phân biệt lỗi mẫu số bằng zero với lỗi yêu cầu chia chính xác không thể đáp ứng.

Không chuyển mẫu số zero thành một epsilon nhỏ tùy tiện. Điều đó thay đổi bài toán, có thể tạo ra giá trị rất lớn và che giấu lỗi dữ liệu.

## 21. Tránh các API làm tròn kiểu int đã lỗi thời

Khi viết code mới, dùng enum `RoundingMode` thay cho các hằng số số nguyên kiểu cũ như `BigDecimal.ROUND_HALF_UP` hoặc overload nhận int rounding mode.

Ví dụ hiện đại:

~~~java
BigDecimal result = amount.divide(
        divisor, 2, RoundingMode.HALF_EVEN);
~~~

Các hằng số và overload dựa trên int đã bị deprecated trong các JDK hiện đại. Chúng làm giảm khả năng đọc vì giá trị số không thể hiện tên chính sách, đồng thời dễ chọn nhầm hằng số. RoundingMode là API type-safe, có từ Java 5 và vẫn là lựa chọn chuẩn.

Với module này, ví dụ dùng RoundingMode và MathContext; không đưa các cách gọi deprecated vào code mẫu.
## 22. Thiết kế hàm chia có chính sách rõ ràng

Thay vì để từng nơi trong ứng dụng tự chọn scale và mode, có thể đóng gói chính sách trong method mang tên nghiệp vụ:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class DecimalPolicy {
    private DecimalPolicy() {
    }

    public static BigDecimal divideForSettlement(
            BigDecimal amount,
            BigDecimal divisor) {

        if (divisor.compareTo(BigDecimal.ZERO) == 0) {
            throw new IllegalArgumentException(
                    "divisor must not be zero");
        }

        return amount.divide(
                divisor, 2, RoundingMode.HALF_EVEN);
    }
}
~~~

Ví dụ này minh họa cách gom scale và mode vào một chính sách có tên. HALF_EVEN và scale 2 chỉ là lựa chọn minh họa; hệ thống thật phải thay bằng quy tắc đã được phê duyệt cho loại tiền, nghiệp vụ và thị trường tương ứng.

Không để người gọi truyền tùy ý RoundingMode ở mọi nơi nếu điều đó cho phép các thành phần cùng một nghiệp vụ tạo kết quả khác nhau. Hãy đặt policy ở đúng boundary, kiểm thử nó và tái sử dụng.

## 23. Kiểm thử các trường hợp biên của làm tròn

Bộ kiểm thử nên bao gồm nhiều hơn một giá trị dương thông thường:

| Nhóm trường hợp | Giá trị gợi ý | Điều cần xác minh |
| --- | --- | --- |
| Chia hữu hạn | 1 / 8 | Kết quả chính xác không cần làm tròn |
| Chia vô hạn | 1 / 3 | Exact divide ném ArithmeticException |
| Điểm giữa | 2.5, 3.5 | HALF_UP, HALF_DOWN và HALF_EVEN |
| Số âm | -2.5, -3.5, -1.21 | Hướng làm tròn theo zero hay theo trục số |
| Giá trị đã đúng scale | 12.340 → scale 2 | UNNECESSARY chấp nhận |
| Cần loại chữ số khác 0 | 12.345 → scale 2 | UNNECESSARY ném exception |
| Mẫu số zero | 10 / 0 | Xử lý điều kiện dữ liệu |
| Scale đầu vào khác nhau | 10.0 và 10.00 | Không vô tình phụ thuộc scale toán hạng trái |
| Làm tròn theo dòng/tổng | Nhiều dòng 0.005 | Kiểm tra đúng điểm làm tròn |
| Giá trị rất lớn/nhỏ | Số có nhiều chữ số | Precision đủ và không tràn kiểu primitive |

Có thể kiểm tra cả giá trị số và scale khi scale là một phần hợp đồng. `compareTo()` so sánh giá trị số, còn `equals()` so sánh cả giá trị và scale; ví dụ 1.0 và 1.00 có compareTo bằng 0 nhưng equals trả false.

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
~~~

Nếu kiểm thử yêu cầu đúng hai chữ số thập phân, kiểm tra scale hoặc so sánh với expected BigDecimal có scale đúng. Đừng chỉ kiểm tra compareTo bằng 0 rồi bỏ qua định dạng số lượng chữ số.

## 24. Những lỗi thường gặp khi chia và làm tròn

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi divide(divisor) với thương vô hạn | ArithmeticException | Chọn scale và RoundingMode hoặc MathContext |
| Dùng scale như precision | Giữ sai số chữ số mong muốn | Phân biệt số chữ số thập phân với chữ số có nghĩa |
| Dùng divide(divisor, mode) mà quên scale lấy từ toán hạng trái | Kết quả phụ thuộc scale đầu vào | Truyền scale tường minh khi policy yêu cầu |
| Coi UP là CEILING | Sai với số âm | UP ra xa zero, CEILING về dương vô cùng |
| Coi DOWN là FLOOR | Sai với số âm | DOWN về zero, FLOOR về âm vô cùng |
| Dùng HALF_UP cho mọi nghiệp vụ | Không theo đúng hợp đồng làm tròn | Chọn mode theo quy định và policy |
| Làm tròn mỗi bước không có chủ đích | Sai lệch tích lũy | Xác định ranh giới làm tròn |
| Dùng UNNECESSARY như một mode bỏ qua lỗi | ArithmeticException khi cần làm tròn | Chỉ dùng khi kết quả phải biểu diễn chính xác |
| Tạo BigDecimal từ double cho dữ liệu thập phân | Mang theo biểu diễn nhị phân | Dùng String hoặc nguồn decimal chính xác |
| Chuyển tiền qua double | Mất độ chính xác | Duy trì BigDecimal xuyên suốt |
| Dùng API rounding int deprecated | Code khó đọc và legacy | Dùng RoundingMode |
| Không kiểm tra mẫu số zero | Lỗi phép tính khó phân loại | Validate và báo lỗi nghiệp vụ rõ |
| Chỉ test số dương | Bỏ sót hướng làm tròn âm | Test cả hai dấu và tie cases |

## 25. Bài tập thực hành

Một dịch vụ phân bổ 100 đơn vị chi phí cho ba nhóm theo tỷ lệ bằng nhau. Hệ thống lưu số tiền với hai chữ số thập phân. Một nhóm khác yêu cầu tính tỷ lệ với sáu chữ số có nghĩa.

**Câu hỏi:**

1. Vì sao divide không truyền scale hoặc MathContext có thể thất bại với 100 chia 3?
2. Viết phép chia cho kết quả hai chữ số thập phân bằng HALF_EVEN.
3. Viết phép chia dùng MathContext có precision 6.
4. Hai cách làm tròn trên kiểm soát đại lượng nào khác nhau?
5. Nếu ba dòng 0.005 được làm tròn riêng bằng HALF_UP rồi cộng, kết quả là bao nhiêu?
6. Nếu cộng ba dòng trước rồi mới làm tròn scale 2 bằng HALF_UP, kết quả là bao nhiêu?
7. Vì sao UP và CEILING khác nhau với -1.21?
8. HALF_EVEN làm tròn -2.5 và -3.5 về đâu khi scale bằng 0?
9. Khi nào UNNECESSARY hữu ích?
10. Vì sao new BigDecimal(0.1) không phải cách khởi tạo tốt cho giá trị thập phân nhập từ người dùng?
11. Vì sao divide(divisor, mode) có thể tạo scale khác nhau khi toán hạng trái lần lượt là 10.0 và 10.00?
12. Chính sách nào cần được xác định trước khi quyết định làm tròn thuế theo từng dòng hay theo tổng?

### Đáp án định hướng

1. 100/3 có khai triển thập phân vô hạn nên exact divide không thể trả về BigDecimal hữu hạn.
2. Dùng divide(new BigDecimal("3"), 2, RoundingMode.HALF_EVEN).
3. Dùng divide(new BigDecimal("3"), new MathContext(6, RoundingMode.HALF_EVEN)).
4. Scale quy định số chữ số sau dấu thập phân; MathContext quy định số chữ số có nghĩa.
5. Mỗi dòng 0.005 thành 0.01; tổng là 0.03.
6. Tổng chính xác 0.015 được làm tròn thành 0.02.
7. UP đi ra xa zero nên -1.21 thành -1.3; CEILING hướng về dương vô cùng nên thành -1.2 ở scale 1.
8. -2.5 thành -2; -3.5 thành -4.
9. Khi cần xác nhận phép tính không loại bỏ chữ số khác 0.
10. Constructor nhận giá trị nhị phân double đã lưu, không phải chuỗi thập phân lý tưởng mà người dùng nhập.
11. Overload đó lấy scale kết quả từ toán hạng trái.
12. Cần căn cứ hợp đồng nghiệp vụ, quy định thuế/kế toán và điểm làm tròn được xác định.

## 26. Checklist xây dựng chính sách làm tròn

Trước khi triển khai phép chia, xác nhận:

1. **Exactness:** kết quả có bắt buộc chính xác tuyệt đối không?
2. **Division:** thương có thể là số thập phân vô hạn không?
3. **Scale:** nghiệp vụ cần số chữ số thập phân nào?
4. **Precision:** hay cần số chữ số có nghĩa nào?
5. **Rounding mode:** mode nào được hợp đồng hoặc quy định yêu cầu?
6. **Negative values:** đã kiểm tra hoàn tiền, số âm và điều chỉnh chưa?
7. **Tie cases:** đã kiểm thử giá trị đúng giữa hai kết quả chưa?
8. **Rounding stage:** làm tròn từng dòng, từng nhóm hay tổng cuối?
9. **Intermediate values:** có giữ đủ precision trong các bước trung gian không?
10. **Input:** BigDecimal có được tạo từ chuỗi/nguồn decimal chính xác không?
11. **Zero divisor:** mẫu số zero được xử lý rõ chưa?
12. **UNNECESSARY:** có bước nào bắt buộc không được làm tròn không?
13. **Scale contract:** có kiểm tra scale nếu số chữ số thập phân là một phần hợp đồng không?
14. **Legacy API:** code mới có dùng RoundingMode thay cho int rounding constants không?
15. **Auditability:** có thể giải thích vì sao một giá trị được làm tròn theo cách đó không?

`BigDecimal.divide()` yêu cầu kết quả chính xác nếu không chỉ định chính sách; thương có khai triển thập phân vô hạn sẽ gây ArithmeticException. Khi nghiệp vụ cho phép làm tròn, chọn rõ scale cùng RoundingMode hoặc precision cùng MathContext. Phân biệt hướng làm tròn với số âm, xác định điểm làm tròn trong chuỗi tính toán và giữ dữ liệu BigDecimal chính xác từ đầu vào đến bước ghi nhận. Đây là nền tảng vẫn thiết thực khi xử lý số thập phân trong Java hiện đại.
