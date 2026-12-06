# Ảnh hưởng của làm tròn trung gian đến kết quả cuối

Trong một pipeline tính toán, mỗi lần làm tròn đều có thể loại bỏ thông tin khỏi giá trị đang xử lý. Nếu làm tròn sau từng dòng, từng phép chia hoặc từng bước biến đổi, sai lệch đó có thể truyền sang các bước sau và làm kết quả cuối khác với trường hợp giữ độ chính xác rồi chỉ làm tròn tại ranh giới đã quy định.

Với `BigDecimal`, các phép cộng, trừ và nhân thông thường giữ kết quả decimal chính xác theo toán hạng. Tuy nhiên, `setScale()`, các overload phép chia có scale, hoặc phép toán nhận `MathContext` có thể làm tròn ngay trong quá trình tính. Vì vậy, cần xác định **làm tròn ở đâu, theo mode nào và vì mục đích gì**. Một số nghiệp vụ bắt buộc làm tròn từng dòng; một số khác chỉ làm tròn tổng hoặc kết quả thanh toán.

Bài thuộc chương **Số thập phân** của module `JAVA_VERSION_JAVA5`. Module tập trung vào các API số học vẫn dùng trong Java hiện đại. Bài này phân tích cách sai lệch phát sinh, ví dụ có thể tái hiện, cách thiết kế ranh giới làm tròn, phân bổ phần dư và kiểm thử kết quả.

## 1. Làm tròn trung gian là gì?

Làm tròn trung gian xảy ra khi chương trình làm tròn một giá trị trước khi hoàn thành toàn bộ phép tính cần thiết.

Ví dụ, mỗi dòng được tính và làm tròn đến hai chữ số trước khi cộng:

```java
BigDecimal line1 = new BigDecimal("1.235")
    .setScale(2, RoundingMode.HALF_UP);
BigDecimal line2 = new BigDecimal("1.235")
    .setScale(2, RoundingMode.HALF_UP);

BigDecimal total = line1.add(line2);
System.out.println(total); // 2.48
```

Nếu cộng các giá trị đầy đủ trước rồi mới làm tròn:

```java
BigDecimal total = new BigDecimal("1.235")
    .add(new BigDecimal("1.235"))
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(total); // 2.47
```

Hai kết quả khác nhau:

- Làm tròn từng dòng: `1.235 → 1.24`; tổng `1.24 + 1.24 = 2.48`.
- Cộng trước: `1.235 + 1.235 = 2.470`; làm tròn tổng cho kết quả `2.47`.

Không có kết quả nào tự động đúng cho mọi hệ thống. Kết quả đúng phụ thuộc quy định: đơn giá từng dòng phải được làm tròn trước, hay tổng giá trị đầy đủ mới là cơ sở làm tròn.

## 2. Vì sao làm tròn làm mất thông tin?

Làm tròn ánh xạ nhiều giá trị chính xác khác nhau về cùng một giá trị biểu diễn ngắn hơn. Khi phần dư bị loại bỏ, các bước sau không thể khôi phục phần đã mất.

Ví dụ, với scale 2 và `HALF_UP`:

| Giá trị ban đầu | Giá trị sau làm tròn |
| --- | --- |
| 1.231 | 1.23 |
| 1.232 | 1.23 |
| 1.234 | 1.23 |
| 1.235 | 1.24 |
| 1.239 | 1.24 |

Sau khi tất cả giá trị đã thành 1.23, chương trình không còn biết phần dư ban đầu là 0.001, 0.002 hay 0.004. Nếu tiếp tục nhân, chia hoặc cộng nhiều lần, sai lệch có thể tích lũy.

Làm tròn không phải lỗi số học. Đó là phép biến đổi có chủ đích, nhưng vị trí thực hiện phải phù hợp với hợp đồng tính toán.

## 3. Sai lệch khi cộng nhiều dòng

Giả sử có ba dòng, mỗi dòng có giá trị `0.335` và tổng cần biểu diễn đến hai chữ số:

