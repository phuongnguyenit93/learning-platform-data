# setScale so với round

## 1. Hai cách làm tròn phục vụ hai mục tiêu khác nhau

`BigDecimal` cung cấp cả `setScale()` và `round(MathContext)`. Cả hai đều có thể làm tròn, nhưng chúng trả lời hai câu hỏi khác nhau:

- `setScale(newScale, roundingMode)` kiểm soát số chữ số nằm bên phải dấu thập phân.
- `round(mathContext)` kiểm soát số chữ số có nghĩa (significant digits) của kết quả.

Hãy bắt đầu từ yêu cầu nghiệp vụ:

- "Lưu hoặc hiển thị đúng hai chữ số sau dấu thập phân" → dùng `setScale(2, mode)`.
- "Giữ tối đa bốn chữ số có nghĩa trong kết quả tính toán" → dùng `round(new MathContext(4, mode))`.
- "Chia tiền theo hai chữ số thập phân" → dùng overload `divide(divisor, scale, mode)`.
- "Không được làm tròn âm thầm" → dùng `RoundingMode.UNNECESSARY` để yêu cầu phép chuyển đổi phải chính xác.

Bài thuộc chương **Số thập phân** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng được đưa vào từ Java 5 và vẫn có giá trị trong Java hiện đại. `BigDecimal`, `RoundingMode` và `MathContext` là API chuẩn; ví dụ trong bài dùng cú pháp tương thích Java 5, tập trung vào cách chọn đúng phép làm tròn trong tính toán tài chính, đo lường và xử lý dữ liệu.

## 2. Nhắc lại mô hình scale và precision

Một `BigDecimal` có thể được mô tả bằng `unscaledValue` và `scale`:

```text
value = unscaledValue × 10^(-scale)
```

- `scale` cho biết số chữ số nằm bên phải dấu thập phân trong biểu diễn hiện tại; scale có thể âm.
- `precision` là số chữ số trong unscaled value, tức số chữ số có nghĩa của biểu diễn.

Ví dụ:

```java
BigDecimal value = new BigDecimal("123.4500");

System.out.println(value.scale());     // 4
System.out.println(value.precision()); // 7
```

Giá trị có bốn chữ số sau dấu thập phân và bảy chữ số trong unscaled value `1234500`.

Đây là nền tảng để hiểu hai API:

- `setScale` thay đổi scale theo một giá trị đích. Precision có thể tăng hoặc giảm theo biểu diễn mới.
- `round(MathContext)` giới hạn precision theo số chữ số có nghĩa. Scale của kết quả được tính theo vị trí dấu thập phân cần thiết và có thể âm.

## 3. setScale: làm tròn theo số chữ số thập phân

### 3.1. Cú pháp

Hai overload thường dùng:

```java
BigDecimal result = value.setScale(newScale);
BigDecimal rounded = value.setScale(newScale, roundingMode);
```

`newScale` là số chữ số bên phải dấu thập phân mà kết quả phải có.

Ví dụ:

```java
BigDecimal price = new BigDecimal("19.9876");

BigDecimal cents = price.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(cents);        // 19.99
System.out.println(cents.scale()); // 2
```

Kết quả luôn có scale 2, kể cả khi phần thập phân sau làm tròn kết thúc bằng zero.

### 3.2. Tăng scale

Khi tăng scale, BigDecimal thêm các số 0 cần thiết vào unscaled value để giữ nguyên giá trị số học. Không cần rounding mode vì không mất thông tin:

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal result = value.setScale(4);

System.out.println(result);        // 12.3000
System.out.println(result.scale()); // 4
```

Giá trị vẫn là 12.3. Biểu diễn mới có bốn chữ số sau dấu thập phân.

### 3.3. Giảm scale khi phần bị bỏ chỉ gồm zero

Nếu chỉ bỏ các chữ số zero, overload không có rounding mode vẫn thành công:

```java
BigDecimal value = new BigDecimal("12.3400");
BigDecimal result = value.setScale(2);

