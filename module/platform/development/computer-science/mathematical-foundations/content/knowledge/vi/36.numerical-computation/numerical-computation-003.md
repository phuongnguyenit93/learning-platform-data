# Biểu diễn dấu phẩy động và giới hạn độ chính xác

Máy tính lưu số bằng một số hữu hạn bit. Vì vậy, nhiều số thực không thể được biểu diễn chính xác; chúng phải được làm tròn về một giá trị máy gần nhất. Sai khác nhỏ này có thể tích lũy qua nhiều phép tính, làm thay đổi kết quả của thuật toán hoặc khiến hai cách viết toán học tương đương cho ra kết quả số khác nhau.

**Biểu diễn dấu phẩy động** (floating-point representation) là cách mã hóa số thực bằng các trường dấu, số mũ và phần trị. Chuẩn IEEE 754 quy định các định dạng phổ biến như binary32 và binary64, cách làm tròn, số đặc biệt và hành vi của phép toán. Hiểu mô hình này giúp ta ước lượng sai số, tránh mất độ chính xác và thiết kế phép tính ổn định hơn.

## 1. Vì sao máy tính không lưu được mọi số thực?

Tập số thực \(\mathbb R\) chứa vô hạn số và có vô hạn chữ số sau dấu thập phân. Một từ máy tính chỉ có hữu hạn bit, nên chỉ có hữu hạn mẫu bit và hữu hạn giá trị có thể biểu diễn trong mỗi định dạng.

Một số nguyên nhỏ như 12 có thể được biểu diễn chính xác. Nhưng các số như:

\[
\frac13=0.333333\ldots,\qquad
\sqrt2=1.41421356\ldots
\]

có biểu diễn thập phân vô hạn. Trong hệ nhị phân, nhiều số thập phân hữu hạn cũng trở thành chuỗi bit vô hạn. Chẳng hạn:

\[
0.1_{10}=0.0001100110011\ldots_2.
\]

Do đó, khi lưu 0.1 trong định dạng nhị phân có độ dài hữu hạn, hệ thống phải chọn một số biểu diễn gần nhất.

## 2. Cấu trúc số dấu phẩy động

Một số dấu phẩy động nhị phân thường được mô tả bằng ba trường:

- **Bit dấu** \(s\): xác định số dương hay âm.
- **Trường số mũ** \(E\): mã hóa độ lớn theo lũy thừa của 2.
- **Trường phần trị** \(F\): lưu các bit có nghĩa của số.

Với số chuẩn hóa (normal number), dạng giá trị là:

\[
\boxed{
x=(-1)^s(1.F)_2\,2^{E-\text{bias}}.
}
\]

Ký hiệu \((1.F)_2\) là số nhị phân có bit đầu 1 và các bit sau dấu chấm được lấy từ trường phần trị. Bit 1 đầu tiên được ngầm định nên không cần lưu trực tiếp.

Nếu trường phần trị có \(q\) bit thì độ chính xác là:

\[
\boxed{p=q+1\text{ bit có nghĩa}.}
\]

Bit được ngầm định làm tăng độ chính xác thêm một bit so với số bit phần trị được lưu.

### 2.1. Độ lệch số mũ

Trường số mũ được lưu dưới dạng số nguyên không dấu \(E\), nhưng giá trị số mũ thực được giải mã bằng cách trừ **bias**:

\[
\boxed{\text{exponent}=E-\text{bias}.}
\]

Với trường số mũ có \(k\) bit, bias của các định dạng nhị phân IEEE 754 thông dụng là:

\[
\text{bias}=2^{k-1}-1.
\]

Việc dùng số mũ lệch giúp mã hóa cả số mũ âm lẫn dương mà không cần trường số mũ có dấu riêng.

## 3. Hai định dạng nhị phân phổ biến

| Thuộc tính | binary32 (độ chính xác đơn) | binary64 (độ chính xác kép) |
|---|---:|---:|
| Tổng số bit | 32 | 64 |
| Bit dấu | 1 | 1 |
| Bit số mũ | 8 | 11 |
| Bit phần trị lưu trữ | 23 | 52 |
| Độ chính xác \(p\) | 24 bit | 53 bit |
| Bias | 127 | 1023 |
| Số chữ số thập phân có nghĩa thường dùng | khoảng 7 | khoảng 15–17 |
| Số nhỏ nhất dương chuẩn hóa | \(2^{-126}\) | \(2^{-1022}\) |
| Số nhỏ nhất dương phi chuẩn hóa | \(2^{-149}\) | \(2^{-1074}\) |

