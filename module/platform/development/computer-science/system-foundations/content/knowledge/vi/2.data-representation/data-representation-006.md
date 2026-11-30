# Số dấu phẩy động IEEE 754: biểu diễn, độ chính xác và làm tròn

Máy tính lưu số nguyên bằng các bit theo một quy tắc hữu hạn. Với số thực, vấn đề khó hơn: có vô hạn số thực nhưng mỗi định dạng chỉ có hữu hạn bit. IEEE 754 giải quyết bài toán này bằng cách biểu diễn số theo dạng dấu, số mũ và phần trị (significand), đồng thời quy định cách làm tròn, xử lý số rất lớn/rất nhỏ và các giá trị đặc biệt.

Vì vậy, số dấu phẩy động (floating-point) thường là **xấp xỉ có kiểm soát** của số thực toán học. Các phép cộng, trừ, nhân, chia và chuyển đổi kiểu có thể làm tròn kết quả. Hiểu cách biểu diễn và làm tròn giúp giải thích vì sao 0.1 + 0.2 có thể không bằng chính xác 0.3, vì sao thứ tự cộng làm thay đổi kết quả, và vì sao một phép tính có thể tràn số hoặc mất độ chính xác.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này nối biểu diễn nhị phân với kiến trúc CPU, bộ nhớ, trình biên dịch và hành vi chương trình. Ta sẽ phân tích binary32 và binary64, số chuẩn hóa và phi chuẩn hóa, ULP và machine epsilon, các chế độ rounding, sai số số học, giá trị đặc biệt và cách viết chương trình số học ổn định.

## 1. Vì sao cần biểu diễn dấu phẩy động?

Số nguyên có thể biểu diễn chính xác trong một miền hữu hạn. Nhưng khoa học, đồ họa, mô phỏng, xử lý tín hiệu và học máy thường cần số có phần lẻ hoặc độ lớn thay đổi trên nhiều bậc.

Một cách biểu diễn số thực là fixed-point: dành một số bit cố định cho phần nguyên và phần lẻ. Cách này hữu ích khi miền giá trị và độ phân giải đã biết, nhưng khó bao phủ đồng thời số rất nhỏ và số rất lớn.

Floating-point dùng ý tưởng tương tự ký pháp khoa học thập phân:

\[
6.25 \times 10^3
\]

Trong nhị phân, số được biểu diễn theo dạng:

\[
(-1)^s \times significand \times 2^{exponent}
\]

Số mũ cho phép dấu phẩy nhị phân dịch chuyển, nên một định dạng có thể biểu diễn số rất nhỏ và số rất lớn. Đổi lại, khoảng cách giữa hai số biểu diễn được không cố định: gần 0 có thể rất nhỏ, còn ở độ lớn lớn hơn thì khoảng cách tăng.

IEEE 754 định nghĩa các định dạng nhị phân và thập phân, các phép toán, quy tắc làm tròn và xử lý ngoại lệ. Trong phần lớn chương trình phổ thông, float thường tương ứng binary32 và double thường tương ứng binary64, nhưng ngôn ngữ và nền tảng có thể có quy tắc riêng; hãy kiểm tra kiểu và ABI của môi trường cụ thể.

## 2. Cấu trúc một số IEEE 754 dạng nhị phân

Một số binary floating-point thông thường gồm ba trường:

- **Sign bit (s):** dấu của số, 0 là dương và 1 là âm.
- **Exponent field (E):** số mũ được lưu dưới dạng biased exponent.
- **Fraction field (F):** các bit phần lẻ của significand.

~~~text
Binary32 — 32 bit
+---+----------------+-------------------------------+
| s | exponent (8)   | fraction (23)                 |
+---+----------------+-------------------------------+
 1 bit    8 bit                 23 bit

Binary64 — 64 bit
+---+----------------------+---------------------------------------------+
| s | exponent (11)        | fraction (52)                               |
+---+----------------------+---------------------------------------------+
 1 bit       11 bit                      52 bit
~~~

Với số chuẩn hóa (normal), bit 1 đứng trước dấu phẩy nhị phân được ngầm định, nên significand có độ chính xác lớn hơn số bit fraction được lưu một bit. Bit 1 ngầm định này không áp dụng cho số phi chuẩn hóa (subnormal).

## 3. Binary32 và binary64

Hai định dạng nhị phân phổ biến có cấu trúc sau:

| Thuộc tính | Binary32 (float thường gặp) | Binary64 (double thường gặp) |
|---|---:|---:|
| Tổng số bit | 32 | 64 |
| Sign | 1 bit | 1 bit |
| Exponent | 8 bit | 11 bit |
| Fraction được lưu | 23 bit | 52 bit |
| Precision của significand chuẩn hóa | 24 bit | 53 bit |
| Exponent bias | 127 | 1023 |
| Số chữ số thập phân có thể round-trip bảo đảm (thường gọi max_digits10) | 9 | 17 |

Binary32 thường có khoảng 6–9 chữ số thập phân có nghĩa tùy cách chuyển đổi; binary64 thường có khoảng 15–17. Con số 9 và 17 là số chữ số thập phân đủ để chuyển một giá trị nhị phân sang chuỗi rồi đọc lại mà khôi phục đúng giá trị nhị phân ban đầu khi dùng quy tắc chuyển đổi phù hợp.

