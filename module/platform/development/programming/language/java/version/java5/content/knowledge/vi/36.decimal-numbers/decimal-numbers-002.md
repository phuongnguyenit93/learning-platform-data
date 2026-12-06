# Phân biệt precision và scale của BigDecimal

## 1. Vì sao precision và scale dễ bị nhầm?

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý và được dùng phổ biến cho tiền tệ, giá, thuế, tỷ lệ và các phép tính cần quy tắc làm tròn rõ ràng. Hai thuộc tính quan trọng để hiểu cách biểu diễn của nó là:

- `precision()`: số chữ số trong phần số nguyên chưa scale (unscaled value).
- `scale()`: số chữ số nằm bên phải dấu thập phân theo biểu diễn hiện tại; giá trị này có thể âm.

Hai thuộc tính liên quan nhưng không thể thay thế cho nhau. Một số có thể có precision nhỏ và scale lớn, như `0.0012300`; cũng có thể có precision nhỏ và scale âm, như `1E+3`.

Bài thuộc chương **Số thập phân** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 vẫn còn được dùng trong Java hiện đại. Nội dung tập trung vào mô hình biểu diễn của `BigDecimal`, cách đọc `precision` và `scale`, ảnh hưởng của phép làm tròn, so sánh số và các lỗi thường gặp trong nghiệp vụ.

## 2. Mô hình biểu diễn của BigDecimal

Một `BigDecimal` được biểu diễn bởi hai thành phần:

- Một số nguyên không giới hạn độ dài gọi là `unscaledValue`.
- Một số nguyên `scale`.

Giá trị số được xác định theo công thức:

```text
value = unscaledValue × 10^(-scale)
```

Scale cho biết vị trí dấu thập phân so với unscaled value.

| Biểu diễn | unscaledValue | scale | Giá trị |
| --- | ---: | ---: | ---: |
| `123.45` | 12345 | 2 | 123.45 |
| `123.4500` | 1234500 | 4 | 123.4500 |
| `0.00123` | 123 | 5 | 0.00123 |
| `1E+3` | 1 | -3 | 1000 |
| `600.0` | 6000 | 1 | 600.0 |

Hai biểu diễn `123.45` và `123.4500` có cùng giá trị số, nhưng unscaled value và scale khác nhau. Đây là lý do một số phép so sánh của BigDecimal quan tâm đến cả biểu diễn, không chỉ giá trị toán học.

### 2.1. Scale dương, bằng zero và âm

- **Scale dương:** có số chữ số ở bên phải dấu thập phân. Ví dụ `12.340` có scale 3.
- **Scale bằng zero:** unscaled value là số nguyên theo biểu diễn hiện tại. Ví dụ `1234` có scale 0.
- **Scale âm:** unscaled value được nhân với lũy thừa dương của 10. Ví dụ `1E+3` có scale -3 và giá trị 1000.

Scale âm là biểu diễn hợp lệ, không phải dữ liệu lỗi. Nó có thể xuất hiện sau `stripTrailingZeros()` hoặc sau một phép làm tròn theo `MathContext`.

### 2.2. BigDecimal là immutable

`BigDecimal` là immutable. Các thao tác như `setScale()`, `round()` và `stripTrailingZeros()` trả về một đối tượng `BigDecimal` mới; chúng không sửa đối tượng ban đầu.

```java
BigDecimal original = new BigDecimal("12.3400");
BigDecimal normalized = original.stripTrailingZeros();

System.out.println(original);   // 12.3400
System.out.println(normalized); // 12.34
```

Nếu bỏ qua giá trị trả về, biến ban đầu vẫn giữ biểu diễn cũ. Luôn gán kết quả khi muốn dùng giá trị đã chuẩn hóa hoặc làm tròn.

## 3. Precision là gì?

`precision()` trả về số chữ số trong `unscaledValue`. Đây là số chữ số có nghĩa của biểu diễn hiện tại, không phải số chữ số sau dấu thập phân.

```java
BigDecimal a = new BigDecimal("123.45");
BigDecimal b = new BigDecimal("0.0012300");
BigDecimal c = new BigDecimal("1000000");
BigDecimal d = new BigDecimal("0.0000");

System.out.println(a.precision()); // 5
System.out.println(b.precision()); // 5
System.out.println(c.precision()); // 7
System.out.println(d.precision()); // 1
```