Các con số thập phân là cách diễn giải gần đúng về độ chính xác; số chữ số round-trip cần thiết phụ thuộc yêu cầu chuyển đổi giữa biểu diễn thập phân và nhị phân.

### 3.1. Ví dụ mã hóa số 13.25

Chuyển sang nhị phân:

\[
13.25_{10}=1101.01_2.
\]

Chuẩn hóa:

\[
1101.01_2=1.10101_2\times2^3.
\]

Vì số dương nên bit dấu \(s=0\). Với binary32:

- Số mũ thực là 3.
- Bias là 127.
- Trường số mũ có giá trị \(E=3+127=130\), tức \(10000010_2\).
- Phần trị lưu trữ là các bit sau bit 1 ngầm định: 10101000000000000000000.

Giá trị này được biểu diễn chính xác vì phần nhị phân hữu hạn vừa đủ nằm trong 23 bit phần trị.

## 4. Số chuẩn hóa, phi chuẩn hóa và giá trị đặc biệt

Không phải mọi mẫu bit đều được giải mã theo công thức số chuẩn hóa.

### 4.1. Số chuẩn hóa

Nếu trường số mũ \(E\) khác 0 và khác giá trị toàn bit 1, số được biểu diễn theo:

\[
x=(-1)^s(1.F)_2\,2^{E-\text{bias}}.
\]

Bit 1 đứng trước dấu chấm được ngầm định. Cách này tận dụng được thêm một bit có nghĩa.

### 4.2. Số phi chuẩn hóa

Nếu trường số mũ bằng 0 nhưng phần trị khác 0, số là **phi chuẩn hóa** (subnormal):

\[
\boxed{
x=(-1)^s(0.F)_2\,2^{1-\text{bias}}.
}
\]

Không có bit 1 ngầm định. Số phi chuẩn hóa lấp đầy khoảng giữa 0 và số dương chuẩn hóa nhỏ nhất, giúp số học tiến dần về 0 thay vì nhảy trực tiếp từ số chuẩn hóa nhỏ nhất về 0.

Hiện tượng này gọi là gradual underflow. Đổi lại, số phi chuẩn hóa có ít bit có nghĩa hơn và phép tính trên chúng có thể chậm hơn hoặc chịu chính sách xử lý riêng trên một số phần cứng.

### 4.3. Số không có dấu

Khi trường số mũ và phần trị đều bằng 0, giá trị là số 0. Bit dấu phân biệt:

\[
+0\quad\text{và}\quad -0.
\]

Hai số so sánh bằng nhau trong phép so sánh thông thường, nhưng có thể tạo khác biệt trong một số phép toán, ví dụ dấu của \(1/(+0)\) và \(1/(-0)\).

### 4.4. Vô cực

Nếu trường số mũ gồm toàn bit 1 và phần trị bằng 0, giá trị là:

\[
+\infty\quad\text{hoặc}\quad-\infty,
\]

tùy bit dấu. Vô cực có thể xuất hiện do tràn số hoặc một số phép toán như chia số dương cho \(+0\).

### 4.5. NaN

Nếu trường số mũ gồm toàn bit 1 và phần trị khác 0, mẫu bit biểu diễn **NaN** (Not a Number). NaN thường xuất hiện từ phép toán không có kết quả thực hợp lệ như \(0/0\) hoặc \(\infty-\infty\).

NaN có các quy tắc so sánh đặc biệt:

- NaN không bằng chính nó theo phép so sánh số học thông thường.
- Các phép so sánh thứ tự như nhỏ hơn hoặc lớn hơn với NaN thường cho kết quả false.
- NaN thường lan truyền qua các phép toán tiếp theo.

Vì vậy, kiểm tra dữ liệu số cần xử lý NaN và vô cực một cách tường minh.

## 5. Khoảng biểu diễn và độ chính xác

Số dấu phẩy động không phân bố đều trên trục số. Khoảng cách giữa hai số máy liên tiếp phụ thuộc vào số mũ.

Với định dạng nhị phân có \(p\) bit có nghĩa, các số chuẩn hóa trong khoảng:

\[
[2^e,2^{e+1})
\]

có khoảng cách giữa hai số biểu diễn liên tiếp:

\[
\boxed{\operatorname{spacing}=2^{e-(p-1)}.}
\]