### Biased exponent

Exponent được lưu bằng cách cộng bias vào số mũ thực e:

\[
E = e + bias
\]

Do đó:

\[
e = E - bias
\]

Binary32 dùng bias 127; binary64 dùng bias 1023. Cách lưu này cho phép exponent field được xem như một số không dấu trong các trường hợp chuẩn hóa, đồng thời dành các giá trị biên cho zero, subnormal, infinity và NaN.

## 4. Công thức giá trị của số chuẩn hóa

Với binary32, khi exponent field nằm từ 1 đến 254, giá trị là:

\[
x = (-1)^s \times (1.F)_2 \times 2^{E-127}
\]

Trong đó (1.F)₂ có bit 1 đứng trước dấu phẩy nhị phân và 23 bit fraction đứng sau.

Với binary64, công thức tương tự:

\[
x = (-1)^s \times (1.F)_2 \times 2^{E-1023}
\]

Bit 1 ngầm định được gọi là hidden bit hoặc implicit leading bit. Nó giúp binary32 có 24 bit significand precision dù chỉ lưu 23 bit fraction; binary64 có 53 bit precision dù chỉ lưu 52 bit fraction.

### Ví dụ: biểu diễn 13,25

Đổi phần nguyên và phần lẻ sang nhị phân:

\[
13_{10} = 1101_2
\]

\[
0.25_{10} = 0.01_2
\]

Vì vậy:

\[
13.25_{10} = 1101.01_2 = 1.10101_2 \times 2^3
\]

Đối với binary32:

- Sign s = 0.
- Số mũ thực e = 3, nên exponent field E = 3 + 127 = 130 = 10000010₂.
- Fraction là các bit sau hidden bit: 10101, rồi thêm các số 0 cho đủ 23 bit.

~~~text
0 | 10000010 | 10101000000000000000000
~~~

Bit pattern này tương ứng 0x41540000. Vì 13,25 có biểu diễn nhị phân hữu hạn, binary32 và binary64 đều biểu diễn chính xác giá trị này.

## 5. Số chuẩn hóa, số phi chuẩn hóa và vùng gần 0

Exponent field có các giá trị đặc biệt. Với binary32:

- E = 1..254: số chuẩn hóa.
- E = 0: zero hoặc subnormal.
- E = 255: infinity hoặc NaN.

Với binary64, các khoảng tương ứng là 1..2046, 0 và 2047.

### Số chuẩn hóa (normal)

Số chuẩn hóa dùng hidden bit 1. Với binary32, exponent thực của số chuẩn hóa chạy từ -126 đến +127. Giá trị dương chuẩn hóa nhỏ nhất là \(2^{-126}\); giá trị hữu hạn lớn nhất là:

\[
(2 - 2^{-23}) \times 2^{127}
\]

Với binary64, exponent thực chạy từ -1022 đến +1023. Giá trị dương chuẩn hóa nhỏ nhất là \(2^{-1022}\); giá trị hữu hạn lớn nhất là:

\[
(2 - 2^{-52}) \times 2^{1023}
\]

### Số phi chuẩn hóa (subnormal)

Khi exponent field bằng 0 và fraction khác 0, hidden bit không còn là 1 mà là 0. Giá trị được tính:

\[
x = (-1)^s \times (0.F)_2 \times 2^{1-bias}
\]

Subnormal cho phép biểu diễn những giá trị nhỏ hơn số chuẩn hóa dương nhỏ nhất, với khoảng cách đều nhau gần 0. Đây là cơ chế **gradual underflow**: độ lớn có thể giảm dần qua các số subnormal thay vì nhảy thẳng từ số chuẩn hóa nhỏ nhất về zero.

| Đại lượng dương | Binary32 | Binary64 |
|---|---:|---:|
| Số chuẩn hóa nhỏ nhất | \(2^{-126}\) | \(2^{-1022}\) |
| Số subnormal nhỏ nhất | \(2^{-149}\) | \(2^{-1074}\) |
| Số hữu hạn lớn nhất | \((2-2^{-23})2^{127}\) | \((2-2^{-52})2^{1023}\) |

Subnormal có ít bit có nghĩa hơn normal nên độ chính xác tương đối giảm khi tiến gần 0. Một số CPU hoặc chế độ tối ưu có thể bật flush-to-zero (FTZ) hoặc denormals-are-zero (DAZ), khiến số subnormal được xử lý như zero ở một số phép toán. Điều này có thể cải thiện hiệu năng trên một số nền tảng nhưng thay đổi hành vi số học; không nên giả định mọi môi trường đều dùng chế độ này.

## 6. Zero, infinity và NaN

IEEE 754 dành các mẫu bit đặc biệt để biểu diễn những kết quả mà số thực hữu hạn không thể mô tả thuận tiện.

### Hai số zero có dấu

Exponent và fraction đều bằng 0 tạo ra zero. Có hai mẫu bit:

- +0: sign bit 0.
- -0: sign bit 1.

