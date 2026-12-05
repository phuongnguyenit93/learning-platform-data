# Cộng, trừ, nhân, chia với MathContext

## 1. Vì sao cần MathContext?

`BigDecimal` biểu diễn số thập phân với độ chính xác tùy ý và hỗ trợ các phép toán không dựa trên sai số nhị phân của `double`. Tuy nhiên, phép tính có thể tạo ra kết quả có nhiều chữ số hơn mức ứng dụng muốn giữ. Phép chia còn có thể tạo ra khai triển thập phân vô hạn, chẳng hạn 1 chia 3.

`MathContext` cho phép quy định **precision** (số chữ số có nghĩa) và **rounding mode** (quy tắc làm tròn) khi thực hiện các phép toán `add`, `subtract`, `multiply` và `divide`. Các API này được đưa vào Java 5 và vẫn là nền tảng chuẩn để kiểm soát độ chính xác của phép tính BigDecimal.

Precision của MathContext không phải số chữ số sau dấu thập phân. Nó giới hạn số chữ số có nghĩa của kết quả. Nếu yêu cầu nghiệp vụ là luôn giữ đúng hai chữ số sau dấu thập phân, cần dùng `setScale()` hoặc overload `divide()` nhận scale.

Sau bài học, bạn có thể:

- Tạo MathContext với precision và RoundingMode phù hợp.
- Dùng cùng một context cho phép cộng, trừ, nhân và chia.
- Phân biệt phép toán chính xác với phép toán được làm tròn theo context.
- Xử lý phép chia có khai triển thập phân vô hạn và phép chia cho zero.
- Phân biệt precision, scale và số chữ số hiển thị.
- Chọn cách làm tròn phù hợp với quy tắc nghiệp vụ.

## 2. MathContext gồm precision và rounding mode

`MathContext` là đối tượng bất biến, chứa hai thông tin:

- **precision**: số chữ số có nghĩa tối đa của kết quả.
- **roundingMode**: cách xử lý khi cần loại bỏ chữ số vượt quá precision.

Ví dụ tạo context có bốn chữ số có nghĩa và làm tròn half-up:

```java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
```

Với context này:

- `123.456` được làm tròn thành `123.5`.
- `0.0123456` được làm tròn thành `0.01235`.
- `98765` được làm tròn thành `9.877E+4` về mặt giá trị.

Các số zero ở đầu phần thập phân không phải chữ số có nghĩa. Precision đếm từ chữ số có nghĩa đầu tiên, không đếm số chữ số sau dấu chấm.

### 2.1. Precision bằng zero

`new MathContext(0, roundingMode)` biểu thị precision không giới hạn. Khi đó phép toán không làm tròn theo số chữ số có nghĩa:

```java
MathContext unlimited = MathContext.UNLIMITED;

BigDecimal result = new BigDecimal("1.25")
        .add(new BigDecimal("2.75"), unlimited);

System.out.println(result); // 4.00
```

Với precision không giới hạn, phép toán cần kết quả chính xác. Phép chia có khai triển thập phân không kết thúc như `1 / 3` sẽ không thể tạo kết quả hữu hạn chính xác và ném `ArithmeticException`.

## 3. Tạo BigDecimal từ dữ liệu thập phân

Trước khi tính toán, cần tạo BigDecimal từ nguồn dữ liệu phù hợp. Với số thập phân viết trong cấu hình, JSON hoặc dữ liệu nghiệp vụ, nên dùng chuỗi:

```java
BigDecimal price = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");
```

Không nên tạo số thập phân nghiệp vụ bằng constructor nhận double:

```java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal exactDecimal = new BigDecimal("0.1");
BigDecimal alsoSuitable = BigDecimal.valueOf(0.1);
```

`new BigDecimal(0.1)` chuyển chính giá trị nhị phân gần đúng đang lưu trong double thành số thập phân chính xác của giá trị nhị phân đó. Kết quả vì thế không phải đúng `0.1` thập phân. Dùng chuỗi hoặc `BigDecimal.valueOf(double)` khi đầu vào ban đầu là một giá trị double và muốn dùng biểu diễn thập phân chuẩn của nó.

## 4. Cộng với add()

`add()` có hai dạng thường dùng:

- `add(BigDecimal augend)`: cộng chính xác, không áp dụng MathContext.
- `add(BigDecimal augend, MathContext mc)`: cộng rồi làm tròn kết quả theo context.

Ví dụ:

```java
BigDecimal a = new BigDecimal("12.345");
BigDecimal b = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactSum = a.add(b);
BigDecimal roundedSum = a.add(b, mc);

System.out.println(exactSum);   // 19.134
System.out.println(roundedSum); // 19.13
```

Tổng chính xác là `19.134`. Context bốn chữ số có nghĩa giữ `1`, `9`, `1`, `3`; chữ số tiếp theo là `4`, nên kết quả là `19.13`.

### 4.1. Cộng nhiều số

Có thể áp dụng context ở mỗi bước:

```java
BigDecimal total = BigDecimal.ZERO;
MathContext mc = new MathContext(6, RoundingMode.HALF_EVEN);

total = total.add(new BigDecimal("12.35"), mc);
total = total.add(new BigDecimal("8.40"), mc);
total = total.add(new BigDecimal("0.25"), mc);
```

`BigDecimal` là immutable: mỗi phép toán trả về một đối tượng mới. Cần gán kết quả trở lại biến nếu muốn giữ giá trị mới.

Nếu yêu cầu nghiệp vụ muốn giữ toàn bộ độ chính xác của từng khoản và chỉ làm tròn tổng cuối cùng, hãy cộng chính xác bằng `add()` không có context rồi áp dụng quy tắc làm tròn tại ranh giới được quy định. Làm tròn sau từng bước có thể tạo kết quả khác với làm tròn một lần ở cuối.

## 5. Trừ với subtract()

`subtract()` có overload nhận MathContext tương tự add():

```java
BigDecimal balance = new BigDecimal("12.345");
BigDecimal expense = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactDifference = balance.subtract(expense);
BigDecimal roundedDifference = balance.subtract(expense, mc);

System.out.println(exactDifference);   // 5.556
System.out.println(roundedDifference); // 5.556
```

Trong ví dụ này kết quả chính xác đã có bốn chữ số có nghĩa, nên context không cần loại bỏ chữ số nào.

Kết quả âm cũng được làm tròn theo cùng precision và rounding mode:

```java
BigDecimal a = new BigDecimal("-12.345");
BigDecimal b = new BigDecimal("0.006");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

System.out.println(a.subtract(b, mc)); // -12.35
```

Khi chọn rounding mode cho giá trị âm, cần hiểu hướng làm tròn của từng mode. `HALF_UP` làm tròn ra xa zero khi phần bị loại bỏ đúng nửa hoặc lớn hơn; `CEILING` và `FLOOR` gắn với hướng dương/vô cực âm, không đơn giản là làm tròn lên hoặc xuống theo trị tuyệt đối.

## 6. Nhân với multiply()

`multiply()` nhân hai giá trị BigDecimal. Overload có context làm tròn kết quả theo precision và rounding mode:

```java
BigDecimal unitPrice = new BigDecimal("12.345");
BigDecimal quantity = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactProduct = unitPrice.multiply(quantity);
BigDecimal roundedProduct = unitPrice.multiply(quantity, mc);

System.out.println(exactProduct);   // 83.810205
System.out.println(roundedProduct); // 83.81
```

Kết quả chính xác có tám chữ số có nghĩa. Context bốn chữ số có nghĩa làm tròn thành `83.81`.

### 6.1. Scale của phép nhân

Với phép nhân chính xác, scale của kết quả bằng tổng scale của hai toán hạng. Ví dụ `1.20` có scale 2 và `3.0` có scale 1; tích chính xác có scale 3:

```java
BigDecimal product = new BigDecimal("1.20")
        .multiply(new BigDecimal("3.0"));

System.out.println(product);         // 3.600
System.out.println(product.scale()); // 3
```

Nếu dùng overload có MathContext, kết quả có thể được làm tròn và scale có thể thay đổi theo biểu diễn kết quả. Không dùng scale để suy ra precision.

## 7. Chia với divide()

Phép chia là trường hợp cần chú ý nhất. Một số kết quả có biểu diễn thập phân hữu hạn:

```java
BigDecimal exact = new BigDecimal("1")
        .divide(new BigDecimal("8"));

System.out.println(exact); // 0.125
```

Nhưng một số kết quả có khai triển thập phân vô hạn:

```java
BigDecimal result = new BigDecimal("1")
        .divide(new BigDecimal("3"));
```

Phép chia trên ném `ArithmeticException` vì overload không nhận context yêu cầu kết quả chính xác, nhưng `1/3` không có biểu diễn thập phân hữu hạn.

