# Độ chính xác p như một tham số khi tính toán số học

Khi phân tích thuật toán số học, cần xác định không chỉ có bao nhiêu phép cộng hoặc phép nhân, mà còn phải biết mỗi toán hạng được biểu diễn với bao nhiêu bit. Một máy tính dùng số dấu phẩy động có độ chính xác hữu hạn; kết quả của phép toán thường phải được làm tròn về một số có thể biểu diễn. Nếu độ chính xác là cố định theo phần cứng, ta có thể tạm xem một phép toán là thao tác hằng số. Nhưng trong tính toán số học độ chính xác tùy ý, số bit \(p\) là một tham số của đầu vào hoặc cấu hình, và chi phí mỗi phép toán tăng theo \(p\).

Độ chính xác cũng ảnh hưởng đến chất lượng kết quả. Dùng ít bit hơn làm giảm thời gian và bộ nhớ, nhưng có thể làm sai số làm tròn tích lũy, làm mất chữ số có nghĩa hoặc khiến một phép tính không phân biệt được hai giá trị gần nhau. Dùng nhiều bit hơn giảm một số sai số biểu diễn, nhưng không tự sửa được một bài toán có điều kiện số kém hoặc một thuật toán không ổn định.

Bài học này xem \(p\) là biến độc lập trong mô hình chi phí bit, mô tả cách biểu diễn và làm tròn, phân tích chi phí cộng, nhân và các phép toán số học, rồi liên hệ độ chính xác với sai số, điều kiện bài toán và độ ổn định thuật toán. Mục tiêu là biết chọn \(p\) theo yêu cầu sai số và đưa chi phí lựa chọn đó vào phân tích thời gian, bộ nhớ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích \(p\) biểu diễn điều gì trong số dấu phẩy động nhị phân.
- Phân biệt độ chính xác significand với miền số mũ và kích thước toàn bộ biểu diễn.
- Phân biệt mô hình phép toán đơn vị với mô hình chi phí bit.
- Viết chi phí cộng và nhân theo tham số \(p\).
- Mô tả sai số làm tròn bằng đơn vị làm tròn \(u\).
- Phân biệt sai số tuyệt đối, sai số tương đối và ULP.
- Phân biệt điều kiện bài toán với độ ổn định của thuật toán.
- Ước lượng sai số tích lũy khi thực hiện nhiều phép toán.
- Giải thích vì sao phép trừ hai số gần nhau dễ mất chữ số có nghĩa.
- Chọn độ chính xác theo dung sai sai số và độ nhạy của bài toán.
- Phân tích ảnh hưởng của \(p\) đến tổng thời gian và bộ nhớ của một thuật toán số học.

## 2. Độ chính xác p trong biểu diễn số dấu phẩy động

### 2.1. Significand có p bit

Trong hệ dấu phẩy động nhị phân, một số chuẩn hóa khác 0 có thể được biểu diễn khái quát:

\[
x=(-1)^s(1.f)_2\,2^e,
\]

trong đó:

- \(s\) là bit dấu.
- \(1.f\) là significand (phần định trị) nhị phân.
- \(e\) là số mũ.
- \(p\) là số bit chính xác của significand theo quy ước đang dùng.

Với \(p\) bit significand, khoảng cách tương đối giữa các số biểu diễn được ở cùng một vùng số mũ có bậc xấp xỉ \(2^{-p}\). Khi số mũ tăng, khoảng cách tuyệt đối giữa hai số biểu diễn liên tiếp cũng tăng.

Độ chính xác \(p\) khác với miền số mũ. Tăng số bit significand giúp phân biệt các giá trị gần nhau hơn; tăng miền số mũ giúp biểu diễn số lớn hơn hoặc nhỏ hơn. Một định dạng có thể có cùng p nhưng miền số mũ khác.

### 2.2. Độ dài biểu diễn tổng thể

Một định dạng dấu phẩy động thường cần:

- Một bit dấu.
- p bit hoặc một số bit tương đương cho significand.
- Một số bit cho exponent.
- Có thể có bit ẩn, bit đặc biệt và trường mã hóa cho vô cực, NaN, số dưới chuẩn.

Vì vậy, nói “độ chính xác p bit” không đồng nghĩa toàn bộ số chỉ chiếm p bit. Nếu miền số mũ được cố định, kích thước biểu diễn phần lớn tăng theo p. Nếu số mũ cũng là số nguyên độ dài tùy ý, độ dài mã hóa exponent cần được tính riêng.

Trong phân tích thuật toán, cần nêu rõ đang đo:

1. Số bit significand.
2. Số bit của toàn bộ định dạng.
3. Độ dài bit của một số nguyên hoặc phân số chính xác.
4. Độ chính xác mục tiêu mà thuật toán phải duy trì.