Trong phép so sánh thông thường, +0 == -0 là true. Tuy nhiên, dấu có thể quan sát được trong một số phép toán:

\[
1/(+0) = +\infty, \qquad 1/(-0) = -\infty
\]

Signed zero hữu ích trong số học dấu phẩy động phức, giới hạn và một số thuật toán số. Không nên dùng so sánh bằng để phân biệt hai zero; có thể dùng hàm kiểm tra sign bit nếu thật sự cần.

### Infinity

Exponent field toàn bit 1 và fraction bằng 0 tạo infinity dương hoặc âm tùy sign bit. Infinity có thể xuất hiện do overflow hoặc phép chia một số hữu hạn khác 0 cho zero trong chế độ IEEE mặc định.

Một số quy tắc thường gặp:

- Số hữu hạn dương chia cho +0 tạo +∞ và cờ divide-by-zero.
- Số hữu hạn âm chia cho +0 tạo -∞.
- Một số hữu hạn chia cho infinity thường cho signed zero.
- ∞ cộng một số hữu hạn vẫn là infinity cùng dấu.
- ∞ - ∞ là phép toán không hợp lệ và tạo NaN trong chế độ mặc định.

### NaN — Not a Number

Exponent field toàn bit 1 và fraction khác 0 tạo NaN. NaN thường xuất hiện từ phép toán không có kết quả số thực hợp lệ, ví dụ 0/0, ∞-∞ hoặc căn bậc hai của số âm trong phép toán real-valued.

NaN có thể là quiet NaN (qNaN) hoặc signaling NaN (sNaN). qNaN lan truyền qua nhiều phép toán mà không nhất thiết tạo trap; sNaN được thiết kế để báo lỗi khi được sử dụng trong phép toán. Một số bit fraction có thể mang payload để hỗ trợ chẩn đoán, nhưng cách sử dụng payload phụ thuộc nền tảng và thư viện.

Các quy tắc so sánh cần nhớ:

- NaN không bằng chính nó: NaN == NaN là false.
- NaN != NaN là true.
- Các phép so sánh thứ tự như <, >, <=, >= với NaN thường trả false.
- Cần kiểm tra NaN bằng isnan() hoặc hàm tương đương, không dùng x == x làm cách kiểm tra duy nhất trong mã tối ưu.

## 7. Vì sao 0,1 không có biểu diễn nhị phân hữu hạn?

Một phân số tối giản có biểu diễn nhị phân hữu hạn khi mẫu số của nó là lũy thừa của 2. Ví dụ:

\[
0.5 = \frac{1}{2} = 0.1_2
\]

\[
0.25 = \frac{1}{4} = 0.01_2
\]

Nhưng:

\[
0.1 = \frac{1}{10} = \frac{1}{2\times5}
\]

Mẫu số còn thừa thừa số 5, nên biểu diễn nhị phân lặp vô hạn:

\[
0.1_{10} = 0.00011001100110011\ldots_2
\]

Binary32 hoặc binary64 chỉ giữ được hữu hạn bit fraction, vì vậy phải làm tròn đến giá trị biểu diễn được gần nhất.

### Giá trị được lưu gần đúng

Với binary32, số gần 0,1 thường có bit pattern 0x3DCCCCCD và giá trị chính xác của bit pattern đó là:

\[
0.100000001490116119384765625
\]

Với binary64, số gần 0,1 có bit pattern 0x3FB999999999999A; giá trị chính xác của bit pattern đó là:

\[
0.1000000000000000055511151231257827021181583404541015625
\]

Khi in ra, thư viện thường chọn chuỗi thập phân ngắn nhất có thể đọc lại thành đúng bit pattern. Vì vậy màn hình có thể chỉ hiện 0.1, dù giá trị lưu trong bộ nhớ không bằng chính xác phân số một phần mười.

Ví dụ thường gặp:

~~~c
#include <stdio.h>

int main(void) {
    printf("%.17g\n", 0.1 + 0.2);
    return 0;
}
~~~

Trên môi trường dùng binary64 và quy tắc làm tròn phổ biến, chương trình thường in 0.30000000000000004. Hai literal 0.1 và 0.2 đã được làm tròn khi chuyển sang binary64; phép cộng tiếp tục làm tròn tổng chính xác của hai giá trị nhị phân đã lưu.

## 8. Chuyển đổi thập phân sang nhị phân và làm tròn

Khi chương trình đọc literal hoặc parse chuỗi "0.1" thành binary floating-point, runtime/compiler phải tìm giá trị biểu diễn được gần nhất theo định dạng đích và rounding mode. Quá trình này không phải đơn giản là cắt bớt các bit ở cuối; nó phải xét các bit bị loại bỏ để quyết định làm tròn lên hay xuống.

Một quy trình khái quát:

1. Phân tích dấu, phần nguyên, phần lẻ và số mũ thập phân.
2. Chuyển giá trị sang dạng nhị phân hoặc dùng phép tính số nguyên chính xác để xác định vị trí giữa các số biểu diễn được.
3. Chuẩn hóa significand và xác định exponent.
4. Giữ số bit precision mà định dạng cho phép.
5. Xem các bit bị loại bỏ và quyết định kết quả theo rounding mode.
6. Xử lý carry nếu làm tròn khiến significand vượt ngưỡng và cần tăng exponent.

