# UNNECESSARY và trường hợp phát sinh ArithmeticException

## 1. Bối cảnh và mục tiêu

Khi tính toán với `BigDecimal`, đôi lúc hệ thống yêu cầu kết quả phải biểu diễn chính xác ở precision hoặc scale đã quy định. Nếu phép toán buộc phải bỏ đi chữ số khác 0, việc tự làm tròn có thể che giấu dữ liệu sai hoặc vi phạm quy tắc nghiệp vụ.

`RoundingMode.UNNECESSARY` giải quyết tình huống này bằng cách yêu cầu phép toán không được làm tròn. Nếu kết quả không thể biểu diễn chính xác theo precision hoặc scale đích, Java ném `ArithmeticException`.

Đây là một chế độ làm tròn có chủ đích, không phải thuật toán làm tròn về 0 hay về số gần nhất. Có thể xem nó như một kiểm tra thực thi: “kết quả phải chính xác trong giới hạn đã khai báo; nếu cần làm tròn thì báo lỗi”.

`RoundingMode.UNNECESSARY` thuộc API `java.math` từ Java 5 và vẫn được dùng trong Java hiện đại. Các overload của `BigDecimal` nhận `RoundingMode` hoặc `MathContext` cho phép áp dụng chính sách này khi đổi scale, giới hạn precision hoặc chia số.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của `UNNECESSARY` và phân biệt với các chế độ làm tròn khác.
- Xác định khi nào thao tác cần bỏ chữ số khác 0 và sẽ ném `ArithmeticException`.
- Dùng `UNNECESSARY` với `setScale`, `round`, `divide` và `MathContext`.
- Phân biệt làm tròn không cần thiết với các nguyên nhân khác của `ArithmeticException`.
- Dùng chế độ này để xác thực độ chính xác đầu vào và hợp đồng tính toán.
- Xử lý exception đúng cách mà không âm thầm chuyển sang một chính sách làm tròn khác.

## 2. Ý nghĩa chính xác của UNNECESSARY

`RoundingMode.UNNECESSARY` có nghĩa là kết quả phải chính xác mà không cần loại bỏ thông tin số học. Nếu thao tác cần làm tròn để đáp ứng scale hoặc precision đích, phép toán ném `ArithmeticException`.

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal exact = new BigDecimal("1.2300");
BigDecimal result = exact.setScale(2, RoundingMode.UNNECESSARY);

System.out.println(result); // 1.23
~~~

Thao tác trên giảm scale từ 4 xuống 2 nhưng chỉ bỏ hai chữ số 0 ở cuối. Giá trị số không thay đổi nên không cần làm tròn; lời gọi thành công.

Ngược lại:

~~~java
BigDecimal value = new BigDecimal("1.234");
BigDecimal result = value.setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException: cần bỏ chữ số 4 khác 0.
~~~

Muốn có scale 2, kết quả phải chuyển từ 1.234 thành một giá trị gần đúng như 1.23. Vì `UNNECESSARY` không cho phép chọn một giá trị gần đúng, lời gọi thất bại.

### 2.1. Không có nghĩa là cấm phần thập phân

`UNNECESSARY` không có nghĩa số phải là số nguyên hoặc không được có chữ số thập phân. Nó chỉ yêu cầu không làm mất thông tin khi chuyển sang độ chính xác đích.

| Giá trị | Thao tác | Kết quả |
| --- | --- | --- |
| `1.25` | `setScale(2, UNNECESSARY)` | Thành công, `1.25`. |
| `1.2` | `setScale(4, UNNECESSARY)` | Thành công, `1.2000`. |
| `1.2300` | `setScale(2, UNNECESSARY)` | Thành công, `1.23`. |
| `1.234` | `setScale(2, UNNECESSARY)` | Ném `ArithmeticException`. |
| `125.00` | `setScale(0, UNNECESSARY)` | Thành công, `125` vì chỉ bỏ các số 0. |

`UNNECESSARY` quan tâm việc có cần làm tròn hay không, không cấm thay đổi cách biểu diễn. Bỏ các số 0 không làm thay đổi giá trị số.

