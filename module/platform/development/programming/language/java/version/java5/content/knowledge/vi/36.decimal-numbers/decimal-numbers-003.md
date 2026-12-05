# Các chế độ làm tròn bằng RoundingMode

Khi tính toán với số thập phân, kết quả đôi khi có nhiều chữ số hơn độ chính xác mà nghiệp vụ hoặc giao diện cho phép. Java cung cấp enum `RoundingMode` để quy định cách loại bỏ phần chữ số dư khi một phép toán cần làm tròn. Các chế độ này được dùng trực tiếp với `BigDecimal.setScale()`, các overload `BigDecimal.divide()` và `MathContext`.

Không có một chế độ làm tròn đúng cho mọi bài toán. `UP` và `DOWN` điều khiển hướng về phía xa/gần số 0; `CEILING` và `FLOOR` điều khiển hướng về dương/vô cực âm; ba chế độ `HALF_*` chọn số gần nhất rồi xử lý trường hợp đúng giữa; `UNNECESSARY` yêu cầu phép toán phải chính xác tuyệt đối. Cần chọn chế độ theo hợp đồng dữ liệu và quy tắc nghiệp vụ, không chọn chỉ vì tên gọi quen thuộc.

Bài thuộc chương **Số thập phân** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các API Java 5 còn áp dụng trong Java hiện đại; bài tập trung vào tám giá trị của `RoundingMode`, các trường hợp tie, số âm, scale, phép chia, precision và cách kiểm thử kết quả.

## 1. Vì sao cần quy định chế độ làm tròn?

Một giá trị decimal có thể cần được biểu diễn ở số chữ số thập phân cố định. Ví dụ, phép chia `10 / 3` tạo ra chuỗi chữ số thập phân vô hạn tuần hoàn. Nếu muốn kết quả có hai chữ số sau dấu thập phân, chương trình phải quyết định giữ phần nào và loại bỏ phần nào.

`RoundingMode` định nghĩa chính sách xử lý các chữ số bị loại bỏ:

```java
BigDecimal value = new BigDecimal("10")
    .divide(new BigDecimal("3"), 2, RoundingMode.HALF_UP);

System.out.println(value); // 3.33
```

Chế độ làm tròn là một phần của ý nghĩa phép tính. Cùng một giá trị đầu vào và cùng scale nhưng chọn mode khác có thể tạo kết quả khác, đặc biệt ở trường hợp đúng giữa hoặc khi làm tròn số âm.

## 2. Tám giá trị của RoundingMode

Java cung cấp tám hằng enum:

| Mode | Quy tắc |
| --- | --- |
| `UP` | Làm tròn ra xa số 0 nếu có phần bị loại bỏ khác 0 |
| `DOWN` | Làm tròn về phía số 0; bỏ phần dư |
| `CEILING` | Làm tròn về phía dương vô cực |
| `FLOOR` | Làm tròn về phía âm vô cực |
| `HALF_UP` | Chọn số gần nhất; trường hợp đúng giữa thì ra xa số 0 |
| `HALF_DOWN` | Chọn số gần nhất; trường hợp đúng giữa thì về phía số 0 |
| `HALF_EVEN` | Chọn số gần nhất; trường hợp đúng giữa thì chọn kết quả có chữ số giữ lại cuối cùng là số chẵn |
| `UNNECESSARY` | Yêu cầu kết quả chính xác; nếu phải làm tròn thì ném ArithmeticException |

Các mode được định nghĩa trong `java.math.RoundingMode` và vẫn là API chuẩn hiện hành.

## 3. Phân biệt hướng làm tròn

Ba cặp tên thường gây nhầm:

- `UP` và `DOWN` xét hướng so với số 0.
- `CEILING` và `FLOOR` xét hướng so với trục số: dương vô cực hoặc âm vô cực.
- `HALF_UP`, `HALF_DOWN` và `HALF_EVEN` trước hết chọn giá trị gần nhất; chỉ khi hai giá trị cách đều mới áp dụng quy tắc tie.

Ví dụ với giá trị dương `2.341` và scale 2:

```java
BigDecimal value = new BigDecimal("2.341");

System.out.println(value.setScale(2, RoundingMode.UP));      // 2.35
System.out.println(value.setScale(2, RoundingMode.DOWN));    // 2.34
System.out.println(value.setScale(2, RoundingMode.CEILING)); // 2.35
System.out.println(value.setScale(2, RoundingMode.FLOOR));   // 2.34
```