System.out.println(result); // 12.34
```

Không có thay đổi giá trị số học. Các số zero cuối chỉ bị bỏ khỏi biểu diễn.

### 3.4. Giảm scale khi phải bỏ chữ số khác zero

Nếu việc giảm scale làm mất thông tin số học và không chỉ định rounding mode, `setScale(int)` ném `ArithmeticException`:

```java
BigDecimal value = new BigDecimal("12.345");

BigDecimal exact = value.setScale(2); // ArithmeticException
```

Khi cần làm tròn, phải chọn mode tường minh:

```java
BigDecimal rounded = value.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(rounded); // 12.35
```

Cách này làm rõ rằng ứng dụng chủ động chấp nhận làm tròn đến hai chữ số thập phân.

## 4. round(MathContext): làm tròn theo chữ số có nghĩa

### 4.1. Cú pháp

`round` nhận một `MathContext`:

```java
MathContext context = new MathContext(
        precision,
        roundingMode
);

BigDecimal result = value.round(context);
```

Tham số `precision` của MathContext là số chữ số có nghĩa tối đa. Nó không phải số chữ số sau dấu thập phân.

Ví dụ:

```java
BigDecimal value = new BigDecimal("12345.6789");

BigDecimal result = value.round(
        new MathContext(4, RoundingMode.HALF_UP)
);

System.out.println(result);             // 1.235E+4
System.out.println(result.precision()); // 4
System.out.println(result.scale());     // -1
```

Kết quả có bốn chữ số có nghĩa: 1, 2, 3 và 5. Scale là -1 vì kết quả tương đương 12350.

### 4.2. Precision không cố định vị trí dấu thập phân

Với số lớn, giữ ba chữ số có nghĩa có thể làm scale âm:

```java
BigDecimal large = new BigDecimal("987654.321");

BigDecimal rounded = large.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(rounded);                 // 9.88E+5
System.out.println(rounded.toPlainString()); // 988000
System.out.println(rounded.precision());     // 3
System.out.println(rounded.scale());         // -3
```

Với số nhỏ, cùng precision có thể cho scale dương:

```java
BigDecimal small = new BigDecimal("0.000987654");

BigDecimal rounded = small.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(rounded);             // 0.000988
System.out.println(rounded.precision()); // 3
System.out.println(rounded.scale());     // 6
```

Vị trí dấu thập phân thay đổi theo độ lớn của số; số chữ số có nghĩa được giữ mới là điều MathContext kiểm soát.

## 5. So sánh trực tiếp trên cùng một giá trị

Xét giá trị `1234.5678`:

```java
BigDecimal value = new BigDecimal("1234.5678");

BigDecimal byScale = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(2, RoundingMode.HALF_UP)
);

System.out.println(byScale);      // 1234.57
System.out.println(byPrecision);  // 1.2E+3
```

Hai kết quả khác nhau vì yêu cầu khác nhau:

| Phép gọi | Quy tắc | Kết quả |
| --- | --- | --- |
| `setScale(2, HALF_UP)` | Giữ hai chữ số sau dấu thập phân | `1234.57` |
| `round(MathContext(2, HALF_UP))` | Giữ hai chữ số có nghĩa | `1.2E+3` |

Với số nhỏ `0.0012345678`, khác biệt càng rõ:

```java
BigDecimal value = new BigDecimal("0.0012345678");

BigDecimal byScale = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(2, RoundingMode.HALF_UP)
);