```java
BigDecimal unit = new BigDecimal("0.335");
BigDecimal roundedLine = unit.setScale(2, RoundingMode.HALF_UP);

BigDecimal lineTotal = roundedLine
    .add(roundedLine)
    .add(roundedLine);

BigDecimal aggregateTotal = unit
    .multiply(new BigDecimal("3"))
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(lineTotal);      // 1.02
System.out.println(aggregateTotal); // 1.01
```

Mỗi dòng được làm tròn thành `0.34`, sau đó cộng thành `1.02`. Nếu giữ giá trị đầy đủ, tổng là `1.005` và làm tròn một lần thành `1.01`.

Trường hợp này thường gặp ở:

- Tổng tiền của nhiều dòng hàng.
- Thuế hoặc phí tính trên từng dòng.
- Phân bổ chi phí cho nhiều đơn vị.
- Tính hoa hồng, chiết khấu hoặc tỷ lệ theo từng giao dịch.

Hãy xác định nghiệp vụ quy định làm tròn từng dòng hay làm tròn tổng. Không tự thay đổi cách tính khi refactor vì kết quả có thể thay đổi dù mỗi phép toán riêng lẻ đều hợp lệ.

## 4. Sai lệch khi chia và làm tròn ở bước trung gian

Phép chia decimal có thể tạo ra kết quả vô hạn tuần hoàn. Nếu làm tròn kết quả chia quá sớm rồi nhân hoặc chia tiếp, phần dư đã bị mất sẽ ảnh hưởng kết quả cuối.

Ví dụ:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal third = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    mc
);
BigDecimal reconstructed = third.multiply(new BigDecimal("3"));

System.out.println(third);         // 0.333
System.out.println(reconstructed); // 0.999
```

Trong toán học chính xác, `1 / 3 × 3 = 1`. Nhưng chương trình đã thay `1/3` bằng `0.333` trước khi nhân, nên kết quả là `0.999`.

Nếu phép chia chỉ là một bước trung gian, hãy cân nhắc giữ precision cao hơn nhu cầu hiển thị cuối cùng hoặc thay đổi cách biến đổi đại số để tránh làm tròn sớm. Không thể dùng precision hữu hạn để biểu diễn chính xác mọi phân số.

## 5. Sai lệch qua nhiều bước biến đổi

Một pipeline có thể gồm nhiều bước: tính tỷ lệ, áp dụng hệ số, cộng phí, trừ chiết khấu và cuối cùng làm tròn. Nếu từng bước đều áp dụng scale hoặc MathContext, mỗi bước có thể tạo sai lệch mới.

Ví dụ minh họa:

```java
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal base = new BigDecimal("123.456");
BigDecimal rate = new BigDecimal("0.075");
BigDecimal factor = new BigDecimal("1.015");

BigDecimal roundedTax = base.multiply(rate, mc);
BigDecimal roundedAdjusted = roundedTax.multiply(factor, mc);
BigDecimal finalValue = roundedAdjusted.setScale(2, RoundingMode.HALF_UP);

System.out.println(roundedTax);
System.out.println(roundedAdjusted);
System.out.println(finalValue);
```

Trong ví dụ, `MathContext` làm tròn sau mỗi phép nhân nhận context; sau đó `setScale()` tiếp tục làm tròn đến hai chữ số thập phân. Nếu nghiệp vụ muốn giữ độ chính xác đầy đủ cho đến bước cuối, không truyền MathContext vào các phép toán trung gian và chỉ làm tròn tại điểm đã xác định.

## 6. Phân biệt độ chính xác của phép toán và độ chính xác hiển thị

Một kết quả có thể được lưu với nhiều chữ số hơn số chữ số hiển thị. Đây là hai yêu cầu khác nhau:

- **Độ chính xác tính toán:** mức độ thông tin cần giữ trong các bước tiếp theo.
- **Độ chính xác biểu diễn:** số chữ số cần trình bày, lưu theo schema hoặc gửi ra hệ thống khác.

Ví dụ:

```java
BigDecimal calculated = new BigDecimal("12.34567");
String display = calculated.setScale(
    2,
    RoundingMode.HALF_UP
).toPlainString();