Ví dụ 13,25 có biểu diễn nhị phân hữu hạn nên không cần bỏ bit có nghĩa. Ngược lại, 0,1 có chuỗi bit lặp vô hạn nên binary32/binary64 phải chọn một giá trị gần nhất.

### Round-trip và chuỗi thập phân

Một chuỗi thập phân có thể được in với đủ chữ số để khi parse lại tạo đúng cùng giá trị floating-point. Đây là tính chất round-trip. Nếu chỉ in ít chữ số, hai giá trị nhị phân khác nhau có thể cùng hiển thị thành một chuỗi ngắn và không thể khôi phục chính xác bit pattern ban đầu.

Khi ghi dữ liệu trao đổi, cần chọn định dạng serialization có quy tắc chuyển đổi rõ ràng. JSON biểu diễn số dưới dạng văn bản thập phân; việc parse vào binary32/binary64 vẫn có thể làm tròn. Nếu cần bảo toàn chính xác bit pattern, có thể dùng định dạng nhị phân quy định rõ kiểu, độ rộng và byte order, hoặc dùng chuỗi thập phân round-trip phù hợp.

## 9. Rounding modes và round-to-nearest, ties-to-even

Khi kết quả chính xác nằm giữa hai giá trị biểu diễn được, IEEE 754 cần quy tắc chọn giá trị nào. Các chế độ làm tròn phổ biến gồm:

| Chế độ | Hành vi |
|---|---|
| Round to nearest, ties to even | Chọn giá trị gần nhất; nếu đúng giữa hai giá trị thì chọn giá trị có bit significand cuối cùng chẵn |
| Round toward zero | Bỏ phần vượt quá về phía 0 |
| Round toward +∞ | Làm tròn theo hướng dương vô cực |
| Round toward -∞ | Làm tròn theo hướng âm vô cực |

IEEE 754 cũng định nghĩa roundTiesToAway trong các phiên bản hiện đại của chuẩn. Tuy nhiên, round-to-nearest, ties-to-even là chế độ mặc định phổ biến cho các phép toán binary floating-point trên CPU thông dụng.

### Tại sao ties-to-even?

Nếu luôn làm tròn trường hợp hòa lên trên, sai số có thể thiên lệch theo một hướng khi lặp lại nhiều phép tính. Ties-to-even chọn kết quả có chữ số cuối của significand chẵn, giúp giảm thiên lệch có hệ thống trong nhiều tình huống.

Khi làm tròn số thập phân về số nguyên theo ties-to-even:

- 2.5 làm tròn thành 2.
- 3.5 làm tròn thành 4.
- -2.5 làm tròn thành -2.
- -3.5 làm tròn thành -4.

Đây là ví dụ về quy tắc hòa; hàm round() trong từng ngôn ngữ có thể dùng quy tắc khác với rounding mode phần cứng. Ví dụ, một số hàm thư viện làm tròn nửa ra xa 0. Hãy phân biệt hàm làm tròn ở API ngôn ngữ với rounding mode của phép toán IEEE 754.

### Guard, round và sticky bits

Phần cứng có thể giữ thêm các bit ngoài precision đích để quyết định làm tròn:

- **Guard bit:** bit đầu tiên bị loại bỏ.
- **Round bit:** bit tiếp theo.
- **Sticky bit:** OR của tất cả các bit còn lại bị loại bỏ.

Các bit này giúp phân biệt trường hợp nhỏ hơn nửa ULP, đúng nửa ULP và lớn hơn nửa ULP. Từ đó, bộ làm tròn chọn kết quả phù hợp rounding mode. Đây là cách giải thích khái niệm; thiết kế mạch thực tế có thể dùng các cấu trúc tương đương.

## 10. Precision, ULP và machine epsilon

**Precision** mô tả số bit có nghĩa mà định dạng giữ được. Binary32 có 24 bit significand precision; binary64 có 53 bit.

**ULP (Unit in the Last Place)** là khoảng cách giữa hai giá trị floating-point kề nhau tại một vùng độ lớn. Với định dạng có p bit precision, trong khoảng [2^e, 2^(e+1)), khoảng cách giữa hai số chuẩn hóa kề nhau là:

\[
ULP = 2^{e-(p-1)}
\]

Do đó, ULP thay đổi theo exponent. Gần 1, khoảng cách giữa 1 và số kế tiếp lớn hơn là:

| Định dạng | Số kế tiếp sau 1 | Khoảng cách tại 1 |
|---|---|---:|
| Binary32 | \(1 + 2^{-23}\) | \(2^{-23}\) |
| Binary64 | \(1 + 2^{-52}\) | \(2^{-52}\) |

**Machine epsilon** thường được định nghĩa là khoảng cách từ 1 đến số floating-point lớn hơn 1 nhỏ nhất:

\[
\epsilon_{32}=2^{-23}, \qquad \epsilon_{64}=2^{-52}
\]

