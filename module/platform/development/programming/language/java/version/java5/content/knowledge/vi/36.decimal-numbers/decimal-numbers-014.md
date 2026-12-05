# Chính sách số thập phân trong tính tiền và tính tổng

## 1. Bối cảnh và mục tiêu

Tính tiền trong ứng dụng thường gồm nhiều bước: nhân đơn giá với số lượng, áp dụng chiết khấu, tính thuế, cộng các dòng hàng, phân bổ phí và xác định số tiền phải thanh toán. Mỗi bước có thể tạo ra nhiều chữ số thập phân hơn số chữ số tiền tệ thường hiển thị. Nếu làm tròn tùy tiện ở từng nơi, tổng hóa đơn, thuế và số tiền thanh toán có thể lệch nhau.

Java cung cấp `BigDecimal` để biểu diễn và tính toán số thập phân chính xác theo giá trị đầu vào, cùng `RoundingMode` và `MathContext` để kiểm soát độ chính xác. Tuy nhiên, API không tự quyết định chính sách kế toán cho ứng dụng. Hệ thống phải xác định loại tiền, scale, quy tắc làm tròn, thời điểm làm tròn và cách phân bổ phần dư.

Chính sách tốt cần được áp dụng thống nhất ở backend, cơ sở dữ liệu, báo cáo và giao tiếp API. Phần định dạng cho người dùng là một bước riêng, phụ thuộc locale; chuỗi hiển thị không được dùng làm giá trị tính toán.

Sau bài học, bạn có thể:

- Biểu diễn tiền bằng `BigDecimal` và mã tiền tệ.
- Chọn scale theo loại tiền và phân biệt scale kế toán với cash rounding.
- Xác định rounding mode và ranh giới làm tròn cho đơn giá, chiết khấu, thuế và tổng.
- Tránh sai lệch do làm tròn từng dòng hoặc từng bước.
- Phân bổ chiết khấu/phí sao cho tổng các phần bằng tổng cần phân bổ.
- Lưu trữ và trao đổi tiền mà không phụ thuộc locale hiển thị.
- Thiết kế kiểm thử để đối chiếu tổng dòng, thuế và số tiền thanh toán.

## 2. Mô hình tiền: giá trị số đi cùng loại tiền

Một số tiền không chỉ là một `BigDecimal`. Nó còn có đơn vị tiền tệ. `100` USD và `100` JPY là hai khoản tiền khác nhau; không thể cộng hoặc so sánh chúng như cùng một đại lượng nếu chưa có quy tắc quy đổi.

Một mô hình tiền tối thiểu cần giữ:

- `amount`: giá trị thập phân, biểu diễn bằng `BigDecimal`.
- `currency`: mã tiền tệ ISO 4217, ví dụ USD, EUR, JPY hoặc VND.
- Chính sách scale và rounding áp dụng cho ngữ cảnh nghiệp vụ.

Không nên dùng `double` hoặc `float` làm kiểu lưu trữ tiền. Các kiểu nhị phân này không biểu diễn chính xác nhiều phân số thập phân như 0.1. Hãy tạo `BigDecimal` từ chuỗi decimal hoặc từ dữ liệu decimal đã được lưu giữ chính xác.

~~~java
import java.math.BigDecimal;

BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.0825");
BigDecimal quantity = new BigDecimal("3");
~~~

Tránh:

~~~java
BigDecimal price = new BigDecimal(19.99);
~~~

Constructor nhận `double` giữ chính xác giá trị nhị phân gần đúng đang có trong double, chứ không khôi phục ý định decimal ban đầu. `BigDecimal.valueOf(double)` thường dễ dự đoán hơn constructor trên, nhưng nếu nguồn đã là chuỗi decimal thì dùng trực tiếp constructor String.

### 2.1. Không cộng khác loại tiền

Phép cộng và trừ tiền phải yêu cầu cùng currency:

~~~java
if (!leftCurrency.equals(rightCurrency)) {
    throw new IllegalArgumentException("Currency mismatch");
}

BigDecimal total = leftAmount.add(rightAmount);
~~~

