# Tạo BigDecimal từ chuỗi và BigDecimal.valueOf

## 1. Vì sao cách tạo BigDecimal quan trọng?

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý, thường được dùng cho tiền tệ, thuế, tỷ lệ và dữ liệu cần quy tắc làm tròn rõ ràng. Tuy nhiên, kết quả phụ thuộc vào cách tạo đối tượng ban đầu.

Hai cách tạo thường gặp:

- `new BigDecimal(String)`: đọc giá trị thập phân từ văn bản, giữ đúng giá trị được mô tả trong chuỗi.
- `BigDecimal.valueOf(...)`: tạo giá trị từ long hoặc double; overload nhận double sử dụng biểu diễn chuỗi chuẩn của giá trị double.

Cách tạo đúng giúp tránh đưa sai số nhị phân của `double` vào phép tính thập phân. Với dữ liệu người dùng, file cấu hình hoặc giá trị tiền đã được biểu diễn dưới dạng văn bản, nên ưu tiên tạo BigDecimal trực tiếp từ String.

## 2. BigDecimal lưu giá trị bằng unscaled value và scale

Có thể hình dung một BigDecimal gồm hai thành phần:

- `unscaledValue`: số nguyên chưa scale.
- `scale`: số chữ số thập phân; giá trị bằng unscaledValue × 10 mũ -scale.

Ví dụ:

```java
BigDecimal amount = new BigDecimal("123.45");

System.out.println(amount.unscaledValue()); // 12345
System.out.println(amount.scale());         // 2
System.out.println(amount.precision());      // 5
```

Giá trị được tính như sau:

[
12345 \times 10^{-2} = 123.45
]

Scale là một phần của biểu diễn, không chỉ là cách hiển thị. Vì vậy, `1.0` và `1.00` có cùng giá trị số nhưng có scale khác nhau.

## 3. Tạo BigDecimal trực tiếp từ String

Constructor `BigDecimal(String)` phân tích biểu diễn số thập phân từ chuỗi:

```java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = price.multiply(quantity);
BigDecimal tax = total.multiply(taxRate);

System.out.println(total); // 59.97
System.out.println(tax);   // 4.7976
```

Các chữ số được đọc từ chuỗi, không phải đi qua phép biểu diễn nhị phân của double. Đây là lựa chọn phù hợp khi nguồn dữ liệu vốn đã là decimal text.

Hãy truyền chuỗi trực tiếp từ nguồn có định dạng rõ ràng. Không chuyển chuỗi sang double rồi mới tạo BigDecimal, vì bước trung gian đó có thể làm thay đổi giá trị thập phân mong muốn.

## 4. Vì sao không nên dùng new BigDecimal(0.1)?

Literal `0.1` trong Java có kiểu double. Phần lớn phân số thập phân, trong đó có 0.1, không thể biểu diễn chính xác bằng hệ nhị phân hữu hạn của double.

Khi truyền double vào constructor `BigDecimal(double)`, BigDecimal tạo giá trị thập phân chính xác tương ứng với giá trị nhị phân double đang có, chứ không đoán rằng người viết muốn chuỗi decimal "0.1".

```java
import java.math.BigDecimal;

BigDecimal fromDouble = new BigDecimal(0.1);
BigDecimal fromText = new BigDecimal("0.1");

System.out.println(fromDouble);
System.out.println(fromText);
```

Kết quả điển hình:

```text
0.1000000000000000055511151231257827021181583404541015625
0.1
```

Đây không phải lỗi của BigDecimal. Constructor đang bảo toàn chính xác giá trị double được truyền vào. Sai lầm là dùng một giá trị nhị phân gần đúng làm nguồn cho phép tính cần decimal chính xác.

## 5. BigDecimal.valueOf(double) khác constructor double thế nào?

`BigDecimal.valueOf(double)` tạo BigDecimal từ biểu diễn String chuẩn của double, về cơ bản dựa trên `Double.toString(double)`.

```java
BigDecimal a = new BigDecimal(0.1);
BigDecimal b = BigDecimal.valueOf(0.1);
BigDecimal c = new BigDecimal("0.1");

System.out.println(a);
System.out.println(b);
System.out.println(c);
```

Với literal 0.1:

