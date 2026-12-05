# Ý nghĩa của HALF_UP, HALF_DOWN và HALF_EVEN

## 1. Vì sao phải chọn chế độ làm tròn?

Số thập phân thường có nhiều chữ số hơn mức mà một nghiệp vụ cần lưu hoặc hiển thị. Ví dụ, hệ thống có thể tính giá trị nội bộ với bốn chữ số sau dấu thập phân nhưng hóa đơn chỉ ghi hai chữ số. Khi giảm số chữ số, chương trình phải quyết định phần bị loại sẽ ảnh hưởng kết quả như thế nào.

Java cung cấp enum `RoundingMode` để biểu diễn chính sách làm tròn. Ba chế độ thường cần phân biệt là:

- `HALF_UP`: tại điểm đúng giữa hai kết quả gần nhất, làm tròn ra xa số 0.
- `HALF_DOWN`: tại điểm đúng giữa, làm tròn về phía số 0.
- `HALF_EVEN`: tại điểm đúng giữa, chọn kết quả có chữ số cuối cùng được giữ lại là số chẵn.

Ba chế độ đều chọn số gần nhất khi phần bị loại nhỏ hơn hoặc lớn hơn nửa đơn vị. Khác biệt chỉ xuất hiện ở trường hợp tie, tức giá trị nằm chính xác giữa hai kết quả có thể biểu diễn ở scale hoặc precision đích.

Các đoạn mã trong bài là snippet tập trung vào quy tắc đang minh họa. Khi biên dịch độc lập, thêm import phù hợp; các kiểu thường dùng gồm `java.math.BigDecimal`, `java.math.MathContext`, `java.math.RoundingMode` và `java.util.Locale`.

## 2. Rounding diễn ra ở độ chính xác nào?

Trước khi chọn mode, cần xác định đang làm tròn theo:

- **Scale:** số chữ số sau dấu thập phân, ví dụ giữ hai chữ số.
- **Precision:** tổng số chữ số có nghĩa, ví dụ giữ bốn chữ số có nghĩa.

Ví dụ, làm tròn `123.456` về scale 2 cho kết quả có hai chữ số sau dấu thập phân. Làm tròn theo precision 4 giữ bốn chữ số có nghĩa, nên vị trí dấu thập phân phụ thuộc độ lớn của số.

`BigDecimal.setScale(...)` dùng scale. `BigDecimal.round(MathContext)` dùng precision. Cả hai có thể nhận một `RoundingMode`, nhưng ý nghĩa vị trí làm tròn khác nhau.

Không chọn HALF_UP/HALF_DOWN/HALF_EVEN trước khi biết quy tắc đích: hai chữ số thập phân, ba chữ số có nghĩa hay một đơn vị nghiệp vụ khác.

## 3. Quy tắc chung của các chế độ HALF

Giả sử ta làm tròn đến một vị trí đích. Có ba trường hợp:

| Phần bị loại | Kết quả với các mode HALF |
| --- | --- |
| Nhỏ hơn nửa đơn vị đích | Chọn giá trị gần hơn về phía số 0 |
| Lớn hơn nửa đơn vị đích | Chọn giá trị gần hơn theo hướng ra xa số 0 |
| Chính xác bằng nửa đơn vị đích | Áp dụng quy tắc riêng của HALF_UP, HALF_DOWN hoặc HALF_EVEN |

Ví dụ làm tròn đến số nguyên:

- 2.4 nằm gần 2 hơn 3 nên cả ba mode cho 2.
- 2.6 nằm gần 3 hơn 2 nên cả ba mode cho 3.
- 2.5 nằm đúng giữa 2 và 3 nên ba mode có thể khác nhau.

Với số âm, “ra xa số 0” và “về phía số 0” vẫn giữ nguyên ý nghĩa. Không diễn giải UP là luôn tăng số theo hướng dương hoặc DOWN là luôn giảm số theo hướng âm.