Nếu cần cộng USD với EUR, trước hết phải có nghiệp vụ chuyển đổi ngoại tệ: tỷ giá nào được dùng, thời điểm tỷ giá, nguồn tỷ giá, chiều quy đổi, scale và rounding mode. Không tự động cộng hai giá trị chỉ vì cả hai đều là BigDecimal.

## 3. Chọn scale theo tiền tệ và nghiệp vụ

Scale là số chữ số nằm bên phải dấu thập phân trong biểu diễn `BigDecimal`. Các loại tiền không nhất thiết có cùng số chữ số thập phân:

| Mã tiền tệ | Fraction digits thường dùng | Ví dụ scale |
| --- | ---: | --- |
| USD | 2 | 12.34 |
| EUR | 2 | 12.34 |
| JPY | 0 | 1234 |
| KWD | 3 | 12.345 |
| VND | 0 theo metadata tiền tệ thông dụng | 1234 |

Đây là ví dụ về fraction digits mặc định, không phải quy tắc áp dụng cho mọi loại giao dịch. Hãy kiểm tra dữ liệu tiền tệ và quy định nghiệp vụ ở môi trường mục tiêu.

Java có lớp `Currency` để lấy metadata tiền tệ:

~~~java
import java.util.Currency;

Currency currency = Currency.getInstance("USD");
int fractionDigits = currency.getDefaultFractionDigits();

if (fractionDigits < 0) {
    throw new IllegalArgumentException(
            "Currency has no default fraction digit information");
}
~~~

`getDefaultFractionDigits()` trả số chữ số lẻ mặc định của currency theo dữ liệu JDK; một số mã đặc biệt có thể trả giá trị âm. Không giả định mọi currency đều có scale 2.

Metadata này là điểm khởi đầu cho định dạng hoặc chính sách mặc định. Nó không thay thế quy định kế toán, thuế, hợp đồng, ngày hiệu lực của quy tắc hay cấu hình của sản phẩm. Một hệ thống có thể cần lưu scale áp dụng theo loại giao dịch hoặc phiên bản chính sách.

### 3.1. Accounting scale khác cash rounding

Hai khái niệm cần tách biệt:

- **Accounting scale / minor unit:** số chữ số thập phân dùng để ghi nhận giá trị tiền tệ.
- **Cash rounding increment:** bước làm tròn khi thanh toán tiền mặt, ví dụ làm tròn đến bội số 0.05 trong một số quy định.

Một khoản có thể được ghi nhận chính xác là 10.02 nhưng số tiền thu tiền mặt được làm tròn thành 10.00 hoặc 10.05 tùy quy tắc và phương thức thanh toán. Không thay đổi số tiền ghi sổ chỉ vì một kênh thanh toán có cash rounding.

Cash rounding không nhất thiết là làm tròn đến số nguyên hoặc đơn giản là đặt scale bằng 1 hay 2. Nó có thể yêu cầu làm tròn đến bội số của một increment cụ thể.

## 4. Chọn rounding mode theo hợp đồng nghiệp vụ

`RoundingMode` quy định cách xử lý phần bị loại bỏ:

| Mode | Ý nghĩa |
| --- | --- |
| `HALF_UP` | Gần nhất; trường hợp đúng nửa làm tròn ra xa 0. |
| `HALF_EVEN` | Gần nhất; trường hợp đúng nửa chọn kết quả có chữ số cuối chẵn. |
| `DOWN` | Cắt về phía 0. |
| `UP` | Làm tròn ra xa 0. |
| `CEILING` | Làm tròn về phía dương vô cùng. |
| `FLOOR` | Làm tròn về phía âm vô cùng. |
| `UNNECESSARY` | Không cho phép làm tròn; cần làm tròn thì ném ArithmeticException. |

Không có một mode đúng cho mọi hệ thống tính tiền. Quy tắc phải dựa trên hợp đồng, chính sách kế toán, thuế và quy định áp dụng. Ví dụ HALF_UP thường dễ giải thích cho người dùng, còn HALF_EVEN có thể giảm thiên lệch tích lũy trong một số tập phép tính; không tự đổi mode giữa các service.