System.out.println(calculated); // 12.34567
System.out.println(display);    // 12.35
```

Nếu chỉ cần hiển thị, có thể giữ giá trị tính toán và tạo chuỗi đã làm tròn riêng. Nếu kết quả đã làm tròn là giá trị nghiệp vụ cần lưu, hãy tạo và lưu BigDecimal đã làm tròn tại đúng ranh giới đó.

Không dùng chuỗi hiển thị làm nguồn cho phép tính tiếp theo nếu vẫn còn giá trị decimal chính xác hơn.

## 7. Phép cộng chính xác và phép cộng có MathContext

Các phép cộng `BigDecimal.add()` không nhận `MathContext` thực hiện phép cộng decimal chính xác theo toán hạng. Với phép cộng chính xác, thay đổi cách nhóm các số không làm thay đổi giá trị toán học (bỏ qua khác biệt scale biểu diễn).

Ngược lại, overload `add(other, mathContext)` làm tròn kết quả theo precision của context. Khi mỗi phép cộng đều bị giới hạn precision, cách nhóm phép toán có thể ảnh hưởng kết quả:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);
BigDecimal a = new BigDecimal("10000");
BigDecimal b = new BigDecimal("-10000");
BigDecimal c = new BigDecimal("1.23");

BigDecimal firstOrder = a.add(b, mc).add(c, mc);
BigDecimal secondOrder = a.add(b.add(c, mc), mc);

System.out.println(firstOrder);  // 1.23
System.out.println(secondOrder); // 0
```

Ở thứ tự thứ hai, `-10000 + 1.23` được làm tròn còn `-1.00E+4` với precision 3; cộng tiếp `10000` cho kết quả 0. Ví dụ cho thấy làm tròn trong từng phép toán có thể phá vỡ tính kết hợp của phép cộng.

Nếu thuật toán cần tính tổng chính xác, cộng các BigDecimal không kèm MathContext rồi làm tròn tại điểm quy định. Nếu cần precision giới hạn cho toàn bộ thuật toán, hãy hiểu và kiểm thử ảnh hưởng của từng phép toán có context.

## 8. Làm tròn trung gian và sai số tích lũy

Khi lặp lại cùng một phép tính trên nhiều phần tử, sai lệch nhỏ ở mỗi phần tử có thể cộng dồn. Tổng sai lệch phụ thuộc:

- Số lượng phần tử.
- Độ lớn và dấu của phần dư bị loại bỏ.
- RoundingMode.
- Phần dư có cùng hướng hay triệt tiêu nhau.
- Làm tròn ở từng dòng hay ở tổng.

Không nên giả định sai lệch luôn tăng theo một hướng. Các phần dư dương và âm có thể triệt tiêu một phần; trong trường hợp khác, cùng một chính sách có thể tạo thiên lệch có hệ thống.

Để đánh giá, cần thử trên dữ liệu đại diện và các trường hợp biên, thay vì chỉ kiểm tra một phép tính đơn lẻ.

## 9. Làm tròn từng bước có thể là yêu cầu nghiệp vụ

Giữ độ chính xác càng lâu không phải lúc nào cũng đúng. Có nghiệp vụ yêu cầu kết quả từng dòng phải được làm tròn trước khi cộng, ví dụ:

- Hóa đơn hiển thị và lưu thành tiền từng dòng theo quy định.
- Thuế được tính và làm tròn riêng cho từng mặt hàng hoặc từng nhóm thuế.
- Hệ thống kế toán phải đối soát theo từng bút toán.
- Hợp đồng quy định làm tròn sau từng kỳ hoặc từng giai đoạn.

Trong những trường hợp này, làm tròn trung gian là một phần của hợp đồng. Điều cần làm là mã hóa quy tắc đó rõ ràng, nhất quán và có kiểm thử; không chuyển điểm làm tròn chỉ vì muốn giữ nhiều chữ số hơn.

## 10. Xác định ranh giới làm tròn trong thiết kế

Trước khi triển khai, hãy mô tả pipeline bằng các bước và đánh dấu vị trí cần làm tròn:

```text
Input
  -> Parse decimal chính xác
  -> Tính đơn giá / số lượng
  -> [Làm tròn dòng?]
  -> Cộng các dòng
  -> [Làm tròn tổng?]
  -> Tính thuế / phí
  -> [Làm tròn thuế / phí?]
  -> Tổng phải trả
  -> [Làm tròn kết quả thanh toán?]
  -> Lưu / hiển thị / gửi hệ thống khác
```

