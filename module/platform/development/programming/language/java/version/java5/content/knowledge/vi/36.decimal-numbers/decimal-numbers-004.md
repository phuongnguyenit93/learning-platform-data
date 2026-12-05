# Ý nghĩa của UP, DOWN, CEILING và FLOOR

`BigDecimal` cho phép làm tròn số thập phân theo một quy tắc được chỉ định rõ. Bốn giá trị `RoundingMode.UP`, `DOWN`, `CEILING` và `FLOOR` đều có thể bỏ các chữ số ở phần bị giảm scale, nhưng hướng làm tròn khác nhau:

- `UP` luôn đi xa số 0.
- `DOWN` luôn đi về phía số 0.
- `CEILING` đi về phía dương vô cực.
- `FLOOR` đi về phía âm vô cực.

Điểm dễ nhầm là `UP` không có nghĩa là luôn tăng giá trị số, và `DOWN` cũng không có nghĩa là luôn giảm giá trị số. Với số âm, hướng đi xa hoặc về gần số 0 khác với hướng tăng hoặc giảm trên trục số. Hiểu đúng sự khác nhau này giúp chọn quy tắc nhất quán khi làm tròn tiền, tỷ lệ, số đo hoặc kết quả phép chia.

## 1. Làm tròn xảy ra khi nào?

`BigDecimal` lưu giá trị thập phân với precision và scale. Scale cho biết vị trí dấu thập phân: scale 2 thường biểu diễn hai chữ số sau dấu thập phân. Khi gọi `setScale()` với scale nhỏ hơn scale hiện tại, một số chữ số có thể bị loại bỏ; nếu phần bị loại có chữ số khác 0, cần một quy tắc làm tròn.

Ví dụ:

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal rounded = amount.setScale(2, RoundingMode.DOWN);

System.out.println(rounded); // 12.34
```

Trong ví dụ, chữ số ở hàng phần nghìn bị bỏ. `DOWN` hướng kết quả về số 0, nên 12.345 trở thành 12.34.

Nếu tăng scale, Java thêm các chữ số 0 cần thiết và không phải làm tròn:

```java
BigDecimal value = new BigDecimal("12.3");
System.out.println(value.setScale(2)); // 12.30
```

`setScale()` trả về một `BigDecimal` mới vì BigDecimal immutable; biến ban đầu không bị sửa.

## 2. Bốn hướng làm tròn

Có thể nhớ bốn quy tắc bằng cách xác định hướng trên trục số:

| RoundingMode | Hướng | Diễn giải |
| --- | --- | --- |
| `UP` | Xa số 0 | Nếu phải bỏ chữ số khác 0, tăng độ lớn tuyệt đối của kết quả |
| `DOWN` | Về số 0 | Bỏ phần dư, giảm độ lớn tuyệt đối của kết quả |
| `CEILING` | Về dương vô cực | Chọn kết quả nhỏ nhất vẫn lớn hơn hoặc bằng giá trị chính xác |
| `FLOOR` | Về âm vô cực | Chọn kết quả lớn nhất vẫn nhỏ hơn hoặc bằng giá trị chính xác |

`UP` và `DOWN` dựa trên khoảng cách tới số 0. `CEILING` và `FLOOR` dựa trên thứ tự số học. Vì vậy, hai cặp này trùng kết quả với số dương trong nhiều trường hợp nhưng có thể cho kết quả khác nhau với số âm.

## 3. So sánh bằng số dương và số âm

Giả sử cần giảm scale xuống một chữ số thập phân:

```java
BigDecimal positive = new BigDecimal("2.13");
BigDecimal negative = new BigDecimal("-2.13");

System.out.println(positive.setScale(1, RoundingMode.UP));      // 2.2
System.out.println(positive.setScale(1, RoundingMode.DOWN));    // 2.1
System.out.println(positive.setScale(1, RoundingMode.CEILING)); // 2.2
System.out.println(positive.setScale(1, RoundingMode.FLOOR));   // 2.1