Đặc biệt, các mode có hành vi khác nhau với số âm. `HALF_UP` làm tròn trường hợp đúng nửa ra xa 0; `CEILING` luôn hướng về dương vô cùng, còn `FLOOR` hướng về âm vô cùng. Khi xử lý hoàn tiền, điều chỉnh giảm hoặc số âm, cần kiểm thử cả hai dấu.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal positive = new BigDecimal("2.5");
BigDecimal negative = new BigDecimal("-2.5");

System.out.println(positive.setScale(0, RoundingMode.HALF_UP)); // 3
System.out.println(negative.setScale(0, RoundingMode.HALF_UP)); // -3
~~~

## 5. Tính toán chính xác trước, làm tròn tại ranh giới đã chọn

Các phép cộng, trừ và nhân của `BigDecimal` không nhận context có thể giữ kết quả chính xác theo toán học với giá trị đầu vào. Phép chia thường cần quyết định precision hoặc scale vì thương có thể là số thập phân tuần hoàn.

Một nguyên tắc thiết kế hữu ích:

1. Đọc giá trị decimal chính xác và currency.
2. Tính các thành phần trung gian bằng BigDecimal.
3. Xác định rõ ranh giới phải làm tròn theo chính sách.
4. Lưu kết quả đã làm tròn cùng thông tin currency và quy tắc áp dụng.
5. Định dạng chuỗi ở tầng trình bày.

Không làm tròn sau mọi phép nhân hoặc cộng chỉ để số nhìn gọn. Làm tròn quá sớm có thể thay đổi tổng. Ngược lại, giữ độ chính xác vô hạn ở mọi nơi cũng không đúng nếu luật hoặc hợp đồng yêu cầu làm tròn ở cấp dòng, cấp thuế hoặc cấp hóa đơn. Ranh giới phải được quyết định rõ.

### 5.1. Nhân đơn giá với số lượng

~~~java
BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal quantity = new BigDecimal("3");

BigDecimal lineSubtotal = unitPrice.multiply(quantity);
System.out.println(lineSubtotal); // 59.97
~~~

Nếu quantity là số nguyên, nên dùng kiểu nguyên phù hợp hoặc BigDecimal được kiểm tra là số nguyên. Nếu quantity là trọng lượng, thời lượng hoặc đơn vị chia nhỏ, cần quy định scale/precision của quantity và chính sách làm tròn của line amount.

### 5.2. Tính phần trăm chiết khấu và thuế

Tỷ lệ phần trăm nên được biểu diễn bằng decimal rõ ràng:

~~~java
BigDecimal subtotal = new BigDecimal("59.97");
BigDecimal discountRate = new BigDecimal("0.10");
BigDecimal taxRate = new BigDecimal("0.0825");

BigDecimal discountExact = subtotal.multiply(discountRate);
BigDecimal taxableExact = subtotal.subtract(discountExact);
BigDecimal taxExact = taxableExact.multiply(taxRate);
~~~

Ở đây 10% được biểu diễn là 0.10, còn 8.25% là 0.0825. Không chia hoặc nhân tỷ lệ bằng double.

Khi cần scale tiền tệ 2 và chính sách HALF_UP, một chính sách minh họa có thể làm tròn chiết khấu ở cấp hóa đơn, rồi tính thuế trên taxable amount đã làm tròn:

~~~java
RoundingMode mode = RoundingMode.HALF_UP;

BigDecimal discount = discountExact.setScale(2, mode);
BigDecimal taxable = subtotal.subtract(discount);
BigDecimal tax = taxable.multiply(taxRate).setScale(2, mode);
BigDecimal payable = taxable.add(tax);
~~~

Với ví dụ này:

| Thành phần | Giá trị |
| --- | ---: |
| Subtotal | 59.97 |
| Discount chính xác | 5.997 |
| Discount sau làm tròn | 6.00 |
| Taxable amount | 53.97 |
| Tax chính xác | 4.452525 |
| Tax sau làm tròn | 4.45 |
| Payable | 58.42 |

Đây là một chính sách minh họa, không phải công thức pháp lý chung. Có hệ thống tính thuế trên từng dòng trước khi cộng; có hệ thống làm tròn thuế ở cấp hóa đơn; có quy tắc riêng cho chiết khấu phân bổ, hàng miễn thuế và nhiều mức thuế. Phải triển khai đúng quy định áp dụng cho sản phẩm và khu vực.