- Constructor `new BigDecimal(0.1)` giữ chính xác giá trị nhị phân double và thể hiện phần sai số dài.
- `BigDecimal.valueOf(0.1)` chuyển biểu diễn thập phân ngắn nhất có thể round-trip của double thành BigDecimal.
- `new BigDecimal("0.1")` đọc trực tiếp decimal text "0.1".

Vì biểu diễn chuẩn của literal double 0.1 là "0.1", hai cách sau cho cùng giá trị và scale trong trường hợp này.

Khi đã có một chuỗi decimal nguồn, constructor String vẫn là cách thể hiện ý định rõ nhất. `valueOf(double)` phù hợp khi đầu vào thực sự là một double và muốn dùng biểu diễn thập phân chuẩn của giá trị đó.

## 6. valueOf(double) không khôi phục thông tin đã mất trước đó

`BigDecimal.valueOf(double)` không thể biết người dùng ban đầu đã nhập chuỗi nào hoặc phép tính double trước đó đã tích lũy sai số ra sao. Nó chỉ dùng biểu diễn thập phân chuẩn của giá trị double hiện tại.

Ví dụ:

```java
double sum = 0.1 + 0.2;

BigDecimal converted = BigDecimal.valueOf(sum);
BigDecimal exactDecimalSum =
        new BigDecimal("0.1").add(new BigDecimal("0.2"));

System.out.println(sum);            // 0.30000000000000004
System.out.println(converted);      // 0.30000000000000004
System.out.println(exactDecimalSum);// 0.3
```

`valueOf(sum)` biểu diễn đúng giá trị double đã tính, không thể phục hồi ý định decimal "0.3". Nếu cần phép cộng decimal chính xác, hãy tạo BigDecimal từ dữ liệu decimal trước khi thực hiện phép toán.

## 7. valueOf(long) cho số nguyên

Khi nguồn là số nguyên kiểu long, có thể dùng `BigDecimal.valueOf(long)`:

```java
long cents = 12345L;

BigDecimal amountInCents = BigDecimal.valueOf(cents);
BigDecimal amount = amountInCents.movePointLeft(2);

System.out.println(amount); // 123.45
```

`valueOf(long)` tạo BigDecimal có scale bằng 0 từ giá trị long. Không có chuyển đổi qua double nên mọi giá trị long đều được giữ chính xác.

Nếu dữ liệu tiền được lưu theo đơn vị nhỏ nhất bằng số nguyên (ví dụ cents), có thể chuyển sang đơn vị chính bằng `movePointLeft` hoặc overload `valueOf(unscaledValue, scale)`.

## 8. valueOf(unscaledValue, scale) cho dữ liệu đã có đơn vị scale

BigDecimal có overload `valueOf(long unscaledVal, int scale)`. Nó tạo giá trị bằng unscaledVal × 10 mũ -scale.

```java
long cents = 12345L;

BigDecimal amount = BigDecimal.valueOf(cents, 2);

System.out.println(amount); // 123.45
System.out.println(amount.scale()); // 2
```

Cách này phù hợp khi hệ thống lưu số tiền bằng số nguyên theo đơn vị nhỏ nhất và schema quy định scale cố định.

Cần xác định rõ scale theo nghiệp vụ. Không mặc định mọi loại tiền hoặc đại lượng đều có hai chữ số thập phân. Một số đơn vị có số chữ số lẻ khác nhau; một số đại lượng kỹ thuật cần scale lớn hơn.

## 9. So sánh ba cách tạo phổ biến

| Cách tạo | Nguồn đầu vào | Ý nghĩa |
|---|---|---|
| `new BigDecimal("0.1")` | Chuỗi decimal | Giữ đúng giá trị ghi trong chuỗi |
| `BigDecimal.valueOf(0.1)` | double | Dùng biểu diễn thập phân chuẩn của double |
| `new BigDecimal(0.1)` | double | Biểu diễn chính xác giá trị nhị phân double |
| `BigDecimal.valueOf(10L)` | long | Số nguyên chính xác, scale 0 |
| `BigDecimal.valueOf(12345L, 2)` | unscaled long và scale | Tạo 123.45 từ 12345 với scale 2 |

Quy tắc thực tế:

- Nguồn là văn bản decimal: dùng constructor String.
- Nguồn là số nguyên: dùng valueOf(long).
- Nguồn là unscaled integer kèm scale: dùng valueOf(long, scale).
- Nguồn thật sự là double: dùng valueOf(double) nếu cần biểu diễn decimal chuẩn của double.
- Tránh constructor BigDecimal(double) trong logic tài chính hoặc decimal nghiệp vụ.