### 7.1. Chia với MathContext

Dùng `divide(divisor, mc)` khi muốn giới hạn precision và quy định cách làm tròn:

```java
BigDecimal numerator = new BigDecimal("1");
BigDecimal denominator = new BigDecimal("3");
MathContext mc = new MathContext(6, RoundingMode.HALF_UP);

BigDecimal quotient = numerator.divide(denominator, mc);
System.out.println(quotient); // 0.333333
```

Kết quả có sáu chữ số có nghĩa. Với các số nhỏ hơn một, các số zero đứng trước chữ số khác zero không được tính vào precision.

Ví dụ với bốn chữ số có nghĩa:

```java
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal quotient = new BigDecimal("12.345")
        .divide(new BigDecimal("6.789"), mc);

System.out.println(quotient); // 1.818
```

### 7.2. Chia cho zero

Dù có truyền MathContext, chia cho zero vẫn không hợp lệ:

```java
BigDecimal numerator = new BigDecimal("10");
BigDecimal zero = BigDecimal.ZERO;
MathContext mc = new MathContext(8, RoundingMode.HALF_UP);

BigDecimal quotient = numerator.divide(zero, mc);
// Ném ArithmeticException: Division by zero
```

Context chỉ quy định độ chính xác và làm tròn; nó không thay đổi quy tắc toán học của phép chia cho zero. Nếu dữ liệu có thể chứa mẫu số zero, hãy kiểm tra hoặc xử lý lỗi theo hợp đồng nghiệp vụ.

### 7.3. MathContext và scale cố định khi chia

MathContext giới hạn số chữ số có nghĩa, không đảm bảo một số chữ số cố định sau dấu thập phân. Nếu cần đúng hai chữ số sau dấu thập phân, dùng overload nhận scale và RoundingMode:

```java
BigDecimal amount = new BigDecimal("10");
BigDecimal divisor = new BigDecimal("3");

BigDecimal perItem = amount.divide(divisor, 2, RoundingMode.HALF_UP);
System.out.println(perItem); // 3.33
```

Hai cách có mục tiêu khác nhau:

| Cách gọi | Quy tắc |
| --- | --- |
| `divide(divisor, mc)` | Giới hạn số chữ số có nghĩa |
| `divide(divisor, scale, roundingMode)` | Quy định số chữ số sau dấu thập phân |

Chọn overload theo yêu cầu nghiệp vụ, không dùng precision thay cho scale.

## 8. RoundingMode thường dùng

`RoundingMode` quy định cách làm tròn khi kết quả có nhiều chữ số hơn precision:

| Mode | Quy tắc khái quát | Đặc điểm |
| --- | --- | --- |
| `UP` | Làm tròn ra xa zero | Chỉ cần có phần dư bị loại bỏ là tăng trị tuyệt đối |
| `DOWN` | Làm tròn về zero | Cắt phần dư bị loại bỏ |
| `CEILING` | Làm tròn về dương vô cực | Kết quả không nhỏ hơn giá trị chính xác |
| `FLOOR` | Làm tròn về âm vô cực | Kết quả không lớn hơn giá trị chính xác |
| `HALF_UP` | Gần nhất; trường hợp đúng nửa làm tròn ra xa zero | Quy tắc thường gặp trong yêu cầu thương mại |
| `HALF_DOWN` | Gần nhất; trường hợp đúng nửa làm tròn về zero | Khác HALF_UP ở điểm giữa |
| `HALF_EVEN` | Gần nhất; trường hợp đúng nửa chọn chữ số cuối chẵn | Giảm thiên lệch khi làm tròn nhiều lần |
| `UNNECESSARY` | Không cho phép làm tròn | Ném ArithmeticException nếu phải loại bỏ chữ số khác zero |

Ví dụ so sánh:

```java
BigDecimal value = new BigDecimal("2.345");

System.out.println(value.round(
        new MathContext(3, RoundingMode.HALF_UP))); // 2.35
System.out.println(value.round(
        new MathContext(3, RoundingMode.HALF_EVEN))); // 2.34
```

Trong trường hợp này chữ số giữ lại cuối cùng trước khi làm tròn là 4 (chẵn), nên `HALF_EVEN` chọn 2.34; `HALF_UP` chọn 2.35.

Không có một rounding mode đúng cho mọi hệ thống. Quy tắc phải xuất phát từ hợp đồng nghiệp vụ, tiêu chuẩn kế toán hoặc đặc tả giao thức.