## 6. Làm tròn từng dòng hay làm tròn tổng?

Làm tròn từng dòng và làm tròn sau khi cộng có thể cho kết quả khác nhau. Ví dụ hai dòng chịu thuế, mỗi dòng có taxable amount 0.05 và thuế suất 10%:

~~~java
BigDecimal rate = new BigDecimal("0.10");
RoundingMode mode = RoundingMode.HALF_UP;

BigDecimal lineTax1 = new BigDecimal("0.05")
        .multiply(rate).setScale(2, mode);
BigDecimal lineTax2 = new BigDecimal("0.05")
        .multiply(rate).setScale(2, mode);

BigDecimal taxByLine = lineTax1.add(lineTax2);

BigDecimal taxOnTotal = new BigDecimal("0.10")
        .multiply(rate).setScale(2, mode);
~~~

Kết quả:

- Làm tròn từng dòng: 0.005 thành 0.01 ở mỗi dòng, tổng thuế là 0.02.
- Cộng taxable amount trước: 0.10 × 10% = 0.010, làm tròn thành 0.01.

Hai kết quả lệch 0.01. Đây không phải lỗi của BigDecimal; đó là hai chính sách làm tròn khác nhau. Hệ thống phải xác định cấp làm tròn cho thuế và áp dụng nhất quán trong báo giá, hóa đơn, báo cáo và đối soát.

### 6.1. Bảo đảm tổng hóa đơn khớp các thành phần

Nếu hiển thị tổng theo từng dòng đã làm tròn nhưng tính payable từ tổng chính xác chưa làm tròn, người dùng có thể thấy:

`sum(displayed line totals) != displayed invoice total`

Để tránh chênh lệch khó giải thích:

- Quy định rõ line total nào là giá trị ghi nhận.
- Quy định tổng hóa đơn được tính từ line total đã làm tròn hay từ giá trị chính xác chưa làm tròn.
- Cùng một chính sách phải được dùng trong tính tiền, in hóa đơn, API và báo cáo.
- Nếu có adjustment do phân bổ phần dư, hiển thị hoặc lưu adjustment có thể truy vết.

Không sửa số cuối cùng bằng một phép cộng/trừ ẩn chỉ để màn hình “khớp”; hãy ghi nhận quy tắc điều chỉnh.

## 7. Phân bổ chiết khấu, phí và phần dư

Khi phân bổ một khoản tổng cho nhiều dòng, từng phần sau làm tròn có thể không cộng lại đúng tổng ban đầu.

Ví dụ phân bổ chiết khấu 0.05 cho ba dòng có trọng số bằng nhau. Chia đều chính xác cho ra các phần 0.016666..., nhưng mỗi phần chỉ được ghi nhận đến hai chữ số lẻ. Nếu làm tròn độc lập từng phần thành 0.02, tổng thành 0.06, vượt khoản chiết khấu 0.01.

Một chính sách phân bổ phải quy định:

1. Trọng số phân bổ (giá trị dòng, số lượng hoặc tiêu chí khác).
2. Scale và rounding mode của từng phần.
3. Cách xử lý phần dư do làm tròn.
4. Quy tắc ổn định khi thứ tự dòng thay đổi.

Một cách phổ biến là phân bổ các phần đến đơn vị nhỏ nhất, sau đó phân phối phần dư còn lại theo một thứ tự xác định (ví dụ phần dư lớn nhất, hoặc một thứ tự dòng cố định). Cách cụ thể phải được thống nhất và có thể giải thích khi đối soát.

### 7.1. Tính phần dư có thể kiểm tra

~~~java
BigDecimal allocationTotal = new BigDecimal("0.05");
BigDecimal allocated1 = new BigDecimal("0.02");
BigDecimal allocated2 = new BigDecimal("0.02");
BigDecimal allocated3 = new BigDecimal("0.01");

BigDecimal allocated = allocated1.add(allocated2).add(allocated3);
BigDecimal remainder = allocationTotal.subtract(allocated);