## 10. Chuỗi có phần thập phân và số 0 ở cuối

BigDecimal(String) giữ scale được biểu diễn trong chuỗi:

```java
BigDecimal a = new BigDecimal("12.5");
BigDecimal b = new BigDecimal("12.50");
BigDecimal c = new BigDecimal("12.500");

System.out.println(a.scale()); // 1
System.out.println(b.scale()); // 2
System.out.println(c.scale()); // 3
```

Các giá trị có cùng trị số nhưng scale khác nhau. Điều này có ý nghĩa khi số chữ số thập phân thể hiện độ chính xác, quy ước tiền tệ hoặc định dạng báo cáo.

Đừng xóa số 0 cuối chuỗi một cách tùy tiện nếu scale là thông tin nghiệp vụ, ví dụ giá niêm yết 12.50 cần thể hiện hai chữ số thập phân.

## 11. Chuỗi dạng số mũ

Constructor String chấp nhận dạng scientific notation:

```java
BigDecimal a = new BigDecimal("1.25E+3");
BigDecimal b = new BigDecimal("4.2e-2");

System.out.println(a); // 1.25E+3
System.out.println(b); // 0.042
System.out.println(a.toPlainString()); // 1250
```

Phần số mũ ảnh hưởng scale. Ví dụ `1.25E+3` có giá trị 1250 và scale -1. Một scale âm là hợp lệ; nó có nghĩa unscaled value được nhân với lũy thừa dương của 10.

Nếu format đầu vào không cho phép exponent, cần validate grammar riêng trước khi tạo BigDecimal hoặc dùng parser phù hợp. Không giả định mọi chuỗi mà BigDecimal chấp nhận đều đúng quy tắc nghiệp vụ của ứng dụng.

## 12. Chuỗi không hợp lệ và NumberFormatException

BigDecimal(String) ném `NumberFormatException` khi chuỗi không có biểu diễn số hợp lệ.

Cú pháp hỗ trợ dấu `+` hoặc `-`, phần chữ số thập phân, dấu chấm thập phân và phần exponent `E`/`e` có dấu tùy chọn. Dấu phân nhóm như dấu phẩy không thuộc cú pháp constructor này.

Các trường hợp thường gặp:

```java
new BigDecimal("");       // Không có chữ số
new BigDecimal("abc");    // Chữ cái không phải cú pháp số
new BigDecimal("1,25");   // Dấu phẩy không phải decimal separator mặc định
new BigDecimal("1 000");  // Có khoảng trắng bên trong
new BigDecimal(" 12.5 "); // Khoảng trắng bao quanh cũng không tự được loại bỏ
```

Nếu dữ liệu có khoảng trắng ngoài, quyết định rõ có được phép bỏ hay không trước khi parse. Ví dụ `trim()` có thể loại bỏ whitespace ASCII thông dụng; nếu yêu cầu xử lý Unicode whitespace, chọn quy tắc chuẩn hóa phù hợp với baseline JDK và miền dữ liệu.

Không bắt NumberFormatException rồi âm thầm thay giá trị bằng zero. Hãy trả lỗi validation, yêu cầu nhập lại hoặc ghi nhận bản ghi không hợp lệ theo chính sách ứng dụng.

## 13. BigDecimal(String) không dùng locale

Chuỗi `"1234.56"` có dấu chấm làm dấu thập phân theo cú pháp BigDecimal. Constructor không tự đọc dấu phẩy thập phân theo locale và không hiểu dấu phân nhóm theo cách trình bày địa phương.

Ví dụ:

```java
new BigDecimal("1234.56"); // Hợp lệ
new BigDecimal("1234,56"); // NumberFormatException
new BigDecimal("1,234.56"); // NumberFormatException
```

Nếu giao diện người dùng nhập số theo locale, cần parse bằng API định dạng số có cấu hình locale, sau đó kiểm tra kết quả parse là BigDecimal. Không thay dấu phẩy thành dấu chấm một cách mù quáng vì dấu phẩy có thể là grouping separator hoặc decimal separator tùy locale.

## 14. Parse decimal theo locale bằng DecimalFormat