| Giá trị | unscaledValue | precision | Giải thích |
| --- | ---: | ---: | --- |
| `123.45` | 12345 | 5 | Có năm chữ số trong unscaled value |
| `0.0012300` | 12300 | 5 | Các số 0 ở đầu phần thập phân không nằm trong unscaled value; hai số 0 cuối vẫn được giữ |
| `1000000` | 1000000 | 7 | Bảy chữ số được giữ trong biểu diễn |
| `0.0000` | 0 | 1 | Precision của giá trị zero là 1 |

### 3.1. Precision không phải số chữ số sau dấu phẩy

Với `0.0012300`:

- Scale là 7 vì có bảy chữ số sau dấu thập phân.
- Precision là 5 vì unscaled value là 12300.

Vì vậy, không dùng `precision()` để lấy số chữ số thập phân cần hiển thị. Muốn biết số chữ số bên phải dấu thập phân theo biểu diễn hiện tại, dùng `scale()`.

### 3.2. Số zero ở đầu không làm tăng precision

Các số `0.00123` và `0.00000123` có precision bằng nhau, dù vị trí dấu thập phân khác nhau:

```java
BigDecimal a = new BigDecimal("0.00123");
BigDecimal b = new BigDecimal("0.00000123");

System.out.println(a.precision()); // 3
System.out.println(b.precision()); // 3

System.out.println(a.scale()); // 5
System.out.println(b.scale()); // 8
```

Cả hai unscaled value đều là 123. Scale thay đổi để biểu diễn vị trí dấu thập phân.

### 3.3. Số zero ở cuối có thể làm tăng precision

`1.23` và `1.2300` có cùng giá trị toán học nhưng precision khác nhau:

```java
BigDecimal a = new BigDecimal("1.23");
BigDecimal b = new BigDecimal("1.2300");

System.out.println(a.precision()); // 3
System.out.println(b.precision()); // 5

System.out.println(a.scale()); // 2
System.out.println(b.scale()); // 4
```

Các số 0 ở cuối là một phần của biểu diễn và làm tăng scale cũng như precision. Điều này hữu ích khi scale thể hiện độ chính xác được yêu cầu của dữ liệu đầu vào, chẳng hạn số tiền được nhập đến hai hay bốn chữ số thập phân.

## 4. Scale là gì?

`scale()` trả về số chữ số nằm bên phải dấu thập phân theo biểu diễn của BigDecimal. Scale có thể dương, zero hoặc âm.

```java
BigDecimal a = new BigDecimal("45.678");
BigDecimal b = new BigDecimal("45");
BigDecimal c = new BigDecimal("4.5E+3");

System.out.println(a.scale()); // 3
System.out.println(b.scale()); // 0
System.out.println(c.scale()); // -2
```

Với `4.5E+3`, unscaled value là 45 và scale là -2:

```text
45 × 10^(-(-2)) = 45 × 100 = 4500
```

### 4.1. Scale không luôn bằng số chữ số nhìn thấy trong chuỗi

Cách hiển thị phụ thuộc phương thức chuyển thành chuỗi. `toString()` có thể dùng scientific notation, trong khi `toPlainString()` không dùng ký pháp số mũ.

```java
BigDecimal value = new BigDecimal("1E+3");

System.out.println(value.toString());      // 1E+3
System.out.println(value.toPlainString()); // 1000
System.out.println(value.scale());         // -3
```

Không suy scale bằng cách đếm ký tự trong output của `toString()`. Hãy dùng `scale()` vì đó là thuộc tính biểu diễn mà BigDecimal công bố.

### 4.2. Scale của BigDecimal không phải precision của cột SQL

Cần phân biệt:

- `BigDecimal.precision()` là số chữ số thực tế trong unscaled value của một đối tượng.
- `BigDecimal.scale()` là scale hiện tại của đối tượng.
- Trong khai báo SQL `DECIMAL(p, s)`, `p` là precision tối đa mà cột cho phép và `s` là scale khai báo của cột.

