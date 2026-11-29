# Biểu diễn dấu phẩy động và giới hạn độ chính xác

Máy tính không lưu mọi số thực một cách chính xác. Một kiểu số có số bit cố định chỉ chứa hữu hạn trạng thái, trong khi ngay cả đoạn `[0, 1]` cũng có vô hạn số thực. Khi một giá trị không nằm trong tập biểu diễn được, máy phải chọn một giá trị gần đó.

Số dấu phẩy động cho phép biểu diễn các độ lớn rất khác nhau, nhưng độ phân giải thay đổi theo độ lớn. Hiểu cấu trúc này giúp giải thích vì sao `0.1 + 0.2` có thể không bằng `0.3`, vì sao cộng 1 vào một số lớn đôi khi không làm số thay đổi và vì sao in nhiều chữ số không tạo thêm độ chính xác.

Trong chương **Tính toán số**, đây là cơ sở để phân tích sai số làm tròn, đặt dung sai và lựa chọn kiểu dữ liệu phù hợp.

## 1. Ý tưởng: phần có nghĩa và số mũ

Tương tự ký hiệu khoa học thập phân:

\[
6.25\times10^3,
\]

số dấu phẩy động nhị phân được biểu diễn bằng dấu, phần có nghĩa và lũy thừa của 2. Với số chuẩn hóa khác 0, dạng khái quát là:

\[
(-1)^s\times(1.b_1b_2\ldots b_{p-1})_2\times2^e.
\]

Trong đó:

- `s` xác định dấu.
- `p` là số bit chính xác của phần có nghĩa.
- `e` quyết định thang độ lớn.

Tên “dấu phẩy động” phản ánh việc vị trí dấu phẩy nhị phân có thể dịch theo số mũ. Số mũ cho phạm vi độ lớn rộng; số bit phần có nghĩa giới hạn số chữ số đáng tin ở mỗi thang.

Cần phân biệt **phạm vi** với **độ chính xác**. Có thể lưu một số cỡ `10^300` không có nghĩa là có thể phân biệt số đó với số chỉ lớn hơn nó 1.

## 2. Vì sao một số thập phân không biểu diễn chính xác bằng nhị phân?

Một phân số đã tối giản có biểu diễn nhị phân hữu hạn khi mẫu số là một lũy thừa của 2.

Ví dụ:

\[
0.125=\frac18=(0.001)_2
\]

nên có thể biểu diễn chính xác bằng một kiểu nhị phân có đủ độ rộng.

Ngược lại:

\[
0.1=\frac1{10}
\]

có mẫu chứa thừa số 5, nên biểu diễn nhị phân kéo dài vô hạn:

\[
0.1=(0.0001100110011\ldots)_2.
\]

Kiểu máy chỉ giữ hữu hạn bit, nên giá trị lưu là một số gần `0.1`, không phải đúng phân số `1/10`.

Điều tương tự cũng xảy ra trong hệ thập phân: `1/3` không có biểu diễn thập phân hữu hạn. Không có cơ số hữu hạn nào làm mọi số hữu tỷ đều có biểu diễn hữu hạn.

Trong Java:

```java
System.out.println(0.1 + 0.2);        // 0.30000000000000004
System.out.println(0.1 + 0.2 == 0.3); // false
System.out.println(0.125 + 0.125);    // 0.25
```

Đây là hệ quả của biểu diễn và làm tròn. Nó không cho phép kết luận mọi phép cộng trên số dấu phẩy động đều sai hoặc kiểu `double` không dùng được.

## 3. Cấu trúc binary64 của kiểu double

Định dạng binary64 dùng 64 bit:

| Thành phần | Số bit | Vai trò |
| --- | --- | --- |
| Dấu `s` | 1 | Dương hoặc âm |
| Trường số mũ `E` | 11 | Số mũ có độ lệch và các mã đặc biệt |
| Trường phần lẻ `F` | 52 | Các bit sau dấu phẩy của phần có nghĩa |

### 3.1. Số chuẩn hóa

Khi \(1\le E\le2046\), giá trị là:

\[
\boxed{
(-1)^s\left(1+\frac{F}{2^{52}}\right)2^{E-1023}
}.
\]

Bit `1` đứng trước dấu phẩy không được lưu trực tiếp trong trường phần lẻ. Nhờ bit đầu ngầm định này, số chuẩn có **53 bit chính xác**, dù trường `F` chỉ có 52 bit.

### 3.2. Số dưới chuẩn

Khi `E = 0`, `F ≠ 0`, giá trị là:

\[
\boxed{(-1)^s F\,2^{-1074}}.
\]

Các giá trị này gọi là số dưới chuẩn, hay subnormal. Chúng cho phép tiến dần đến 0 thay vì nhảy thẳng từ số chuẩn dương nhỏ nhất về 0. Đổi lại, số bit có nghĩa hữu hiệu giảm khi giá trị tiến gần 0.

### 3.3. Số 0 và các giá trị đặc biệt

| Trường số mũ | Phần lẻ | Cách hiểu |
| --- | --- | --- |
| `E = 0` | `F = 0` | `+0.0` hoặc `-0.0` tùy dấu |
| `E = 2047` | `F = 0` | `+Infinity` hoặc `-Infinity` |
| `E = 2047` | `F ≠ 0` | `NaN`, giá trị không phải một số thông thường |

Vì một số mẫu bit dùng cho giá trị đặc biệt, không phải mọi tổ hợp bit đều biểu diễn một số thực hữu hạn.

## 4. Các giới hạn cần biết

| Đại lượng binary64 | Giá trị |
| --- | --- |
| Độ chính xác của số chuẩn | 53 bit nhị phân |
| Số chuẩn dương nhỏ nhất | \(2^{-1022}\approx2.2251\times10^{-308}\) |
| Số dương nhỏ nhất khác 0 | \(2^{-1074}\approx4.9407\times10^{-324}\) |
| Số hữu hạn lớn nhất | \((2-2^{-52})2^{1023}\approx1.7977\times10^{308}\) |
| Khoảng cách từ 1 đến số lớn hơn kế tiếp | \(2^{-52}\approx2.2204\times10^{-16}\) |

Trong Java:

```java
System.out.println(Double.MIN_NORMAL);
System.out.println(Double.MIN_VALUE);
System.out.println(Double.MAX_VALUE);
```

`Double.MIN_VALUE` là số **dương** nhỏ nhất khác 0, không phải số âm có trị tuyệt đối lớn nhất. Giá trị hữu hạn âm có độ lớn lớn nhất là `-Double.MAX_VALUE`.

53 bit tương ứng khoảng 15–16 chữ số thập phân có nghĩa trong cách nhìn độ chính xác. Khi chuyển một giá trị binary64 hữu hạn thành chuỗi thập phân rồi đọc lại, có thể cần tới 17 chữ số có nghĩa để phân biệt đầy đủ các giá trị và khôi phục đúng giá trị ban đầu bằng quy trình chuyển đổi phù hợp.

Hai phát biểu này phục vụ mục tiêu khác nhau: số chữ số phản ánh độ chính xác đầu vào thập phân và số chữ số cần cho việc chuyển đổi qua lại không hoàn toàn giống nhau.

## 5. Khoảng cách giữa các số biểu diễn được không cố định

Trong khoảng:

\[
[2^k,2^{k+1}),
\]

các số chuẩn binary64 dương cách nhau:

\[
2^{k-52}.
\]

Khi độ lớn tăng gấp đôi qua một biên lũy thừa của 2, khoảng cách theo phía lớn hơn cũng tăng gấp đôi. Trong miền dưới chuẩn, khoảng cách tuyệt đối bằng `2^-1074`.

Khái niệm **ULP**, unit in the last place, thường dùng để diễn tả độ phân giải ở thang của một giá trị. Trong Java, có thể xem bằng `Math.ulp`:

```java
System.out.println(Math.ulp(1.0));
System.out.println(Math.ulp(1e16)); // 2.0
```

Ở thang `1e16`, một thay đổi bằng 1 có thể nhỏ hơn mức cần để chuyển sang số biểu diễn kế tiếp theo quy tắc làm tròn.

### Miền số nguyên được biểu diễn chính xác

Mọi số nguyên từ `-2^53` đến `2^53` đều biểu diễn chính xác trong binary64. Ngoài miền đó, vẫn có nhiều số nguyên biểu diễn được, nhưng không còn mọi số nguyên liên tiếp.

```java
double x = 9_007_199_254_740_992d; // 2^53
System.out.println(x + 1 == x);   // true
System.out.println(x + 2 == x);   // false
```

Ở phép cộng đầu, giá trị chính xác nằm giữa hai số biểu diễn và được làm tròn về `x` theo quy tắc mặc định. Đây là lý do không nên dùng `double` làm bộ đếm nguyên rất lớn khi cần giữ chính xác từng đơn vị.

## 6. Làm tròn và mô hình sai số một phép toán