Với giá trị âm `-2.341`:

```java
BigDecimal value = new BigDecimal("-2.341");

System.out.println(value.setScale(2, RoundingMode.UP));      // -2.35
System.out.println(value.setScale(2, RoundingMode.DOWN));    // -2.34
System.out.println(value.setScale(2, RoundingMode.CEILING)); // -2.34
System.out.println(value.setScale(2, RoundingMode.FLOOR));   // -2.35
```

Kết quả cho thấy `UP` không có nghĩa là số luôn tăng theo hướng dương. Nó có nghĩa là đi xa số 0. Tương tự, `CEILING` không có nghĩa là luôn tăng độ lớn; nó chọn giá trị lớn hơn hoặc bằng giá trị chính xác trên trục số.

## 4. UP: làm tròn ra xa số 0

`UP` tăng độ lớn tuyệt đối nếu có bất kỳ phần dư khác 0 nào bị loại bỏ. Nó không chỉ áp dụng khi phần dư từ 5 trở lên.

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.UP)); // 1.3

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.UP)); // -1.3
```

Nếu phần bị loại bỏ bằng 0, không cần thay đổi giá trị:

```java
System.out.println(new BigDecimal("1.20")
    .setScale(1, RoundingMode.UP)); // 1.2
```

Chọn `UP` khi quy tắc yêu cầu mọi phần dư khác 0 đều phải làm tăng độ lớn theo hướng ra xa số 0. Không diễn giải nó thành “làm tròn lên” theo nghĩa số học thông thường.

## 5. DOWN: làm tròn về phía số 0

`DOWN` bỏ phần dư bị loại bỏ mà không tăng độ lớn tuyệt đối:

```java
System.out.println(new BigDecimal("1.29")
    .setScale(1, RoundingMode.DOWN)); // 1.2

System.out.println(new BigDecimal("-1.29")
    .setScale(1, RoundingMode.DOWN)); // -1.2
```

`DOWN` tương đương cắt bỏ phần chữ số vượt scale theo hướng về số 0. Với số âm, kết quả ít âm hơn về độ lớn; không được nhầm với `FLOOR`.

## 6. CEILING: hướng về dương vô cực

`CEILING` chọn giá trị làm tròn nhỏ nhất vẫn lớn hơn hoặc bằng giá trị chính xác. Nói cách khác, nó làm tròn theo hướng dương trên trục số:

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.CEILING)); // 1.3

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.CEILING)); // -1.2
```

Với số âm, `CEILING` đi gần số 0 hơn. Nó không đồng nghĩa với `UP`.

## 7. FLOOR: hướng về âm vô cực

`FLOOR` chọn giá trị làm tròn lớn nhất vẫn nhỏ hơn hoặc bằng giá trị chính xác. Nó làm tròn theo hướng âm trên trục số:

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.FLOOR)); // 1.2

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.FLOOR)); // -1.3
```

Với số âm, `FLOOR` đi xa số 0 hơn. Không nhầm `FLOOR` với `DOWN`: hai mode khác nhau khi số âm có phần dư.

## 8. Các chế độ HALF và trường hợp tie

Các mode `HALF_*` chọn giá trị gần nhất. Nếu phần bị loại bỏ nhỏ hơn nửa đơn vị ở vị trí làm tròn, chọn ứng viên gần số 0 hơn; nếu lớn hơn nửa, chọn ứng viên xa số 0 hơn. Nếu đúng bằng nửa, áp dụng quy tắc tie riêng.

Ví dụ làm tròn đến số nguyên:

| Giá trị | HALF_UP | HALF_DOWN | HALF_EVEN |
| --- | --- | --- | --- |
| 2.4 | 2 | 2 | 2 |
| 2.5 | 3 | 2 | 2 |
| 2.6 | 3 | 3 | 3 |
| 3.5 | 4 | 3 | 4 |
| -2.5 | -3 | -2 | -2 |
| -3.5 | -4 | -3 | -4 |

Chỉ các giá trị đúng giữa mới làm ba mode khác nhau. Với giá trị không tie, cả ba chọn cùng số gần nhất.

## 9. HALF_UP: tie ra xa số 0

`HALF_UP` làm tròn đến số gần nhất; nếu đúng giữa, chọn kết quả xa số 0 hơn:

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_UP)); // 3

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_UP)); // -3
```