Với mỗi điểm, cần trả lời:

1. Giá trị nào được làm tròn: đơn giá, thành tiền, thuế, tỷ lệ, số dư hay tổng?
2. Scale hoặc precision là bao nhiêu?
3. Dùng RoundingMode nào?
4. Kết quả làm tròn được dùng cho bước tiếp theo hay chỉ dùng để hiển thị?
5. Quy tắc áp dụng theo từng dòng, từng nhóm, từng kỳ hay toàn bộ giao dịch?

Việc ghi rõ các câu trả lời này giúp người viết code và người kiểm thử dùng cùng một hợp đồng số học.

## 11. Tách giá trị tính toán và giá trị đã làm tròn

Khi nghiệp vụ cần giữ cả giá trị đầy đủ và giá trị đã làm tròn, dùng biến riêng và đặt tên thể hiện ý nghĩa:

```java
BigDecimal rawTax = taxableAmount.multiply(taxRate);
BigDecimal roundedTax = rawTax.setScale(2, RoundingMode.HALF_UP);

BigDecimal rawTotal = taxableAmount.add(rawTax);
BigDecimal invoiceTotal = taxableAmount.add(roundedTax);
```

Trong ví dụ, `rawTax` là kết quả tính toán chưa làm tròn; `roundedTax` là số thuế được quy định dùng cho hóa đơn. `rawTotal` và `invoiceTotal` có ý nghĩa khác nhau, nên không nên dùng một biến chung rồi ghi đè qua nhiều bước.

Chỉ lưu cả hai giá trị nếu có yêu cầu audit, giải thích kết quả hoặc tái lập phép tính. Nếu không, giữ cấu trúc đơn giản nhưng vẫn đặt tên rõ ràng cho ranh giới nghiệp vụ.

## 12. Không làm tròn chỉ để sửa lỗi hiển thị

Một giao diện muốn hiển thị hai chữ số thập phân không có nghĩa giá trị nội bộ phải bị làm tròn ngay. Có thể định dạng riêng:

```java
BigDecimal balance = new BigDecimal("123.456789");
String display = balance.setScale(2, RoundingMode.HALF_UP)
    .toPlainString();

// balance vẫn giữ 123.456789.
// display là "123.46".
```

Nếu dùng giá trị đã làm tròn cho các phép tính sau chỉ vì giao diện không hiển thị phần dư, ứng dụng có thể tích lũy sai lệch mà không có lý do nghiệp vụ.

Ngược lại, nếu schema lưu trữ hoặc giao thức bên ngoài yêu cầu scale cố định, phải chuyển đổi tại ranh giới đó và kiểm tra kết quả trước khi gửi.

## 13. Chia theo tỷ lệ và phân bổ phần dư

Một tình huống đặc biệt là phân bổ tổng cho nhiều đối tượng. Mỗi phần được làm tròn có thể khiến tổng các phần không còn bằng tổng ban đầu.

Ví dụ chia 1.00 thành ba phần bằng nhau, mỗi phần làm tròn hai chữ số:

```java
BigDecimal total = new BigDecimal("1.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal part = total.divide(
    divisor,
    2,
    RoundingMode.HALF_UP
);

BigDecimal allocated = part.multiply(new BigDecimal("3"));
BigDecimal remainder = total.subtract(allocated);

System.out.println(part);      // 0.33
System.out.println(allocated); // 0.99
System.out.println(remainder); // 0.01
```

Phần dư 0.01 không biến mất. Nghiệp vụ phải quy định cách xử lý, ví dụ:

- Gán phần dư cho một đối tượng theo thứ tự xác định.
- Phân bổ thêm một đơn vị nhỏ nhất cho một số đối tượng theo thuật toán công bằng.
- Lưu phần dư thành một dòng riêng.
- Giữ phân số/tỷ lệ đầy đủ cho đến bước thanh toán nếu hệ thống cho phép.

Không tự ý bỏ phần dư hoặc cộng đều theo cách có thể khiến một lần chạy cho kết quả khác lần khác. Quy tắc phân bổ phải xác định được và có thể kiểm toán.

## 14. Làm tròn số lượng và đơn giá có thể khác làm tròn thành tiền