Bài học này dùng p để chỉ số bit significand trong số học dấu phẩy động độ chính xác tùy ý, trừ khi có ghi chú khác.

### 2.3. ULP và đơn vị làm tròn

ULP (unit in the last place) là khoảng cách giữa các số biểu diễn liên tiếp tại vùng độ lớn đang xét. ULP phụ thuộc số mũ, nên không có một khoảng cách tuyệt đối duy nhất cho mọi số.

Đơn vị làm tròn \(u\) mô tả sai số tương đối tối đa của một phép làm tròn chuẩn. Với số dấu phẩy động nhị phân có p bit significand và làm tròn về số gần nhất, trong miền chuẩn hóa và khi không tràn hoặc hụt dưới, có thể dùng:

\[
u=2^{-p}.
\]

Một số tài liệu gọi machine epsilon là khoảng cách giữa 1 và số biểu diễn kế tiếp lớn hơn 1, thường là \(2^{1-p}\) theo quy ước p bit significand. Machine epsilon và unit roundoff khác nhau một hệ số 2 trong quy ước này. Khi dùng công thức sai số, cần nêu rõ đang dùng đại lượng nào.

## 3. Mô hình làm tròn cho một phép toán

### 3.1. Mô hình tương đối

Gọi \(\operatorname{fl}(z)\) là kết quả làm tròn của giá trị thực z vào định dạng p bit.

Với làm tròn về số gần nhất, trong điều kiện chuẩn hóa, không tràn và không hụt dưới, ta dùng mô hình:

\[
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\le u.
\]

Do đó, với phép toán \(\circ\) như cộng, trừ, nhân hoặc chia:

\[
\operatorname{fl}(a\circ b)
=
(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

nếu kết quả chính xác khác 0 và các điều kiện của mô hình được thỏa mãn.

Mô hình này biểu diễn sai số làm tròn tương đối cục bộ. Nó không nói rằng sai số của toàn bộ thuật toán luôn nhỏ hơn u. Nhiều phép toán liên tiếp có thể tích lũy sai số.

### 3.2. Trường hợp kết quả bằng 0

Nếu kết quả chính xác bằng 0, biểu thức sai số tương đối không có ý nghĩa vì không thể chia cho độ lớn của kết quả. Khi đó cần dùng sai số tuyệt đối hoặc một mô hình tuyệt đối phù hợp.

### 3.3. Tràn và hụt dưới

Mô hình tương đối đơn giản có thể không còn đúng khi:

- Kết quả vượt miền số mũ và tràn thành vô cực.
- Kết quả quá nhỏ, bị hụt dưới hoặc làm tròn thành 0.
- Số dưới chuẩn được xử lý với độ chính xác tương đối khác.

Vì vậy, phân tích số học cần kiểm tra miền giá trị trung gian, không chỉ số bit significand.

## 4. Chi phí thời gian theo p

Độ chính xác p là tham số kích thước cho mỗi toán hạng. Chi phí số học phải được biểu diễn bằng hàm của p.

### 4.1. Cộng và trừ

Cộng hai significand p bit cần duyệt các bit và xử lý nhớ. Trong mô hình bit:

\[
A(p)=O(p).
\]

Trừ hai số cũng có chi phí:

\[
S(p)=O(p).
\]

Nếu hai số có số mũ khác nhau, cần căn chỉnh significand trước khi cộng hoặc trừ. Với định dạng độ chính xác p cố định, việc căn chỉnh và làm tròn thường vẫn có chi phí \(O(p)\) trong mô hình thao tác trên các từ hoặc bit, với điều kiện miền exponent có biểu diễn và xử lý được giới hạn. Nếu exponent có độ dài tùy ý, chi phí xử lý exponent cần cộng riêng.

### 4.2. Nhân

Gọi \(M(p)\) là chi phí nhân hai số có p bit significand.

Với thuật toán nhân theo trường học:

\[
M(p)=O(p^2).
\]

Nếu dùng Karatsuba:

\[
M(p)=O(p^{\log_2 3})
\approx O(p^{1.585}).
\]

Các thuật toán nhân nhanh hơn có thể được dùng ở độ chính xác rất lớn. Khi phân tích một thuật toán số học tổng quát, nên giữ ký hiệu \(M(p)\) thay vì cố định một thuật toán nhân cụ thể.

### 4.3. Chia và các phép toán khác

Phép chia độ chính xác p thường cần một thuật toán chia số lớn hoặc một chuỗi bước hiệu chỉnh. Cách chia cổ điển có thể có chi phí bậc \(O(p^2)\); các phương pháp dùng nhân nhanh và xấp xỉ nghịch đảo có thể đạt cận gần với \(M(p)\) nhân thêm một số hệ số logarit, tùy mô hình và yêu cầu làm tròn.

Căn bậc hai, hàm mũ, logarit và lượng giác thường được tính bằng thuật toán lặp, đa thức xấp xỉ hoặc phương pháp đặc biệt. Chi phí phụ thuộc cả p, số vòng lặp và độ chính xác trung gian.

Vì vậy, không nên coi mọi phép toán dấu phẩy động đều có cùng chi phí khi p tăng.

### 4.4. Bảng chi phí điển hình

| Phép toán | Mô hình chi phí theo p | Ghi chú |
|---|---:|---|
| So sánh hai số cùng định dạng | \(O(p)\) | Có thể dừng sớm; phải xét dấu, exponent và significand |
| Cộng/trừ | \(O(p)\) | Bao gồm căn chỉnh và làm tròn trong mô hình thông thường |
| Nhân trường học | \(O(p^2)\) | Chi phí nhân significand |
| Nhân Karatsuba | \(O(p^{1.585})\) | Khi p đủ lớn và dùng ngưỡng thích hợp |
| Chia cổ điển | \(O(p^2)\) | Tùy thuật toán chia |
| Sao chép một số p bit | \(O(p)\) | Nếu phải sao chép biểu diễn tường minh |

Các cận này mô tả chi phí bit hoặc chi phí trên số từ có độ rộng phù hợp. Trên CPU có phép toán dấu phẩy động phần cứng với độ chính xác cố định, phép cộng và nhân có thể được xem là \(O(1)\) trong mô hình máy đó. Hai mô hình trả lời hai câu hỏi khác nhau.

## 5. Khi nào p là hằng số, khi nào p là biến?

### 5.1. Độ chính xác phần cứng cố định

Nếu chương trình luôn dùng một định dạng cố định, chẳng hạn một định dạng nhị phân 64 bit, p không tăng theo kích thước đầu vào. Khi phân tích theo số phần tử n, một phép cộng hoặc nhân dấu phẩy động phần cứng có thể được xem là \(O(1)\).

Điều này không có nghĩa phép toán có sai số bằng 0. Nó chỉ nói chi phí thời gian được mô hình hóa như hằng số.

### 5.2. Độ chính xác tùy ý

Trong thư viện số học độ chính xác tùy ý, người dùng có thể yêu cầu p tăng theo độ khó của bài toán. Khi đó:

- Cộng có chi phí theo p.
- Nhân có chi phí \(M(p)\).
- Bộ nhớ cho mỗi số tăng theo p.
- Các thuật toán xấp xỉ có thể cần số vòng lặp phụ thuộc p.

Nếu một chương trình xử lý n số, mỗi số p bit, không thể bỏ p khỏi phân tích khi p thay đổi.

### 5.3. Ví dụ p tăng theo logarit n

Giả sử một thuật toán xử lý n giá trị và cần p bit chính xác, với:

\[
p=\Theta(\log n).
\]

Nếu mỗi giá trị được cộng một lần bằng số học độ chính xác tùy ý, tổng chi phí cộng là:

\[
O(np)=O(n\log n).
\]

Nếu mỗi giá trị cần nhân bằng Karatsuba, tổng chi phí nhân là:

\[
O(nM(p))
=
O\left(n(\log n)^{\log_2 3}\right).
\]

Nếu dùng nhân trường học, tổng chi phí là:

\[
O(np^2)=O(n\log^2 n).
\]

Cùng một thuật toán ở mức logic có thể có cận thời gian khác nhau tùy mô hình số học và cách p phụ thuộc n.

## 6. Sai số tuyệt đối và sai số tương đối

### 6.1. Sai số tuyệt đối

Nếu giá trị chính xác là x và kết quả tính được là \(\widehat x\), sai số tuyệt đối là:

\[
E_{\mathrm{abs}}=|\widehat x-x|.
\]

Sai số tuyệt đối đo khoảng cách theo đơn vị của đại lượng. Ví dụ, sai số 0,001 mét có cùng ý nghĩa tuyệt đối dù giá trị đúng là 1 mét hay 1 triệu mét.

### 6.2. Sai số tương đối

Khi \(x\ne0\), sai số tương đối là:

\[
E_{\mathrm{rel}}=
\frac{|\widehat x-x|}{|x|}.
\]

Sai số tương đối cho biết sai số so với độ lớn kết quả. Nó hữu ích khi các giá trị có quy mô rất khác nhau.

Nếu x gần 0, sai số tương đối có thể rất lớn hoặc không ổn định. Khi đó cần dùng sai số tuyệt đối hoặc một thang đo hỗn hợp.

### 6.3. Độ chính xác không đồng nghĩa số chữ số đúng

Một phép tính p bit không bảo đảm mọi kết quả có p bit chính xác. Kết quả còn phụ thuộc:

- Sai số của dữ liệu đầu vào.
- Số lượng phép toán.
- Cách các phép toán kết hợp.
- Điều kiện số của bài toán.
- Tính ổn định của thuật toán.
- Tràn, hụt dưới và cách làm tròn.

p là năng lực biểu diễn; số chữ số đúng cuối cùng là thuộc tính của toàn bộ quá trình tính toán.

## 7. Sai số tích lũy qua nhiều phép toán

### 7.1. Nhiều lần làm tròn

Giả sử mỗi phép toán gây sai số tương đối không quá u. Nếu thực hiện k phép nhân liên tiếp và mỗi bước thỏa mô hình làm tròn, hệ số sai số có dạng:

\[
\prod_{i=1}^{k}(1+\delta_i),
\qquad |\delta_i|\le u.
\]

Với ku nhỏ, tích này có thể được chặn bởi:

\[
(1+u)^k\approx1+ku.
\]

Một ký hiệu thường dùng là:

\[
\gamma_k=\frac{ku}{1-ku},
\qquad ku<1.
\]

Nó giúp biểu diễn một số cận sai số tích lũy trong phân tích số học dấu phẩy động.

Không nên hiểu \(\gamma_k\) là sai số chính xác của mọi thuật toán có k phép toán. Cận cụ thể còn phụ thuộc cấu trúc biểu thức và cách sai số được truyền.

### 7.2. Cộng tuần tự n số

Xét tổng:

\[
s=x_1+x_2+\cdots+x_n.
\]

Nếu cộng tuần tự bằng số dấu phẩy động, một cận sai số tuyệt đối chuẩn có dạng:

\[
|\widehat s-s|
\le
\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\]

với \((n-1)u<1\), dưới các giả định làm tròn thông thường và không có tràn/hụt dưới.

Nếu các số đều dương, tổng \(\sum |x_i|=|s|\), nên cận sai số tương đối là khoảng \(\gamma_{n-1}\), tức tăng gần tuyến tính theo n khi nu nhỏ.

Nếu có triệt tiêu giữa số dương và số âm, \(\sum |x_i|\) có thể lớn hơn nhiều so với \(|s|\), nên sai số tương đối của tổng có thể lớn.

### 7.3. Cộng theo cặp

Thay vì cộng tuần tự, có thể cộng theo cây cân bằng:

- Cộng các cặp phần tử.
- Cộng các tổng theo cặp tiếp theo.
- Lặp đến khi còn một giá trị.

Độ sâu cây là \(O(\log n)\). Cận sai số thường có hệ số \(\gamma_{\lceil\log_2 n\rceil}\) thay vì \(\gamma_{n-1}\), nhân với tổng độ lớn các phần tử theo dạng cận tương tự.

Cộng theo cặp có thể giảm sai số tích lũy và phù hợp với tính toán song song vì các nhánh có thể chạy độc lập.

## 8. Điều kiện bài toán và độ ổn định thuật toán

Để hiểu vì sao tăng p đôi khi không cải thiện nhiều kết quả, cần phân biệt hai khái niệm.

### 8.1. Điều kiện số của bài toán

Điều kiện (conditioning) mô tả mức độ đầu ra thay đổi khi đầu vào bị nhiễu nhỏ.

Với hàm \(f\), một số đo điều kiện tương đối cục bộ có thể được biểu diễn:

\[
\kappa(x)
=
\left|
\frac{x f'(x)}{f(x)}
\right|
\]

khi biểu thức có nghĩa và bài toán một biến.

Nếu \(\kappa\) lớn, một nhiễu tương đối nhỏ ở đầu vào có thể tạo ra nhiễu tương đối lớn ở đầu ra. Đây là đặc tính của bài toán, không phải lỗi riêng của một thuật toán.

### 8.2. Độ ổn định số của thuật toán

Độ ổn định mô tả thuật toán phản ứng ra sao với sai số làm tròn trong quá trình tính.

Một thuật toán ổn định thường có thể được diễn giải như đã giải chính xác một bài toán rất gần với bài toán ban đầu (ổn định ngược), hoặc có sai số tiến được kiểm soát tương ứng với độ nhạy của bài toán.

Một bài toán có điều kiện tốt vẫn có thể bị giải bằng thuật toán không ổn định. Ngược lại, một thuật toán ổn định không thể loại bỏ độ nhạy vốn có của một bài toán điều kiện xấu.

### 8.3. Sai số tiến và sai số ngược

- **Sai số tiến (forward error):** khoảng cách giữa kết quả tính được và kết quả đúng của đầu vào đã cho.
- **Sai số ngược (backward error):** mức thay đổi nhỏ nhất hoặc một mức thay đổi được chứng minh của đầu vào để kết quả tính được trở thành kết quả chính xác của bài toán đã nhiễu.

Một thuật toán có sai số ngược nhỏ thường được gọi là ổn định ngược. Nếu bài toán cũng có điều kiện tốt, sai số tiến thường được kiểm soát tốt.

## 9. Mất chữ số có nghĩa khi trừ hai số gần nhau

Xét:

\[
a=1.2345678,\qquad b=1.2345671.
\]

Hiệu chính xác là:

\[
a-b=0.0000007.
\]

Hai số ban đầu gần nhau và có nhiều chữ số đầu giống nhau. Khi biểu diễn chúng với độ chính xác hữu hạn, sai số làm tròn tuyệt đối nhỏ của từng số có thể trở nên lớn so với hiệu rất nhỏ.

Đây là hiện tượng triệt tiêu (cancellation). Phép trừ có thể chính xác theo nghĩa thực hiện đúng trên hai toán hạng đã làm tròn, nhưng kết quả vẫn có sai số tương đối lớn so với hiệu của hai giá trị ban đầu.

### 9.1. Điều kiện của phép trừ

Một chỉ số nhạy cảm của phép trừ hai số là:

\[
\kappa_{\mathrm{sub}}
=
\frac{|a|+|b|}{|a-b|}
\]

khi \(a\ne b\).

Nếu a và b gần nhau, mẫu số nhỏ và \(\kappa_{\mathrm{sub}}\) lớn. Điều này cho thấy phép trừ nhạy với nhiễu ở toán hạng.

### 9.2. Cách xử lý

Tùy bài toán, có thể:

- Biến đổi đại số để tránh trừ hai số gần nhau.
- Dùng công thức ổn định hơn.
- Tăng p nếu sai số biểu diễn là nguyên nhân đáng kể.
- Dùng phép tính bù hoặc thuật toán chuyên biệt.
- Kiểm tra điều kiện số trước khi tin vào chữ số cuối.

Tăng p giảm sai số làm tròn nhưng không làm điều kiện của bài toán nhỏ đi. Nếu bài toán vốn nhạy, vẫn cần phân tích sai số đầu vào và thuật toán.

## 10. Chọn p từ dung sai sai số

### 10.1. Mối quan hệ gần đúng

Với một phép làm tròn, sai số tương đối cục bộ có bậc \(u=2^{-p}\). Nếu thuật toán có hệ số khuếch đại sai số tổng quát cỡ \(\kappa\), một ước lượng sơ bộ là:

\[
E_{\mathrm{rel}}\approx C\kappa 2^{-p},
\]

trong đó C phản ánh số phép toán và cấu trúc thuật toán.

Muốn sai số tương đối không vượt \(\varepsilon\), ta cần:

\[
C\kappa 2^{-p}\lesssim\varepsilon.
\]

Suy ra:

\[
\boxed{
p\gtrsim\log_2\left(\frac{C\kappa}{\varepsilon}\right).
}
\]

Đây là quy tắc ước lượng, không thay thế chứng minh sai số cho thuật toán cụ thể. Cần cộng thêm các bit dự phòng (guard bits) nếu cận chỉ là xấp xỉ hoặc nếu có các phép toán trung gian nhạy.

### 10.2. Ví dụ chọn độ chính xác

Giả sử cần sai số tương đối mục tiêu khoảng:

\[
\varepsilon=10^{-8}
\]

và bài toán có điều kiện tốt, \(\kappa\approx1\), với hệ số C gần 1.

Ta cần xấp xỉ:

\[
p\gtrsim\log_2(10^8)\approx26.6.
\]

Vì p phải là số nguyên và cận thực tế còn có hệ số an toàn, ta có thể bắt đầu thử với khoảng 32 bit hoặc cao hơn rồi kiểm chứng bằng phân tích sai số và benchmark.

Nếu bài toán có \(\kappa=10^6\), ước lượng trở thành:

\[
p\gtrsim\log_2(10^{14})\approx46.5.
\]

Cần nhiều bit hơn vì cùng một sai số tương đối ở đầu vào có thể bị khuếch đại mạnh hơn ở đầu ra.

### 10.3. Không chọn p chỉ từ số chữ số đầu ra

Nếu cần in 10 chữ số thập phân, không phải lúc nào chỉ cần 10 chữ số significand. Các phép toán trung gian có thể khuếch đại sai số, và kết quả gần ranh giới làm tròn có thể cần thêm bit bảo vệ.

Cần xét:

- Độ chính xác của đầu vào.
- Số phép toán và cấu trúc phụ thuộc.
- Điều kiện của bài toán.
- Sai số thuật toán.
- Dung sai đầu ra.
- Quy tắc làm tròn cuối cùng.

## 11. Độ chính xác và tổng chi phí của thuật toán

Giả sử thuật toán thực hiện:

- \(N_a\) phép cộng/trừ.
- \(N_m\) phép nhân.
- \(N_d\) phép chia.

Một mô hình tổng quát là:

\[
T=
O\left(
N_a A(p)+N_m M(p)+N_d D(p)
\right),
\]

trong đó:

- \(A(p)\) là chi phí cộng/trừ.
- \(M(p)\) là chi phí nhân.
- \(D(p)\) là chi phí chia.

Với cộng tuyến tính và nhân trường học:

\[
T=O(N_a p+N_m p^2+N_d p^2)
\]

nếu dùng phép chia cổ điển có cùng bậc.

Nếu dùng Karatsuba cho phép nhân:

\[
T=O(N_a p+N_m p^{\log_2 3}+N_d D(p)).
\]

Số phép toán cũng có thể phụ thuộc p. Chẳng hạn, một phương pháp lặp có thể cần nhiều vòng hơn khi yêu cầu sai số nhỏ hơn. Khi đó không thể coi \(N_a,N_m,N_d\) là hằng số độc lập với p.

### 11.1. Ví dụ: lặp để đạt độ chính xác

Giả sử một phương pháp lặp có sai số giảm theo:

\[
e_k\le Cq^k,\qquad 0<q<1.
\]

Muốn \(e_k\le\varepsilon\), cần:

\[
k\ge
\frac{\log(C/\varepsilon)}{\log(1/q)}.
\]

Do đó số vòng lặp tăng theo \(\log(1/\varepsilon)\). Nếu mỗi vòng thực hiện một số phép toán độ chính xác p, tổng chi phí có dạng:

\[
T(\varepsilon,p)
=
O\left(
\log(1/\varepsilon)\cdot C_{\mathrm{iter}}(p)
\right).
\]

Nếu p cũng được chọn theo \(\log(1/\varepsilon)\), phải thay p vào hàm chi phí để có cận cuối cùng.

## 12. Bộ nhớ theo độ chính xác

Một số p bit significand cần \(\Theta(p)\) bit để lưu phần định trị. Nếu lưu nhiều số trung gian, bộ nhớ tăng theo số lượng giá trị đang tồn tại.

Giả sử thuật toán giữ đồng thời K số có p bit significand, bỏ qua exponent và overhead đối tượng, bộ nhớ cho các significand là:

\[
S=\Theta(Kp).
\]

Nếu các số trung gian có độ dài khác nhau \(p_i\), bộ nhớ là:

\[
S=\Theta\left(\sum_{i=1}^{K}p_i\right).
\]

Đối với thuật toán đệ quy, cần tính số lời gọi đang hoạt động và các bộ đệm trung gian. Không thể chỉ đếm độ sâu đệ quy mà bỏ qua độ dài các số tại mỗi mức.

Nếu p tăng theo n, bộ nhớ cũng tăng theo n. Ví dụ, với \(p=\Theta(\log n)\) và K=\(\Theta(n)\), bộ nhớ significand là \(O(n\log n)\) bit.

## 13. Tăng độ chính xác thích nghi

Không phải mọi phần của một phép tính đều cần cùng độ chính xác.

Một thuật toán thích nghi có thể:

1. Bắt đầu với p vừa phải.
2. Tính kết quả và ước lượng sai số.
3. Nếu sai số vượt dung sai, tăng p.
4. Tính lại hoặc tiếp tục với độ chính xác cao hơn.
5. Dừng khi có chứng nhận sai số đủ nhỏ.

Ví dụ, một phương pháp tìm nghiệm có thể tính gần đúng ở độ chính xác thấp để xác định vùng chứa nghiệm, rồi tăng p khi cần phân biệt hai nghiệm gần nhau.

### 13.1. Phân tích chi phí thích nghi

Nếu các mức độ chính xác là:

\[
p_0,p_1,\ldots,p_r
\]

và mỗi lần tính lại tốn \(C(p_i)\), tổng chi phí là:

\[
T=\sum_{i=0}^{r}C(p_i).
\]

Không nên chỉ báo cáo chi phí ở mức p cuối cùng nếu thuật toán đã thực hiện nhiều lần tính lại. Tuy nhiên, nếu các lần tính có thể tái sử dụng trạng thái hoặc chỉ cập nhật phần chưa biết, tổng chi phí có thể thấp hơn tổng của các lần chạy độc lập; điều đó cần được chứng minh từ cách cài đặt.

### 13.2. Dừng với chứng nhận sai số

Một giá trị gần đúng không tự cho biết số chữ số đúng. Để dừng đáng tin cậy, có thể cần một cận sai số:

\[
|\widehat x-x|\le\varepsilon
\]

hoặc một khoảng bao chứa giá trị chính xác:

\[
x\in[L,U],
\qquad U-L\le 2\varepsilon.
\]

Khi đó thuật toán có cơ sở để khẳng định kết quả đạt dung sai. Nếu chỉ quan sát hai lần lặp liên tiếp gần nhau, điều đó chưa chắc chứng minh sai số thực nhỏ.

## 14. Ví dụ tổng hợp: tính tổng với p bit

Giả sử cần tính:

\[
s=\sum_{i=1}^{n}x_i
\]

với mỗi \(x_i\) được biểu diễn bằng p bit significand.

### 14.1. Chi phí

Cộng tuần tự thực hiện \(n-1\) phép cộng:

\[
T(n,p)=O(np)
\]

nếu mỗi phép cộng có chi phí \(O(p)\).

Bộ nhớ phụ có thể là \(O(p)\) nếu chỉ giữ tổng tạm thời và một số biến, ngoài bộ nhớ đầu vào.

### 14.2. Sai số

Với làm tròn chuẩn và không có tràn/hụt dưới:

\[
|\widehat s-s|
\le
\gamma_{n-1}\sum_{i=1}^{n}|x_i|.
\]

Nếu các \(x_i\) dương, cận tương đối có bậc \(\gamma_{n-1}\approx(n-1)u\) khi \((n-1)u\) nhỏ.

Nếu các giá trị trái dấu và gần triệt tiêu, sai số tương đối có thể lớn hơn nhiều. Khi đó cần xét điều kiện của tổng:

\[
\kappa_{\mathrm{sum}}
=
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

Một cận tương đối có dạng xấp xỉ:

\[
E_{\mathrm{rel}}
\lesssim
\gamma_{n-1}\kappa_{\mathrm{sum}}.
\]

### 14.3. Chọn p

Nếu muốn sai số tương đối không quá \(\varepsilon\), có thể dùng ước lượng:

\[
\gamma_{n-1}\kappa_{\mathrm{sum}}\lesssim\varepsilon.
\]

Với \(nu\ll1\), ta có \(\gamma_{n-1}\approx(n-1)2^{-p}\), nên:

\[
p\gtrsim
\log_2\left(
\frac{(n-1)\kappa_{\mathrm{sum}}}{\varepsilon}
\right).
\]

Công thức này cho thấy p có thể phải tăng khi số phần tử n tăng hoặc khi tổng nhạy với triệt tiêu.

## 15. Những lỗi thường gặp

- **Coi p là số bit của toàn bộ số.** p thường chỉ số bit significand; exponent và trường mã hóa có chi phí riêng.
- **Coi phép toán dấu phẩy động là chính xác.** Kết quả thường được làm tròn.
- **Nhầm machine epsilon với unit roundoff.** Cần nêu quy ước; với p bit significand, hai đại lượng thường khác nhau hệ số 2.
- **Coi mọi phép toán có chi phí O(1).** Điều đó chỉ phù hợp khi p cố định trong mô hình phần cứng.
- **Dùng O(p²) cho mọi phép nhân.** Đây là cận của nhân trường học; thuật toán nhanh có thể tốt hơn.
- **Bỏ qua chi phí căn chỉnh exponent.** Cộng hai số có exponent khác nhau cần căn chỉnh và làm tròn.
- **Cộng sai số cục bộ một cách máy móc.** Sai số có thể khuếch đại hoặc triệt tiêu tùy cấu trúc phép tính.
- **Nhầm điều kiện xấu với thuật toán không ổn định.** Một bài toán nhạy vẫn có thể được giải bằng thuật toán ổn định, nhưng kết quả vẫn nhạy với dữ liệu.
- **Tăng p mà không xem xét điều kiện.** Thêm bit có thể không đủ nếu bài toán rất nhạy hoặc dữ liệu đầu vào đã sai.
- **Chọn p chỉ theo số chữ số cần in.** Cần tính cả sai số trung gian và dung sai.
- **Bỏ qua số vòng lặp phụ thuộc epsilon.** Độ chính xác mục tiêu có thể làm tăng cả p lẫn số vòng lặp.
- **Bỏ qua bộ nhớ số trung gian.** Nhiều số p bit đang sống đồng thời làm bộ nhớ tăng theo p.

## 16. Bài tập tự kiểm tra

### Bài 1: Đơn vị làm tròn

Một định dạng nhị phân dùng p=24 bit significand và làm tròn về số gần nhất. Theo quy ước trong bài, unit roundoff u bằng bao nhiêu?

**Lời giải.**

\[
u=2^{-24}.
\]

### Bài 2: Chi phí cộng

Cộng hai số nguyên độ dài p bit bằng thuật toán cộng từng bit có chi phí bậc nào?

**Lời giải.**

Mỗi bit được xử lý một số thao tác hằng số, nên:

\[
O(p).
\]

### Bài 3: Chi phí nhân

Dùng nhân trường học để nhân hai số p bit. Chi phí là bao nhiêu?

**Lời giải.**

Có p² tích từng phần và chi phí cộng cùng bậc, nên:

\[
\Theta(p^2).
\]

### Bài 4: Sai số tương đối

Giá trị đúng là 200, kết quả tính là 199.8. Sai số tuyệt đối và tương đối là bao nhiêu?

**Lời giải.**

\[
E_{\mathrm{abs}}=0.2,
\qquad
E_{\mathrm{rel}}=\frac{0.2}{200}=0.001.
\]

Tức sai số tương đối là 0,1%.

### Bài 5: Sai số cộng tuần tự

Với n số dương, cận sai số tương đối của tổng tuần tự có bậc nào khi \(nu\) nhỏ?

**Lời giải.**

Vì \(\gamma_{n-1}\approx(n-1)u\), cận sai số tương đối có bậc \(O(nu)\).

### Bài 6: Điều kiện của tổng

Vì sao tổng các số dương và âm gần triệt tiêu có thể có sai số tương đối lớn?

**Lời giải.**

Tổng đúng \(|s|\) có thể rất nhỏ so với \(\sum_i|x_i|\). Chỉ số điều kiện \(\kappa_{\mathrm{sum}}=\sum_i|x_i|/|s|\) lớn, làm nhiễu nhỏ bị khuếch đại trong sai số tương đối.

### Bài 7: Chọn p

Một phép tính có điều kiện xấp xỉ \(\kappa=10^4\), yêu cầu sai số tương đối \(10^{-6}\), giả sử hệ số C gần 1. Ước lượng p tối thiểu theo công thức sơ bộ là bao nhiêu?

**Lời giải.**

\[
p\gtrsim\log_2\left(\frac{10^4}{10^{-6}}\right)
=\log_2(10^{10})
\approx33.22.
\]

Cần chọn ít nhất khoảng 34 bit theo ước lượng lý tưởng và thường cộng thêm bit dự phòng theo phân tích thực tế.

### Bài 8: p phụ thuộc n

Một thuật toán cộng n số, mỗi số có p=\(\Theta(\log n)\) bit. Tổng chi phí cộng là bao nhiêu?

**Lời giải.**

Mỗi phép cộng tốn \(O(\log n)\), có \(O(n)\) phép cộng, nên tổng là:

\[
O(n\log n).
\]

### Bài 9: Điều kiện và ổn định

Một bài toán có điều kiện số rất lớn. Có thể khẳng định thuật toán đang dùng không ổn định không?

**Lời giải.**

Không. Điều kiện số là thuộc tính của bài toán; ổn định là thuộc tính của thuật toán. Bài toán điều kiện xấu có thể được giải bằng thuật toán ổn định, nhưng đầu ra vẫn nhạy với nhiễu đầu vào.

## 17. Kết luận

Độ chính xác p cần được xem là một tham số khi tính toán số học độ chính xác tùy ý. Nó quyết định số bit significand, chi phí cộng \(O(p)\), chi phí nhân \(M(p)\), bộ nhớ cho các số trung gian và sai số làm tròn của từng phép toán. Nếu p cố định theo phần cứng, có thể dùng mô hình phép toán đơn vị cho một số phân tích; nếu p tăng theo kích thước hoặc dung sai, phải đưa p vào cận thời gian và bộ nhớ.

Sai số của toàn bộ phép tính phụ thuộc số lần làm tròn, cách kết hợp phép toán, điều kiện bài toán và độ ổn định thuật toán. Công thức \(u=2^{-p}\) giúp mô hình hóa sai số cục bộ, còn các cận như \(\gamma_k\) mô tả một số dạng tích lũy. Để chọn p, cần kết hợp dung sai đầu ra với độ nhạy của bài toán và hệ số sai số của thuật toán.

Một phân tích tốt luôn nêu rõ p đo gì, mô hình làm tròn nào được giả định, phép toán có chi phí bao nhiêu theo p và yêu cầu sai số được bảo đảm bằng cách nào. Tăng p chỉ là một phần của giải pháp; cần đồng thời dùng thuật toán ổn định, kiểm soát miền giá trị trung gian và kiểm chứng sai số đầu ra.