`DecimalFormat` có thể cấu hình để parse kết quả thành BigDecimal bằng `setParseBigDecimal(true)`. Ví dụ cho locale Đức, nơi dấu phẩy là decimal separator:

```java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.ParsePosition;
import java.util.Locale;

String input = "1.234,50";

DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.GERMANY);
DecimalFormat format = new DecimalFormat("#,##0.###", symbols);
format.setParseBigDecimal(true);

ParsePosition position = new ParsePosition(0);
Object parsed = format.parse(input, position);

if (!(parsed instanceof BigDecimal)
        || position.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid decimal input");
}

BigDecimal amount = (BigDecimal) parsed;
System.out.println(amount); // 1234.50
```

`ParsePosition` giúp xác nhận parser đã tiêu thụ toàn bộ chuỗi. Một số parser có thể parse được tiền tố hợp lệ và để lại phần ký tự dư; kiểm tra vị trí giúp tránh chấp nhận input không hoàn chỉnh.

Kiểm tra tiêu thụ hết chuỗi không đồng nghĩa mọi dấu phân nhóm đã đặt đúng vị trí. `DecimalFormat` có thể parse grouping khá linh hoạt; nếu định dạng nhập yêu cầu grouping nghiêm ngặt, hãy validate cấu trúc chuỗi theo locale trước khi parse hoặc yêu cầu một định dạng canonical không có grouping.

Trong ứng dụng đa luồng, không chia sẻ một DecimalFormat mutable giữa các thread nếu không có đồng bộ. Tạo instance theo request/thread hoặc bảo vệ việc sử dụng theo hợp đồng phù hợp.

## 15. Precision và scale không giống nhau

Hai khái niệm này trả lời hai câu hỏi khác nhau:

- `precision()` là số chữ số trong unscaled value.
- `scale()` là số chữ số nằm bên phải dấu thập phân trong biểu diễn giá trị; scale có thể âm.

```java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
```

Với `123.4500`, unscaled value là 1234500, precision là 7 và scale là 4.

Không dùng precision như số chữ số sau dấu thập phân. Nếu nghiệp vụ yêu cầu tối đa hai chữ số thập phân, kiểm tra scale hoặc chuẩn hóa bằng setScale theo chính sách rounding cụ thể.

## 16. equals() và compareTo() có semantics khác nhau

`BigDecimal.equals()` so sánh cả trị số lẫn scale. `compareTo()` so sánh giá trị số và xem hai giá trị có cùng trị số là bằng nhau dù scale khác nhau.

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
```

Điều này ảnh hưởng tới collection:

- `HashMap` và `HashSet` dùng equals/hashCode nên phân biệt 1.0 và 1.00.
- `TreeSet` hoặc `TreeMap` dùng thứ tự compareTo mặc định có thể xem hai giá trị này là cùng một khóa.
- Nếu nghiệp vụ coi scale không quan trọng, dùng compareTo bằng 0 để so sánh trị số.
- Nếu scale mang ý nghĩa, giữ equality theo biểu diễn.

Hãy chọn semantics rõ ràng cho key và điều kiện so sánh.

## 17. stripTrailingZeros() có thể thay đổi scale

`stripTrailingZeros()` trả về BigDecimal mới đã loại bỏ các số 0 thập phân cuối khi có thể:

```java
BigDecimal amount = new BigDecimal("12.5000");
BigDecimal normalized = amount.stripTrailingZeros();

System.out.println(amount);     // 12.5000
System.out.println(normalized);  // 12.5
System.out.println(normalized.scale()); // 1
```

Với một số giá trị nguyên, stripTrailingZeros có thể tạo scale âm:

```java
BigDecimal value = new BigDecimal("1000");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(stripped);                  // 1E+3
System.out.println(stripped.scale());          // -3
System.out.println(stripped.toPlainString());  // 1000
```

Đây là hành vi hợp lệ. Nếu cần hiển thị cố định hai chữ số thập phân, dùng setScale(2, roundingMode) thay vì giả định stripTrailingZeros giữ format.

## 18. valueOf(double) và scale

Vì `BigDecimal.valueOf(double)` tạo đối tượng từ biểu diễn chuỗi chuẩn của double, scale phản ánh chuỗi đó:

```java
BigDecimal a = BigDecimal.valueOf(1.0);
BigDecimal b = BigDecimal.valueOf(1.25);