System.out.println(negative.setScale(1, RoundingMode.UP));      // -2.2
System.out.println(negative.setScale(1, RoundingMode.DOWN));    // -2.1
System.out.println(negative.setScale(1, RoundingMode.CEILING)); // -2.1
System.out.println(negative.setScale(1, RoundingMode.FLOOR));   // -2.2
```

Kết quả có thể tóm tắt:

| Giá trị ban đầu | UP | DOWN | CEILING | FLOOR |
| --- | ---: | ---: | ---: | ---: |
| 2.13, scale 1 | 2.2 | 2.1 | 2.2 | 2.1 |
| -2.13, scale 1 | -2.2 | -2.1 | -2.1 | -2.2 |

Với số dương, đi xa số 0 cũng là đi lên trục số, nên `UP` trùng `CEILING`; đi về 0 cũng là đi xuống, nên `DOWN` trùng `FLOOR`.

Với số âm, đi xa số 0 là đi xuống trục số, nên `UP` trùng `FLOOR`; đi về 0 là đi lên, nên `DOWN` trùng `CEILING`.

## 4. UP: luôn đi xa số 0

`RoundingMode.UP` làm tròn ra xa số 0 nếu có phần bị loại khác 0. Nó không quan tâm phần dư lớn hay nhỏ; chỉ cần có phần dư khác 0 là độ lớn tuyệt đối của kết quả tăng lên ở đơn vị scale đang giữ.

```java
BigDecimal a = new BigDecimal("4.201");
BigDecimal b = new BigDecimal("-4.201");

System.out.println(a.setScale(2, RoundingMode.UP));  // 4.21
System.out.println(b.setScale(2, RoundingMode.UP));  // -4.21
```

Ở ví dụ này, 4.201 thành 4.21 và -4.201 thành -4.21. Kết quả âm nhỏ hơn giá trị ban đầu trên trục số, nhưng độ lớn tuyệt đối lớn hơn.

`UP` có thể phù hợp khi quy tắc nghiệp vụ yêu cầu không đánh giá thấp độ lớn của một đại lượng sau khi giảm độ chính xác. Tuy nhiên, làm tròn ra xa số 0 có thể tạo thiên lệch nếu áp dụng lặp lại cho nhiều khoản nhỏ; phải chọn theo chính sách nghiệp vụ, không dùng chỉ vì tên gọi.

## 5. DOWN: luôn đi về số 0

`RoundingMode.DOWN` bỏ phần dư và đi về số 0. Đây là làm tròn theo hướng cắt bỏ phần thập phân dư, không phải làm tròn đến số gần nhất:

```java
BigDecimal a = new BigDecimal("4.209");
BigDecimal b = new BigDecimal("-4.209");

System.out.println(a.setScale(2, RoundingMode.DOWN));  // 4.20
System.out.println(b.setScale(2, RoundingMode.DOWN));  // -4.20
```

Ngay cả khi chữ số bị bỏ là 9, `DOWN` vẫn không tăng chữ số cuối đang giữ. Với số âm, kết quả -4.20 lớn hơn -4.209 trên trục số vì nó gần 0 hơn.

`DOWN` hữu ích khi đặc tả yêu cầu cắt phần dư theo hướng về 0. Cần kiểm tra xem điều này có làm giá trị bị đánh giá thấp ngoài ý muốn hay không, nhất là khi xử lý số lượng, thuế, phí hoặc giới hạn tài nguyên.

## 6. CEILING: hướng về dương vô cực

`RoundingMode.CEILING` chọn giá trị làm tròn nhỏ nhất vẫn lớn hơn hoặc bằng giá trị chính xác. Với số dương có phần dư, nó tăng lên đơn vị được giữ; với số âm có phần dư, nó đi về 0:

```java
BigDecimal positive = new BigDecimal("4.201");
BigDecimal negative = new BigDecimal("-4.201");