Tên `HALF_UP` thường bị hiểu nhầm là luôn đi về số dương lớn hơn. Thực tế, với số âm tie, kết quả là âm hơn vì quy tắc tie đi xa số 0.

## 10. HALF_DOWN: tie về phía số 0

`HALF_DOWN` chọn số gần nhất; nếu đúng giữa, chọn kết quả gần số 0 hơn:

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_DOWN)); // 2

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_DOWN)); // -2
```

Mode này khác `DOWN`. `DOWN` luôn đi về số 0 nếu có phần dư; `HALF_DOWN` chỉ ưu tiên phía số 0 trong trường hợp tie, còn các trường hợp khác vẫn chọn số gần nhất.

## 11. HALF_EVEN: tie về chữ số chẵn

`HALF_EVEN` chọn số gần nhất; nếu đúng giữa, chọn kết quả mà chữ số cuối cùng được giữ lại là số chẵn. Đây thường được gọi là rounding to nearest, ties to even.

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // 2

System.out.println(new BigDecimal("3.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // 4

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // -2
```

Khi làm tròn đến hai chữ số thập phân, chữ số cần xét là chữ số hàng phần trăm được giữ lại:

```java
System.out.println(new BigDecimal("2.345")
    .setScale(2, RoundingMode.HALF_EVEN)); // 2.34

System.out.println(new BigDecimal("2.355")
    .setScale(2, RoundingMode.HALF_EVEN)); // 2.36
```

Ở ví dụ đầu, chữ số cuối đang giữ là 4 (chẵn), nên giữ 2.34. Ở ví dụ sau, chữ số cuối là 5 (lẻ), nên tăng lên 6 để kết quả có chữ số cuối chẵn.

`HALF_EVEN` có thể giảm thiên lệch tích lũy trong một số tập phép làm tròn lặp lại, nhưng không tự động là chính sách đúng cho mọi loại tiền tệ, thuế hoặc nghiệp vụ. Hãy dùng quy định mà hệ thống phải tuân thủ.

## 12. UNNECESSARY: cấm làm tròn

`UNNECESSARY` yêu cầu kết quả phải biểu diễn chính xác ở scale/precision đích. Nếu phải loại bỏ chữ số khác 0 và làm thay đổi giá trị, Java ném `ArithmeticException`:

```java
BigDecimal exact = new BigDecimal("2.340");
System.out.println(exact.setScale(2, RoundingMode.UNNECESSARY)); // 2.34

BigDecimal inexact = new BigDecimal("2.341");
System.out.println(inexact.setScale(2, RoundingMode.UNNECESSARY));
// ArithmeticException: rounding necessary
```

Mode này hữu ích để khẳng định một đầu vào phải có độ chính xác đã cam kết. Ví dụ, nếu dữ liệu tiền được yêu cầu có tối đa hai chữ số thập phân, `UNNECESSARY` giúp phát hiện đầu vào có phần nghìn khác 0 thay vì âm thầm làm tròn.

Việc tăng scale không cần làm tròn:

```java
System.out.println(new BigDecimal("2.34")
    .setScale(4, RoundingMode.UNNECESSARY)); // 2.3400
```

## 13. Dùng setScale() để làm tròn số chữ số thập phân

`setScale(newScale, roundingMode)` trả về một `BigDecimal` có scale được yêu cầu. `BigDecimal` là immutable nên method trả về object kết quả; nó không sửa object ban đầu.

```java
BigDecimal amount = new BigDecimal("123.4567");
BigDecimal rounded = amount.setScale(2, RoundingMode.HALF_UP);

System.out.println(amount);  // 123.4567
System.out.println(rounded); // 123.46
```

Nếu chỉ tăng scale, giá trị không đổi và các số 0 được thêm vào biểu diễn:

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal scaled = value.setScale(3, RoundingMode.UNNECESSARY);

System.out.println(scaled); // 12.300
```

Scale mô tả số chữ số ở bên phải dấu thập phân trong biểu diễn `BigDecimal`. Scale âm cũng hợp lệ; ví dụ scale -2 làm tròn theo bội số 100.

## 14. Dùng divide() khi kết quả có thể vô hạn tuần hoàn

Phép chia `BigDecimal.divide(divisor)` không có scale hoặc MathContext chỉ thành công nếu kết quả có biểu diễn thập phân hữu hạn chính xác. Nếu kết quả là vô hạn tuần hoàn, nó ném `ArithmeticException`.

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// Không có kết quả decimal hữu hạn chính xác:
// one.divide(three) ném ArithmeticException.

BigDecimal result = one.divide(
    three,
    2,
    RoundingMode.HALF_UP
);
System.out.println(result); // 0.33
```