Khi độ lớn tăng gấp đôi và chuyển sang binade tiếp theo, khoảng cách biểu diễn cũng tăng gấp đôi. Vì vậy, gần các số rất lớn, hai số máy liên tiếp cách nhau xa hơn nhiều so với gần 0.

### 5.1. Độ chính xác tương đối

Với số chuẩn hóa quanh độ lớn \(2^e\), khoảng cách tương đối giữa các số máy liên tiếp có cỡ:

\[
2^{-(p-1)}.
\]

Vì thế, dấu phẩy động duy trì độ chính xác tương đối gần như ổn định trên các thang độ lớn, thay vì duy trì một khoảng cách tuyệt đối cố định.

Điều này khác với số nguyên có độ rộng cố định: ở vùng số nguyên lớn, không phải mọi số nguyên liên tiếp đều biểu diễn được.

### 5.2. Giới hạn số nguyên chính xác

Với binary64 có \(p=53\), mọi số nguyên có trị tuyệt đối không vượt quá \(2^{53}\) đều biểu diễn chính xác. Ở phía trên ngưỡng này, khoảng cách giữa các số máy lớn hơn 1, nên một số số nguyên liên tiếp không thể được biểu diễn.

Tương tự, binary32 có \(p=24\), nên mọi số nguyên có trị tuyệt đối không vượt quá \(2^{24}\) được biểu diễn chính xác.

Đây là lý do một chương trình dùng số dấu phẩy động để lưu mã định danh nguyên lớn có thể làm tròn và thay đổi mã.

## 6. Epsilon máy và sai số làm tròn

**Machine epsilon** mô tả độ phân giải của định dạng quanh số 1. Theo quy ước phổ biến, machine epsilon là khoảng cách từ 1 đến số dấu phẩy động kế tiếp lớn hơn 1:

\[
\boxed{\varepsilon_{\text{machine}}=2^{1-p}.}
\]

Do đó:

- binary32: \(\varepsilon_{\text{machine}}=2^{-23}\).
- binary64: \(\varepsilon_{\text{machine}}=2^{-52}\).

Một đại lượng liên quan là **unit roundoff** \(u\), tức cận sai số tương đối tối đa của phép làm tròn gần nhất trong mô hình số chuẩn:

\[
\boxed{u=2^{-p}=\frac12\varepsilon_{\text{machine}}.}
\]

Với binary64, \(u=2^{-53}\). Một số tài liệu dùng từ epsilon cho unit roundoff thay vì khoảng cách từ 1 đến số kế tiếp; khi đọc tài liệu cần kiểm tra quy ước.

### 6.1. Mô hình sai số làm tròn

Với phép toán được làm tròn đúng, kết quả chính xác hữu hạn và không rơi vào trường hợp tràn/thiếu số, ta thường mô hình hóa:

\[
\boxed{
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\le u
}
\]

cho kết quả chuẩn hóa khác 0 khi dùng chế độ làm tròn gần nhất. Ở đây \(\operatorname{fl}(z)\) là giá trị máy sau khi làm tròn.

Mô hình này là một xấp xỉ phân tích hữu ích, không phải công thức áp dụng vô điều kiện cho mọi giá trị đặc biệt, số phi chuẩn hóa hoặc mọi chế độ làm tròn.

### 6.2. Làm tròn gần nhất, hòa thì chọn chẵn

Chế độ thường gặp nhất là round to nearest, ties to even:

1. Chọn số máy gần giá trị chính xác nhất.
2. Nếu giá trị chính xác nằm đúng giữa hai số máy, chọn số có bit cuối phần trị chẵn.

Quy tắc này giảm thiên lệch tích lũy khi làm tròn nhiều giá trị. IEEE 754 cũng quy định các hướng làm tròn khác như về 0, về \(+\infty\), về \(-\infty\), và một chế độ xử lý trường hợp hòa khác.

## 7. Sai số tuyệt đối và sai số tương đối

Giả sử \(x\) là giá trị chính xác và \(\widehat x\) là giá trị tính được.

**Sai số tuyệt đối**:

\[
\boxed{E_{\text{abs}}=|\widehat x-x|.}
\]

Sai số tuyệt đối đo khoảng cách theo đơn vị của đại lượng.

**Sai số tương đối** khi \(x\ne0\):

\[
\boxed{
E_{\text{rel}}=\frac{|\widehat x-x|}{|x|}.
}
\]