Một phép tính thương mại thường có các đại lượng khác nhau:

- Đơn giá có scale riêng.
- Số lượng có thể có nhiều chữ số thập phân.
- Thành tiền được tính bằng đơn giá nhân số lượng.
- Thuế được tính trên cơ sở chịu thuế đã xác định.

Ví dụ:

```java
BigDecimal unitPrice = new BigDecimal("0.3333");
BigDecimal quantity = new BigDecimal("3");

BigDecimal amountFromFullPrice = unitPrice.multiply(quantity)
    .setScale(2, RoundingMode.HALF_UP);

BigDecimal roundedUnitPrice = unitPrice.setScale(2, RoundingMode.HALF_UP);
BigDecimal amountFromRoundedPrice = roundedUnitPrice.multiply(quantity)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(amountFromFullPrice);   // 1.00
System.out.println(amountFromRoundedPrice); // 0.99
```

Nếu làm tròn đơn giá từ 0.3333 thành 0.33 trước khi nhân, kết quả thành tiền khác với trường hợp nhân đơn giá đầy đủ rồi làm tròn. Hợp đồng phải quy định đơn giá được lưu và sử dụng ở scale nào, và thành tiền được tính từ giá trị nào.

## 15. Làm tròn tỷ lệ phần trăm và thuế

Tỷ lệ phần trăm thường có nhiều chữ số hơn số tiền cuối cùng. Làm tròn tỷ lệ quá sớm rồi nhân với cơ sở tính có thể tạo sai lệch:

```java
BigDecimal base = new BigDecimal("1234.56");
BigDecimal exactRate = new BigDecimal("0.0825");
BigDecimal roundedRate = exactRate.setScale(2, RoundingMode.HALF_UP);

BigDecimal taxUsingExactRate = base.multiply(exactRate);
BigDecimal taxUsingRoundedRate = base.multiply(roundedRate);

System.out.println(taxUsingExactRate); // 101.851200
System.out.println(taxUsingRoundedRate); // 98.7648
```

Tỷ lệ 8.25% được biểu diễn dưới dạng 0.0825. Làm tròn tỷ lệ thành 0.08 đã thay đổi chính sách tính toán đáng kể. Không làm tròn rate chỉ vì kết quả tiền cuối cùng có hai chữ số; làm tròn số tiền ở điểm mà quy định yêu cầu.

## 16. MathContext và độ chính xác guard digits

Trong thuật toán cần precision hữu hạn, có thể giữ thêm chữ số trung gian (guard digits) để giảm ảnh hưởng của việc làm tròn trước kết quả cuối. Tuy nhiên, số chữ số bổ sung cần được xác định theo phân tích sai số của thuật toán; không có một con số chung cho mọi bài toán.

Ví dụ, dùng context rộng hơn cho phép chia trung gian rồi làm tròn về scale đầu ra:

```java
MathContext working = new MathContext(20, RoundingMode.HALF_EVEN);

BigDecimal ratio = BigDecimal.ONE.divide(
    new BigDecimal("7"),
    working
);

BigDecimal output = ratio.setScale(6, RoundingMode.HALF_EVEN);
System.out.println(output); // 0.142857
```

Guard digits làm giảm sai lệch do cắt precision quá sớm, nhưng không biến phép chia tuần hoàn thành chính xác tuyệt đối. Với yêu cầu tài chính hoặc khoa học nghiêm ngặt, cần xác định tolerance, phân tích sai số và quy định rounding boundary.

## 17. Không trộn double vào pipeline decimal

Nếu pipeline bắt đầu bằng `double`, sai số biểu diễn nhị phân có thể xuất hiện trước khi áp dụng RoundingMode. Làm tròn ở cuối không thể tự khôi phục giá trị decimal mong muốn.

```java
double binaryValue = 0.1 + 0.2;
BigDecimal fromDouble = new BigDecimal(binaryValue);
BigDecimal fromText = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));

System.out.println(fromDouble);
System.out.println(fromText); // 0.3
```