System.out.println(a);         // 1.0
System.out.println(a.scale()); // 1
System.out.println(b);         // 1.25
System.out.println(b.scale()); // 2
```

Nếu đầu vào là double, không thể suy ra số chữ số thập phân người dùng ban đầu đã nhập. Ví dụ literal 1.00 và 1.0 đều trở thành cùng một giá trị double; thông tin người dùng gõ hai hay một số 0 cuối đã mất trước khi gọi valueOf.

Nếu scale là dữ liệu nghiệp vụ, hãy giữ chuỗi gốc hoặc truyền unscaled value cùng scale thay vì chuyển qua double.

## 19. BigDecimal là immutable

Các phép toán BigDecimal không sửa đối tượng hiện tại. Chúng trả về một BigDecimal mới:

```java
BigDecimal amount = new BigDecimal("10.00");

amount.add(new BigDecimal("2.50"));
System.out.println(amount); // 10.00

amount = amount.add(new BigDecimal("2.50"));
System.out.println(amount); // 12.50
```

Quên gán kết quả là lỗi thường gặp. Các method như add, subtract, multiply, divide, setScale và stripTrailingZeros không mutate đối tượng gốc.

Tính bất biến giúp chia sẻ giá trị BigDecimal an toàn hơn giữa các thành phần, miễn là không có mutable wrapper khác bị thay đổi.

## 20. Làm tròn khi thay đổi scale

Nếu cần chuẩn hóa số chữ số thập phân, dùng `setScale(int, RoundingMode)` và chọn rounding mode theo quy tắc nghiệp vụ:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("12.345");

BigDecimal halfUp = amount.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = amount.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(halfUp);   // 12.35
System.out.println(halfEven); // 12.34
```

`HALF_UP` làm tròn nửa lên theo hướng xa zero; `HALF_EVEN` chọn chữ số cuối chẵn ở trường hợp đúng giữa hai giá trị. Không chọn rounding mode theo thói quen; hãy dựa trên hợp đồng tài chính, kế toán hoặc nghiệp vụ.

Không làm tròn ngay lúc parse nếu dữ liệu nguồn cần được giữ nguyên. Hãy phân biệt bước nhận dữ liệu, bước tính toán và bước làm tròn theo quy tắc đầu ra.

## 21. Chia BigDecimal và kết quả thập phân vô hạn

Phép cộng, trừ và nhân BigDecimal có thể giữ kết quả chính xác theo biểu diễn decimal. Phép chia có thể tạo kết quả thập phân vô hạn tuần hoàn, ví dụ 1 chia 3.

Nếu gọi divide không có scale hoặc MathContext phù hợp, BigDecimal ném ArithmeticException khi kết quả không thể biểu diễn chính xác hữu hạn:

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// one.divide(three); // ArithmeticException: non-terminating decimal expansion

BigDecimal rounded = one.divide(
        three,
        2,
        RoundingMode.HALF_UP);

System.out.println(rounded); // 0.33
```

Cũng có thể dùng `MathContext` để giới hạn precision của kết quả:

```java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext context =
        new MathContext(8, RoundingMode.HALF_EVEN);

BigDecimal result = one.divide(three, context);
System.out.println(result); // 0.33333333
```

Chọn scale và rounding mode theo đơn vị kết quả. Với tiền tệ, việc làm tròn có thể diễn ra theo từng dòng, tổng hóa đơn hoặc thời điểm ghi sổ; các lựa chọn đó có thể cho kết quả khác nhau.

## 22. Kiểm tra double trước khi gọi valueOf

`BigDecimal.valueOf(double)` không nhận NaN hoặc infinity; những giá trị này không có biểu diễn BigDecimal hữu hạn và sẽ gây `NumberFormatException`.

```java
double input = readMeasurement();

if (Double.isNaN(input) || Double.isInfinite(input)) {
    throw new IllegalArgumentException("Value must be finite");
}