Sai số tương đối so sánh sai số với độ lớn của giá trị đúng, nên thuận tiện khi đánh giá các đại lượng ở thang độ lớn khác nhau.

Ví dụ, nếu giá trị đúng là 1000 và kết quả là 999:

\[
E_{\text{abs}}=1,\qquad
E_{\text{rel}}=0.001=0.1\%.
\]

Nếu giá trị đúng là 0.001 và kết quả là 0.002:

\[
E_{\text{abs}}=0.001,\qquad
E_{\text{rel}}=1=100\%.
\]

Sai số tuyệt đối giống nhau nhưng mức sai lệch tương đối rất khác nhau.

Khi giá trị đúng bằng 0 hoặc rất gần 0, sai số tương đối không xác định hoặc trở nên rất lớn. Khi đó cần dùng sai số tuyệt đối hoặc tiêu chuẩn kết hợp.

## 8. Vì sao phép tính dấu phẩy động không tuân theo mọi quy tắc đại số?

Trong số thực chính xác, phép cộng có tính kết hợp:

\[
(a+b)+c=a+(b+c).
\]

Trong dấu phẩy động, mỗi phép toán có thể được làm tròn, nên hai cách nhóm phép tính có thể cho kết quả khác nhau.

### 8.1. Phép cộng không có tính kết hợp

Trong binary64, xét các giá trị:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

Khi tính:

\[
(a+b)+c,
\]

ta nhận được \(0+1=1\).

Nhưng khi tính:

\[
a+(b+c),
\]

phép cộng \(b+c\) có thể làm tròn về \(-10^{16}\), vì số 1 quá nhỏ so với khoảng cách biểu diễn ở độ lớn đó. Kết quả cuối có thể là:

\[
10^{16}+(-10^{16})=0.
\]

Hai cách nhóm cho kết quả khác nhau. Vì vậy, không thể tùy ý đổi thứ tự hoặc nhóm phép cộng trong chương trình số.

### 8.2. Mất phần đóng góp nhỏ

Nếu cộng một số rất nhỏ vào một số rất lớn, số nhỏ có thể bị hấp thụ:

\[
\operatorname{fl}(10^{16}+1)=10^{16}
\]

trong binary64. Phần đóng góp 1 không làm thay đổi giá trị lưu trữ.

Hiện tượng này thường được gọi là absorption hoặc loss of significance.

## 9. Triệt tiêu chữ số có nghĩa

**Triệt tiêu chữ số có nghĩa** (catastrophic cancellation) xảy ra khi trừ hai giá trị gần bằng nhau. Các chữ số đầu giống nhau bị loại bỏ, khiến sai số đã có trong từng giá trị đầu vào trở nên lớn so với hiệu còn lại.

Ví dụ, với \(x\) nhỏ và dương:

\[
\sqrt{1+x}-1
\]

là hiệu của hai số gần 1. Nếu tính trực tiếp, có thể mất nhiều chữ số có nghĩa.

Nhân cả tử và mẫu với biểu thức liên hợp:

\[
\begin{aligned}
\sqrt{1+x}-1
&=\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{\sqrt{1+x}+1}\\
&=\boxed{\frac{x}{\sqrt{1+x}+1}}.
\end{aligned}
\]

Biểu thức tương đương này tránh phép trừ hai số gần bằng nhau và thường ổn định hơn khi \(x\) nhỏ.

Triệt tiêu không có nghĩa mọi phép trừ hai số gần nhau đều tạo sai số lớn. Vấn đề là phép trừ có thể khuếch đại sai số tương đối đã tồn tại trong các số hạng.

## 10. Tràn số và thiếu số

### 10.1. Tràn số (overflow)

Tràn số xảy ra khi kết quả có độ lớn vượt phạm vi hữu hạn của định dạng. Với làm tròn gần nhất, kết quả đủ lớn thường trở thành:

\[
+\infty\quad\text{hoặc}\quad-\infty.
\]

Ví dụ, nhân hai số rất lớn có thể tạo ra vô cực dù cả hai toán hạng ban đầu đều hữu hạn.

### 10.2. Thiếu số (underflow)

Thiếu số xảy ra khi kết quả khác 0 có độ lớn quá nhỏ để được biểu diễn ở vùng chuẩn hóa. Nếu còn nằm trong vùng phi chuẩn hóa, nó có thể được biểu diễn với độ chính xác giảm dần; nếu nhỏ hơn nữa, kết quả có thể làm tròn về 0.