## 4. HALF_UP: trường hợp đúng giữa làm tròn ra xa số 0

`RoundingMode.HALF_UP` chọn số gần nhất. Nếu phần bị loại đúng bằng nửa đơn vị, nó làm tròn lên theo độ lớn, tức ra xa số 0.

Ví dụ làm tròn đến số nguyên:

| Giá trị | Kết quả HALF_UP |
| ---: | ---: |
| 2.4 | 2 |
| 2.5 | 3 |
| 2.6 | 3 |
| -2.4 | -2 |
| -2.5 | -3 |
| -2.6 | -3 |

Ở số âm, kết quả -3 có độ lớn lớn hơn -2, nên đây vẫn là làm tròn ra xa số 0. HALF_UP thường được hiểu là “tie away from zero”, không phải “luôn cộng 1”.

Ví dụ với BigDecimal:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("2.5");

BigDecimal rounded =
        value.setScale(0, RoundingMode.HALF_UP);

System.out.println(rounded); // 3
~~~

## 5. HALF_DOWN: trường hợp đúng giữa làm tròn về số 0

`RoundingMode.HALF_DOWN` cũng chọn số gần nhất. Nếu phần bị loại đúng bằng nửa đơn vị, nó chọn kết quả gần số 0 hơn.

| Giá trị | Kết quả HALF_DOWN |
| ---: | ---: |
| 2.4 | 2 |
| 2.5 | 2 |
| 2.6 | 3 |
| -2.4 | -2 |
| -2.5 | -2 |
| -2.6 | -3 |

Với 2.5, kết quả là 2; với -2.5, kết quả là -2. Cả hai đều đi về phía số 0 tại điểm tie.

Ví dụ:

~~~java
BigDecimal value = new BigDecimal("-2.5");

BigDecimal rounded =
        value.setScale(0, RoundingMode.HALF_DOWN);

System.out.println(rounded); // -2
~~~

HALF_DOWN không có nghĩa là mọi phần thập phân đều bị cắt về 0. Với 2.6, số gần nhất vẫn là 3; với -2.6, số gần nhất vẫn là -3. Quy tắc hướng về 0 chỉ áp dụng khi đúng tie.

## 6. HALF_EVEN: trường hợp đúng giữa chọn chữ số cuối chẵn

`RoundingMode.HALF_EVEN` chọn số gần nhất. Nếu phần bị loại đúng bằng nửa đơn vị, nó chọn kết quả có chữ số cuối cùng được giữ lại là số chẵn.

Ví dụ làm tròn đến số nguyên:

| Giá trị | Hai lựa chọn ở điểm tie | Kết quả HALF_EVEN |
| ---: | ---: | ---: |
| 2.5 | 2 hoặc 3 | 2 |
| 3.5 | 3 hoặc 4 | 4 |
| -2.5 | -2 hoặc -3 | -2 |
| -3.5 | -3 hoặc -4 | -4 |

Ở 2.5, chọn 2 vì chữ số cuối được giữ là chẵn. Ở 3.5, chọn 4 vì 4 chẵn. Quy tắc tương tự áp dụng với số âm.

~~~java
BigDecimal first = new BigDecimal("2.5");
BigDecimal second = new BigDecimal("3.5");

System.out.println(first.setScale(0, RoundingMode.HALF_EVEN));  // 2
System.out.println(second.setScale(0, RoundingMode.HALF_EVEN)); // 4
~~~

HALF_EVEN thường được gọi là “banker's rounding”, nhưng tên gọi đó không có nghĩa mọi ngân hàng, hệ thống kế toán hoặc quy định tiền tệ đều bắt buộc dùng mode này. Chính sách thực tế phải lấy từ hợp đồng nghiệp vụ và quy định áp dụng.

## 7. Bảng so sánh ba mode tại các điểm tie