System.out.println(byScale.toPlainString());     // 0.00
System.out.println(byPrecision.toPlainString()); // 0.0012
```

`setScale(2)` làm tròn đến hàng phần trăm, nên giá trị rất nhỏ trở thành 0.00. `round(precision=2)` giữ hai chữ số có nghĩa, nên kết quả vẫn giữ được độ lớn của số.

## 6. RoundingMode áp dụng cho cả hai API

`RoundingMode` quy định cách xử lý chữ số bị loại. Các mode dùng được cho `setScale` và `MathContext`.

| Mode | Quy tắc |
| --- | --- |
| `UP` | Làm tròn ra xa zero nếu có phần bị bỏ |
| `DOWN` | Bỏ phần dư, tiến về zero |
| `CEILING` | Làm tròn về phía dương vô cùng |
| `FLOOR` | Làm tròn về phía âm vô cùng |
| `HALF_UP` | Gần nhất; tie thì ra xa zero |
| `HALF_DOWN` | Gần nhất; tie thì về zero |
| `HALF_EVEN` | Gần nhất; tie thì chọn chữ số cuối được giữ là chẵn |
| `UNNECESSARY` | Không cho phép làm tròn; nếu cần làm tròn thì ném ArithmeticException |

### 6.1. Các mode không phải đều là "làm tròn lên" hoặc "làm tròn xuống"

Với số dương 2.5 và scale 0:

```java
BigDecimal value = new BigDecimal("2.5");

System.out.println(value.setScale(0, RoundingMode.UP));         // 3
System.out.println(value.setScale(0, RoundingMode.DOWN));       // 2
System.out.println(value.setScale(0, RoundingMode.CEILING));    // 3
System.out.println(value.setScale(0, RoundingMode.FLOOR));      // 2
System.out.println(value.setScale(0, RoundingMode.HALF_UP));    // 3
System.out.println(value.setScale(0, RoundingMode.HALF_DOWN));  // 2
System.out.println(value.setScale(0, RoundingMode.HALF_EVEN));  // 2
```

`UP` có nghĩa ra xa zero, không phải luôn hướng lên trên trục số. Với số âm, UP đi về phía âm hơn.

### 6.2. Cẩn thận với số âm

`CEILING` và `FLOOR` được định nghĩa theo hướng trên/dưới trục số, trong khi `UP` và `DOWN` được định nghĩa theo khoảng cách đến zero.

```java
BigDecimal value = new BigDecimal("-2.5");

System.out.println(value.setScale(0, RoundingMode.UP));        // -3
System.out.println(value.setScale(0, RoundingMode.DOWN));      // -2
System.out.println(value.setScale(0, RoundingMode.CEILING));   // -2
System.out.println(value.setScale(0, RoundingMode.FLOOR));     // -3
System.out.println(value.setScale(0, RoundingMode.HALF_UP));   // -3
System.out.println(value.setScale(0, RoundingMode.HALF_DOWN)); // -2
System.out.println(value.setScale(0, RoundingMode.HALF_EVEN)); // -2
```

Không chọn mode dựa trên một ví dụ số dương. Kiểm tra cả số âm, đặc biệt khi tính số dư, điều chỉnh, hoàn tiền và chênh lệch.

### 6.3. HALF_EVEN và trường hợp tie

`HALF_EVEN` chỉ ảnh hưởng khác biệt khi giá trị nằm đúng giữa hai kết quả có thể chọn. Nó chọn kết quả có chữ số cuối được giữ là chẵn:

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
```

Trong thực tế, sai số biểu diễn đầu vào có thể khiến một giá trị không còn đúng tie như dự kiến nếu đi qua double. Với BigDecimal, tạo từ chuỗi decimal để kiểm thử chính xác các trường hợp tie.

### 6.4. UNNECESSARY để phát hiện dữ liệu cần làm tròn

`UNNECESSARY` hữu ích khi hợp đồng yêu cầu dữ liệu phải vừa scale đích mà không thay đổi giá trị:

```java
BigDecimal valid = new BigDecimal("12.340");
BigDecimal normalized = valid.setScale(
        2,
        RoundingMode.UNNECESSARY
);

System.out.println(normalized); // 12.34

BigDecimal invalid = new BigDecimal("12.345");
invalid.setScale(2, RoundingMode.UNNECESSARY); // ArithmeticException
```

Mode này không chọn kết quả gần nhất. Nó xác nhận rằng không có chữ số khác zero nào bị loại.

## 7. setScale với scale âm

`setScale` không chỉ dùng cho số chữ số thập phân dương. Scale âm làm tròn theo hàng chục, hàng trăm, hàng nghìn...