Ví dụ cột `DECIMAL(12, 4)` có thể chứa giá trị `0.0012`. Đối tượng BigDecimal biểu diễn giá trị đó có precision 2 và scale 4, trong khi precision khai báo của cột vẫn là 12.

Không dùng `value.precision()` để suy ra precision khai báo của schema database. Cần đọc metadata schema nếu ứng dụng phải kiểm tra giới hạn của cột.

## 5. Đọc ba thuộc tính precision, scale và unscaledValue

Ba phương thức thường dùng:

| Phương thức | Kiểu trả về | Mục đích |
| --- | --- | --- |
| `precision()` | `int` | Số chữ số trong unscaled value |
| `scale()` | `int` | Số chữ số bên phải dấu thập phân; có thể âm |
| `unscaledValue()` | `BigInteger` | Số nguyên chưa scale |

```java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println("value=" + amount);
System.out.println("unscaled=" + amount.unscaledValue());
System.out.println("precision=" + amount.precision());
System.out.println("scale=" + amount.scale());
```

Kết quả:

```text
value=123.4500
unscaled=1234500
precision=7
scale=4
```

Có thể tự dựng lại giá trị từ hai thành phần:

```java
BigDecimal amount = new BigDecimal("123.4500");

BigDecimal rebuilt = new BigDecimal(
        amount.unscaledValue(),
        amount.scale()
);

System.out.println(amount.compareTo(rebuilt) == 0); // true
System.out.println(amount.equals(rebuilt));         // true
```

Constructor nhận `BigInteger` và scale tạo BigDecimal từ đúng biểu diễn đó. Ví dụ này hữu ích khi lưu hoặc truyền hai thành phần biểu diễn qua một định dạng trung gian.

## 6. setScale thay đổi scale như thế nào?

`setScale(int newScale)` tạo BigDecimal có scale được yêu cầu. Nếu tăng scale, giá trị có thể được biểu diễn chính xác bằng cách thêm số 0 ở cuối. Nếu giảm scale và phải bỏ chữ số khác zero, cần một quy tắc làm tròn.

### 6.1. Tăng scale

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal expanded = value.setScale(4);

System.out.println(expanded);             // 12.3000
System.out.println(expanded.scale());     // 4
System.out.println(expanded.precision()); // 6
```

Giá trị toán học không đổi. Unscaled value chuyển từ 123 thành 123000, vì vậy precision tăng từ 3 lên 6.

### 6.2. Giảm scale khi không mất thông tin

Nếu các chữ số bị bỏ đều là zero, có thể giảm scale mà không cần làm tròn:

```java
BigDecimal value = new BigDecimal("12.3400");
BigDecimal reduced = value.setScale(2);

System.out.println(reduced); // 12.34
```

Không có thông tin số học nào bị mất; hai số 0 cuối chỉ được loại khỏi biểu diễn.

### 6.3. Giảm scale khi cần làm tròn

Nếu việc giảm scale phải bỏ chữ số khác zero, overload không có rounding mode sẽ ném `ArithmeticException`:

```java
BigDecimal value = new BigDecimal("12.345");

BigDecimal rounded = value.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(rounded); // 12.35
```

Với nghiệp vụ tiền tệ, phải chọn rounding mode theo quy tắc nghiệp vụ hoặc quy định áp dụng. Không mặc định mọi trường hợp đều dùng `HALF_UP`.

### 6.4. Các rounding mode thường gặp

| RoundingMode | Quy tắc khái quát |
| --- | --- |
| `UP` | Làm tròn ra xa zero nếu có phần bị bỏ |
| `DOWN` | Cắt phần bị bỏ, tiến về zero |
| `CEILING` | Làm tròn về phía dương vô cùng |
| `FLOOR` | Làm tròn về phía âm vô cùng |
| `HALF_UP` | Gần nhất; trường hợp đúng giữa thì ra xa zero |
| `HALF_DOWN` | Gần nhất; trường hợp đúng giữa thì về zero |
| `HALF_EVEN` | Gần nhất; trường hợp đúng giữa chọn chữ số cuối chẵn |
| `UNNECESSARY` | Yêu cầu không được phát sinh làm tròn; nếu cần làm tròn thì ném ArithmeticException |

Ví dụ trường hợp tie:

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(b.setScale(0, RoundingMode.HALF_UP));   // 4

System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
```