System.out.println(positive.setScale(2, RoundingMode.CEILING)); // 4.21
System.out.println(negative.setScale(2, RoundingMode.CEILING)); // -4.20
```

Có thể hiểu `CEILING` là hướng lên trên trục số, không phải luôn tăng độ lớn tuyệt đối. Ví dụ -4.20 lớn hơn -4.201, nên đó là kết quả ceiling đúng.

`CEILING` thường được cân nhắc khi cần bảo đảm kết quả không thấp hơn giá trị chính xác, ví dụ tính số đơn vị nguyên tối thiểu cần cấp phát theo một lượng yêu cầu. Hãy xác định rõ đơn vị scale và ý nghĩa nghiệp vụ trước khi dùng.

## 7. FLOOR: hướng về âm vô cực

`RoundingMode.FLOOR` chọn giá trị làm tròn lớn nhất vẫn nhỏ hơn hoặc bằng giá trị chính xác. Với số dương có phần dư, nó đi về 0; với số âm có phần dư, nó đi xa 0:

```java
BigDecimal positive = new BigDecimal("4.201");
BigDecimal negative = new BigDecimal("-4.201");

System.out.println(positive.setScale(2, RoundingMode.FLOOR)); // 4.20
System.out.println(negative.setScale(2, RoundingMode.FLOOR)); // -4.21
```

`FLOOR` luôn hướng xuống trên trục số. Với số âm, điều này có nghĩa kết quả âm hơn, không phải gần 0 hơn.

`FLOOR` có thể phù hợp khi cần bảo đảm kết quả không vượt quá giá trị chính xác. Ví dụ, nếu chuyển một lượng tài nguyên khả dụng thành số đơn vị nguyên có thể sử dụng mà không vượt giới hạn, floor có thể là quy tắc cần xem xét.

## 8. Không nhầm UP/DOWN với CEILING/FLOOR

Tên gọi dễ gây hiểu nhầm nếu chỉ thử với số dương. Bảng sau thể hiện hướng theo dấu:

| Giá trị | UP | DOWN | CEILING | FLOOR |
| --- | --- | --- | --- | --- |
| Số dương có phần dư | Tăng độ lớn | Giảm độ lớn | Tăng giá trị | Giảm giá trị |
| Số âm có phần dư | Tăng độ lớn âm | Giảm độ lớn âm | Tăng giá trị về 0 | Giảm giá trị ra xa 0 |

Một cách kiểm tra nhanh:

- Nếu yêu cầu là “không thấp hơn giá trị chính xác”, xem xét `CEILING`.
- Nếu yêu cầu là “không cao hơn giá trị chính xác”, xem xét `FLOOR`.
- Nếu yêu cầu là “độ lớn không nhỏ đi”, xem xét `UP`.
- Nếu yêu cầu là “độ lớn không lớn lên”, xem xét `DOWN`.

Đây là cách diễn giải toán học. Quy tắc nghiệp vụ còn phải xác định scale, đơn vị, dấu của đại lượng và cách xử lý số dư.

## 9. Dùng setScale() để làm tròn theo số chữ số thập phân

`setScale(newScale, roundingMode)` tạo BigDecimal mới có scale yêu cầu:

```java
BigDecimal price = new BigDecimal("19.999");

BigDecimal up = price.setScale(2, RoundingMode.UP);
BigDecimal down = price.setScale(2, RoundingMode.DOWN);
BigDecimal ceiling = price.setScale(2, RoundingMode.CEILING);
BigDecimal floor = price.setScale(2, RoundingMode.FLOOR);

System.out.println(up);      // 20.00
System.out.println(down);    // 19.99
System.out.println(ceiling); // 20.00
System.out.println(floor);   // 19.99
```

Với số dương này, `UP` và `CEILING` cùng cho 20.00; `DOWN` và `FLOOR` cùng cho 19.99. Hãy thử thêm giá trị âm trong test để không vô tình chọn quy tắc dựa trên một trường hợp duy nhất.

`setScale()` không sửa đối tượng gốc:

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal rounded = amount.setScale(2, RoundingMode.DOWN);

System.out.println(amount);  // 12.345
System.out.println(rounded); // 12.34
```