Do đó, underflow không nhất thiết đồng nghĩa với việc kết quả lập tức bằng 0. Các số phi chuẩn hóa hỗ trợ gradual underflow.

### 10.3. Kiểm tra giá trị đặc biệt

Trong các phép tính quan trọng, nên kiểm tra:

- Kết quả có hữu hạn hay là vô cực.
- Kết quả có phải NaN không.
- Đầu vào có hợp lệ không.
- Phép chia có mẫu số bằng 0 hoặc quá gần 0 không.
- Kết quả có nằm trong miền giá trị mà thuật toán hỗ trợ không.

## 11. Độ chính xác của phép cộng nhiều số

Khi cộng nhiều số có độ lớn khác nhau, thứ tự cộng ảnh hưởng đến sai số. Một cách đơn giản để giảm mất mát là cộng các số theo độ lớn tăng dần, dù cách này không bảo đảm tối ưu trong mọi trường hợp.

### 11.1. Cộng theo cặp

Pairwise summation chia dãy thành các nhóm nhỏ, cộng từng cặp rồi tiếp tục cộng các tổng trung gian. Cách này thường có sai số tích lũy tốt hơn phép cộng tuần tự với dãy dài, đồng thời dễ song song hóa.

### 11.2. Bù sai số Kahan

Thuật toán Kahan giữ một biến bù để theo dõi phần nhỏ bị mất trong phép cộng:

~~~text
sum = 0
correction = 0

for x in values:
    y = x - correction
    t = sum + y
    correction = (t - sum) - y
    sum = t

return sum
~~~

Ý tưởng là đưa phần sai số của lần cộng trước trở lại phép cộng tiếp theo. Kahan summation thường cải thiện độ chính xác của tổng, dù vẫn chịu giới hạn của định dạng và không khắc phục mọi nguồn sai số.

## 12. So sánh số dấu phẩy động

Không nên mặc định rằng hai kết quả tính toán phải bằng nhau tuyệt đối sau khi đi qua các phép toán dấu phẩy động khác nhau.

Một tiêu chuẩn so sánh kết hợp sai số tuyệt đối và tương đối là:

\[
\boxed{
|a-b|\le \text{atol}
+\text{rtol}\cdot\max(|a|,|b|).
}
\]

Trong đó:

- atol là dung sai tuyệt đối, hữu ích gần 0.
- rtol là dung sai tương đối, hữu ích khi độ lớn thay đổi.

Chọn dung sai dựa trên độ chính xác cần thiết của ứng dụng và quy mô dữ liệu; không có một cặp atol, rtol phù hợp cho mọi bài toán.

### 12.1. Vì sao không nên dùng một epsilon tùy ý?

Nếu chọn dung sai quá lớn, hai giá trị khác biệt đáng kể có thể bị xem là bằng nhau. Nếu chọn quá nhỏ, các kết quả hợp lý có thể bị xem là khác nhau chỉ vì sai số làm tròn.

Nên xét:

1. Đơn vị và thang độ lớn của đại lượng.
2. Sai số tích lũy của thuật toán.
3. Độ chính xác đầu vào.
4. Hậu quả của việc chấp nhận hoặc từ chối một kết quả.

## 13. Quy tắc tính toán ổn định

Một số thực hành giúp hạn chế lỗi số:

1. **Tránh trừ hai số gần nhau** nếu có biểu thức đại số tương đương ổn định hơn.
2. **Tránh cộng số rất nhỏ vào số rất lớn** khi phần nhỏ cần được giữ lại; có thể đổi cách tổ chức phép tính.
3. **Chọn thứ tự cộng hợp lý**, dùng pairwise hoặc Kahan cho tổng dài khi cần.
4. **Tránh trung gian quá lớn hoặc quá nhỏ** bằng cách chuẩn hóa thang đo hoặc biến đổi công thức.
5. **Dùng hàm thư viện ổn định**, ví dụ các hàm tính log(1+x) hoặc exp(x)-1 chuyên biệt khi x nhỏ.
6. **Kiểm tra NaN, vô cực và miền đầu vào** ở ranh giới của thuật toán.
7. **Dùng kiểu dữ liệu phù hợp**; không lưu mã định danh nguyên lớn bằng float nếu cần giữ chính xác từng đơn vị.
8. **Không giả định phép toán có tính kết hợp** khi tái cấu trúc hoặc song song hóa chương trình.
9. **Đánh giá sai số bằng dữ liệu kiểm thử có trường hợp biên**, không chỉ bằng ví dụ thông thường.