Overload nhận scale và mode cho phép xác định rõ số chữ số thập phân cùng quy tắc xử lý phần dư. Hãy chọn scale theo hợp đồng đầu ra, không mặc định mọi phép chia đều cần hai chữ số.

## 15. Dùng MathContext để giới hạn chữ số có nghĩa

Scale và precision là hai khái niệm khác nhau:

- Scale điều khiển số chữ số sau dấu thập phân.
- Precision trong `MathContext` điều khiển tổng số chữ số có nghĩa.

Ví dụ:

```java
MathContext context = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal value = new BigDecimal("123.456");

BigDecimal rounded = value.round(context);
System.out.println(rounded); // 123.5
```

Precision 4 giữ bốn chữ số có nghĩa, không có nghĩa là giữ bốn chữ số sau dấu thập phân. Với số nhỏ hoặc số lớn, vị trí dấu thập phân có thể khác nhau.

Có thể dùng MathContext cho phép chia:

```java
MathContext context = new MathContext(5, RoundingMode.HALF_EVEN);
BigDecimal result = BigDecimal.ONE.divide(new BigDecimal("7"), context);

System.out.println(result); // 0.14286
```

Chọn scale khi yêu cầu đầu ra có số chữ số thập phân cố định; chọn precision khi thuật toán yêu cầu số chữ số có nghĩa cố định.

## 16. Phân biệt setScale, divide và MathContext

| API | Điều khiển | Ví dụ nhu cầu |
| --- | --- | --- |
| `setScale(scale, mode)` | Số chữ số thập phân | Lưu hoặc hiển thị giá trị có hai chữ số sau dấu thập phân |
| `divide(divisor, scale, mode)` | Scale của kết quả phép chia | Chia tỷ lệ và quy định số chữ số thập phân |
| `round(MathContext)` | Số chữ số có nghĩa | Tính toán số học với precision giới hạn |
| `divide(divisor, MathContext)` | Precision của kết quả phép chia | Phép chia cần số chữ số có nghĩa cố định |

Không thay thế scale bằng precision hoặc ngược lại. Chọn đúng API giúp code thể hiện rõ hợp đồng số học.

## 17. Tạo BigDecimal chính xác trước khi làm tròn

Khi cần biểu diễn decimal theo đúng chữ số nhập vào, tạo `BigDecimal` từ chuỗi:

```java
BigDecimal amount = new BigDecimal("0.1");
BigDecimal result = amount.add(new BigDecimal("0.2"));

System.out.println(result); // 0.3
```

Không dùng `new BigDecimal(0.1)` nếu mục tiêu là biểu diễn chính xác decimal 0.1. Constructor nhận `double` sẽ ghi nhận giá trị nhị phân gần nhất của double, không phải decimal literal mà con người viết.

Nếu nguồn dữ liệu vốn là `double` và cần chuyển sang BigDecimal theo biểu diễn thập phân chuẩn của giá trị đó, `BigDecimal.valueOf(double)` thường là lựa chọn phù hợp hơn constructor trực tiếp. Với dữ liệu tiền hoặc decimal từ file/API, ưu tiên giữ chuỗi decimal gốc và parse bằng constructor String.

Làm tròn đúng không thể khôi phục độ chính xác đã mất ở bước tạo giá trị đầu vào. Hãy chọn biểu diễn số phù hợp trước khi áp dụng RoundingMode.

## 18. Làm tròn số âm: ví dụ tổng hợp

Với `-1.25` làm tròn đến một chữ số thập phân:

| Mode | Kết quả | Lý do |
| --- | --- | --- |
| UP | -1.3 | Ra xa số 0 |
| DOWN | -1.2 | Về phía số 0 |
| CEILING | -1.2 | Hướng dương vô cực |
| FLOOR | -1.3 | Hướng âm vô cực |
| HALF_UP | -1.3 | Tie ra xa số 0 |
| HALF_DOWN | -1.2 | Tie về số 0 |
| HALF_EVEN | -1.2 | Chữ số cuối giữ lại là 2, chẵn |

Ví dụ code:

```java
BigDecimal value = new BigDecimal("-1.25");
for (RoundingMode mode : RoundingMode.values()) {
    try {
        System.out.println(mode + ": " + value.setScale(1, mode));
    } catch (ArithmeticException e) {
        System.out.println(mode + ": cần làm tròn");
    }
}
```

`UNNECESSARY` ném exception trong ví dụ vì -1.25 không thể biểu diễn chính xác ở scale 1.

## 19. Làm tròn ở đâu trong pipeline tính toán?

Làm tròn quá sớm có thể làm sai kết quả tổng hợp. Ví dụ, cộng các giá trị đã làm tròn từng dòng có thể khác với cộng giá trị đầy đủ rồi làm tròn tổng:

```java
BigDecimal first = new BigDecimal("1.235");
BigDecimal second = new BigDecimal("1.235");

BigDecimal roundEach = first.setScale(2, RoundingMode.HALF_UP)
    .add(second.setScale(2, RoundingMode.HALF_UP));

BigDecimal roundTotal = first.add(second)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(roundEach);  // 2.48
System.out.println(roundTotal); // 2.47
```

Hai kết quả khác nhau vì vị trí làm tròn khác nhau. Nghiệp vụ phải quy định làm tròn theo từng dòng, theo từng bước hay chỉ tại tổng cuối cùng. Không tự ý chuyển điểm làm tròn chỉ để code ngắn hơn.

## 20. Làm tròn để tính toán và định dạng để hiển thị

Làm tròn số học thay đổi giá trị BigDecimal được tạo ra. Định dạng hiển thị chỉ tạo chuỗi biểu diễn. Hai việc này không nên bị đánh đồng.

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal roundedValue = amount.setScale(2, RoundingMode.HALF_UP);

String display = String.format(Locale.ROOT, "%.2f", amount);
System.out.println(roundedValue); // 12.35
System.out.println(display);      // 12.35
```

Ví dụ có kết quả giống nhau, nhưng `roundedValue` là giá trị BigDecimal đã có scale 2, còn `display` chỉ là chuỗi. Nếu cần dùng kết quả trong phép tính tiếp theo, hãy làm tròn rõ ràng bằng BigDecimal thay vì chỉ format thành String.

## 21. Quy tắc cho tiền tệ và đơn vị

Không giả định mọi loại tiền đều có hai chữ số thập phân hoặc cùng một chính sách làm tròn. Số chữ số và mode phụ thuộc loại tiền, quy định, hợp đồng và quy tắc nghiệp vụ cụ thể.

Một số điểm cần xác định trong hệ thống:

- Đơn vị lưu trữ và scale được phép.
- Làm tròn ở từng dòng, từng giao dịch hay tổng.
- Mode áp dụng cho thuế, chiết khấu, tỷ giá và phân bổ.
- Cách xử lý phần dư khi phân bổ tổng cho nhiều đối tượng.
- Chính sách khi đầu vào có nhiều chữ số hơn mức được chấp nhận.

`RoundingMode` chỉ quyết định hướng làm tròn tại một vị trí decimal. Nó không tự quyết định số chữ số hợp lệ của một currency, cũng không định nghĩa cách làm tròn tới bội số như 0.05. Các quy tắc đó phải được mô hình hóa riêng.

## 22. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Hiểu UP là luôn tăng về số dương | Làm tròn số âm sai hướng | Nhớ UP là ra xa số 0 |
| Nhầm CEILING với UP | Kết quả âm bị làm tròn sai | CEILING hướng dương vô cực; UP hướng ra xa số 0 |
| Nhầm FLOOR với DOWN | Kết quả âm bị làm tròn sai | FLOOR hướng âm vô cực; DOWN hướng về số 0 |
| Nghĩ HALF_UP luôn chọn số lớn hơn | Tie âm cho kết quả sai | HALF_UP tie ra xa số 0 |
| Nghĩ HALF_EVEN luôn làm tròn xuống | Chỉ tie mới xét chữ số chẵn | Xác định chữ số cuối cùng được giữ lại |
| Dùng UNNECESSARY như mode mặc định | Phép toán có phần dư ném ArithmeticException | Chỉ dùng khi bắt buộc chính xác |
| Dùng divide() không có mode cho 1/3 | Ném ArithmeticException vì decimal tuần hoàn | Chọn scale hoặc MathContext và mode |
| Dùng precision thay cho scale | Số chữ số sau dấu thập phân không đúng yêu cầu | Phân biệt chữ số có nghĩa và chữ số thập phân |
| Tạo BigDecimal trực tiếp từ double | Mang sai số biểu diễn nhị phân vào phép tính | Dùng String hoặc BigDecimal.valueOf khi phù hợp |
| Làm tròn từng bước không theo quy tắc | Tổng cuối có thể khác | Quy định rõ điểm làm tròn trong pipeline |
| Chỉ format chuỗi rồi dùng làm kết quả tính toán | Giá trị số thực tế không được cập nhật theo mode | Làm tròn BigDecimal trước khi tính tiếp |

## 23. Bài thực hành

### Bài 1: Phân biệt UP và CEILING

```java
BigDecimal value = new BigDecimal("-4.21");
```

**Câu hỏi:** Làm tròn đến một chữ số thập phân bằng UP và CEILING cho kết quả nào?

**Đáp án:** UP cho -4.3 vì đi xa số 0; CEILING cho -4.2 vì đi về phía dương vô cực.

### Bài 2: HALF_EVEN ở trường hợp tie

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");
```