`HALF_EVEN` còn gọi là banker's rounding trong một số ngữ cảnh. Không nên chọn rounding mode theo tên gọi; hãy căn cứ hợp đồng nghiệp vụ và kiểm thử cả số dương, số âm, trường hợp tie.

## 7. Precision trong MathContext khác scale

`MathContext` giới hạn precision của kết quả phép toán bằng số chữ số có nghĩa và một rounding mode. Nó không có nghĩa là giữ đúng số chữ số sau dấu thập phân.

```java
MathContext context = new MathContext(
        4,
        RoundingMode.HALF_UP
);

BigDecimal value = new BigDecimal("12345.6789");
BigDecimal result = value.round(context);

System.out.println(result);                 // 1.235E+4
System.out.println(result.precision());     // 4
System.out.println(result.scale());         // -1
System.out.println(result.toPlainString()); // 12350
```

Kết quả có bốn chữ số có nghĩa. Scale là -1 vì giá trị được biểu diễn theo bội số của 10.

### 7.1. MathContext và setScale phục vụ hai yêu cầu khác nhau

| API | Kiểm soát | Ví dụ mục tiêu |
| --- | --- | --- |
| `setScale(2, mode)` | Số chữ số bên phải dấu thập phân | Hiển thị/lưu tiền với hai chữ số thập phân |
| `new MathContext(5, mode)` | Số chữ số có nghĩa của kết quả | Giới hạn precision của phép tính |
| `round(context)` | Làm tròn một BigDecimal theo MathContext | Giữ tối đa số chữ số có nghĩa quy định |

Ví dụ hai yêu cầu khác nhau:

```java
BigDecimal value = new BigDecimal("1234.5678");

BigDecimal twoDecimals = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal fourSignificantDigits = value.round(
        new MathContext(4, RoundingMode.HALF_UP)
);

System.out.println(twoDecimals);           // 1234.57
System.out.println(fourSignificantDigits); // 1.235E+3
```

Kết quả thứ nhất có scale 2. Kết quả thứ hai có precision 4; scale của nó có thể khác 2.

### 7.2. Phép toán có MathContext

Các phép toán như `add`, `multiply` và `divide` có overload nhận `MathContext`. Khi truyền context, kết quả được làm tròn theo precision và rounding mode đã chỉ định.

Nếu không truyền context, nhiều phép toán BigDecimal thực hiện phép toán chính xác trong khả năng biểu diễn; riêng phép chia có kết quả thập phân vô hạn tuần hoàn có thể ném `ArithmeticException` nếu không chỉ định cách giới hạn hoặc làm tròn.

```java
BigDecimal numerator = new BigDecimal("1");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient = numerator.divide(
        denominator,
        new MathContext(6, RoundingMode.HALF_UP)
);

System.out.println(quotient); // 0.333333
System.out.println(quotient.precision()); // 6
```

Không dùng MathContext như một cách thay thế cho scale cố định nếu yêu cầu nghiệp vụ nói rõ số chữ số thập phân cần lưu hoặc thanh toán.

## 8. stripTrailingZeros có thể làm precision và scale thay đổi

`stripTrailingZeros()` trả về BigDecimal có các số 0 không cần thiết ở cuối unscaled value được loại bỏ. Giá trị toán học được giữ nguyên, nhưng precision và scale có thể thay đổi.

```java
BigDecimal value = new BigDecimal("123.4500");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(value);                  // 123.4500
System.out.println(value.precision());      // 7
System.out.println(value.scale());          // 4

System.out.println(stripped);               // 123.45
System.out.println(stripped.precision());   // 5
System.out.println(stripped.scale());       // 2
```

### 8.1. Scale có thể trở thành số âm

```java
BigDecimal value = new BigDecimal("600.0");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(stripped);                // 6E+2
System.out.println(stripped.unscaledValue()); // 6
System.out.println(stripped.precision());    // 1
System.out.println(stripped.scale());        // -2
System.out.println(stripped.toPlainString()); // 600
```

Các số zero ở cuối đã được loại bỏ khỏi unscaled value. Scale âm biểu diễn việc nhân unscaled value với 100.