Ví dụ làm tròn đến hàng trăm:

```java
BigDecimal value = new BigDecimal("12345");

BigDecimal nearestHundred = value.setScale(
        -2,
        RoundingMode.HALF_UP
);

System.out.println(nearestHundred);                 // 1.23E+4
System.out.println(nearestHundred.toPlainString()); // 12300
System.out.println(nearestHundred.scale());         // -2
```

Đây vẫn là thao tác cố định vị trí thập phân theo scale. `setScale(-2)` không có nghĩa giữ hai chữ số có nghĩa; nó yêu cầu kết quả theo bội số 100.

So sánh với MathContext:

```java
BigDecimal value = new BigDecimal("12345");

BigDecimal byScale = value.setScale(
        -2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(byScale.toPlainString());     // 12300
System.out.println(byPrecision.toPlainString()); // 12300
```

Trong ví dụ này hai kết quả số học trùng nhau, nhưng hợp đồng khác nhau: một bên yêu cầu scale -2, bên kia yêu cầu ba chữ số có nghĩa. Đừng suy ra hai API tương đương chỉ từ một kết quả cụ thể.

## 8. MathContext và các phép toán BigDecimal

`MathContext` không chỉ dùng với `round()`. Nhiều phép toán BigDecimal có overload nhận MathContext để làm tròn kết quả:

- `add(augend, mc)`.
- `subtract(subtrahend, mc)`.
- `multiply(multiplicand, mc)`.
- `divide(divisor, mc)`.
- `pow(n, mc)`.

Ví dụ:

```java
MathContext context = new MathContext(
        5,
        RoundingMode.HALF_EVEN
);

BigDecimal left = new BigDecimal("123.456");
BigDecimal right = new BigDecimal("7.89");

BigDecimal product = left.multiply(right, context);
BigDecimal sum = left.add(right, context);

System.out.println(product);
System.out.println(product.precision()); // không vượt quá 5
System.out.println(sum);
```

MathContext giới hạn precision của kết quả từng phép toán được gọi với context. Nếu chuỗi tính toán gồm nhiều bước, việc làm tròn ở từng bước có thể khác với việc giữ độ chính xác cao hơn rồi chỉ làm tròn ở cuối.

### 8.1. Quyết định điểm làm tròn trong chuỗi tính toán

Hai chiến lược thường gặp:

- Làm tròn sau mỗi phép toán theo quy định nghiệp vụ.
- Giữ độ chính xác trung gian và chỉ làm tròn tại ranh giới được quy định, ví dụ khi ghi số tiền phải thanh toán.

Không tự chọn một chiến lược cho mọi lĩnh vực. Thuế, lãi suất, tỷ giá và đo lường có thể quy định điểm làm tròn khác nhau. Hãy viết quy tắc đó thành hợp đồng và test.

### 8.2. Chia số và kết quả thập phân vô hạn

Phép chia không có MathContext hoặc scale có thể ném `ArithmeticException` nếu kết quả có khai triển thập phân vô hạn, ví dụ 1/3:

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal exact = one.divide(three); // ArithmeticException
```

Nếu nghiệp vụ cần hai chữ số thập phân:

```java
BigDecimal amount = one.divide(
        three,
        2,
        RoundingMode.HALF_UP
);

System.out.println(amount); // 0.33
```

Nếu cần sáu chữ số có nghĩa:

```java
BigDecimal ratio = one.divide(
        three,
        new MathContext(6, RoundingMode.HALF_UP)
);

System.out.println(ratio); // 0.333333
```

Hai overload phản ánh hai mục tiêu khác nhau: một scale cố định và một precision có nghĩa.

## 9. MathContext.UNLIMITED và precision bằng zero

`MathContext.UNLIMITED` có precision bằng zero, nghĩa là không áp dụng giới hạn precision và không làm tròn theo MathContext đó.

```java
BigDecimal value = new BigDecimal("123.456789");

BigDecimal result = value.round(MathContext.UNLIMITED);