## 9. Precision khác scale

Hai khái niệm thường bị nhầm:

- **Precision** là số chữ số có nghĩa của giá trị.
- **Scale** là số chữ số nằm bên phải dấu thập phân trong biểu diễn BigDecimal.

Ví dụ:

| Giá trị | Precision | Scale |
| --- | ---: | ---: |
| `123.45` | 5 | 2 |
| `0.00123` | 3 | 5 |
| `1.2300` | 5 | 4 |
| `1000` | 4 | 0 |

```java
BigDecimal value = new BigDecimal("0.0012300");

System.out.println(value.precision()); // 5
System.out.println(value.scale());     // 7
```

Các số zero ở đầu không làm tăng precision; các số zero ở cuối phần thập phân có thể làm tăng precision và scale. MathContext làm việc theo precision. `setScale()` làm việc theo số chữ số thập phân.

## 10. Áp dụng context nhất quán trong một phép tính

Có thể truyền cùng một MathContext cho từng bước tính:

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

public class CalculationExample {
    public static void main(String[] args) {
        MathContext mc =
                new MathContext(8, RoundingMode.HALF_EVEN);

        BigDecimal unitPrice = new BigDecimal("19.95");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal discount = new BigDecimal("2.50");

        BigDecimal subtotal = unitPrice.multiply(quantity, mc);
        BigDecimal total = subtotal.subtract(discount, mc);
        BigDecimal tax = total.multiply(
                new BigDecimal("0.08"), mc);
        BigDecimal payable = total.add(tax, mc);

        System.out.println("Subtotal: " + subtotal);
        System.out.println("Total: " + total);
        System.out.println("Tax: " + tax);
        System.out.println("Payable: " + payable);
    }
}
```

Ví dụ minh họa cách truyền context qua các phép toán. Ứng dụng tính tiền thực tế phải xác định rõ điểm làm tròn theo quy định: làm tròn từng dòng hàng, tổng trước thuế, thuế từng dòng hay tổng thuế có thể cho kết quả khác nhau. Không tự chọn precision tùy ý thay cho chính sách nghiệp vụ.

### 10.1. Làm tròn ở từng bước và làm tròn ở cuối

Vì các phép toán có context làm tròn kết quả ngay sau mỗi thao tác, thứ tự tính toán có thể ảnh hưởng kết quả:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("1.234");
BigDecimal b = new BigDecimal("5.678");
BigDecimal c = new BigDecimal("9.012");

BigDecimal roundedAtEachStep = a.add(b, mc).add(c, mc);
BigDecimal roundedAtEnd = a.add(b).add(c).round(mc);

System.out.println(roundedAtEachStep);
System.out.println(roundedAtEnd);
```

Hai cách biểu diễn chính sách làm tròn khác nhau. Nếu yêu cầu là giữ độ chính xác tối đa trong các bước trung gian rồi làm tròn kết quả cuối, dùng các overload không có context trong phần tính toán và gọi `round(mc)` tại ranh giới cuối. Nếu yêu cầu quy định mỗi bước phải làm tròn, truyền context vào từng phép toán.

## 11. Context dựng sẵn và context tùy chỉnh

MathContext cung cấp một số context dựng sẵn:

| Context | Precision | Rounding mode |
| --- | ---: | --- |
| `MathContext.DECIMAL32` | 7 | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 | `HALF_EVEN` |
| `MathContext.UNLIMITED` | Không giới hạn | HALF_UP được lưu nhưng không dùng khi không làm tròn |

Các context DECIMAL32/64/128 phù hợp khi cần quy tắc precision tương ứng các định dạng decimal của IEEE 754. Chúng không tự động là lựa chọn tốt nhất cho mọi ứng dụng tài chính.

Khi quy tắc nghiệp vụ khác các context dựng sẵn, tạo context tường minh:

```java
MathContext calculationContext =
        new MathContext(12, RoundingMode.HALF_EVEN);
```