Bảng dưới đây làm tròn đến số nguyên. Các giá trị đều nằm chính xác giữa hai số nguyên:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN |
| ---: | ---: | ---: | ---: |
| 1.5 | 2 | 1 | 2 |
| 2.5 | 3 | 2 | 2 |
| 3.5 | 4 | 3 | 4 |
| 4.5 | 5 | 4 | 4 |
| -1.5 | -2 | -1 | -2 |
| -2.5 | -3 | -2 | -2 |
| -3.5 | -4 | -3 | -4 |
| -4.5 | -5 | -4 | -4 |

Có thể quan sát:

- HALF_UP chọn kết quả xa 0 hơn ở mọi tie.
- HALF_DOWN chọn kết quả gần 0 hơn ở mọi tie.
- HALF_EVEN chọn kết quả chẵn, nên hướng làm tròn thay đổi theo chữ số cuối đang giữ.

Đây là khác biệt cốt lõi. Với giá trị không nằm đúng giữa, cả ba đều chọn cùng một số gần nhất.

## 8. Ví dụ làm tròn đến hai chữ số thập phân

Trong nghiệp vụ tiền hoặc tỷ lệ, thường cần giữ hai chữ số sau dấu thập phân. Các ví dụ sau cho thấy tie phụ thuộc chữ số cuối được giữ:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN | Giải thích HALF_EVEN |
| ---: | ---: | ---: | ---: | --- |
| 1.245 | 1.25 | 1.24 | 1.24 | Chữ số giữ lại là 4, chẵn |
| 1.255 | 1.26 | 1.25 | 1.26 | Chữ số giữ lại là 5, lẻ nên tăng thành 6 |
| 1.265 | 1.27 | 1.26 | 1.26 | Chữ số giữ lại là 6, chẵn |
| 1.275 | 1.28 | 1.27 | 1.28 | Chữ số giữ lại là 7, lẻ nên tăng thành 8 |
| -1.245 | -1.25 | -1.24 | -1.24 | Chữ số giữ lại là 4, chẵn |
| -1.255 | -1.26 | -1.25 | -1.26 | Chữ số giữ lại là 5, lẻ nên tăng độ lớn đến 6 |

Điểm tie là khi phần bị loại đúng nửa đơn vị ở scale đích. Ví dụ 1.245 làm tròn đến hai chữ số thập phân nằm giữa 1.24 và 1.25.

Nếu input là 1.2451, phần bị loại lớn hơn nửa đơn vị nên các mode HALF đều chọn 1.25. Nếu input là 1.2449, cả ba chọn 1.24.

## 9. Cách dùng setScale với RoundingMode

`BigDecimal.setScale(newScale, roundingMode)` trả về một BigDecimal có scale được yêu cầu. BigDecimal immutable nên giá trị ban đầu không bị sửa.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("1.255");

BigDecimal up = amount.setScale(2, RoundingMode.HALF_UP);
BigDecimal down = amount.setScale(2, RoundingMode.HALF_DOWN);
BigDecimal even = amount.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(up);   // 1.26
System.out.println(down); // 1.25
System.out.println(even); // 1.26
System.out.println(amount); // 1.255, không thay đổi
~~~

Khi tăng scale, chẳng hạn từ 2 lên 4, BigDecimal có thể thêm các số 0 mà không cần làm tròn. Khi giảm scale và phải loại bỏ chữ số khác 0, mode quyết định kết quả.

Nếu gọi `setScale(2)` mà việc giảm scale cần làm tròn, overload không có mode yêu cầu kết quả chính xác và có thể ném ArithmeticException. Khi nghiệp vụ cho phép làm tròn, hãy truyền mode tường minh.

## 10. HALF_EVEN dựa vào chữ số được giữ ở scale đích

Để áp dụng HALF_EVEN, không nhìn chữ số 5 bị loại rồi luôn tăng hoặc luôn giữ. Cần xem hai kết quả gần nhất ở scale đích:

- 1.245 đến scale 2 nằm giữa 1.24 và 1.25; chữ số cuối của 1.24 là 4 nên chọn 1.24.
- 1.255 đến scale 2 nằm giữa 1.25 và 1.26; chữ số cuối của 1.25 là 5 nên chọn 1.26.
- 1.265 đến scale 2 nằm giữa 1.26 và 1.27; chữ số cuối của 1.26 là 6 nên chọn 1.26.

“Chẵn” ở đây là chữ số cuối cùng được giữ lại trong biểu diễn tại độ chính xác đích, không phải kiểm tra toàn bộ số có phải số chẵn hay không.

Các số 0 ở cuối và scale của BigDecimal cũng có thể ảnh hưởng cách diễn giải vị trí chữ số. Hãy xác định scale đích trước khi áp dụng quy tắc.

## 11. Phần bị loại không phải lúc nào cũng là đúng tie

Chỉ khi phần bị loại chính xác bằng nửa đơn vị thì HALF_UP, HALF_DOWN và HALF_EVEN mới khác nhau. Một chữ số 5 xuất hiện ở giữa chuỗi không đủ để kết luận là tie nếu còn chữ số khác 0 phía sau.

~~~java
BigDecimal tie = new BigDecimal("1.2450");
BigDecimal above = new BigDecimal("1.2451");
BigDecimal below = new BigDecimal("1.2449");

System.out.println(tie.setScale(2, RoundingMode.HALF_EVEN));   // 1.24
System.out.println(above.setScale(2, RoundingMode.HALF_EVEN)); // 1.25
System.out.println(below.setScale(2, RoundingMode.HALF_EVEN)); // 1.24
~~~

1.2450 vẫn đúng tie vì phần sau chữ số 5 chỉ có số 0. 1.2451 lớn hơn tie nên làm tròn lên; 1.2449 nhỏ hơn tie nên làm tròn xuống.

Khi kiểm tra test case, cần tạo dữ liệu decimal chính xác và phân biệt tie thật với giá trị chỉ gần tie.

## 12. Làm tròn số âm

Các mode HALF đối xứng theo độ lớn quanh 0:

- HALF_UP: tie ra xa 0.
- HALF_DOWN: tie về 0.
- HALF_EVEN: tie chọn chữ số cuối chẵn, không phụ thuộc dấu.

Ví dụ:

~~~java
BigDecimal negative = new BigDecimal("-1.255");

System.out.println(negative.setScale(2, RoundingMode.HALF_UP));   // -1.26
System.out.println(negative.setScale(2, RoundingMode.HALF_DOWN)); // -1.25
System.out.println(negative.setScale(2, RoundingMode.HALF_EVEN)); // -1.26
~~~

Không dùng suy luận “làm tròn lên” theo trục số học mà quên dấu. Với số âm, đi xa số 0 có nghĩa là giá trị nhỏ hơn về mặt số học, ví dụ -1.26 thay vì -1.25.

Các trường hợp âm cần có trong unit test, nhất là hoàn tiền, số dư điều chỉnh và chênh lệch.

## 13. Phân biệt các mode HALF với UP, DOWN, CEILING và FLOOR

Các mode không thuộc nhóm HALF có quy tắc khác:

| Mode | Quy tắc |
| --- | --- |
| UP | Khi phải bỏ chữ số, luôn làm tròn ra xa 0 |
| DOWN | Khi phải bỏ chữ số, luôn làm tròn về 0 |
| CEILING | Làm tròn về dương vô cùng |
| FLOOR | Làm tròn về âm vô cùng |
| HALF_UP | Gần nhất; tie ra xa 0 |
| HALF_DOWN | Gần nhất; tie về 0 |
| HALF_EVEN | Gần nhất; tie chọn chữ số cuối chẵn |
| UNNECESSARY | Không cho phép làm tròn; nếu cần làm tròn thì báo lỗi |

Ví dụ với scale 0:

| Input | UP | DOWN | CEILING | FLOOR |
| ---: | ---: | ---: | ---: | ---: |
| 2.1 | 3 | 2 | 3 | 2 |
| -2.1 | -3 | -2 | -2 | -3 |

UP và DOWN không có nghĩa là ceiling và floor. UP/DOWN được định nghĩa theo khoảng cách với 0; CEILING/FLOOR được định nghĩa theo hướng trên/dưới của trục số.

## 14. HALF mode với MathContext precision

`MathContext` quy định precision và rounding mode. Khi gọi `BigDecimal.round(MathContext)`, precision là tổng số chữ số có nghĩa cần giữ.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("1.245");

MathContext halfUp =
        new MathContext(3, RoundingMode.HALF_UP);
MathContext halfDown =
        new MathContext(3, RoundingMode.HALF_DOWN);
MathContext halfEven =
        new MathContext(3, RoundingMode.HALF_EVEN);

System.out.println(value.round(halfUp));   // 1.25
System.out.println(value.round(halfDown)); // 1.24
System.out.println(value.round(halfEven)); // 1.24
~~~

Với precision 3, 1.245 được làm tròn còn ba chữ số có nghĩa. Kết quả tình cờ giống ví dụ scale 2, nhưng hai khái niệm không đồng nhất.

Ví dụ số 12345 với precision 3 sẽ được làm tròn theo ba chữ số có nghĩa, trong khi setScale(2) giữ hai chữ số sau dấu thập phân. Hãy chọn API theo yêu cầu nghiệp vụ.

## 15. Chia số không có biểu diễn thập phân hữu hạn

Một phép chia như 1/3 có kết quả thập phân vô hạn tuần hoàn. `BigDecimal.divide(divisor)` không có mode sẽ ném ArithmeticException nếu kết quả chính xác không thể biểu diễn bằng decimal hữu hạn.

Có thể chỉ định scale và mode:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal halfUp =
        one.divide(three, 4, RoundingMode.HALF_UP);
BigDecimal halfDown =
        one.divide(three, 4, RoundingMode.HALF_DOWN);
BigDecimal halfEven =
        one.divide(three, 4, RoundingMode.HALF_EVEN);

System.out.println(halfUp);   // 0.3333
System.out.println(halfDown); // 0.3333
System.out.println(halfEven); // 0.3333
~~~

Trong ví dụ này, chữ số bị loại không phải tie, nên cả ba mode cho cùng kết quả. Khác biệt giữa các mode chỉ xuất hiện nếu chữ số bị loại tạo đúng trường hợp nửa đơn vị.

Ví dụ 1 chia 8 cho kết quả đúng tie khi giữ hai chữ số thập phân:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");

System.out.println(one.divide(eight, 2, RoundingMode.HALF_UP));   // 0.13
System.out.println(one.divide(eight, 2, RoundingMode.HALF_DOWN)); // 0.12
System.out.println(one.divide(eight, 2, RoundingMode.HALF_EVEN)); // 0.12
~~~

0.125 nằm giữa 0.12 và 0.13. HALF_EVEN chọn 0.12 vì chữ số cuối được giữ lại là 2, một chữ số chẵn.

Nếu cần precision thay vì scale cố định, dùng overload `divide(divisor, MathContext)` với MathContext đã định nghĩa rõ.

## 16. Làm tròn ở bước nào trong quy trình nghiệp vụ?

Chính sách làm tròn gồm cả mode lẫn thời điểm áp dụng. Hai quy trình sau có thể cho kết quả khác nhau:

- Làm tròn từng dòng rồi cộng các dòng đã làm tròn.
- Cộng giá trị đầy đủ trước, sau đó làm tròn tổng.

Ví dụ hai khoản đều bằng 0.005, làm tròn đến hai chữ số:

~~~java
BigDecimal first = new BigDecimal("0.005");
BigDecimal second = new BigDecimal("0.005");

BigDecimal lineRounded =
        first.setScale(2, RoundingMode.HALF_UP)
             .add(second.setScale(2, RoundingMode.HALF_UP));