Với dữ liệu decimal có ý nghĩa nghiệp vụ, giữ đầu vào dạng chuỗi hoặc dùng BigDecimal xuyên suốt pipeline. Nếu API nguồn chỉ cung cấp double, hãy xác định rõ hợp đồng chuyển đổi; `BigDecimal.valueOf(double)` thường cho biểu diễn thập phân ngắn gọn tương ứng với giá trị double, nhưng không thể khôi phục thông tin đã mất trước đó.

## 18. Kiểm thử ảnh hưởng của điểm làm tròn

Một bộ kiểm thử nên bao gồm nhiều loại dữ liệu:

- Giá trị nằm ngay dưới điểm tie, đúng điểm tie và ngay trên điểm tie.
- Giá trị dương, âm và zero.
- Giá trị có nhiều chữ số dư và giá trị có các số 0 ở cuối.
- Một dòng so với nhiều dòng; số lượng phần tử nhỏ và lớn.
- Chia có kết quả hữu hạn và chia tuần hoàn.
- Làm tròn từng dòng so với làm tròn tổng.
- Phân bổ có phần dư và không có phần dư.
- Thay đổi thứ tự phép toán khi MathContext được áp dụng.

Ví dụ test kiểm tra hai chính sách phải cho hai kết quả đã biết:

```java
BigDecimal value = new BigDecimal("1.235");
BigDecimal lineRounded = value.setScale(2, RoundingMode.HALF_UP);
BigDecimal eachLine = lineRounded.multiply(new BigDecimal("2"));
BigDecimal aggregate = value.multiply(new BigDecimal("2"))
    .setScale(2, RoundingMode.HALF_UP);

if (eachLine.compareTo(new BigDecimal("2.48")) != 0) {
    throw new AssertionError("Unexpected per-line result");
}
if (aggregate.compareTo(new BigDecimal("2.47")) != 0) {
    throw new AssertionError("Unexpected aggregate result");
}
```

Dùng `compareTo()` khi kiểm tra giá trị số học vì `BigDecimal.equals()` còn xét scale. Ví dụ 2.0 và 2.00 có cùng giá trị số nhưng không bằng nhau theo equals.

## 19. Kiểm toán và khả năng tái lập kết quả

Với phép tính quan trọng, cần có đủ thông tin để giải thích tại sao kết quả cuối có giá trị đó:

- Giá trị đầu vào và scale/đơn vị ban đầu.
- Công thức hoặc phiên bản quy tắc tính toán.
- Ranh giới làm tròn của từng bước.
- Scale/precision và RoundingMode được dùng.
- Giá trị trung gian nếu cần đối soát.
- Phiên bản cấu hình hoặc quy tắc nghiệp vụ có hiệu lực tại thời điểm tính.

Không nhất thiết lưu mọi biến trung gian trong mọi hệ thống. Hãy lưu dấu vết theo yêu cầu audit, khả năng tái lập, chi phí lưu trữ và dữ liệu nhạy cảm. Không ghi thông tin cá nhân hoặc bí mật vào log chỉ để debug số học.

## 20. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Làm tròn từng dòng rồi cộng dù quy tắc yêu cầu làm tròn tổng | Tổng lệch so với kết quả mong đợi | Xác định rounding boundary trong hợp đồng |
| Chỉ làm tròn cuối dù quy định yêu cầu từng dòng | Kết quả không đối soát được hóa đơn/bút toán | Làm tròn đúng từng đơn vị nghiệp vụ |
| Làm tròn tỷ lệ trước khi nhân | Sai lệch có thể lớn hơn nhiều so với một đơn vị nhỏ nhất | Giữ tỷ lệ chính xác theo dữ liệu nguồn |
| Chia với precision thấp rồi nhân/chia tiếp | Sai lệch truyền sang các bước sau | Chọn precision trung gian đủ dùng hoặc biến đổi thuật toán |
| Truyền MathContext vào mọi phép cộng theo thói quen | Thay đổi kết quả và có thể làm phép cộng phụ thuộc thứ tự | Chỉ áp dụng context khi thuật toán cần giới hạn precision |
| Bỏ phần dư khi phân bổ | Tổng các phần không bằng tổng gốc | Có quy tắc phân phối residual xác định |
| Dùng chuỗi hiển thị làm đầu vào phép tính sau | Mất phần độ chính xác không hiển thị | Giữ riêng giá trị tính toán và giá trị hiển thị |
| Tạo BigDecimal từ double rồi chỉ làm tròn cuối | Sai số nguồn vẫn còn | Dùng decimal input và BigDecimal xuyên suốt |
| Dùng equals để so sánh số mà không xét scale | Test báo sai dù giá trị số bằng nhau | Dùng compareTo khi so sánh giá trị số |
| Chỉ test một giá trị mẫu | Bỏ sót tie, số âm và phần dư tích lũy | Kiểm thử biên và nhiều dòng |