BigDecimal decimal = BigDecimal.valueOf(input);
```

Trong thiết kế cần decimal chính xác, tốt hơn hết giữ dữ liệu ở dạng String hoặc BigDecimal từ nguồn. Chỉ dùng double nếu nguồn hoặc API upstream thực sự cung cấp double và chấp nhận semantics chuyển đổi của nó.

Đừng dùng valueOf(double) như cách khắc phục sai số đã xuất hiện trong phép tính double trước đó.

## 23. Không dùng locale hoặc format hiển thị làm dữ liệu tính toán

Chuỗi hiển thị như `"1.234,50"` là format theo locale, không phải cú pháp chuẩn của BigDecimal(String). Tách riêng hai trách nhiệm:

- Parse input theo locale thành BigDecimal.
- Tính toán bằng BigDecimal.
- Format kết quả theo locale ở tầng hiển thị.

Không lưu chuỗi đã format rồi parse lại bằng constructor BigDecimal(String). Dấu phân nhóm, dấu thập phân và khoảng trắng có thể khác giữa locale.

Khi cần output, dùng NumberFormat/DecimalFormat phù hợp locale; khi cần dữ liệu trao đổi ổn định, quy định một decimal format canonical rõ ràng, thường dùng dấu chấm và không có grouping separator.

## 24. Lựa chọn cách tạo trong các tình huống thực tế

| Nguồn dữ liệu | Cách khuyến nghị | Lý do |
|---|---|---|
| JSON decimal token được parser giữ dưới dạng text/BigDecimal | Tạo từ String hoặc cấu hình parser trả BigDecimal | Giữ decimal intent |
| Giá nhập từ form | Parse locale thành BigDecimal hoặc chuẩn hóa chuỗi rồi dùng constructor String | Kiểm soát dấu thập phân |
| Giá trị trong file CSV chuẩn dùng dấu chấm | `new BigDecimal(field)` sau validation | Không qua double |
| Số tiền lưu bằng cents dạng long | `BigDecimal.valueOf(cents, 2)` nếu scale 2 đúng theo schema | Chính xác và thể hiện scale |
| Số nguyên từ database | `BigDecimal.valueOf(long)` hoặc lấy BigDecimal trực tiếp từ JDBC | Tránh double |
| API trả double | `BigDecimal.valueOf(value)` nếu chấp nhận decimal representation của double | Dùng canonical decimal form |
| Kết quả tính toán double | Xem lại phép tính nguồn; không kỳ vọng valueOf sửa sai số | Thông tin decimal intent có thể đã mất |
| Cần chính xác biểu diễn nhị phân double | `new BigDecimal(double)` chỉ khi đây thật sự là mục tiêu | Giữ chính xác giá trị binary floating-point |

Với JDBC hoặc parser JSON, ưu tiên lấy kiểu BigDecimal trực tiếp nếu API cung cấp, thay vì chuyển qua double.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| `new BigDecimal(0.1)` | Nhận decimal expansion của binary double | Dùng `new BigDecimal("0.1")` |
| Nghĩ `valueOf(0.1 + 0.2)` trả 0.3 | Sai số đã có trong double vẫn còn | Tạo BigDecimal từ chuỗi trước khi tính |
| Chuyển decimal String sang double rồi valueOf | Mất ý định decimal ban đầu | Parse String trực tiếp |
| Dùng `new BigDecimal("1,25")` | NumberFormatException | Parse theo locale bằng DecimalFormat |
| Quên kiểm tra phần dư sau parse locale | Chấp nhận chuỗi có ký tự rác ở cuối | Kiểm tra ParsePosition tiêu thụ toàn bộ input |
| Dùng double để lưu tiền | Sai số tích lũy và làm tròn khó kiểm soát | Dùng BigDecimal hoặc số nguyên đơn vị nhỏ nhất |
| Nhầm precision với scale | Kiểm tra sai số chữ số thập phân | Dùng scale cho số chữ số sau dấu thập phân |
| Dùng equals để so sánh trị số | 1.0 khác 1.00 theo equals | Dùng compareTo(...) == 0 khi scale không quan trọng |
| Gọi stripTrailingZeros rồi mong giữ scale | Có thể nhận scale âm | Dùng setScale với quy tắc cụ thể |
| Gọi add mà không giữ kết quả | Giá trị ban đầu không đổi | Gán kết quả trả về |
| Chia không kết thúc mà không rounding | ArithmeticException | Chọn scale hoặc MathContext |
| Làm tròn ngay khi parse | Mất thông tin nguồn | Chỉ làm tròn tại bước nghiệp vụ quy định |
| Dùng valueOf để sửa kết quả double | Không phục hồi decimal intent | Tránh double từ đầu |
| Đưa NaN/infinity vào valueOf(double) | NumberFormatException | Kiểm tra finite hoặc giữ BigDecimal từ nguồn |

## 26. Bài thực hành

**Bối cảnh:** Xây module tính giá đơn hàng. Giá và thuế được nhập từ form hoặc file; một hệ thống cũ có thể cung cấp giá dưới dạng double; dữ liệu phải được tính toán và hiển thị có quy tắc.

### Bài A — So sánh cách tạo

1. Tạo BigDecimal từ `"0.1"`.
2. Tạo BigDecimal từ `0.1` bằng constructor double.
3. Tạo BigDecimal bằng `BigDecimal.valueOf(0.1)`.
4. In giá trị, scale và precision của từng đối tượng.
5. Giải thích vì sao constructor String phù hợp với decimal text.

### Bài B — Phát hiện sai số đã có trong double

1. Tính `0.1 + 0.2` bằng double.
2. Chuyển kết quả bằng BigDecimal.valueOf.
3. Cộng hai BigDecimal tạo từ chuỗi.
4. So sánh kết quả.
5. Giải thích vì sao valueOf không khôi phục được dữ liệu đã mất.

### Bài C — Dữ liệu tiền theo unscaled value

1. Lưu 12345 cents trong long.
2. Tạo BigDecimal bằng valueOf(long, 2).
3. Tính thuế và tổng tiền.
4. Quy định scale và rounding mode cho kết quả.
5. Kiểm tra output với giá trị có số 0 cuối.

### Bài D — Parse theo locale

1. Parse `"1.234,50"` theo Locale.GERMANY.
2. Bật `setParseBigDecimal(true)`.
3. Dùng ParsePosition để xác nhận đã tiêu thụ toàn bộ chuỗi.
4. Thử input có ký tự dư và grouping sai.
5. Tách bước parse locale khỏi bước tính toán.

### Bài E — Equality và scale

1. Tạo `1.0` và `1.00`.
2. So sánh bằng equals và compareTo.
3. Đưa cả hai vào HashSet và TreeSet.
4. Thử stripTrailingZeros.
5. Giải thích scale ảnh hưởng tới equality/hash collection như thế nào.

**Tiêu chí hoàn thành:** chọn đúng constructor theo loại nguồn, giải thích được sai số binary double, dùng valueOf đúng ngữ nghĩa, giữ scale theo nghiệp vụ, parse locale có kiểm tra và làm tròn có chủ đích.

## 27. Ghi nhớ trọng tâm

- Dữ liệu decimal dạng String nên tạo bằng `new BigDecimal(String)` để giữ đúng giá trị ghi trong chuỗi.
- `new BigDecimal(double)` giữ chính xác giá trị nhị phân double và có thể tạo decimal expansion dài.
- `BigDecimal.valueOf(double)` dùng biểu diễn chuỗi chuẩn của double; nó không khôi phục ý định decimal đã mất trong phép tính double.
- `BigDecimal.valueOf(long)` tạo số nguyên chính xác; `valueOf(unscaled, scale)` tạo giá trị từ số nguyên chưa scale và scale.
- Scale là thành phần của biểu diễn BigDecimal; 1.0 và 1.00 có cùng trị số nhưng scale khác nhau.
- Precision là số chữ số của unscaled value, không phải số chữ số sau dấu thập phân.
- equals so sánh cả scale; compareTo so sánh trị số.
- BigDecimal immutable; phải giữ giá trị trả về từ add, multiply, setScale và các phép toán khác.
- Constructor String không dùng locale; input địa phương cần parse bằng NumberFormat/DecimalFormat cấu hình phù hợp.
- Không làm tròn khi parse; chọn scale và RoundingMode tại bước nghiệp vụ.
- Phép chia không kết thúc cần scale hoặc MathContext có rounding mode.
- Kiểm tra NaN/infinity trước khi gọi valueOf(double).
- Với tiền và dữ liệu decimal chính xác, giữ BigDecimal hoặc String xuyên suốt pipeline, tránh chuyển qua double.

### Tài liệu tham khảo chuẩn

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE API — BigDecimal.valueOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html#valueOf(double))
- [Java SE API — Double.toString](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#toString(double))
- [Java SE API — DecimalFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormat.html)
- [Java SE API — ParsePosition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/ParsePosition.html)
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