BigDecimal totalRounded =
        first.add(second).setScale(2, RoundingMode.HALF_UP);

System.out.println(lineRounded); // 0.02
System.out.println(totalRounded); // 0.01
~~~

Kết quả khác nhau vì mỗi dòng bị làm tròn riêng trước khi cộng. Không có một lựa chọn đúng cho mọi hệ thống; hợp đồng nghiệp vụ phải quy định rõ làm tròn theo dòng, theo tổng, theo thuế hay tại ranh giới ghi sổ.

Không làm tròn lặp đi lặp lại qua nhiều tầng nếu chưa có lý do nghiệp vụ. Giữ độ chính xác cần thiết trong các bước trung gian rồi làm tròn tại điểm được quy định.

## 17. Vì sao HALF_EVEN thường được dùng để giảm thiên lệch ở tie?

Nếu một hệ thống có rất nhiều giá trị nằm đúng giữa hai mức, HALF_UP luôn đẩy tie ra xa 0. Qua nhiều phép tính, điều đó có thể tạo thiên lệch theo hướng tăng độ lớn.

HALF_EVEN phân phối tie theo chữ số cuối đang giữ: khi chữ số đó chẵn thì giữ, khi lẻ thì chọn số kế tiếp có chữ số chẵn. Điều này giúp giảm thiên lệch có hệ thống trong một số phân bố dữ liệu và chuỗi phép làm tròn.

Tuy nhiên, HALF_EVEN không bảo đảm tổng sai số bằng 0 cho mọi tập dữ liệu. Nó cũng không tự động phù hợp với mọi quy định tài chính. Cần chọn mode theo chính sách nghiệp vụ, đặc tính dữ liệu và yêu cầu pháp lý áp dụng.

## 18. BigDecimal phải được tạo từ nguồn decimal chính xác

Nếu muốn kiểm tra tie, hãy tạo BigDecimal từ chuỗi:

~~~java
BigDecimal exact = new BigDecimal("1.245");
BigDecimal rounded =
        exact.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(rounded); // 1.24
~~~

Tránh dùng `new BigDecimal(1.245)` khi mong muốn một giá trị decimal đúng bằng 1.245. Literal double được biểu diễn theo nhị phân và có thể không nằm chính xác tại tie decimal.

Nếu dữ liệu ban đầu là văn bản hoặc decimal từ database, hãy giữ nguồn decimal đó. `BigDecimal.valueOf(double)` thường dễ dự đoán hơn constructor nhận double vì dùng biểu diễn thập phân chuẩn của double, nhưng không thể khôi phục thông tin đã mất nếu phép tính trước đó đã dùng double.

## 19. Làm tròn khi định dạng hiển thị không thay đổi giá trị gốc

Formatter hoặc NumberFormat có thể làm tròn phần chuỗi được hiển thị. Việc đó không đồng nghĩa BigDecimal trong bộ nhớ đã được chuẩn hóa theo scale nghiệp vụ.

~~~java
import java.util.Locale;

BigDecimal amount = new BigDecimal("1.245");

String display = String.format(Locale.US, "%.2f", amount);
BigDecimal stored = amount;

System.out.println(display); // Chuỗi hiển thị theo quy tắc Formatter
System.out.println(stored);  // 1.245, giá trị gốc vẫn giữ nguyên
~~~

Nếu nghiệp vụ yêu cầu lưu hai chữ số, hãy gọi `setScale(2, mode)` và lưu kết quả trả về. Nếu chỉ cần hiển thị hai chữ số, chọn formatter phù hợp và locale rõ ràng.

Không dùng số chữ số trong chuỗi hiển thị để suy ra scale của giá trị đã lưu.

## 20. UNNECESSARY để phát hiện trường hợp không được phép làm tròn

`RoundingMode.UNNECESSARY` yêu cầu phép chuyển đổi phải chính xác. Nếu phải bỏ chữ số khác 0, Java ném ArithmeticException.