## 21. Bài thực hành

### Bài 1: Làm tròn từng dòng hay tổng?

Có hai dòng, mỗi dòng là 1.235. Dùng HALF_UP và scale 2.

**Câu hỏi:** Tổng làm tròn từng dòng và tổng cộng trước rồi làm tròn khác nhau thế nào?

**Đáp án:** Làm tròn từng dòng: 1.24 + 1.24 = 2.48. Cộng trước: 2.470 làm tròn thành 2.47.

### Bài 2: Phép chia trung gian

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);
BigDecimal result = BigDecimal.ONE.divide(new BigDecimal("3"), mc)
    .multiply(new BigDecimal("3"));
```

**Câu hỏi:** Vì sao kết quả là 0.999 thay vì 1?

**Đáp án:** 1/3 đã được làm tròn thành 0.333 trước khi nhân với 3.

### Bài 3: Phân bổ phần dư

Chia 1.00 cho ba đối tượng, mỗi phần scale 2 và HALF_UP.

**Câu hỏi:** Tổng ba phần là bao nhiêu và phần dư là bao nhiêu?

**Đáp án:** Mỗi phần 0.33, tổng 0.99, phần dư 0.01. Hệ thống cần quy tắc phân bổ phần dư.

### Bài 4: Đơn giá và thành tiền

Đơn giá là 0.3333, số lượng là 3.

**Câu hỏi:** Vì sao làm tròn đơn giá trước khi nhân tạo kết quả khác?

**Đáp án:** 0.3333 × 3 làm tròn thành 1.00; còn 0.3333 làm tròn thành 0.33 rồi nhân 3 thành 0.99.

### Bài 5: So sánh BigDecimal

**Câu hỏi:** `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` trả false vì sao?

**Đáp án:** equals xét cả giá trị và scale. Dùng compareTo để kiểm tra hai giá trị số có bằng nhau hay không.

## 22. Quy tắc áp dụng trong Java hiện đại

1. Xác định ranh giới làm tròn theo hợp đồng nghiệp vụ trước khi viết phép tính.
2. Phân biệt làm tròn từng dòng, từng bước, từng nhóm và làm tròn tổng.
3. Giữ BigDecimal chính xác trong các phép cộng/nhân trung gian khi chưa đến điểm làm tròn.
4. Chỉ truyền MathContext vào phép toán khi muốn giới hạn precision ngay tại bước đó.
5. Chọn precision trung gian đủ dùng cho thuật toán; không có số guard digits chung cho mọi bài toán.
6. Quy định rõ cách xử lý phần dư khi phân bổ tổng cho nhiều đối tượng.
7. Giữ riêng giá trị tính toán, giá trị nghiệp vụ đã làm tròn và chuỗi hiển thị khi chúng có ý nghĩa khác nhau.
8. Không đưa double vào pipeline decimal nếu hợp đồng yêu cầu decimal chính xác.
9. Kiểm thử tie, số âm, zero, nhiều dòng, chia tuần hoàn, residual và thay đổi thứ tự phép toán.
10. Dùng compareTo khi kiểm tra giá trị số BigDecimal và ghi lại quy tắc làm tròn cần thiết cho audit.

Ảnh hưởng của làm tròn trung gian không chỉ nằm ở vài chữ số cuối. Nó có thể thay đổi tổng tiền, tỷ lệ, phần phân bổ và kết quả của cả pipeline. Khi quy định rõ điểm làm tròn, scale/precision, mode và cách xử lý phần dư, kết quả sẽ nhất quán và có thể giải thích, đối soát trong Java hiện đại.

## Tài liệu API tham khảo

- [BigDecimal — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [MathContext — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
- [RoundingMode — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