**Câu hỏi:** Làm tròn về số nguyên bằng HALF_EVEN?

**Đáp án:** a thành 2 vì chữ số giữ lại 2 là chẵn; b thành 4 vì từ 3 phải tăng lên 4 để giữ chữ số chẵn.

### Bài 3: UNNECESSARY

**Câu hỏi:** `new BigDecimal("8.120").setScale(2, RoundingMode.UNNECESSARY)` có ném exception không?

**Đáp án:** Không. Chữ số bị loại bỏ là 0, nên giá trị được biểu diễn chính xác thành 8.12.

### Bài 4: Phép chia tuần hoàn

**Câu hỏi:** Vì sao `BigDecimal.ONE.divide(new BigDecimal("6"))` có thể ném ArithmeticException?

**Đáp án:** 1/6 có biểu diễn thập phân vô hạn tuần hoàn. Cần chỉ định scale và RoundingMode hoặc MathContext.

### Bài 5: Scale và precision

**Câu hỏi:** `setScale(2, mode)` khác `new MathContext(2, mode)` như thế nào?

**Đáp án:** setScale giữ hai chữ số sau dấu thập phân; MathContext giữ hai chữ số có nghĩa.

### Bài 6: Điểm làm tròn

Hai dòng đều có giá trị 1.235. Vì sao làm tròn từng dòng rồi cộng có thể khác cộng trước rồi làm tròn?

**Đáp án:** Mỗi lần làm tròn loại bỏ thông tin dư. Tổng các giá trị đã làm tròn không nhất thiết bằng giá trị tổng đầy đủ được làm tròn một lần.

## 24. Quy tắc áp dụng trong Java hiện đại

1. Chọn RoundingMode theo quy tắc nghiệp vụ đã xác định; không mặc định một mode cho mọi phép tính.
2. Nhớ UP/DOWN là hướng ra xa/về số 0, còn CEILING/FLOOR là hướng dương/âm vô cực.
3. Với HALF_UP, HALF_DOWN và HALF_EVEN, chỉ trường hợp đúng giữa mới áp dụng quy tắc tie riêng.
4. Dùng UNNECESSARY khi muốn phép tính thất bại nếu cần làm tròn.
5. Dùng setScale khi cần số chữ số thập phân cố định; dùng MathContext khi cần số chữ số có nghĩa.
6. Dùng divide có scale/mode hoặc MathContext cho phép chia không có biểu diễn decimal hữu hạn.
7. Tạo BigDecimal từ chuỗi decimal khi cần giữ chính xác dữ liệu đầu vào.
8. Quy định rõ điểm làm tròn trong pipeline và kiểm thử cả giá trị dương, âm, tie, zero và biên scale.
9. Phân biệt làm tròn giá trị số với định dạng chuỗi để hiển thị.
10. Không suy ra scale hoặc mode tiền tệ chỉ từ việc một currency thường hiển thị hai chữ số.

`RoundingMode` biến quy tắc làm tròn thành lựa chọn tường minh trong phép tính. Khi hiểu hướng làm tròn, trường hợp tie, scale và precision, ứng dụng có thể tạo kết quả nhất quán, kiểm thử được và phù hợp với hợp đồng dữ liệu. Với các phép tính decimal quan trọng, hãy xác định cả đầu vào, điểm làm tròn và mode như một phần của thiết kế nghiệp vụ.

## Tài liệu API tham khảo

- [RoundingMode — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
- [BigDecimal — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [MathContext — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