Đặt context ở một nơi có tên rõ ràng giúp các phép tính trong cùng nghiệp vụ dùng chung quy tắc và dễ kiểm tra hơn.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ precision là số chữ số sau dấu thập phân | Precision đếm chữ số có nghĩa | Dùng scale hoặc `setScale()` khi cần số chữ số thập phân cố định |
| Gọi `divide()` không context với 1/3 | Kết quả có khai triển thập phân vô hạn | Truyền MathContext hoặc scale cùng RoundingMode |
| Dùng MathContext để chia cho zero | Context không thay đổi quy tắc phép chia | Kiểm tra mẫu số và xử lý ArithmeticException |
| Dùng `new BigDecimal(0.1)` | Đưa sai số biểu diễn nhị phân vào BigDecimal | Dùng chuỗi hoặc `BigDecimal.valueOf()` |
| Quên gán lại kết quả | BigDecimal immutable | Gán kết quả phép toán vào biến |
| Làm tròn ở mỗi bước mà không có chủ đích | Sai khác tích lũy hoặc thay đổi tổng | Xác định điểm làm tròn theo nghiệp vụ |
| Chọn HALF_UP theo thói quen | Không phải quy tắc phù hợp với mọi chính sách | Chọn RoundingMode theo đặc tả |
| Nhầm HALF_EVEN luôn làm tròn xuống | Chỉ trường hợp đúng nửa mới xét chữ số chẵn | Kiểm tra cả chữ số giữ lại và phần dư |
| Dùng context precision để đảm bảo hai chữ số thập phân | Precision không cố định scale | Dùng `divide(divisor, 2, roundingMode)` hoặc `setScale(2, roundingMode)` |
| Dùng UNNECESSARY khi kết quả cần làm tròn | Mode này cấm loại bỏ chữ số khác zero | Chọn mode được nghiệp vụ cho phép hoặc kiểm tra tính chính xác |

## 13. Bài tập tự kiểm tra

1. Tạo MathContext có precision 4 và HALF_UP. Tính `12.345 + 6.789`; so sánh kết quả có context và không context.
2. Tính `12.345 - 6.789` với cùng context. Vì sao kết quả có thể không thay đổi?
3. Nhân `12.345` với `6.789`, ghi lại kết quả chính xác và kết quả được làm tròn.
4. Vì sao `new BigDecimal("1").divide(new BigDecimal("3"))` ném ArithmeticException?
5. Chia 1 cho 3 với precision 6 và HALF_UP. Kết quả có bao nhiêu chữ số có nghĩa?
6. So sánh `divide(divisor, mc)` với `divide(divisor, 2, RoundingMode.HALF_UP)`.
7. Dùng HALF_UP và HALF_EVEN làm tròn `2.345` với precision 3. Giải thích kết quả.
8. Với `0.0012300`, xác định precision và scale.
9. Viết một phép tính tiền có nhân số lượng, trừ giảm giá và cộng thuế; chỉ rõ bước làm tròn.
10. Vì sao BigDecimal cần được tạo từ chuỗi hoặc valueOf() thay vì constructor double?
11. Điều gì xảy ra nếu dùng RoundingMode.UNNECESSARY nhưng phép toán cần bỏ chữ số khác zero?
12. Xác định khi nào nên dùng MathContext.UNLIMITED và khi nào phép chia cần context hữu hạn.

## 14. Nguyên tắc áp dụng trong Java hiện đại

- Dùng BigDecimal cho số thập phân cần quy tắc chính xác; tạo từ chuỗi hoặc BigDecimal.valueOf().
- Dùng MathContext để quy định precision theo chữ số có nghĩa và rounding mode.
- Truyền context vào add, subtract, multiply, divide khi chính sách yêu cầu làm tròn ở từng phép toán.
- Dùng overload không context khi cần giữ kết quả chính xác ở bước trung gian.
- Với phép chia có khai triển vô hạn, cung cấp precision hữu hạn hoặc scale cùng rounding mode.
- Kiểm tra mẫu số zero; context không làm phép chia cho zero trở nên hợp lệ.
- Phân biệt precision với scale; dùng setScale() hoặc overload divide nhận scale khi cần số chữ số thập phân cố định.
- Xác định rõ làm tròn ở từng bước hay chỉ ở kết quả cuối; hai chính sách có thể cho kết quả khác nhau.
- Chọn RoundingMode theo yêu cầu nghiệp vụ, không mặc định một mode cho mọi trường hợp.
- Dùng context dựng sẵn DECIMAL32/64/128 khi cần semantics tương ứng; nếu không, khai báo context rõ ràng và dùng nhất quán.

## Tài liệu tham khảo

- [Java SE 25 API – BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html) — phép toán số học, overload nhận MathContext, scale, precision và divide.
- [Java SE 25 API – MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html) — precision, rounding mode và các context dựng sẵn.
- [Java SE 25 API – RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html) — định nghĩa các quy tắc làm tròn.