Nếu muốn biến tham chiếu tiếp tục trỏ tới kết quả đã làm tròn, phải gán lại:

```java
amount = amount.setScale(2, RoundingMode.DOWN);
```

## 10. Dùng RoundingMode với phép chia

Phép chia thập phân có thể cho kết quả vô hạn tuần hoàn. Ví dụ 1 chia 3 không có biểu diễn thập phân hữu hạn. Dùng overload nhận scale và `RoundingMode` để quy định số chữ số giữ lại:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal down = one.divide(three, 2, RoundingMode.DOWN);
BigDecimal ceiling = one.divide(three, 2, RoundingMode.CEILING);

System.out.println(down);    // 0.33
System.out.println(ceiling); // 0.34
```

Với kết quả dương 1/3, `DOWN` giữ 0.33 và `CEILING` chọn 0.34 để không thấp hơn giá trị chính xác.

Dấu của kết quả vẫn quan trọng:

```java
BigDecimal minusOne = new BigDecimal("-1");
BigDecimal three = new BigDecimal("3");

System.out.println(minusOne.divide(three, 2, RoundingMode.UP));      // -0.34
System.out.println(minusOne.divide(three, 2, RoundingMode.DOWN));    // -0.33
System.out.println(minusOne.divide(three, 2, RoundingMode.CEILING)); // -0.33
System.out.println(minusOne.divide(three, 2, RoundingMode.FLOOR));   // -0.34
```

Nếu phép chia có kết quả thập phân hữu hạn và gọi overload chính xác `divide(divisor)`, BigDecimal có thể trả về kết quả chính xác mà không cần rounding mode. Nếu kết quả không thể biểu diễn chính xác hữu hạn, overload này ném `ArithmeticException`. Khi nghiệp vụ cho phép làm tròn, hãy chọn overload có scale và RoundingMode rõ ràng.

## 11. Phân biệt với các chế độ làm tròn đến gần nhất

`UP`, `DOWN`, `CEILING` và `FLOOR` không chọn số gần nhất. Chúng chọn hướng cố định. Các chế độ `HALF_UP`, `HALF_DOWN` và `HALF_EVEN` chọn số gần nhất, chỉ dùng quy tắc riêng khi phần bị bỏ nằm đúng giữa hai lựa chọn:

| Chế độ | Quy tắc chính |
| --- | --- |
| `UP` | Xa số 0 nếu có phần dư |
| `DOWN` | Về số 0 |
| `CEILING` | Về dương vô cực |
| `FLOOR` | Về âm vô cực |
| `HALF_UP` | Gần nhất; trường hợp giữa thì xa số 0 |
| `HALF_DOWN` | Gần nhất; trường hợp giữa thì về số 0 |
| `HALF_EVEN` | Gần nhất; trường hợp giữa thì chọn chữ số cuối chẵn |

Ví dụ 2.11 giảm về một chữ số thập phân:

```java
BigDecimal value = new BigDecimal("2.11");

System.out.println(value.setScale(1, RoundingMode.UP));       // 2.2
System.out.println(value.setScale(1, RoundingMode.DOWN));     // 2.1
System.out.println(value.setScale(1, RoundingMode.HALF_UP));  // 2.1
```

`UP` đi xa số 0 ngay khi có phần dư; `HALF_UP` chỉ đi lên khi phần dư đạt ngưỡng giữa. Không thay thế hai quy tắc cho nhau chỉ vì cùng cho một kết quả ở một số ví dụ.

## 12. UNNECESSARY và kiểm tra dữ liệu có thể biểu diễn chính xác

`RoundingMode.UNNECESSARY` yêu cầu không được làm tròn. Nếu giảm scale mà phải bỏ chữ số khác 0, Java ném `ArithmeticException`:

```java
BigDecimal exact = new BigDecimal("12.340");
BigDecimal valid = exact.setScale(2, RoundingMode.UNNECESSARY);
System.out.println(valid); // 12.34