~~~java
BigDecimal exact = new BigDecimal("12.340");

System.out.println(exact.setScale(
        2, RoundingMode.UNNECESSARY)); // 12.34

BigDecimal needsRounding = new BigDecimal("12.345");

needsRounding.setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException
~~~

Mode này hữu ích khi dữ liệu đầu vào được kỳ vọng đã tuân theo scale, chẳng hạn một trường tiền phải có tối đa hai chữ số thập phân. Nó giúp phát hiện dữ liệu vi phạm thay vì âm thầm làm tròn.

Nếu scale lớn hơn hiện tại, việc thêm số 0 không làm thay đổi giá trị và không cần rounding. Nếu scale nhỏ hơn nhưng chỉ loại các số 0 ở cuối, vẫn có thể giảm scale chính xác.

## 21. Kiểm thử các trường hợp tie và non-tie

Một bộ test cần bao gồm:

| Nhóm | Ví dụ đến scale 2 | Điều cần xác minh |
| --- | --- | --- |
| Dưới tie | 1.2449 | Cả ba chọn 1.24 |
| Tie, chữ số giữ chẵn | 1.245 | HALF_EVEN giữ 1.24 |
| Tie, chữ số giữ lẻ | 1.255 | HALF_EVEN chọn 1.26 |
| Trên tie | 1.2451 | Cả ba chọn 1.25 |
| Tie âm | -1.255 | Kiểm tra hướng theo dấu |
| Có số 0 phía sau tie | 1.2450 | Vẫn là tie chính xác |
| Số nguyên âm | -2.5 | Phân biệt về 0 và xa 0 |
| Không cần làm tròn | 12.340 đến scale 2 | UNNECESSARY thành công |
| Bắt buộc làm tròn | 12.345 đến scale 2 | UNNECESSARY ném lỗi |

Test nên so sánh BigDecimal bằng `compareTo` nếu chỉ quan tâm giá trị số học. Nếu scale là một phần của hợp đồng, kiểm tra cả `scale()` hoặc dùng `equals` với kỳ vọng scale rõ ràng.

Không chỉ kiểm tra các số dương kết thúc bằng .5. Số âm và trường hợp scale khác nhau thường bộc lộ lỗi hiểu sai chính sách.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ HALF_UP luôn tăng giá trị | Số âm bị diễn giải sai | Hiểu “up” là ra xa số 0 tại tie |
| Nghĩ HALF_DOWN luôn cắt phần lẻ | Các giá trị không tie bị làm tròn sai | Chỉ tie mới áp dụng hướng về 0 |
| Nghĩ HALF_EVEN luôn làm tròn xuống | Bỏ qua chữ số cuối đang giữ | Chọn kết quả có chữ số cuối chẵn |
| Nhìn thấy chữ số 5 là kết luận tie | Giá trị có chữ số khác 0 phía sau có thể lớn hơn nửa | Xét toàn bộ phần bị loại |
| Nhầm scale với precision | Làm tròn sai vị trí | Dùng setScale cho số chữ số thập phân, MathContext cho chữ số có nghĩa |
| Dùng double để tạo test tie decimal | Giá trị nhị phân có thể lệch khỏi tie | Tạo BigDecimal từ chuỗi |
| Chỉ làm tròn khi format nhưng lưu giá trị thô | Dữ liệu lưu khác chính sách nghiệp vụ | setScale tại ranh giới nghiệp vụ |
| Làm tròn từng dòng và tổng theo hai quy tắc khác nhau | Tổng có thể lệch | Quy định rõ thời điểm làm tròn |
| Chọn HALF_EVEN chỉ vì tên “banker's rounding” | Không đáp ứng chính sách thực tế | Theo hợp đồng và quy định áp dụng |
| Gọi setScale không mode khi cần bỏ chữ số khác 0 | ArithmeticException ngoài dự kiến | Truyền RoundingMode tường minh |
| Dùng UNNECESSARY khi dữ liệu có phần lẻ dư | Lỗi runtime | Chỉ dùng khi yêu cầu chính xác tuyệt đối |