## 14. Ví dụ với số thập phân 0.1 và 0.2

Trong hệ nhị phân, 0.1 và 0.2 có khai triển vô hạn. Chúng được làm tròn về các số binary64 gần nhất. Vì vậy, một môi trường tính toán phổ biến có thể cho:

~~~python
0.1 + 0.2
0.30000000000000004

(0.1 + 0.2) == 0.3
False
~~~

Kết quả không phải lỗi riêng của một ngôn ngữ lập trình; đó là hệ quả của việc biểu diễn nhị phân hữu hạn và làm tròn. Khi hiển thị, thư viện định dạng thường chọn một chuỗi thập phân ngắn có thể chuyển ngược về đúng giá trị binary64 đã lưu.

Nếu bài toán cần số thập phân chính xác theo quy tắc tài chính, có thể dùng kiểu decimal hoặc số nguyên theo đơn vị nhỏ nhất (ví dụ lưu số xu thay vì số đô la). Nếu bài toán là tính toán khoa học, cần dùng sai số dung sai phù hợp thay vì so sánh bằng tuyệt đối.

## 15. Số hữu tỉ, số thập phân và kiểu dữ liệu

Một số hữu tỉ \(m/n\) có biểu diễn nhị phân hữu hạn khi sau khi rút gọn, mẫu \(n\) chỉ chứa thừa số 2. Ví dụ:

\[
\frac18=0.001_2
\]

là hữu hạn trong nhị phân, nhưng:

\[
\frac1{10}
\]

có mẫu chứa thừa số 5 nên biểu diễn nhị phân lặp vô hạn.

Vì vậy:

- Số nguyên trong phạm vi độ chính xác được biểu diễn chính xác.
- Phân số có mẫu là lũy thừa của 2 có biểu diễn nhị phân hữu hạn.
- Nhiều số thập phân thông dụng như 0.1, 0.2, 0.3 không biểu diễn chính xác bằng binary floating point.
- Số vô tỉ không có biểu diễn nhị phân hữu hạn chính xác.

Khi chọn kiểu dữ liệu, cần xem xét ý nghĩa của đại lượng:

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Tính toán khoa học, đồ họa, mô phỏng | binary32 hoặc binary64 tùy sai số và hiệu năng |
| Tính toán cần độ chính xác cao hơn | binary64, số dấu phẩy động độ chính xác mở rộng hoặc thư viện số học đa chính xác |
| Tiền tệ theo đơn vị nhỏ nhất cố định | Số nguyên theo đơn vị nhỏ nhất |
| Quy tắc thập phân và làm tròn nghiệp vụ | Kiểu decimal với chính sách làm tròn rõ ràng |
| Mã định danh hoặc bộ đếm nguyên lớn | Kiểu số nguyên đủ rộng hoặc số nguyên tùy ý |

## 16. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng mọi số thập phân hữu hạn đều biểu diễn chính xác trong nhị phân | Mẫu rút gọn có thể chứa thừa số khác 2 | Kiểm tra biểu diễn hoặc dùng decimal khi cần |
| So sánh hai số thực bằng phép bằng tuyệt đối sau phép tính gần đúng | Sai số làm tròn có thể tạo chênh lệch rất nhỏ | Dùng tiêu chuẩn dung sai tuyệt đối/tương đối phù hợp |
| Nghĩ binary64 có 64 bit phần trị | Chỉ có 52 bit lưu trữ phần trị và một bit 1 ngầm định | Phân biệt số bit lưu và độ chính xác 53 bit |
| Nhầm machine epsilon với unit roundoff | Hai đại lượng khác nhau theo hệ số 2 trong quy ước phổ biến | Nêu rõ định nghĩa đang dùng |
| Cho rằng số dấu phẩy động phân bố đều | Khoảng cách biểu diễn tăng theo số mũ | Xem ULP/spacing tại thang độ lớn đang xét |
| Cho rằng phép cộng có tính kết hợp | Làm tròn sau mỗi phép toán làm kết quả phụ thuộc thứ tự | Giữ thứ tự phù hợp và dùng thuật toán cộng ổn định |
| Trừ hai số gần nhau mà không xét triệt tiêu | Sai số đầu vào có thể bị khuếch đại tương đối | Biến đổi công thức để tránh cancellation |
| Cho rằng underflow luôn lập tức cho 0 | Có vùng số phi chuẩn hóa | Kiểm tra subnormal và chính sách phần cứng |
| Không kiểm tra NaN hoặc vô cực | Giá trị đặc biệt có quy tắc lan truyền và so sánh khác | Kiểm tra tính hữu hạn và NaN |
| Lưu số nguyên lớn bằng float | Không phải mọi số nguyên lớn đều biểu diễn được | Dùng kiểu nguyên đủ rộng |