System.out.println(result); // 123.456789
```

Khi precision bằng zero, rounding mode không tạo ra phép làm tròn hữu hạn. Tuy nhiên, điều đó không làm mọi phép toán trở nên luôn có kết quả thập phân hữu hạn: phép chia 1/3 vẫn không thể biểu diễn chính xác bằng BigDecimal hữu hạn và có thể ném ArithmeticException nếu không cung cấp scale hoặc MathContext có precision dương.

Dùng precision zero khi muốn yêu cầu phép toán không làm tròn theo giới hạn chữ số có nghĩa. Với phép chia, hãy quyết định rõ kết quả cần chính xác hoàn toàn hay cần một quy tắc làm tròn hữu hạn.

## 10. Hiển thị kết quả sau khi làm tròn

Không nhầm thao tác làm tròn với thao tác định dạng. `setScale` thay đổi scale của giá trị BigDecimal; `NumberFormat` hoặc phương thức chuyển thành chuỗi quyết định cách hiển thị.

```java
BigDecimal amount = new BigDecimal("1234.5");

BigDecimal fixedScale = amount.setScale(
        2,
        RoundingMode.UNNECESSARY
);

System.out.println(fixedScale.toPlainString()); // 1234.50
```

`toPlainString()` không dùng scientific notation. `toString()` có thể dùng scientific notation tùy biểu diễn. Nếu cần dấu phân nhóm hoặc ký hiệu tiền tệ theo locale, dùng API định dạng số ở tầng giao diện; không thay đổi giá trị nghiệp vụ chỉ để thêm dấu phân cách.

### 10.1. Không dùng format hiển thị làm nguồn tính toán

Một chuỗi như `1,234.50` phụ thuộc locale và mục tiêu hiển thị. Không parse lại chuỗi đã định dạng để tiếp tục tính toán nếu vẫn còn BigDecimal gốc.

Giữ BigDecimal trong tầng nghiệp vụ; chỉ định dạng khi trình bày hoặc xuất theo giao thức có quy tắc rõ ràng.

## 11. Ví dụ nghiệp vụ: tính tiền và tỷ lệ

Giả sử hệ thống cần tính thành tiền theo đơn giá và số lượng, sau đó làm tròn thuế đến hai chữ số thập phân. Tổng thanh toán cũng phải có scale 2.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class InvoiceRoundingDemo {

    public static void main(String[] args) {
        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal taxRate = new BigDecimal("0.075");

        BigDecimal subtotal = unitPrice.multiply(quantity);

        BigDecimal tax = subtotal.multiply(taxRate).setScale(
                2,
                RoundingMode.HALF_UP
        );

        BigDecimal total = subtotal.add(tax).setScale(
                2,
                RoundingMode.UNNECESSARY
        );

        System.out.println("subtotal=" + subtotal);
        System.out.println("tax=" + tax);
        System.out.println("total=" + total);
    }
}
```

Ở đây `setScale(2, HALF_UP)` làm tròn thuế đến hai chữ số thập phân theo chính sách ví dụ. `setScale(2, UNNECESSARY)` ở tổng yêu cầu kết quả đã có thể biểu diễn chính xác ở scale 2; nếu phải bỏ chữ số khác zero, chương trình sẽ báo lỗi thay vì tự làm tròn lần nữa.

Trong hệ thống thực tế, cần xác định thuế được làm tròn theo từng dòng hay trên tổng hóa đơn, cách xử lý chiết khấu, loại tiền và quy định pháp lý. Ví dụ chỉ minh họa kỹ thuật BigDecimal.

### 11.1. Ví dụ tỷ lệ với significant precision

Với một tỷ lệ khoa học hoặc hệ số trung gian, có thể cần giới hạn chữ số có nghĩa:

```java
BigDecimal numerator = new BigDecimal("1234567");
BigDecimal denominator = new BigDecimal("81");

MathContext context = new MathContext(
        6,
        RoundingMode.HALF_EVEN
);

BigDecimal ratio = numerator.divide(denominator, context);

System.out.println(ratio);
System.out.println("precision=" + ratio.precision());
```