## 3. UNNECESSARY với setScale

`setScale(newScale, RoundingMode)` là nơi dễ thấy nhất hành vi của chế độ này:

~~~java
BigDecimal a = new BigDecimal("25.6700");
BigDecimal b = a.setScale(2, RoundingMode.UNNECESSARY);
BigDecimal c = a.setScale(5, RoundingMode.UNNECESSARY);

System.out.println(b); // 25.67
System.out.println(c); // 25.67000
~~~

- Khi giảm scale, Java kiểm tra các chữ số bị loại bỏ. Nếu chúng đều là 0, giá trị được giữ chính xác.
- Khi tăng scale, Java thêm các số 0 ở cuối phần thập phân; thao tác này không làm thay đổi giá trị.
- Khi giảm scale và phải bỏ chữ số khác 0, Java ném `ArithmeticException`.

Ví dụ dữ liệu đầu vào cần có thể biểu diễn với tối đa hai chữ số lẻ:

~~~java
public static BigDecimal requireAtMostTwoFractionDigits(
        BigDecimal amount) {
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

Hàm trên chấp nhận `12`, `12.3`, `12.30` và `12.3000`, vì các giá trị đó có thể biểu diễn chính xác với scale 2. Nó từ chối `12.301`, vì muốn ép về scale 2 phải làm tròn.

Nếu quy tắc nghiệp vụ yêu cầu chuỗi đầu vào phải có không quá hai ký tự sau dấu thập phân, đó là quy tắc cú pháp khác. `setScale(2, UNNECESSARY)` kiểm tra khả năng biểu diễn chính xác, không kiểm tra số chữ số người dùng đã gõ. Ví dụ `12.3000` vẫn được chấp nhận.

## 4. UNNECESSARY với MathContext và precision

`MathContext` giới hạn số chữ số có nghĩa, không giới hạn số chữ số sau dấu thập phân. Khi dùng `RoundingMode.UNNECESSARY`, kết quả chỉ được chấp nhận nếu có thể giảm về precision yêu cầu mà không làm mất phần khác 0.

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("12.300").round(mc);
System.out.println(exact); // 12.3

BigDecimal inexact = new BigDecimal("12.301").round(mc);
// ArithmeticException: phải loại bỏ chữ số khác 0.
~~~

`12.300` có thể được biểu diễn bằng ba chữ số có nghĩa là `12.3`; các số 0 bị bỏ không làm thay đổi giá trị. `12.301` cần bỏ phần khác 0 để còn ba chữ số có nghĩa, nên không được chấp nhận.

### 4.1. Precision không phải scale

Một số có nhiều chữ số sau dấu thập phân vẫn có thể đạt precision nhỏ nếu các chữ số dư chỉ là số 0. Ngược lại, một số có ít chữ số sau dấu thập phân vẫn có thể vượt precision.

| Giá trị | Precision ban đầu | Context | Kết quả |
| --- | ---: | --- | --- |
| `12.300` | 5 | Precision 3, `UNNECESSARY` | Thành công: `12.3`. |
| `12.301` | 5 | Precision 3, `UNNECESSARY` | `ArithmeticException`. |
| `123.000` | 6 | Precision 3, `UNNECESSARY` | Thành công: `123`. |
| `123.001` | 6 | Precision 3, `UNNECESSARY` | `ArithmeticException`. |

Hãy chọn `MathContext` khi yêu cầu được diễn đạt bằng chữ số có nghĩa; chọn `setScale` khi yêu cầu được diễn đạt bằng số chữ số sau dấu thập phân.

## 5. UNNECESSARY với phép chia

Phép chia thường tạo ra kết quả cần làm tròn. `UNNECESSARY` giúp phát hiện thương không thể biểu diễn chính xác theo precision hoặc scale đã chọn.

### 5.1. Chia theo scale cố định

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");

BigDecimal exact = one.divide(
        eight, 3, RoundingMode.UNNECESSARY);
System.out.println(exact); // 0.125

BigDecimal rejected = one.divide(
        eight, 2, RoundingMode.UNNECESSARY);
// ArithmeticException: 0.125 không biểu diễn chính xác ở scale 2.
~~~

Với scale 3, thương `0.125` biểu diễn chính xác. Với scale 2, không thể giữ nguyên giá trị mà chỉ có hai chữ số lẻ; thao tác phải làm tròn nên bị từ chối.

### 5.2. Chia theo precision của MathContext

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(5, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("2").divide(
        new BigDecimal("8"), mc);
System.out.println(exact); // 0.25

BigDecimal rejected = new BigDecimal("1").divide(
        new BigDecimal("3"), mc);
// ArithmeticException: thương tuần hoàn cần làm tròn.
~~~

`2 / 8 = 0.25` có biểu diễn thập phân hữu hạn và dùng ít hơn năm chữ số có nghĩa, nên thành công. `1 / 3` có khai triển thập phân tuần hoàn; với precision hữu hạn 5, không thể giữ kết quả chính xác nên phát sinh exception.

### 5.3. Phân biệt với divide không có context

Overload `divide(divisor)` cũng yêu cầu kết quả thập phân chính xác. Nếu thương có khai triển thập phân không kết thúc, nó ném `ArithmeticException` vì không thể trả kết quả chính xác bằng số chữ số hữu hạn.

Đây là yêu cầu chính xác của overload đó, không phải vì caller đã chọn `RoundingMode.UNNECESSARY`. Khi muốn giới hạn độ chính xác và chủ động chọn chế độ không làm tròn, dùng overload nhận `MathContext` hoặc scale cùng `RoundingMode`.

## 6. Những phép toán nào có thể ném ArithmeticException?

`ArithmeticException` là exception không kiểm tra (unchecked) báo một lỗi số học. Với `UNNECESSARY`, nguyên nhân là phép toán cần làm tròn nhưng chính sách không cho phép.

| Thao tác | Điều kiện gây lỗi do `UNNECESSARY` |
| --- | --- |
| `setScale(scale, UNNECESSARY)` | Giảm scale và phải bỏ ít nhất một chữ số khác 0. |
| `round(mathContext)` | Giá trị vượt precision và cần bỏ phần khác 0. |
| `add(value, mathContext)` | Tổng vượt precision và phải làm tròn. |
| `subtract(value, mathContext)` | Hiệu vượt precision và phải làm tròn. |
| `multiply(value, mathContext)` | Tích vượt precision và phải làm tròn. |
| `divide(value, mathContext)` | Thương không biểu diễn chính xác trong precision đã chọn. |
| `divide(value, scale, UNNECESSARY)` | Thương không thể biểu diễn chính xác ở scale yêu cầu. |

Ví dụ phép nhân:

~~~java
MathContext mc = new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("12.0").multiply(
        new BigDecimal("0.5"), mc);
System.out.println(exact); // 6.00

BigDecimal rejected = new BigDecimal("12.34").multiply(
        new BigDecimal("0.56"), mc);
// ArithmeticException: 6.9104 cần hơn ba chữ số có nghĩa.
~~~

Không phải mọi `ArithmeticException` đều do `UNNECESSARY`. Chia cho 0 cũng gây `ArithmeticException`; chia không có context cho thương tuần hoàn cũng có thể gây exception vì overload yêu cầu kết quả chính xác. Cần đọc thao tác và thông báo lỗi để xác định nguyên nhân.

## 7. UNNECESSARY là kiểm tra hợp đồng độ chính xác

Một cách dùng có ích là biến yêu cầu độ chính xác thành điều kiện thực thi. Ví dụ, hệ thống nhận một khoản tiền và hợp đồng quy định số tiền phải biểu diễn được chính xác với hai chữ số thập phân:

~~~java
public static BigDecimal validateMoney(BigDecimal input) {
    if (input == null) {
        throw new IllegalArgumentException("amount is required");
    }

    return input.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

Hàm chấp nhận giá trị có thể biểu diễn chính xác ở scale 2. Nếu đầu vào cần làm tròn, `ArithmeticException` được ném để caller quyết định cách xử lý.

Một ví dụ khác là kiểm tra tỷ lệ phải có tối đa bốn chữ số có nghĩa:

~~~java
public static BigDecimal validateRatio(BigDecimal ratio) {
    MathContext context =
            new MathContext(4, RoundingMode.UNNECESSARY);
    return ratio.round(context);
}
~~~

Hai hàm kiểm tra hai hợp đồng khác nhau: một hợp đồng theo scale, một hợp đồng theo precision. Không thay thế lẫn nhau.

### 7.1. Không âm thầm đổi sang HALF_UP khi gặp lỗi

Một cách xử lý nguy hiểm là bắt `ArithmeticException` rồi tự động gọi lại phép toán với `HALF_UP`. Hành vi đó biến một lỗi vi phạm hợp đồng thành một giá trị đã làm tròn mà caller không biết.

Thay vào đó, hãy chọn rõ một trong các chính sách:

- Từ chối dữ liệu và trả lỗi validation cho caller.
- Yêu cầu nguồn gửi lại dữ liệu với độ chính xác phù hợp.
- Nếu nghiệp vụ cho phép làm tròn, thực hiện ở một bước được chỉ định rõ với rounding mode đã thống nhất.
- Ghi nhận lý do từ chối để có thể điều tra dữ liệu nguồn.

Không thay đổi rounding mode chỉ để làm cho exception biến mất.

## 8. Xử lý ArithmeticException có chủ đích

Ví dụ hàm validation có thông báo nghiệp vụ rõ ràng:

~~~java
public static BigDecimal parseAmountForTwoDecimals(String input) {
    BigDecimal amount = new BigDecimal(input);
    try {
        return amount.setScale(2, RoundingMode.UNNECESSARY);
    } catch (ArithmeticException e) {
        throw new IllegalArgumentException(
                "Amount has non-zero digits beyond two decimal places",
                e);
    }
}
~~~

Ở đây:

- `NumberFormatException` có thể xuất hiện khi chuỗi không phải số hợp lệ.
- `ArithmeticException` xuất hiện khi giá trị hợp lệ về cú pháp nhưng không thể biểu diễn ở scale 2 mà không làm tròn.
- `IllegalArgumentException` cung cấp thông báo phù hợp với hợp đồng đầu vào của hàm.

Không nên bắt `ArithmeticException` quá rộng quanh một khối có nhiều phép toán khác nhau rồi kết luận tất cả đều là “quá nhiều chữ số lẻ”. Chỉ bắt gần thao tác có thể gây lỗi và chuyển đổi exception với thông tin nguyên nhân cụ thể.

## 9. Những điểm cần phân biệt khi thiết kế

| Câu hỏi | Cách chọn |
| --- | --- |
| Có được phép làm tròn khi scale giảm không? | Nếu không, dùng `setScale(scale, UNNECESSARY)`. |
| Kết quả phải có tối đa N chữ số có nghĩa không? | Dùng `MathContext(N, UNNECESSARY)`. |
| Thương phải chính xác ở N chữ số sau dấu thập phân không? | Dùng `divide(divisor, N, UNNECESSARY)`. |
| Thương tuần hoàn có được làm tròn không? | Nếu không, `UNNECESSARY` sẽ từ chối với precision hữu hạn; nếu có, chọn rounding mode theo nghiệp vụ. |
| Dữ liệu chỉ được phép có tối đa N chữ số người dùng đã nhập? | Kiểm tra chuỗi đầu vào; `setScale` không kiểm tra số ký tự đã gõ. |
| Exception xuất hiện khi chia cho 0? | Đây là lỗi số học khác, không phải yêu cầu làm tròn của `UNNECESSARY`. |

## 10. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `UNNECESSARY` làm tròn về 0. | Nó không làm tròn; nếu phải làm tròn thì ném `ArithmeticException`. |
| `UNNECESSARY` cấm mọi chữ số thập phân. | Giá trị thập phân vẫn hợp lệ nếu biểu diễn chính xác ở precision/scale đích. |
| Giảm scale luôn gây exception. | Nếu các chữ số bị bỏ đều là 0, kết quả vẫn chính xác và được chấp nhận. |
| Tăng scale gây mất chính xác. | Tăng scale thêm các số 0, không làm thay đổi giá trị số. |
| `setScale(2, UNNECESSARY)` kiểm tra chuỗi có tối đa hai ký tự lẻ. | Nó kiểm tra giá trị có thể biểu diễn chính xác ở scale 2; `12.3000` vẫn được chấp nhận. |
| Precision trong MathContext là số chữ số sau dấu thập phân. | Precision là số chữ số có nghĩa; scale mới là số chữ số bên phải dấu thập phân. |
| Chia 1 cho 3 với UNNECESSARY có thể trả kết quả gần đúng. | Với precision hữu hạn, thương tuần hoàn cần làm tròn nên bị từ chối. |
| Mọi ArithmeticException đều do UNNECESSARY. | Chia cho 0 và phép chia chính xác không kết thúc cũng có thể gây exception. |
| Nên tự động chuyển sang HALF_UP khi gặp exception. | Việc đó âm thầm thay đổi chính sách chính xác thành chính sách làm tròn và có thể che giấu lỗi dữ liệu. |

## 11. Bài tập tự kiểm tra

**Câu 1.** `new BigDecimal("1.2300").setScale(2, UNNECESSARY)` thành công hay thất bại?

**Đáp án:** Thành công, vì chỉ bỏ các số 0 ở cuối và giá trị vẫn chính xác; kết quả là `1.23`.

**Câu 2.** `new BigDecimal("1.234").setScale(2, UNNECESSARY)` gây ra điều gì?

**Đáp án:** Ném `ArithmeticException`, vì phải bỏ chữ số 4 khác 0 để đạt scale 2.

**Câu 3.** `new BigDecimal("12.300").round(new MathContext(3, UNNECESSARY))` có cần làm tròn không?

**Đáp án:** Không. Có thể biểu diễn chính xác bằng `12.3`, nên thao tác thành công.

**Câu 4.** Vì sao `1 / 8` ở scale 3 thành công nhưng ở scale 2 thất bại với UNNECESSARY?

**Đáp án:** `0.125` biểu diễn chính xác ở scale 3; scale 2 buộc phải bỏ chữ số khác 0.

**Câu 5.** `UNNECESSARY` có tương đương `RoundingMode.DOWN` không?

**Đáp án:** Không. DOWN cắt về phía 0; UNNECESSARY từ chối nếu việc cắt làm mất phần khác 0.

**Câu 6.** `ArithmeticException` khi chia cho 0 có liên quan tới UNNECESSARY không?

**Đáp án:** Không. Đó là lỗi chia cho 0; exception có thể xuất hiện bất kể rounding mode.

**Câu 7.** Vì sao không nên bắt exception rồi tính lại với HALF_UP?

**Đáp án:** Vì cách đó âm thầm thay đổi chính sách chính xác thành chính sách làm tròn và có thể che giấu dữ liệu không hợp lệ.

## Ghi nhớ

`RoundingMode.UNNECESSARY` yêu cầu phép toán giữ nguyên giá trị chính xác ở precision hoặc scale đích. Bỏ các số 0 ở cuối vẫn hợp lệ; bỏ chữ số khác 0 để đạt giới hạn thì ném `ArithmeticException`. Dùng nó với `setScale`, `round` hoặc `divide` khi cần xác thực hợp đồng độ chính xác. Phân biệt lỗi làm tròn với các nguyên nhân khác như chia cho 0, chỉ bắt exception gần phép toán liên quan và không tự động đổi sang một rounding mode khác.

### Tài liệu tham khảo

- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): hợp đồng của UNNECESSARY và các chế độ làm tròn.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): setScale, round, divide, MathContext và các trường hợp ArithmeticException.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision và rounding mode cho phép toán số thập phân.