BigDecimal inexact = new BigDecimal("12.345");
inexact.setScale(2, RoundingMode.UNNECESSARY); // ArithmeticException
```

Chế độ này hữu ích khi dữ liệu phải có độ chính xác quy định và hệ thống muốn phát hiện giá trị không thể biểu diễn ở scale đích thay vì âm thầm làm tròn.

## 13. Khởi tạo BigDecimal để phép làm tròn có ý nghĩa

Khi làm việc với số thập phân nghiệp vụ, tạo BigDecimal từ chuỗi thập phân:

```java
BigDecimal price = new BigDecimal("0.10");
```

Tránh tạo từ literal double khi mong muốn giá trị thập phân chính xác:

```java
BigDecimal risky = new BigDecimal(0.1);
BigDecimal decimal = new BigDecimal("0.1");
```

`double` lưu số nhị phân dấu phẩy động; nhiều phân số thập phân như 0.1 không biểu diễn chính xác ở dạng nhị phân. Constructor nhận double giữ giá trị nhị phân thực tế của double đó, nên kết quả BigDecimal có thể chứa nhiều chữ số ngoài mong đợi. Constructor nhận String diễn giải chính xác chuỗi thập phân đã cung cấp.

Nếu dữ liệu đến từ nguồn đã là BigDecimal, giữ nguyên giá trị đó cho đến khi áp dụng quy tắc scale theo hợp đồng nghiệp vụ.

## 14. Chọn chế độ theo yêu cầu nghiệp vụ

Không có một chế độ nào đúng cho mọi tình huống. Hãy diễn đạt yêu cầu bằng bất đẳng thức hoặc hướng sai số:

| Yêu cầu | Chế độ cần xem xét | Lý do |
| --- | --- | --- |
| Kết quả không thấp hơn giá trị chính xác | `CEILING` | Kết quả làm tròn luôn lớn hơn hoặc bằng giá trị ban đầu |
| Kết quả không cao hơn giá trị chính xác | `FLOOR` | Kết quả làm tròn luôn nhỏ hơn hoặc bằng giá trị ban đầu |
| Độ lớn không bị giảm | `UP` | Kết quả đi xa số 0 |
| Độ lớn không bị tăng | `DOWN` | Kết quả đi về số 0 |
| Phải biểu diễn chính xác ở scale đích | `UNNECESSARY` | Từ chối nếu cần loại phần khác 0 |

Trong bài toán tài chính, thuế, chiết khấu, phân bổ hoặc tính phí, quy tắc thường do tiêu chuẩn kế toán, hợp đồng hoặc quy định sản phẩm quyết định. Không tự chọn `UP` hay `DOWN` chỉ dựa trên tên gọi; kiểm tra cả số âm, số dương, giá trị sát ranh giới và cách cộng dồn nhiều kết quả đã làm tròn.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `UP` luôn tăng giá trị số | Với số âm, UP làm kết quả âm hơn | Nhớ UP là đi xa số 0 |
| Nghĩ `DOWN` luôn giảm giá trị số | Với số âm, DOWN làm kết quả gần 0 hơn | Nhớ DOWN là đi về số 0 |
| Nghĩ `CEILING` luôn tăng độ lớn | Với số âm, ceiling có thể đi về 0 | Xét hướng dương vô cực trên trục số |
| Nghĩ `FLOOR` luôn giảm độ lớn | Với số dương, floor có thể đi về 0 | Xét hướng âm vô cực trên trục số |
| Chỉ test số dương | Bỏ sót khác biệt giữa UP/DOWN và CEILING/FLOOR | Test cặp giá trị dương và âm |
| Coi UP là HALF_UP | Làm tròn sớm hơn yêu cầu | Phân biệt hướng cố định với gần nhất |
| Quên gán kết quả setScale() | Biến BigDecimal ban đầu không đổi | Gán kết quả trả về |
| Dùng divide() chính xác cho phân số tuần hoàn | Có thể nhận ArithmeticException | Chọn scale và RoundingMode theo hợp đồng |
| Dùng new BigDecimal(double) cho dữ liệu thập phân | Mang sai số nhị phân vào phép tính | Tạo từ String hoặc nguồn thập phân chính xác |
| Chọn scale mà không xác định đơn vị | Kết quả đúng cú pháp nhưng sai ý nghĩa nghiệp vụ | Quy định scale và rounding mode cùng nhau |
| Làm tròn từng bước không có chính sách | Sai số có thể tích lũy qua nhiều phép tính | Giữ độ chính xác trung gian và làm tròn ở ranh giới nghiệp vụ |

## 16. Bài tập thực hành

### Bài 1 — Phân biệt hướng

Làm tròn -3.141 về scale 2 bằng UP và DOWN cho kết quả nào?

**Đáp án:** UP cho -3.15 vì đi xa số 0; DOWN cho -3.14 vì đi về số 0.

### Bài 2 — CEILING và FLOOR

Làm tròn -3.141 về scale 2 bằng CEILING và FLOOR cho kết quả nào?

**Đáp án:** CEILING cho -3.14 vì đi về dương vô cực; FLOOR cho -3.15 vì đi về âm vô cực.

### Bài 3 — Số dương

Làm tròn 3.141 về scale 2 bằng UP, DOWN, CEILING và FLOOR.

**Đáp án:** UP = 3.15; DOWN = 3.14; CEILING = 3.15; FLOOR = 3.14.

### Bài 4 — Phần dư bằng 0

Giá trị 3.140 giảm về scale 2. Bốn chế độ có tạo kết quả khác nhau không?

**Đáp án:** không. Không có chữ số khác 0 bị loại nên cả bốn đều cho 3.14.

### Bài 5 — Chia 1 cho 3

Tính 1/3 với scale 2 bằng DOWN và CEILING.

**Đáp án:** DOWN = 0.33; CEILING = 0.34.

### Bài 6 — Yêu cầu không làm tròn

Ứng dụng cần từ chối giá trị 12.345 khi scale đích là 2. Dùng chế độ nào?

**Đáp án:** UNNECESSARY; setScale(2, UNNECESSARY) ném ArithmeticException vì phải bỏ chữ số khác 0.

### Bài 7 — Chọn theo bất đẳng thức

Một phép tính cần kết quả sau làm tròn không vượt quá giá trị chính xác, kể cả khi giá trị âm. Chế độ nào phù hợp về mặt toán học?

**Đáp án:** FLOOR, vì kết quả luôn nhỏ hơn hoặc bằng giá trị chính xác trên trục số.

## Ghi nhớ

- UP đi xa số 0; DOWN đi về số 0.
- CEILING đi về dương vô cực; FLOOR đi về âm vô cực.
- Với số dương, UP thường trùng CEILING và DOWN trùng FLOOR; với số âm, UP trùng FLOOR và DOWN trùng CEILING khi có phần dư.
- setScale() giảm scale có thể cần rounding mode; tăng scale chỉ thêm chữ số 0. BigDecimal immutable nên phải dùng giá trị trả về.
- divide() với kết quả thập phân vô hạn cần scale và rounding mode; overload chia chính xác có thể ném ArithmeticException.
- UP/DOWN/CEILING/FLOOR là các hướng cố định, không phải chế độ làm tròn đến số gần nhất.
- UNNECESSARY từ chối phép làm tròn nếu phải bỏ chữ số khác 0.
- Tạo BigDecimal từ chuỗi thập phân khi cần giá trị thập phân chính xác; tránh đưa sai số double vào phép tính.
- Chọn rounding mode theo scale, dấu, đơn vị và quy tắc nghiệp vụ; luôn kiểm thử cả số dương lẫn số âm.