if (remainder.compareTo(BigDecimal.ZERO) != 0) {
    throw new IllegalStateException("Allocation does not reconcile");
}
~~~

Ví dụ trên minh họa điều kiện đối soát: tổng các phần phải bằng tổng cần phân bổ. Thuật toán thực tế cần tính các phần theo trọng số và phân phối residual theo chính sách đã chọn; không mặc định phần dư luôn cộng vào dòng cuối cùng nếu điều đó làm sai quy tắc công bằng hoặc thuế.

## 8. Cash rounding theo increment

Nếu một kênh thanh toán yêu cầu làm tròn đến increment 0.05, không thể chỉ gọi `setScale(1)`: thao tác đó làm tròn đến một chữ số thập phân, tức bội số 0.1, khác với bội số 0.05.

Ví dụ helper làm tròn đến increment dương:

~~~java
public static BigDecimal roundToIncrement(
        BigDecimal amount,
        BigDecimal increment,
        RoundingMode mode) {
    if (increment == null || increment.compareTo(BigDecimal.ZERO) <= 0) {
        throw new IllegalArgumentException("increment must be positive");
    }

    BigDecimal units = amount.divide(increment, 0, mode);
    return units.multiply(increment);
}
~~~

Sử dụng:

~~~java
BigDecimal cashTotal = roundToIncrement(
        new BigDecimal("10.03"),
        new BigDecimal("0.05"),
        RoundingMode.HALF_UP);
System.out.println(cashTotal); // 10.05
~~~

Đây chỉ là minh họa phép làm tròn theo increment. Trong hệ thống thật, chỉ áp dụng ở bước thanh toán tiền mặt khi chính sách yêu cầu; lưu riêng số tiền trước cash rounding và adjustment nếu cần đối soát. Kiểm thử cả giá trị âm, điểm đúng nửa và increment của currency cụ thể.

## 9. Chia tiền và phân bổ số lẻ

Phép chia tiền thường tạo thương tuần hoàn. Chẳng hạn chia 10.00 cho 3 người không thể biểu diễn chính xác bằng số chữ số thập phân hữu hạn:

~~~java
BigDecimal total = new BigDecimal("10.00");
BigDecimal share = total.divide(
        new BigDecimal("3"), 2, RoundingMode.DOWN);
~~~

Mỗi phần là 3.33; ba phần chỉ cộng thành 9.99. Cần phân bổ phần dư 0.01 cho một người hoặc một dòng theo quy tắc công bằng và xác định. Không nhân lại phần share rồi giả định tổng sẽ khớp.

Một chiến lược là:

- Chia phần cơ sở ở scale nhỏ nhất được phép.
- Tính residual = total - sum(shares).
- Phân phối residual theo thứ tự ổn định, có thể lần lượt cộng một minor unit cho một số phần.
- Xác nhận tổng các phần bằng đúng total.

~~~java
BigDecimal total = new BigDecimal("10.00");
BigDecimal baseShare = total.divide(
        new BigDecimal("3"), 2, RoundingMode.DOWN);

BigDecimal share1 = baseShare.add(new BigDecimal("0.01"));
BigDecimal share2 = baseShare;
BigDecimal share3 = baseShare;

BigDecimal check = share1.add(share2).add(share3);
// 3.34 + 3.33 + 3.33 = 10.00
~~~

Ví dụ này chọn phần đầu tiên nhận residual; sản phẩm thực tế có thể cần quy tắc luân phiên hoặc phân phối theo remainder để không thiên vị một người/dòng.

## 10. Định dạng hiển thị không phải tính toán

`NumberFormat` và `DecimalFormat` dùng để hiển thị số theo locale. Chúng không nên quyết định giá trị ghi sổ hoặc thay thế phép tính `BigDecimal`.

Ví dụ:

~~~java
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

BigDecimal amount = new BigDecimal("1234.50");
Currency currency = Currency.getInstance("USD");

NumberFormat formatter =
        NumberFormat.getCurrencyInstance(Locale.US);
formatter.setCurrency(currency);
formatter.setMinimumFractionDigits(2);
formatter.setMaximumFractionDigits(2);