Ở đây yêu cầu là tối đa sáu chữ số có nghĩa, không phải sáu chữ số sau dấu thập phân. Nếu đầu ra cần một scale cố định, áp dụng `setScale` theo quy tắc riêng ở bước trình bày hoặc lưu trữ.

## 12. Cách chọn API theo yêu cầu

| Yêu cầu | API phù hợp | Lý do |
| --- | --- | --- |
| Giữ đúng 2 chữ số sau dấu thập phân | `setScale(2, mode)` | Kiểm soát scale |
| Làm tròn đến hàng trăm | `setScale(-2, mode)` | Scale âm biểu diễn bội số 100 |
| Giữ 4 chữ số có nghĩa | `round(new MathContext(4, mode))` | Kiểm soát precision |
| Nhân hai số và giới hạn 8 chữ số có nghĩa | `multiply(other, mathContext)` | Làm tròn kết quả theo MathContext |
| Chia tiền đến cent | `divide(divisor, 2, mode)` | Scale đích rõ ràng |
| Chia tỷ lệ với 6 chữ số có nghĩa | `divide(divisor, mathContext)` | Precision đích rõ ràng |
| Bảo đảm không có chữ số khác zero bị loại | `RoundingMode.UNNECESSARY` | Báo lỗi nếu cần làm tròn |
| Chỉ thêm số 0 để đủ scale | `setScale(newScale)` | Không thay đổi giá trị số học |

## 13. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `round(MathContext(2))` để giữ hai chữ số thập phân | Chỉ còn hai chữ số có nghĩa | Dùng `setScale(2, mode)` |
| Dùng `setScale(2)` để giữ hai chữ số có nghĩa | Ép số chữ số sau dấu thập phân | Dùng MathContext |
| Gọi `setScale(int)` khi cần bỏ chữ số khác zero | Ném ArithmeticException | Truyền rounding mode rõ ràng |
| Nghĩ scale chỉ có thể dương | Bỏ sót làm tròn đến hàng chục/hàng trăm | Hiểu scale âm |
| Nghĩ `round` giữ scale ban đầu | Kết quả có thể có scale khác hoặc âm | Kiểm tra precision và scale sau phép toán |
| Chọn rounding mode chỉ theo số dương | Kết quả âm có thể trái mong đợi | Test cả số âm |
| Dùng `HALF_UP` mặc định cho mọi nghiệp vụ | Có thể sai quy định làm tròn | Chốt mode trong hợp đồng nghiệp vụ |
| Dùng `MathContext.UNLIMITED` cho 1/3 và mong kết quả hữu hạn | Phép chia exact không có biểu diễn hữu hạn | Chỉ định precision hoặc scale và mode |
| Làm tròn ở mọi bước mà không có quy định | Sai lệch tích lũy | Xác định điểm làm tròn |
| Dùng chuỗi đã format để tính tiếp | Phụ thuộc locale và mất dữ liệu | Giữ BigDecimal trong tầng nghiệp vụ |
| Dùng double để tạo dữ liệu decimal chính xác | Mang theo sai số nhị phân | Khởi tạo từ String hoặc nguồn decimal chính xác |
| Coi cùng kết quả số học nghĩa là hai API cùng hợp đồng | Code khó bảo trì khi yêu cầu thay đổi | Chọn API theo scale hay precision cần giữ |

## 14. Checklist trước khi làm tròn BigDecimal

Trước khi gọi `setScale` hoặc `round`, hãy xác định:

1. Yêu cầu là số chữ số sau dấu thập phân hay số chữ số có nghĩa?
2. Scale đích là bao nhiêu? Có thể âm không?
3. Precision đích trong MathContext là bao nhiêu?
4. Dữ liệu có thể là số âm không?
5. Quy tắc tie là HALF_UP, HALF_EVEN hay mode khác?
6. Có được phép làm tròn hay phải dùng UNNECESSARY?
7. Phép chia có thể tạo khai triển thập phân vô hạn không?
8. Làm tròn ở từng bước hay chỉ tại ranh giới nghiệp vụ?
9. Có cần giữ số zero ở cuối để thể hiện scale không?
10. Chuỗi hiển thị có đang bị dùng nhầm làm dữ liệu tính toán không?
11. Test có bao gồm số lớn, số nhỏ, zero, số âm và trường hợp tie không?
12. Kết quả có scale/precision phù hợp với schema lưu trữ không?