Đây là hành vi hợp lệ. Nếu hệ thống cần scale cố định, ví dụ luôn hiển thị tiền với hai chữ số thập phân, hãy gọi `setScale(2, roundingMode)` tại ranh giới nghiệp vụ thay vì giả định `stripTrailingZeros()` giữ scale mong muốn.

### 8.2. Không chuẩn hóa trước khi hiểu yêu cầu nghiệp vụ

Scale đôi khi mang ý nghĩa nghiệp vụ:

- Số tiền nhập `10.00` có thể cần giữ hai chữ số để thể hiện quy ước tiền tệ.
- Tỷ lệ `0.1250` có thể cần giữ bốn chữ số theo hợp đồng dữ liệu.
- Một kết quả tính toán có thể cần scale cố định để tương thích với cột database.

Chuẩn hóa bằng `stripTrailingZeros()` có thể làm mất thông tin về cách biểu diễn ban đầu. Chỉ dùng khi mục tiêu thực sự là chuẩn hóa biểu diễn, không dùng tự động trên mọi giá trị.

## 9. equals và compareTo: cùng giá trị nhưng khác biểu diễn

Đây là khác biệt rất quan trọng của BigDecimal:

- `equals(Object)` trả true khi giá trị và scale bằng nhau theo biểu diễn.
- `compareTo(BigDecimal)` so sánh giá trị số học; các biểu diễn khác scale nhưng cùng giá trị được xem là bằng nhau.

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
```

`2.0` có scale 1, còn `2.00` có scale 2. Giá trị toán học giống nhau nhưng biểu diễn khác nhau.

### 9.1. Ảnh hưởng khi dùng làm key trong collection

Vì `equals` và `hashCode` tính đến scale, hai BigDecimal có cùng giá trị số nhưng scale khác nhau có thể là hai key khác nhau trong `HashMap` hoặc hai phần tử khác nhau trong `HashSet`.

`TreeSet` dùng thứ tự tự nhiên dựa trên `compareTo`; do đó hai giá trị so sánh bằng zero có thể được xem là cùng vị trí trong set.

Nếu nghiệp vụ cần xem các số có giá trị tương đương là cùng một key, hãy chuẩn hóa theo quy tắc rõ ràng hoặc dùng comparator phù hợp. Không tự động bỏ scale nếu scale là một phần của ý nghĩa dữ liệu.

### 9.2. Chọn phép so sánh theo câu hỏi nghiệp vụ

Khi mục tiêu là so sánh giá trị số học:

```java
if (a.compareTo(b) == 0) {
    System.out.println("same numeric value");
}
```

Khi mục tiêu là kiểm tra biểu diễn phải giống nhau, ví dụ cùng scale đã chuẩn hóa:

```java
if (a.equals(b)) {
    System.out.println("same value and scale");
}
```

Chọn phép so sánh theo câu hỏi nghiệp vụ. Không có một lựa chọn đúng cho mọi tình huống.

## 10. Tạo BigDecimal chính xác

Precision và scale chỉ có ý nghĩa nếu giá trị ban đầu được tạo đúng. Với số thập phân từ input, ưu tiên chuỗi:

```java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.075");
```

Không nên dùng constructor nhận `double` cho literal thập phân cần chính xác:

```java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal safe = new BigDecimal("0.1");
BigDecimal alsoSafe = BigDecimal.valueOf(0.1);

System.out.println(unsafe);
System.out.println(safe);
System.out.println(alsoSafe);
```

`new BigDecimal(0.1)` chuyển chính xác giá trị double nhị phân đã được lưu, nên thường tạo ra biểu diễn thập phân dài ngoài mong đợi. `new BigDecimal("0.1")` phân tích chính xác chuỗi decimal. `BigDecimal.valueOf(0.1)` dùng biểu diễn chuỗi chuẩn của double và thường phù hợp hơn constructor double trực tiếp nếu nguồn bắt buộc là double.

Nếu dữ liệu đến từ JSON, database hoặc form, hãy kiểm soát cách parser chuyển token thập phân thành BigDecimal để không đi qua double trước khi tạo đối tượng.

## 11. Ví dụ nghiệp vụ: tiền và scale quy định

Giả sử hệ thống tính tiền hàng và thuế. Quy tắc nghiệp vụ yêu cầu đơn giá và số tiền thanh toán có hai chữ số thập phân; tỷ lệ thuế được giữ theo precision phù hợp.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalPrecisionScaleDemo {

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
        System.out.println("tax precision=" + tax.precision());
        System.out.println("tax scale=" + tax.scale());
    }
}
```