Trong phân tích sai số với round-to-nearest, người ta thường dùng **unit roundoff** u, bằng một nửa epsilon:

\[
u_{32}=2^{-24}, \qquad u_{64}=2^{-53}
\]

Với một phép toán được làm tròn đúng, kết quả chính xác hữu hạn và chuẩn hóa, đồng thời không overflow/underflow, mô hình sai số tương đối thường dùng là:

\[
fl(x)=x(1+\delta), \qquad |\delta|\leq u
\]

Trong đó fl(x) là kết quả sau làm tròn và u là unit roundoff của định dạng. Mô hình này giúp phân tích sai số của thuật toán, nhưng không áp dụng máy móc cho kết quả subnormal, overflow, NaN hoặc mọi chuỗi phép toán dài.

Không nên nhầm machine epsilon với sai số tối đa của mọi phép tính. Epsilon mô tả khoảng cách gần 1; ULP thay đổi theo độ lớn; sai số thực tế còn phụ thuộc dữ liệu, thuật toán, số phép toán và rounding mode.

## 11. Vì sao cộng hai số rất khác độ lớn có thể làm mất số nhỏ?

Một định dạng chỉ có hữu hạn bit significand. Nếu hai số có exponent chênh lệch lớn, khi cộng chúng, significand của số nhỏ phải được dịch phải để căn chỉnh exponent. Những bit thấp có thể bị loại bỏ khi làm tròn.

Ví dụ trong binary64, ở độ lớn \(10^{16}\), khoảng cách giữa các số biểu diễn được đã lớn hơn 1. Vì vậy, phép cộng 1e16 + 1 có thể cho kết quả đúng bằng 1e16: số 1 quá nhỏ để làm thay đổi bit pattern ở độ lớn đó.

~~~c
#include <stdio.h>

int main(void) {
    double large = 1e16;
    double result = large + 1.0;
    printf("large  = %.17g\n", large);
    printf("result = %.17g\n", result);
    printf("equal  = %d\n", result == large);
    return 0;
}
~~~

Trên hệ thống dùng binary64 với chế độ làm tròn thông dụng, kết quả thường cho thấy result == large. Phép cộng không sai theo quy tắc floating-point; nó làm tròn kết quả chính xác về giá trị biểu diễn được gần nhất.

## 12. Phép toán floating-point không có tính kết hợp

Trong số học thực, phép cộng có tính kết hợp:

\[
(a+b)+c = a+(b+c)
\]

Với floating-point, mỗi phép toán có thể làm tròn trung gian. Vì vậy, đổi thứ tự tính có thể làm thay đổi kết quả.

Ví dụ trong binary64:

~~~c
double a = 1e20;
double x = (a + -a) + 3.0;
double y = a + (-a + 3.0);
~~~

- Với x, a + -a triệt tiêu thành 0, sau đó cộng 3 cho kết quả 3.
- Với y, -a + 3 làm mất phần 3 khi làm tròn ở độ lớn rất lớn; kết quả trung gian gần như -a, rồi cộng a cho 0.

Do đó, x và y có thể khác nhau dù biểu thức toán học tương đương. Tính không kết hợp cũng xuất hiện trong phép nhân, phép cộng dồn và các phép toán hỗn hợp.

### Song song hóa phép cộng

Khi compiler hoặc thư viện chia tổng thành nhiều phần rồi cộng kết quả theo cây, thứ tự cộng thay đổi. Kết quả có thể khác phiên bản tuần tự nhưng vẫn nằm trong sai số cho phép của ứng dụng. Nếu cần tính tái lập bit-for-bit, cần cố định thứ tự reduction, rounding mode, kiến trúc và các tùy chọn tối ưu hóa phù hợp.

## 13. Catastrophic cancellation và cách viết biểu thức ổn định

Cancellation xảy ra khi trừ hai số gần bằng nhau. Các chữ số có nghĩa đầu bị triệt tiêu, khiến sai số tương đối của kết quả có thể lớn.

Ví dụ:

\[
\sqrt{x+1}-\sqrt{x}
\]

Khi x rất lớn, hai căn bậc hai gần nhau. Nếu mỗi căn đã được làm tròn, phép trừ có thể mất nhiều chữ số có nghĩa. Dùng phép biến đổi đại số:

\[
\sqrt{x+1}-\sqrt{x}
=\frac{(x+1)-x}{\sqrt{x+1}+\sqrt{x}}
=\frac{1}{\sqrt{x+1}+\sqrt{x}}
\]

Biểu thức bên phải tránh trừ hai số gần bằng nhau và thường ổn định hơn khi x lớn.

Không phải mọi cancellation đều có thể tránh. Một số bài toán bản chất nhạy với sai số đầu vào; khi đó cần phân tích condition number của bài toán và chọn thuật toán có sai số số học phù hợp.

## 14. Overflow, underflow và gradual underflow

### Overflow

Overflow xảy ra khi kết quả có độ lớn vượt quá giá trị hữu hạn lớn nhất của định dạng. Trong chế độ round-to-nearest phổ biến, kết quả thường trở thành infinity có dấu và cờ overflow/inexact được đặt. Với rounding mode hướng về 0, kết quả có thể là giá trị hữu hạn lớn nhất cùng dấu thay vì infinity.