Một quy tắc phổ biến là làm tròn về số gần nhất; nếu nằm đúng giữa hai số, chọn theo quy tắc bit cuối chẵn, thường gọi là ties to even.

Trong miền phù hợp, một phép toán cơ bản được mô tả bởi:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le u.
\]

Với binary64 làm tròn gần nhất:

\[
u=2^{-53}\approx1.1102\times10^{-16}.
\]

`u` là đơn vị làm tròn. Nó khác với khoảng cách từ 1 đến số lớn hơn kế tiếp là `2^-52`; cả hai đôi khi được gọi là epsilon theo các quy ước khác nhau.

Mô hình sai số tương đối trên cần loại trừ các tình huống như tràn số và lưu ý miền dưới chuẩn. Gần 0, đánh giá sai số tuyệt đối có thể phù hợp hơn một cận tương đối thống nhất.

Sai số nhỏ của từng phép toán không tự bảo đảm toàn bộ thuật toán có sai số nhỏ. Cần xem cách sai số tích lũy và độ nhạy của bài toán.

## 7. Các tính chất đại số có thể không giữ khi thực thi

### 7.1. Tính kết hợp của phép cộng

Trên số thực:

\[
(a+b)+c=a+(b+c).
\]

Với số dấu phẩy động, vị trí làm tròn có thể làm hai vế khác nhau:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Ở vế thứ hai, số hạng nhỏ có thể mất khi cộng vào số có độ lớn rất lớn. Các phép cộng sau không tự lấy lại thông tin đó.

Vì vậy, tổng song song, thay đổi thứ tự duyệt hoặc thay đổi cách nhóm các hạng có thể làm các bit cuối khác nhau. Khi cần tái lập nghiêm ngặt, thứ tự phép toán là một phần của thiết kế.

### 7.2. Phân phối và rút gọn đại số

Các biểu thức tương đương trên số thực có thể khác nhau về làm tròn, tràn và mất chữ số trên máy. Chẳng hạn, tính `a*b + c` với hai lần làm tròn khác với phép nhân–cộng hợp nhất chỉ làm tròn một lần; Java cung cấp `Math.fma` cho trường hợp thích hợp.

Điều này không có nghĩa được tùy ý thay đổi công thức. Cần xem biểu thức nào cho sai số nhỏ hơn trong miền dữ liệu thực sự cần xử lý.

## 8. Triệt tiêu chữ số và mất số hạng nhỏ

Hai hiện tượng cần phân biệt:

### Mất số hạng nhỏ

Khi cộng một số rất nhỏ với một số lớn, kết quả chính xác có thể làm tròn về số lớn ban đầu. Ví dụ `1e16 + 1` không khác `1e16` trong binary64.

### Triệt tiêu khi trừ hai đại lượng gần nhau

Nếu hai toán hạng gần nhau và đã có sai số, phần chênh lệch nhỏ có thể chứa sai số tương đối lớn. Sự triệt tiêu làm mất các chữ số chung và bộc lộ sai số của các toán hạng.

Không phải mọi phép trừ hai số gần nhau đều tạo lỗi lớn trong chính phép trừ. Nếu dữ liệu biểu diễn chính xác và phép trừ cho kết quả biểu diễn được, kết quả có thể chính xác. Vấn đề cần phân tích là toàn bộ quá trình tạo ra các toán hạng và độ nhạy của đại lượng chênh lệch.

Ví dụ, với `x` rất nhỏ, tính `exp(x) - 1` trực tiếp dễ làm mất thông tin vì `exp(x)` gần 1. Hàm `Math.expm1(x)` được thiết kế để tính biểu thức đó tốt hơn gần 0. Tương tự, `Math.log1p(x)` hỗ trợ tính `log(1 + x)` khi `x` gần 0.

## 9. Tràn, dưới ngưỡng và giá trị không hữu hạn

### Tràn số

Khi độ lớn kết quả vượt phạm vi hữu hạn, phép toán dấu phẩy động có thể tạo vô cực:

```java
System.out.println(Double.MAX_VALUE * 2.0); // Infinity
```

### Tiến vào miền dưới chuẩn rồi về 0

Một kết quả nhỏ chưa nhất thiết lập tức thành 0. Nó có thể được biểu diễn dưới chuẩn trước:

```java
System.out.println(Double.MIN_NORMAL / 2.0); // một số dưới chuẩn dương
System.out.println(Double.MIN_VALUE / 2.0);  // 0.0
```

Số dưới chuẩn giữ tính liên tục dần theo độ lớn, nhưng không còn cùng độ chính xác tương đối như các số chuẩn.

### NaN và số 0 có dấu