## 17. Bài tập tự kiểm tra

**Câu 1.** Một số dấu phẩy động nhị phân gồm những trường nào? Vai trò của từng trường là gì?

**Câu 2.** Với binary64, có bao nhiêu bit dấu, số mũ và phần trị được lưu? Độ chính xác có bao nhiêu bit có nghĩa?

**Câu 3.** Viết dạng giá trị của một số chuẩn hóa theo bit dấu, phần trị và số mũ lệch.

**Câu 4.** Phân biệt số chuẩn hóa và số phi chuẩn hóa.

**Câu 5.** Theo quy ước khoảng cách từ 1 đến số máy kế tiếp, machine epsilon của binary64 bằng bao nhiêu?

**Câu 6.** Phân biệt sai số tuyệt đối và sai số tương đối.

**Câu 7.** Vì sao \((a+b)+c\) có thể khác \(a+(b+c)\) trong số học dấu phẩy động?

**Câu 8.** Giải thích hiện tượng triệt tiêu chữ số có nghĩa và nêu một cách tránh.

**Câu 9.** Phân biệt overflow và underflow.

**Câu 10.** Vì sao nên dùng tiêu chuẩn dung sai thay vì so sánh bằng tuyệt đối cho kết quả gần đúng?

### Gợi ý đáp án

1. Bit dấu quyết định dấu; trường số mũ xác định độ lớn theo lũy thừa cơ số; trường phần trị lưu các bit có nghĩa.
2. 1 bit dấu, 11 bit số mũ, 52 bit phần trị lưu trữ; có 53 bit có nghĩa do bit 1 ngầm định ở số chuẩn hóa.
3. \(x=(-1)^s(1.F)_2\,2^{E-\text{bias}}\).
4. Số chuẩn hóa có bit 1 đứng đầu ngầm định; số phi chuẩn hóa dùng \(0.F\) và số mũ \(1-\text{bias}\), giúp biểu diễn các số rất nhỏ gần 0.
5. \(2^{-52}\).
6. Sai số tuyệt đối là \(|\widehat x-x|\); sai số tương đối là \(|\widehat x-x|/|x|\) khi \(x\ne0\).
7. Mỗi phép cộng có thể được làm tròn, nên nhóm phép tính khác nhau có thể làm tròn ở các thời điểm và độ lớn khác nhau.
8. Trừ hai số gần nhau làm mất các chữ số đầu giống nhau, khiến sai số đã có trở nên lớn so với hiệu; biến đổi đại số để tránh phép trừ trực tiếp.
9. Overflow xảy ra khi độ lớn vượt phạm vi hữu hạn; underflow xảy ra khi kết quả quá nhỏ, có thể thành số phi chuẩn hóa hoặc làm tròn về 0.
10. Kết quả gần đúng thường lệch vài đơn vị làm tròn; dung sai kết hợp mức sai số tuyệt đối và tương đối theo yêu cầu ứng dụng.

## Kết luận

Số dấu phẩy động dùng hữu hạn bit để xấp xỉ số thực bằng các trường dấu, số mũ và phần trị. IEEE 754 định nghĩa các định dạng, số chuẩn hóa, phi chuẩn hóa và giá trị đặc biệt như số không có dấu, vô cực và NaN. Độ chính xác bị giới hạn bởi số bit có nghĩa; mỗi phép toán có thể làm tròn, nên phép tính không luôn giữ các quy tắc đại số của số thực chính xác. Hiểu machine epsilon, unit roundoff, sai số tuyệt đối/tương đối, triệt tiêu, tràn và thiếu số giúp thiết kế thuật toán ổn định hơn. Trong thực hành, cần chọn kiểu dữ liệu theo ý nghĩa đại lượng, kiểm soát sai số và dùng các công thức số học phù hợp với miền giá trị.