Ví dụ, nhân một số binary32 gần cực đại với 2 có thể overflow. Chương trình cần kiểm tra kết quả hữu hạn nếu phép tính có thể vượt miền giá trị.

### Underflow

Underflow liên quan đến kết quả có độ lớn rất nhỏ, nằm dưới miền số chuẩn hóa. Subnormal cho phép giữ các giá trị nhỏ hơn số normal nhỏ nhất với độ chính xác giảm dần. Khi kết quả quá nhỏ để biểu diễn, nó có thể làm tròn thành zero.

Underflow thường được báo khi kết quả rất nhỏ đồng thời không chính xác theo quy tắc IEEE; việc đặt cờ còn phụ thuộc định nghĩa tininess và cách triển khai. Một kết quả subnormal chính xác không nhất thiết luôn đặt cờ underflow.

### Gradual underflow

Gradual underflow tạo vùng chuyển tiếp giữa normal và zero bằng các số subnormal. Điều này giúp một số phép trừ hoặc thuật toán gần 0 giữ được tính liên tục tốt hơn. Tuy nhiên, subnormal có thể chậm hơn trên một số vi kiến trúc hoặc bị chế độ FTZ/DAZ xử lý đặc biệt.

## 15. Các ngoại lệ IEEE 754

IEEE 754 định nghĩa năm nhóm ngoại lệ số học phổ biến:

| Ngoại lệ | Ví dụ | Hành vi mặc định thường gặp |
|---|---|---|
| Invalid operation | 0/0, ∞-∞, căn số âm trong miền real | Tạo NaN và đặt cờ invalid |
| Division by zero | Số hữu hạn khác 0 chia cho 0 | Tạo infinity có dấu và đặt cờ divide-by-zero |
| Overflow | Kết quả lớn hơn miền hữu hạn | Tạo infinity hoặc giá trị cực đại tùy rounding mode; đặt cờ overflow và thường cả inexact |
| Underflow | Kết quả rất nhỏ, không chính xác | Có thể tạo subnormal hoặc zero và đặt cờ underflow theo quy tắc chuẩn |
| Inexact | Kết quả chính xác không biểu diễn được trong định dạng | Trả kết quả đã làm tròn và đặt cờ inexact |

Ở chế độ mặc định, nhiều môi trường không dừng chương trình khi có ngoại lệ mà trả kết quả đặc biệt và đặt sticky flag. Một số ngôn ngữ/thư viện cho phép kiểm tra, xóa hoặc thay đổi trạng thái ngoại lệ; một số nền tảng cũng hỗ trợ trap để chuyển điều khiển khi ngoại lệ xảy ra.

Không nên nhầm ngoại lệ IEEE 754 với exception của ngôn ngữ lập trình. Ví dụ, phép chia số nguyên cho 0 trong C có hành vi không xác định; phép chia floating-point có thể tạo infinity và cờ divide-by-zero theo môi trường IEEE.

## 16. Fused multiply-add (FMA)

FMA tính biểu thức a × b + c với một lần làm tròn cuối cùng, thay vì làm tròn tích a × b trước rồi mới cộng c:

\[
fma(a,b,c)=round(a\times b+c)
\]

Trong đó phép nhân và cộng được thực hiện với độ chính xác trung gian đủ theo định nghĩa FMA trước khi làm tròn một lần về định dạng đích.

FMA thường giảm sai số so với hai phép toán tách rời và có thể nhanh hơn trên CPU hỗ trợ. Tuy nhiên, kết quả có thể khác biểu thức a*b+c nếu biểu thức đó được thực hiện thành hai bước làm tròn. Compiler có thể contraction hai phép toán thành FMA tùy ngôn ngữ, cờ biên dịch và quy tắc cho phép.

Nếu ứng dụng yêu cầu kết quả tái lập chính xác, hãy xác định có cho phép FMA/contraction hay không và dùng cùng quy tắc trên các nền tảng so sánh.

## 17. Cộng dồn chính xác hơn: pairwise sum và Kahan summation

Khi cộng rất nhiều số có độ lớn khác nhau, sai số làm tròn tích lũy có thể đáng kể. Một cách đơn giản là cộng theo cặp (pairwise summation), giúp giảm độ sâu của chuỗi cộng tuần tự. Một cách khác là Kahan summation, dùng biến bù để giữ lại phần nhỏ bị mất trong lần cộng trước.

Ví dụ Kahan bằng C:

~~~c
#include <stddef.h>

double kahan_sum(const double *values, size_t count) {
    double sum = 0.0;
    double compensation = 0.0;

    for (size_t i = 0; i < count; ++i) {
        double y = values[i] - compensation;
        double t = sum + y;
        compensation = (t - sum) - y;
        sum = t;
    }

    return sum;
}
~~~

Kahan không làm mọi phép tính trở nên chính xác tuyệt đối. Nó cải thiện một số dạng tổng bằng cách theo dõi sai số bị mất; thuật toán có thể không phù hợp hoặc không mang lại lợi ích trong mọi trường hợp. Pairwise sum, compensated summation hoặc accumulator có độ chính xác cao nên được chọn theo kích thước dữ liệu và yêu cầu sai số.