```java
System.out.println(0.0 / 0.0);   // NaN
System.out.println(1.0 / 0.0);   // Infinity
System.out.println(1.0 / -0.0);  // -Infinity
```

Phép chia số nguyên cho 0 trong Java có hành vi khác và gây ngoại lệ; không nên đồng nhất với phép chia dấu phẩy động.

`NaN` không bằng chính nó theo toán tử `==`:

```java
double value = Double.NaN;
System.out.println(value == value);       // false
System.out.println(Double.isNaN(value));  // true
```

Các so sánh thứ tự thông thường với `NaN` cũng không cho kết quả như số thực. Nếu yêu cầu đầu vào và đầu ra phải hữu hạn, nên kiểm tra bằng `Double.isFinite` thay vì đợi kết quả sai lan qua nhiều bước.

`+0.0 == -0.0` là `true` trong Java, nhưng dấu vẫn có thể ảnh hưởng những phép tính như lấy nghịch đảo. Không nên xem biểu diễn bit của chúng là giống nhau.

## 10. So sánh gần bằng cần theo mục tiêu bài toán

Toán tử `==` hỏi hai giá trị biểu diễn có bằng nhau theo quy tắc so sánh của kiểu hay không. Nó không hỏi hai kết quả có đủ gần theo yêu cầu ứng dụng hay không.

Một tiêu chí hỗn hợp thường dùng là:

\[
|a-b|\le
\max\left(\mathrm{atol},\;
\mathrm{rtol}\max(|a|,|b|)\right).
\]

- `atol` kiểm soát sai khác tuyệt đối, hữu ích gần 0.
- `rtol` kiểm soát sai khác tương đối theo thang độ lớn.

Ví dụ Java sau dùng dung sai hữu hạn, không âm, với `rtol < 1`:

```java
static boolean nearlyEqual(double a, double b,
                           double absTol, double relTol) {
    if (!Double.isFinite(absTol) || absTol < 0.0
            || !Double.isFinite(relTol) || relTol < 0.0 || relTol >= 1.0) {
        throw new IllegalArgumentException("Invalid tolerance");
    }
    if (Double.isNaN(a) || Double.isNaN(b)) return false;
    if (a == b) return true;
    if (!Double.isFinite(a) || !Double.isFinite(b)) return false;

    double difference = Math.abs(a - b);
    double scale = Math.max(Math.abs(a), Math.abs(b));
    return difference <= Math.max(absTol, relTol * scale);
}
```

Dung sai cần xuất phát từ sai số đầu vào, độ nhạy, thuật toán hoặc mức chấp nhận của ứng dụng. Không có một giá trị `1e-9` dùng đúng cho mọi đại lượng và đơn vị.

Quan hệ “gần bằng” thường không bắc cầu. Với dung sai tuyệt đối 1, `0` gần `0.75`, `0.75` gần `1.5`, nhưng `0` không gần `1.5`. Vì vậy, không nên dùng nó trực tiếp như quan hệ tương đương để tạo khóa tập hợp hoặc như bộ so sánh thứ tự nếu chưa có thiết kế rõ ràng.

Trong những bài toán cần so sánh chính xác giá trị nguyên, định danh hoặc số tiền theo đơn vị nhỏ nhất, đổi sang so sánh dung sai có thể làm sai yêu cầu. Cần chọn mô hình dữ liệu phù hợp ngay từ đầu.

## 11. Phép cộng nhiều số cần quan tâm thứ tự và thuật toán

Tổng hàng triệu số có thể tích lũy sai số, nhất là khi các số chênh lệch lớn hoặc tổng cuối nhỏ do triệt tiêu.

Với phép cộng tuần tự `n` số, trong mô hình làm tròn thích hợp và không có tràn hoặc vấn đề dưới ngưỡng, một dạng cận là:

\[
|\widehat s-s|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\qquad
\gamma_k=\frac{ku}{1-ku},\quad ku<1.
\]

Tổng trị tuyệt đối xuất hiện vì sai số các phép cộng có thể tích lũy theo chiều bất lợi. Nếu tổng thật `s` rất nhỏ so với tổng các trị tuyệt đối, sai số tương đối có thể lớn.

Các cách cải thiện có thể gồm:

- Cộng theo cặp để giảm độ sâu tích lũy.
- Dùng tổng có bù như Kahan trong tình huống phù hợp.
- Chọn độ chính xác lớn hơn nếu yêu cầu cần đến.
- Tránh công thức tạo hiệu của hai đại lượng lớn gần nhau khi có công thức ổn định hơn.