## 15. Bài tập tự kiểm tra

1. `setScale(2, mode)` kiểm soát điều gì?
2. `round(new MathContext(2, mode))` kiểm soát điều gì?
3. Vì sao hai API có thể cho kết quả khác nhau trên cùng một BigDecimal?
4. `setScale(2)` có thể ném ArithmeticException khi nào?
5. Tăng scale từ 1 lên 3 có nhất thiết làm thay đổi giá trị số học không?
6. Scale âm trong `setScale(-2, mode)` có ý nghĩa gì?
7. Precision trong MathContext có phải số chữ số sau dấu thập phân không?
8. Vì sao `round()` có thể trả kết quả có scale âm?
9. `HALF_UP` xử lý tie của số âm như thế nào?
10. `CEILING` và `UP` khác nhau ở điểm nào?
11. `UNNECESSARY` phù hợp với loại hợp đồng nào?
12. Vì sao `MathContext.UNLIMITED` không giải quyết được phép chia 1/3?
13. Khi chia tiền đến hai chữ số thập phân, overload nào thể hiện mục tiêu rõ?
14. Khi tính tỷ lệ cần sáu chữ số có nghĩa, API nào phù hợp?
15. Vì sao không nên format BigDecimal rồi parse lại để tính?
16. Khi nào nên làm tròn ở cuối chuỗi tính toán thay vì mỗi bước?

**Gợi ý đáp án:**

1. Số chữ số bên phải dấu thập phân.
2. Số chữ số có nghĩa tối đa.
3. Một bên giữ scale đích; bên kia giữ số chữ số có nghĩa.
4. Khi giảm scale phải bỏ chữ số khác zero mà không có rounding mode.
5. Không; thường chỉ thêm zero ở cuối biểu diễn.
6. Làm tròn đến hàng chục, hàng trăm hoặc bậc 10 tương ứng.
7. Không, đó là số chữ số có nghĩa.
8. Vì số chữ số có nghĩa được giữ có thể nằm bên trái dấu thập phân.
9. Tie được làm tròn ra xa zero.
10. CEILING hướng về dương vô cùng; UP hướng ra xa zero.
11. Khi dữ liệu phải biểu diễn chính xác ở scale đích và không được phép mất chữ số.
12. Vì 1/3 có khai triển thập phân vô hạn, không có BigDecimal hữu hạn chính xác.
13. `divide(divisor, 2, roundingMode)`.
14. `divide(divisor, new MathContext(6, mode))`.
15. Vì format có thể phụ thuộc locale và làm mất biểu diễn nghiệp vụ.
16. Khi hợp đồng nghiệp vụ yêu cầu giữ độ chính xác trung gian và chỉ làm tròn ở ranh giới cuối.

## 16. Tài liệu tham khảo

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): `setScale`, `round`, các overload arithmetic và mô hình precision/scale.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision có nghĩa, rounding mode và `UNLIMITED`.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): quy tắc làm tròn và trường hợp không cho phép làm tròn.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): định dạng số theo locale ở tầng hiển thị.

**Ghi nhớ:** `setScale` làm tròn theo vị trí dấu thập phân; `round(MathContext)` làm tròn theo số chữ số có nghĩa. Hai API có thể dùng cùng RoundingMode nhưng biểu diễn hai hợp đồng khác nhau. Với tiền và số lượng chữ số thập phân cố định, chọn scale; với tỷ lệ hoặc phép tính cần precision có nghĩa, chọn MathContext. Luôn quy định rounding mode, xử lý số âm, xác định điểm làm tròn và giữ BigDecimal làm dữ liệu tính toán cho đến tầng hiển thị.