## 18. So sánh số dấu phẩy động

Không nên mặc định so sánh bằng (==) giữa hai kết quả floating-point được tạo bởi các chuỗi phép toán khác nhau. Sai số làm tròn có thể khiến hai giá trị toán học dự kiến bằng nhau lệch vài ULP.

Một cách kiểm tra gần bằng thường kết hợp sai số tuyệt đối và tương đối:

\[
|a-b| \leq \max(absTol, relTol\times\max(|a|,|b|))
\]

- absTol phù hợp khi giá trị gần 0 hoặc có một đơn vị sai số tuyệt đối có ý nghĩa trong miền bài toán.
- relTol phù hợp khi sai số cần tỷ lệ theo độ lớn của giá trị.
- Cần xử lý riêng NaN và infinity trước khi áp dụng công thức.
- Không dùng một epsilon cố định cho mọi miền giá trị; tolerance phải xuất phát từ yêu cầu bài toán.

Ví dụ trong C:

~~~c
#include <math.h>
#include <stdbool.h>

bool nearly_equal(double a, double b,
                  double abs_tol, double rel_tol) {
    if (a == b) return true;       // gồm cả +0 và -0; infinity cùng dấu
    if (!isfinite(a) || !isfinite(b)) return false;

    double diff = fabs(a - b);
    double scale = fmax(fabs(a), fabs(b));
    return diff <= fmax(abs_tol, rel_tol * scale);
}
~~~

Hàm ví dụ này cần được gọi với tolerance phù hợp miền ứng dụng. Nó không thay thế phân tích sai số và không nên được dùng để che lỗi thuật toán.

## 19. Tiền tệ và dữ liệu cần chính xác thập phân

Binary floating-point phù hợp với nhiều bài toán đo lường và mô phỏng, nhưng thường không phải lựa chọn tốt để biểu diễn số tiền cần quy tắc thập phân chính xác.

Ví dụ, 0.1 không có biểu diễn nhị phân hữu hạn. Nếu cộng nhiều giá trị tiền bằng binary floating-point, sai số nhỏ có thể tích lũy hoặc khiến kết quả ở ranh giới làm tròn khác kỳ vọng nghiệp vụ.

Các cách biểu diễn thường dùng:

- **Integer minor units:** lưu số tiền theo đơn vị nhỏ nhất như đồng, xu hoặc cent bằng số nguyên; cần quy định rõ số chữ số thập phân và cách xử lý tiền tệ có đơn vị nhỏ khác nhau.
- **Decimal floating-point:** dùng định dạng thập phân hoặc thư viện decimal khi cần biểu diễn chính xác các phân số thập phân phổ biến và quy tắc rounding nghiệp vụ.
- **Rational/fixed-point:** dùng phân số hoặc số nguyên có scale cố định khi miền dữ liệu và phép toán cho phép.

Ngay cả khi dùng decimal, vẫn cần định nghĩa rõ rounding mode, scale, thời điểm làm tròn và cách xử lý thuế/phí. Độ chính xác biểu diễn không tự động quyết định quy tắc kế toán.

## 20. Quan sát bit pattern trong chương trình

Khi debug, có thể xem bit pattern của một số để xác định sign, exponent và fraction. Trong C, dùng memcpy để sao chép biểu diễn sang kiểu số nguyên cùng kích thước, tránh aliasing không hợp lệ:

~~~c
#include <float.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if FLT_RADIX != 2 || FLT_MANT_DIG != 24 || FLT_MAX_EXP != 128
#error "This example requires a binary32-compatible float"
#endif

_Static_assert(sizeof(float) == sizeof(uint32_t),
               "float and uint32_t must have the same size");

int main(void) {
    float value = 13.25f;
    uint32_t bits;
    memcpy(&bits, &value, sizeof bits);
    printf("bits = 0x%08x\n", bits);
    return 0;
}
~~~

Trên hệ thống dùng binary32 tương thích IEEE 754, bit pattern của 13,25 là 0x41540000. Các kiểm tra ở đầu ví dụ xác nhận một số đặc tính cần thiết của float; nếu cần bảo đảm tuân thủ IEEE 754 đầy đủ, vẫn phải xác nhận ABI và nền tảng. Khi phân tích dữ liệu ở mức byte, cần phân biệt thứ tự bit của định dạng với byte order trong RAM.

Trong C++20 có thể dùng std::bit_cast<uint32_t>(value) khi hai kiểu có cùng kích thước và đáp ứng yêu cầu trivially copyable. Trong Python, struct.pack/struct.unpack có thể chuyển giữa float và bytes theo định dạng chỉ định.

## 21. Định dạng in và parse số

Một giá trị floating-point có thể được hiển thị bằng nhiều chuỗi thập phân khác nhau. Ví dụ cùng một bit pattern binary64 có thể in với 6, 15 hoặc 17 chữ số; các chuỗi ngắn có thể không round-trip về đúng bit pattern.

Trong C:

~~~c
printf("%.6f\n", value);   // cố định 6 chữ số sau dấu thập phân
printf("%.17g\n", value); // đủ chữ số thường cần cho binary64 round-trip
~~~

%f và %g có quy tắc hiển thị khác nhau. %.17g là lựa chọn thường dùng để hiển thị đủ chữ số cho binary64, nhưng không phải định dạng serialization tối ưu về độ ngắn. Các thuật toán shortest-round-trip có thể tạo chuỗi ngắn hơn mà vẫn khôi phục đúng giá trị.

Khi parse dữ liệu, hãy xác định locale và quy tắc dấu thập phân. Một số hàm theo locale có thể dùng dấu phẩy thay dấu chấm; dữ liệu giao tiếp giữa hệ thống thường cần định dạng locale-independent.

## 22. Những lỗi thường gặp khi làm việc với floating-point

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| float lưu mọi số thập phân với độ chính xác tuyệt đối | Binary32 lưu giá trị nhị phân gần nhất; nhiều phân số thập phân lặp vô hạn trong nhị phân |
| double loại bỏ hoàn toàn sai số | Binary64 tăng precision và range nhưng vẫn hữu hạn |
| Machine epsilon là sai số tối đa của mọi phép toán | Epsilon là khoảng cách từ 1 đến số kế tiếp; sai số phụ thuộc độ lớn, thuật toán và phép toán |
| Hai biểu thức cộng tương đương luôn cho cùng kết quả | Mỗi bước có thể làm tròn, nên floating-point addition không kết hợp |
| So sánh a == b luôn phù hợp cho kết quả tính toán | Nên chọn tolerance theo miền bài toán; xử lý riêng NaN và infinity |
| -0 và +0 luôn hoàn toàn giống nhau | Chúng so sánh bằng nhau nhưng dấu có thể ảnh hưởng một số phép toán |
| NaN lớn hơn hoặc nhỏ hơn mọi số | So sánh thứ tự với NaN là unordered và thường trả false |
| Tăng precision giải quyết mọi vấn đề số học | Thuật toán không ổn định hoặc dữ liệu đầu vào nhạy vẫn có thể gây sai số lớn |
| In 0.1 chứng minh giá trị lưu chính xác bằng 1/10 | Chuỗi in có thể là biểu diễn ngắn nhất round-trip của một giá trị nhị phân gần 0,1 |
| FMA luôn cho cùng kết quả với phép nhân rồi cộng riêng | FMA chỉ làm tròn một lần, nên có thể khác hai phép toán tách rời |

## 23. Checklist phân tích một phép tính floating-point

- [ ] Kiểu dữ liệu là binary32, binary64 hay định dạng khác?
- [ ] Số đầu vào có biểu diễn nhị phân hữu hạn không?
- [ ] Có chuyển đổi từ decimal text sang binary và làm tròn ở bước nào?
- [ ] Giá trị nằm trong miền normal, subnormal hay có thể overflow?
- [ ] Precision và ULP tại độ lớn hiện tại là bao nhiêu?
- [ ] Rounding mode có phải round-to-nearest, ties-to-even không?
- [ ] Phép toán trung gian có bị làm tròn riêng hay được kết hợp bằng FMA?
- [ ] Thứ tự cộng dồn hoặc reduction có thay đổi kết quả không?
- [ ] Có phép trừ hai số gần nhau gây cancellation không?
- [ ] Có cần kiểm tra NaN, infinity, signed zero hoặc cờ ngoại lệ không?
- [ ] Tolerance so sánh có dựa trên đơn vị và sai số cho phép của bài toán không?
- [ ] Định dạng in/serialization có đủ chữ số để round-trip không?

## 24. Kết nối với CPU, bộ nhớ và trình biên dịch

CPU thực hiện các phép toán floating-point bằng các đơn vị số học chuyên dụng như FPU hoặc execution unit vector/SIMD. Các thanh ghi chứa bit pattern của binary32/binary64; phần cứng giải mã sign, exponent và significand, thực hiện phép toán, chuẩn hóa kết quả rồi làm tròn về định dạng đích. Các cờ ngoại lệ có thể được ghi vào trạng thái floating-point của CPU.

Trình biên dịch ảnh hưởng đến kết quả qua lựa chọn precision, thứ tự phép toán, vectorization, FMA contraction và các tùy chọn tối ưu hóa giả định về số học. Một số tùy chọn fast math cho phép biến đổi biểu thức mạnh hơn, có thể bỏ qua một số quy tắc về NaN, infinity, signed zero hoặc thứ tự làm tròn. Vì vậy, kết quả có thể khác khi đổi compiler, cờ tối ưu hóa hoặc kiến trúc.

IEEE 754 cung cấp hợp đồng để các hệ thống xử lý số nhị phân nhất quán hơn, nhưng lập trình viên vẫn cần chọn thuật toán phù hợp và hiểu miền sai số chấp nhận được. Khi một kết quả bất ngờ xuất hiện, hãy lần theo **bit pattern đầu vào, precision, rounding mode, các bước làm tròn trung gian và miền giá trị**. Đó là cách nối biểu diễn dữ liệu ở mức bit với hành vi số học mà chương trình quan sát được.