String display = formatter.format(amount);
~~~

Locale ảnh hưởng dấu thập phân, dấu nhóm, vị trí ký hiệu và khoảng trắng. Nếu currency nghiệp vụ không trùng currency mặc định của locale, phải đặt currency rõ ràng. Việc gọi `setCurrency` không nên được xem là thay thế cho cấu hình fraction digits; hãy đặt min/max fraction digits theo chính sách hiển thị đã chọn.

Không parse chuỗi đã format để tính tiếp. Giữ `BigDecimal` và currency code làm dữ liệu chuẩn; chỉ chuyển thành chuỗi ở tầng presentation.

## 11. Lưu trữ và trao đổi tiền

Trong database, dùng kiểu decimal/numeric có precision và scale được chọn theo miền giá trị, thay vì FLOAT hoặc REAL. Lưu mã tiền tệ riêng bên cạnh số tiền:

| Trường | Kiểu dữ liệu gợi ý | Mục đích |
| --- | --- | --- |
| amount | DECIMAL/NUMERIC(p, s) | Giá trị tiền thập phân chính xác. |
| currency_code | CHAR(3) hoặc VARCHAR phù hợp | Mã tiền tệ ISO 4217. |
| rounding_policy_version | Mã phiên bản hoặc tham chiếu chính sách | Truy vết quy tắc đã áp dụng nếu nghiệp vụ cần. |
| cash_rounding_adjustment | DECIMAL/NUMERIC(p, s), nếu cần | Điều chỉnh riêng của phương thức thanh toán. |

Chọn precision đủ cho giá trị lớn nhất, số lượng, tỷ lệ và phép tính trung gian. Kiểm tra giới hạn cột trước khi ghi; không giả định database tự làm tròn theo đúng chính sách Java.

Với JSON hoặc API, truyền decimal dưới dạng chuỗi nếu hợp đồng yêu cầu giữ chính xác decimal và client có thể parse bằng floating-point. Một lựa chọn khác là quy định rõ kiểu decimal trong schema và cách client xử lý. Không gửi chuỗi hiển thị phụ thuộc locale như `1.234,50` làm giá trị máy đọc nếu giao thức yêu cầu dấu chấm thập phân.

## 12. Kiểm thử chính sách tính tiền

Kiểm thử cần xác minh cả từng bước lẫn bất biến tổng thể. Một bộ test có thể bao gồm:

- Giá trị có đúng số chữ số lẻ và giá trị có các số 0 thừa ở cuối.
- Giá trị cần làm tròn, đặc biệt trường hợp đúng nửa.
- Số âm cho hoàn tiền, giảm giá hoặc điều chỉnh.
- Currency có 0, 2 và 3 fraction digits.
- Thuế tính theo từng dòng so với tổng hóa đơn.
- Chiết khấu/phí phân bổ có residual.
- Chia một tổng cho nhiều người/dòng.
- Cash rounding theo increment.
- Giá trị gần giới hạn precision/scale của database.
- So sánh cùng giá trị nhưng BigDecimal có scale khác nhau.

Các bất biến quan trọng:

1. Tổng payable bằng tổng các thành phần theo đúng chính sách đã công bố.
2. Tổng phần phân bổ bằng chính xác khoản cần phân bổ.
3. Tổng refund/credit note tham chiếu đúng giá trị và currency của giao dịch gốc.
4. Không cộng khác currency nếu chưa có bước FX được xác định.
5. Giá trị lưu trữ không phụ thuộc locale máy chạy.
6. Việc hiển thị không làm thay đổi giá trị đã lưu.

### 12.1. compareTo và equals

`BigDecimal.equals` xét cả giá trị và scale; `compareTo` so sánh giá trị số:

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
~~~