Trong ví dụ, subtotal là phép nhân chính xác của các BigDecimal đầu vào. Thuế được làm tròn đến scale 2 theo chính sách đã chọn. Tổng được đặt scale 2 với `UNNECESSARY` để xác nhận rằng không cần thêm một lần làm tròn.

Đây chỉ là ví dụ kỹ thuật. Quy tắc tính thuế thực tế có thể yêu cầu làm tròn theo từng dòng, theo tổng hóa đơn, theo loại tiền hoặc theo luật áp dụng. Phải xác định rõ điểm làm tròn trong hợp đồng nghiệp vụ.

### 11.1. Precision và scale trong kiểm tra giới hạn

Giả sử một trường tiền chỉ cho phép tối đa 9 chữ số có nghĩa và tối đa 2 chữ số thập phân. Có thể kiểm tra:

```java
static BigDecimal validateMoney(BigDecimal value) {
    if (value == null) {
        throw new NullPointerException("value");
    }

    if (value.scale() > 2) {
        throw new IllegalArgumentException(
                "at most two fractional digits are allowed"
        );
    }

    if (value.precision() > 9) {
        throw new IllegalArgumentException(
                "too many significant digits"
        );
    }

    return value;
}
```

Điều kiện trên là một chính sách ví dụ, không phải quy tắc tiền tệ phổ quát. Scale âm có thể hợp lệ nếu hệ thống chấp nhận giá trị theo bội số của 10. Nếu yêu cầu là "không quá hai chữ số thập phân" theo giá trị, cần xác định có chấp nhận biểu diễn như `1E+3` hay không và chuẩn hóa phù hợp.

## 12. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi precision là số chữ số sau dấu thập phân | Đọc sai thuộc tính | Dùng `scale()` cho số chữ số bên phải dấu thập phân |
| Coi scale luôn không âm | Bỏ sót biểu diễn scientific notation | Chấp nhận scale âm theo hợp đồng BigDecimal |
| Nghĩ số 0 có precision bằng 0 | Kiểm tra giới hạn sai | Precision của zero là 1 |
| Bỏ qua số 0 ở cuối | Mất scale và precision biểu diễn ban đầu | Giữ scale nếu có ý nghĩa nghiệp vụ |
| Dùng `stripTrailingZeros()` mà mong scale giữ nguyên | Có thể nhận scale âm | Đặt scale đích rõ ràng sau chuẩn hóa nếu cần |
| Dùng `MathContext` để đặt số chữ số thập phân | Làm tròn sai mục tiêu | Dùng `setScale()` khi cần số lẻ cố định |
| Dùng `setScale()` để giới hạn chữ số có nghĩa | Không kiểm soát đúng precision | Dùng `MathContext` |
| Dùng `equals()` để so giá trị số học | `2.0` và `2.00` bị xem là khác | Dùng `compareTo() == 0` khi so số học |
| Dùng `compareTo()` khi cần kiểm tra biểu diễn | Bỏ qua khác biệt scale | Dùng `equals()` nếu scale là một phần hợp đồng |
| Dùng `new BigDecimal(double)` cho số decimal chính xác | Mang theo sai số biểu diễn nhị phân | Dùng String hoặc `BigDecimal.valueOf()` |
| Dùng `UNNECESSARY` khi dữ liệu có thể cần làm tròn | Nhận `ArithmeticException` | Chọn rounding mode theo quy tắc nghiệp vụ |
| Nghĩ `precision()` là precision khai báo của SQL column | Kiểm tra schema sai | Đọc metadata database riêng |

## 13. Checklist khi thiết kế trường BigDecimal

Trước khi lưu, tính hoặc so sánh BigDecimal, hãy xác định:

1. Nguồn số đến từ chuỗi decimal, database hay double?
2. Có cần giữ số 0 ở cuối vì ý nghĩa nghiệp vụ không?
3. Scale được phép là bao nhiêu? Có chấp nhận scale âm không?
4. Precision là giới hạn chữ số có nghĩa hay đang nhầm với precision khai báo của database?
5. Khi giảm scale, rounding mode nào được phép?
6. Khi phép chia không kết thúc, dùng scale và rounding mode hay MathContext?
7. So sánh cần giá trị số học hay cần cả biểu diễn/scale?
8. Có dùng BigDecimal làm key của HashMap/HashSet/TreeSet không?
9. Có gọi stripTrailingZeros() trước khi serialize hoặc persist không?
10. Database column có precision/scale khai báo nào?
11. Điểm làm tròn là từng dòng, tổng hóa đơn hay lúc hiển thị?
12. Test có bao gồm số âm, zero, số có nhiều số 0 cuối và trường hợp tie không?

## 14. Bài tập tự kiểm tra

1. BigDecimal được biểu diễn bởi hai thành phần nào?
2. Công thức liên hệ unscaled value, scale và giá trị số là gì?
3. `precision()` trả về điều gì?
4. `scale()` trả về điều gì?
5. Vì sao `0.0012300` có precision 5 và scale 7?
6. Vì sao precision của BigDecimal zero là 1?
7. Scale âm có nghĩa gì?
8. `stripTrailingZeros()` có thể làm scale âm trong trường hợp nào?
9. `setScale(2)` có thể ném exception khi nào?
10. `setScale()` khác `MathContext` như thế nào?
11. `HALF_UP` và `HALF_EVEN` khác nhau ở trường hợp tie ra sao?
12. Vì sao `new BigDecimal(0.1)` thường không cho kết quả mong đợi?
13. `equals()` khác `compareTo()` như thế nào?
14. Điều gì xảy ra khi dùng `2.0` và `2.00` làm key của HashMap?
15. Precision của một BigDecimal có phải precision tối đa khai báo trong SQL column không?
16. Vì sao phải xác định điểm làm tròn trong nghiệp vụ tiền tệ?

**Gợi ý đáp án:**

1. Unscaled value và scale.
2. `value = unscaledValue × 10^(-scale)`.
3. Số chữ số trong unscaled value.
4. Số chữ số bên phải dấu thập phân; có thể âm.
5. Unscaled value là 12300, có năm chữ số; scale là 7.
6. API định nghĩa precision của zero là 1.
7. Unscaled value được nhân với lũy thừa dương của 10.
8. Khi loại số 0 cuối làm biểu diễn gọn hơn, ví dụ `600.0` thành `6E+2`.
9. Khi giảm scale làm mất chữ số khác zero mà không chỉ định rounding mode.
10. setScale kiểm soát số chữ số thập phân; MathContext kiểm soát số chữ số có nghĩa.
11. HALF_UP làm tie ra xa zero; HALF_EVEN chọn chữ số cuối chẵn.
12. Vì constructor nhận giá trị double nhị phân chính xác, không phải decimal literal lý tưởng.
13. equals xét cả scale; compareTo so sánh giá trị số học.
14. Chúng có thể là hai key khác nhau vì equals/hashCode xét scale.
15. Không. Đó là precision của giá trị hiện tại; SQL column có precision khai báo riêng.
16. Vì làm tròn theo từng dòng hoặc trên tổng có thể tạo kết quả khác nhau.

## 15. Tài liệu tham khảo

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): mô hình unscaled value/scale, precision, scale, setScale, stripTrailingZeros, equals và compareTo.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision có nghĩa và rounding mode cho phép toán BigDecimal.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): các quy tắc làm tròn.
- [Java SE API — BigInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): kiểu số nguyên dùng làm unscaled value.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): định dạng số theo locale ở tầng hiển thị.

**Ghi nhớ:** BigDecimal biểu diễn giá trị bằng `unscaledValue × 10^(-scale)`. Precision đếm chữ số trong unscaled value; scale đếm chữ số bên phải dấu thập phân và có thể âm. Dùng `setScale` để kiểm soát số chữ số thập phân, `MathContext` để giới hạn chữ số có nghĩa, và `compareTo` khi so giá trị số học. Giữ scale khi nó mang ý nghĩa nghiệp vụ và luôn quy định rõ rounding mode cùng điểm làm tròn.