Không phương pháp nào làm mọi tổng trở thành chính xác. Cần phân tích hoặc đối chiếu phù hợp với phân phối và kích thước dữ liệu.

## 12. Khi nào chọn kiểu khác?

| Yêu cầu | Lựa chọn có thể phù hợp | Giới hạn vẫn cần xét |
| --- | --- | --- |
| Đếm chính xác trong miền hữu hạn | Kiểu số nguyên | Tràn số nếu vượt miền |
| Số nguyên rất lớn | `BigInteger` | Chi phí tăng theo số bit |
| Số thập phân cần giữ chính xác các chữ số đầu vào | `BigDecimal` | Phép chia có thể vô hạn, cần quy tắc làm tròn |
| Tính khoa học, đại lượng liên tục | `double` với thuật toán và sai số phù hợp | Phạm vi, làm tròn, điều kiện bài toán |
| Phân số cần giữ chính xác | Biểu diễn tử–mẫu bằng số nguyên phù hợp | Kích thước tử và mẫu có thể tăng nhanh |

Trong Java:

```java
new java.math.BigDecimal("0.1");
```

biểu diễn đúng số thập phân `0.1`. Trong khi đó:

```java
new java.math.BigDecimal(0.1);
```

bắt đầu từ giá trị `double` đã được làm tròn và giữ chính xác giá trị nhị phân đó dưới dạng thập phân. Đổi kiểu sau khi mất thông tin không tự lấy lại giá trị ban đầu.

`BigDecimal.valueOf(0.1)` đi qua cách biểu diễn thập phân của giá trị `double` và cho kết quả `0.1` trong ví dụ này; nó không đồng nghĩa với việc mọi giá trị `double` đã giữ đúng ý định thập phân của dữ liệu nguồn.

Dù dùng `BigDecimal`, phép chia `1/3` vẫn không có khai triển thập phân hữu hạn. Cần chỉ định độ chính xác hoặc cách làm tròn nếu muốn kết quả hữu hạn.

## 13. Một quy trình thực hành khi gặp kết quả số bất ngờ

1. Xác định giá trị mong muốn là số nguyên, thập phân hữu hạn, phân số hay số thực gần đúng.
2. Kiểm tra dữ liệu đã được chuyển kiểu ở đâu và có mất thông tin trước phép tính chính không.
3. Xem độ lớn của giá trị và ULP tương ứng.
4. Kiểm tra `NaN`, vô cực, tràn và miền dưới chuẩn.
5. Xem thứ tự phép toán, mất số hạng nhỏ và hiệu của các đại lượng gần nhau.
6. Chọn sai số tuyệt đối hoặc tương đối theo ý nghĩa của đại lượng.
7. Đối chiếu với công thức ổn định hơn, độ chính xác cao hơn hoặc trường hợp có đáp án biết trước.

In nhiều chữ số có thể giúp quan sát biểu diễn, nhưng không làm phép tính chính xác hơn. Làm tròn khi hiển thị cũng không sửa sai số trong các phép tính tiếp theo nếu chương trình vẫn dùng dữ liệu cũ.

## 14. Bài tập tự kiểm tra

1. Những số nào trong `0.5`, `0.2`, `0.375`, `0.01` có biểu diễn nhị phân hữu hạn? Giải thích bằng phân số tối giản.
2. Vì sao binary64 có 53 bit chính xác dù trường phần lẻ chỉ có 52 bit?
3. Tính khoảng cách giữa các số chuẩn trong các khoảng `[1, 2)`, `[2, 4)` và `[8, 16)`.
4. Tại sao `x + 1 == x` có thể đúng với `x = 2^53` nhưng `x + 2 == x` lại sai?
5. Dùng ba số `1e16`, `-1e16`, `1` để giải thích sự khác nhau giữa phép cộng trên số thực và phép cộng đã làm tròn.
6. Với một đại lượng gần 0, vì sao chỉ dùng dung sai tương đối thường chưa đủ?
7. Nếu dữ liệu thập phân chính xác được đọc thành `double` rồi mới chuyển sang `BigDecimal`, thông tin nào có thể đã mất? Cách đọc nào phù hợp hơn nếu cần giữ nguyên số thập phân?

Biểu diễn dấu phẩy động là một sự đánh đổi có cấu trúc giữa phạm vi, độ chính xác và chi phí. Khi hiểu tập giá trị biểu diễn, khoảng cách giữa chúng và thời điểm làm tròn, ta có thể thiết kế phép tính phù hợp và đánh giá kết quả bằng những tiêu chí rõ ràng.