Khi đối chiếu số tiền theo giá trị, thường dùng `compareTo(...) == 0` sau khi đã xác nhận currency. Nếu scale là một phần của hợp đồng lưu trữ hoặc output, kiểm tra scale riêng.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Mọi tiền tệ đều có hai chữ số lẻ. | Fraction digits thay đổi theo currency; lấy metadata và chính sách nghiệp vụ. |
| Currency fraction digits quyết định mọi quy tắc làm tròn. | Nó không quyết định thuế, kế toán, cash increment hay điểm làm tròn. |
| Cứ làm tròn sau mỗi phép nhân là an toàn. | Làm tròn sớm có thể làm thay đổi tổng; cần chọn ranh giới theo nghiệp vụ. |
| Làm tròn tổng luôn tương đương làm tròn từng dòng. | Hai cách có thể lệch nhau, nhất là với thuế và số tiền nhỏ. |
| Chia tiền rồi nhân ngược sẽ khớp tổng. | Thương có thể tuần hoàn; cần phân phối residual và đối soát. |
| Cash rounding là setScale(1) hoặc setScale(2). | Cash rounding có thể theo increment như 0.05, khác với số chữ số lẻ. |
| Có thể cộng mọi BigDecimal amount. | Chỉ cộng trực tiếp các khoản cùng currency. |
| NumberFormat là công cụ tính toán. | Nó chỉ định dạng hiển thị; phép tính phải dùng BigDecimal. |
| BigDecimal(double) giữ đúng decimal người dùng nhập. | Nó giữ giá trị double nhị phân; ưu tiên tạo từ chuỗi decimal. |
| Database DECIMAL tự biết chính sách làm tròn ứng dụng. | Schema chỉ quy định precision/scale; ứng dụng phải kiểm soát rounding và overflow. |
| equals là đủ để so sánh mọi BigDecimal tiền. | equals xét scale; compareTo so sánh giá trị số. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao một khoản tiền cần cả BigDecimal và currency code?

**Đáp án:** BigDecimal biểu diễn giá trị số; currency xác định đơn vị. Không thể cộng hoặc so sánh số tiền khác currency như cùng đại lượng.

**Câu 2.** Vì sao không mặc định scale bằng 2 cho mọi loại tiền?

**Đáp án:** Currency có fraction digits khác nhau; ngoài ra scale kế toán còn phụ thuộc quy định và nghiệp vụ.

**Câu 3.** Làm tròn thuế từng dòng và làm tròn sau khi cộng có luôn giống nhau không?

**Đáp án:** Không. Các phần lẻ bị làm tròn ở từng dòng có thể cộng thành kết quả khác với làm tròn một lần trên tổng.

**Câu 4.** Vì sao phân bổ 10.00 cho ba người cần xử lý residual?

**Đáp án:** Chia ở scale 2 cho mỗi người 3.33, tổng chỉ 9.99; phải phân phối 0.01 còn lại theo quy tắc xác định.

**Câu 5.** Cash rounding đến 0.05 khác setScale(1) như thế nào?

**Đáp án:** setScale(1) làm tròn đến bội số 0.1; cash rounding đến 0.05 làm tròn theo increment 0.05.

**Câu 6.** Có nên dùng chuỗi NumberFormat đã format làm dữ liệu API không?

**Đáp án:** Không nếu chuỗi phụ thuộc locale; API cần một biểu diễn decimal được đặc tả ổn định và giữ chính xác.

**Câu 7.** Khi nào dùng compareTo thay vì equals cho BigDecimal?

**Đáp án:** Khi cần so sánh giá trị số mà không coi scale khác nhau là khác giá trị.

## Ghi nhớ

Chính sách tiền phải gắn giá trị BigDecimal với currency code, scale và rounding rule. Dùng BigDecimal từ chuỗi decimal, chọn fraction digits theo currency và quy tắc nghiệp vụ, xác định rõ làm tròn ở cấp dòng hay hóa đơn, và xử lý residual khi phân bổ. Cash rounding theo increment là bước riêng với accounting scale. Lưu decimal cùng currency trong database/API; chỉ dùng NumberFormat ở tầng hiển thị. Mọi tổng, thuế, chiết khấu và thanh toán cần đối soát theo cùng một chính sách có thể truy vết.

### Tài liệu tham khảo

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): số thập phân chính xác, phép toán, precision và scale.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): các quy tắc làm tròn.
- [Java SE API — Currency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Currency.html): mã tiền tệ và fraction digits mặc định.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): định dạng số và tiền tệ theo locale.
- [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html): mã tiền tệ.