## 23. Bài tập thực hành

**Bài tập 1 — Bảng tie số nguyên.** Tính kết quả của 1.5, 2.5, 3.5, -1.5 và -2.5 theo HALF_UP, HALF_DOWN, HALF_EVEN. Giải thích chữ số chẵn được chọn.

**Bài tập 2 — Scale 2.** Dùng BigDecimal từ chuỗi để làm tròn 1.245, 1.255, 1.265 và 1.275 đến scale 2. So sánh ba mode.

**Bài tập 3 — Phần bị loại.** So sánh 1.2450, 1.2451 và 1.2449. Xác định trường hợp nào là tie thật.

**Bài tập 4 — Số âm.** Làm tròn -1.245 và -1.255 bằng ba mode. Giải thích “ra xa số 0” khác “tăng giá trị số học” như thế nào.

**Bài tập 5 — Scale và precision.** So sánh setScale(2, mode) với round(new MathContext(3, mode)) trên 12345.678. Giải thích hai vị trí đích.

**Bài tập 6 — Chia 1/3.** Thực hiện divide với scale 4 và từng HALF mode. Tạo thêm một phép chia có kết quả tie ở chữ số đích để quan sát khác biệt.

**Bài tập 7 — Làm tròn từng dòng.** Tính hai khoản 0.005, so sánh làm tròn từng khoản trước khi cộng với cộng trước rồi làm tròn. Xác định chính sách nào hợp đồng nghiệp vụ yêu cầu.

**Bài tập 8 — UNNECESSARY.** Dùng setScale với UNNECESSARY cho 12.340 và 12.345 ở scale 2. Giải thích trường hợp thành công và trường hợp ném ArithmeticException.

**Bài tập 9 — Kiểm thử regression.** Tạo bảng test gồm số dương, số âm, tie, non-tie, scale khác nhau và giá trị có trailing zero. Kiểm tra cả giá trị và scale.

## 24. Ghi nhớ

- HALF_UP, HALF_DOWN và HALF_EVEN đều chọn số gần nhất; chúng chỉ khác nhau khi phần bị loại đúng nửa đơn vị.
- HALF_UP làm tròn tie ra xa số 0; HALF_DOWN làm tròn tie về số 0.
- HALF_EVEN chọn kết quả có chữ số cuối được giữ lại là số chẵn, áp dụng cho cả số dương và âm.
- Một chữ số 5 không tự động có nghĩa là tie; phải xét toàn bộ phần bị loại và vị trí scale/precision đích.
- `setScale` làm tròn theo số chữ số sau dấu thập phân; `MathContext` và `round` làm tròn theo tổng số chữ số có nghĩa.
- `BigDecimal` immutable; giữ kết quả trả về từ setScale/round thay vì mong object ban đầu bị sửa.
- Tạo BigDecimal từ chuỗi để kiểm tra decimal tie chính xác; tránh constructor double cho literal nghiệp vụ.
- `divide` có thể cần scale và rounding mode khi thương có biểu diễn thập phân vô hạn.
- Làm tròn khi hiển thị không thay đổi giá trị lưu trữ; làm tròn nghiệp vụ phải được thực hiện tại điểm đã quy định.
- Thời điểm làm tròn từng dòng hay làm tròn tổng có thể làm thay đổi kết quả; cần chính sách rõ ràng và test cả số âm.
- HALF_EVEN có thể giảm thiên lệch ở nhiều trường hợp tie nhưng không phải quy định bắt buộc cho mọi lĩnh vực; luôn theo hợp đồng nghiệp vụ và quy định áp dụng.
- Dùng UNNECESSARY khi muốn phát hiện việc giảm scale/precision mà buộc phải làm tròn.

