# Sai số dữ liệu đầu vào, sai số rời rạc hóa và sai số tính toán

Một kết quả số thường không bằng chính xác giá trị toán học mà ta muốn tìm. Khi đo nhiệt độ, giải hệ phương trình, tính tích phân hoặc mô phỏng chuyển động, sai khác có thể xuất hiện từ dữ liệu ban đầu, từ việc thay một bài toán liên tục bằng một bài toán rời rạc, hoặc từ các phép toán thực hiện trên máy tính với độ chính xác hữu hạn.

Ba nguồn sai số này cần được phân biệt:

- **Sai số dữ liệu đầu vào** xuất hiện khi giá trị đưa vào đã khác giá trị thực hoặc giá trị lý tưởng.
- **Sai số rời rạc hóa** xuất hiện khi ta thay một mô hình liên tục hoặc một phép toán chính xác bằng lưới hữu hạn, bước thời gian, công thức xấp xỉ hay hệ hữu hạn.
- **Sai số tính toán** xuất hiện do biểu diễn số hữu hạn và làm tròn trong quá trình thực hiện thuật toán.

Một thuật toán đáng tin cậy cần xem xét cả ba nguồn, cùng với độ nhạy của bài toán đối với nhiễu và độ ổn định của phương pháp tính. Bài học xây dựng cách đo sai số, phân rã tổng sai số, phân tích lan truyền sai số, ví dụ về sai số sai phân và tích phân, mô hình số học dấu phẩy động, hiện tượng triệt tiêu và các nguyên tắc kiểm soát sai số.

## 1. Giá trị chính xác và giá trị tính được

Giả sử bài toán cần tính một đại lượng:

\[
y=f(x)
\]

trong đó \(x\) là dữ liệu đầu vào và \(f\) mô tả phép tính hoặc mô hình toán học. Máy tính nhận dữ liệu đo được \(\widetilde{x}\), thực hiện một phương pháp xấp xỉ và trả về kết quả \(\widehat{y}\).

Ta có thể phân biệt:

- \(x\): dữ liệu lý tưởng hoặc giá trị đầu vào đúng theo mô hình.
- \(\widetilde{x}\): dữ liệu thực tế được đo, lưu trữ hoặc nhập vào.
- \(y=f(x)\): kết quả chính xác của bài toán toán học ban đầu.
- \(\widehat{y}\): kết quả cuối cùng do thuật toán tính ra.

Sai số tổng thể là:

\[
\boxed{e=\widehat{y}-y}
\]

Với đại lượng vector, sai số có thể được đo bằng một chuẩn:

\[
e=\widehat{y}-y,\qquad
\|e\|
\]

Giá trị chính xác \(y\) thường không biết trước; vì thế trong thực tế ta dùng nghiệm tham chiếu có độ chính xác cao, cận sai số lý thuyết, kiểm tra hội tụ hoặc các phương pháp độc lập để đánh giá kết quả.

## 2. Sai số tuyệt đối và sai số tương đối

Cho giá trị đúng \(x\) và giá trị gần đúng \(\widetilde{x}\).

### Sai số tuyệt đối

Sai số tuyệt đối được định nghĩa:

\[
\boxed{E_{\mathrm{abs}}=|\widetilde{x}-x|}
\]

Nó đo độ chênh lệch theo cùng đơn vị với đại lượng đang xét.

Ví dụ, giá trị đúng là \(10.0\) giây và giá trị đo được là \(10.2\) giây:

\[
E_{\mathrm{abs}}=|10.2-10.0|=0.2\text{ giây}
\]

### Sai số tương đối

Nếu \(x\ne0\), sai số tương đối là:

\[
\boxed{
E_{\mathrm{rel}}=
\frac{|\widetilde{x}-x|}{|x|}
}
\]

Sai số tương đối không có đơn vị, thường được biểu diễn dưới dạng phần trăm:

\[
E_{\mathrm{rel}}(\%)=100E_{\mathrm{rel}}
\]

Với ví dụ trên:

\[
E_{\mathrm{rel}}=\frac{0.2}{10.0}=0.02=2\%
\]

Sai số tuyệt đối giúp hiểu mức chênh lệch theo đơn vị thực tế; sai số tương đối giúp so sánh mức chính xác giữa các đại lượng có quy mô khác nhau.

### Khi giá trị đúng bằng 0 hoặc rất gần 0

Sai số tương đối không được định nghĩa khi \(x=0\), và có thể rất lớn khi \(|x|\) rất nhỏ. Trong trường hợp đó nên dùng sai số tuyệt đối hoặc một thang chuẩn hóa khác có ý nghĩa với bài toán.

### Sai số có dấu

Đôi khi cần giữ dấu:

\[
e=\widetilde{x}-x
\]

- \(e>0\): giá trị gần đúng lớn hơn giá trị đúng.
- \(e<0\): giá trị gần đúng nhỏ hơn giá trị đúng.

Dấu sai số giúp phân tích thiên lệch có hệ thống, trong khi trị tuyệt đối cho biết độ lớn sai khác.

## 3. Ba nguồn sai số chính

### Sai số dữ liệu đầu vào

Dữ liệu có thể không chính xác vì:

- cảm biến có độ phân giải hữu hạn;
- thiết bị đo có sai lệch hiệu chuẩn;
- phép đo chịu nhiễu môi trường;
- dữ liệu bị làm tròn hoặc cắt bớt chữ số;
- thông tin nhập vào bị lỗi hoặc không đầy đủ.

Ví dụ, cảm biến ghi nhiệt độ \(25.4^\circ C\), trong khi giá trị thực tại thời điểm đo có thể là \(25.37^\circ C\). Sai khác này tồn tại trước khi thuật toán bắt đầu tính toán.

### Sai số rời rạc hóa

Nhiều bài toán toán học liên tục không thể giải chính xác bằng một số hữu hạn phép toán. Ta thay chúng bằng bài toán hữu hạn:

- thay đạo hàm bằng sai phân;
- thay tích phân bằng tổng có trọng số;
- thay phương trình vi phân bằng bước thời gian;
- thay miền liên tục bằng lưới điểm;
- thay nghiệm liên tục bằng một không gian xấp xỉ hữu hạn.

Sai số do phép thay thế này gọi là sai số rời rạc hóa hoặc sai số cắt cụt (truncation error), tùy ngữ cảnh.

### Sai số tính toán

Máy tính chỉ biểu diễn hữu hạn nhiều số. Một số thực như \(0.1\) không có biểu diễn nhị phân hữu hạn, nên phải lưu bằng số gần đúng. Các phép cộng, trừ, nhân, chia và các hàm số có thể làm tròn kết quả trung gian.

Sai số này được gọi là sai số làm tròn (round-off error) hoặc sai số số học.

### Phân biệt sai số mô hình

Ngoài ba nguồn trên, mô hình toán học có thể không mô tả đầy đủ hệ thống thực. Chẳng hạn mô hình bỏ qua ma sát, độ trễ hoặc biến ẩn. Đây là sai số mô hình (model error), cần được phân tích riêng; tăng độ chính xác số học không tự sửa được mô hình sai.

## 4. Phân rã tổng sai số

Ta có thể tách sai số tổng thể thành ba phần bằng cách xét các kết quả trung gian.

Gọi:

- \(y=f(x)\): nghiệm chính xác với dữ liệu lý tưởng.
- \(\widetilde{x}\): dữ liệu đầu vào bị nhiễu.
- \(f(\widetilde{x})\): kết quả chính xác nếu dùng dữ liệu nhiễu nhưng chưa rời rạc hóa.
- \(f_h(\widetilde{x})\): kết quả chính xác của bài toán rời rạc với bước \(h\).
- \(\widehat{y}\): kết quả thực sự được tính bằng số học hữu hạn.

Ta có đẳng thức:

\[
\begin{aligned}
\widehat{y}-y
={}&[f(\widetilde{x})-f(x)]\\
&+[f_h(\widetilde{x})-f(\widetilde{x})]\\
&+[\widehat{y}-f_h(\widetilde{x})]
\end{aligned}
\]

Ba số hạng lần lượt là:

1. Sai số do dữ liệu đầu vào.
2. Sai số do rời rạc hóa.
3. Sai số do tính toán.

Dùng bất đẳng thức tam giác:

\[
\boxed{
|\widehat{y}-y|
\le E_{\mathrm{input}}
+E_{\mathrm{discretization}}
+E_{\mathrm{computation}}
}
\]

Đây là một cách lập ngân sách sai số. Trong bài toán vector, có thể dùng chuẩn tương ứng:

\[
\|\widehat{y}-y\|
\le E_{\mathrm{input}}
+E_{\mathrm{discretization}}
+E_{\mathrm{computation}}
\]

Các thành phần có thể tương tác và phụ thuộc vào nhau; phép phân rã trên là một cách tổ chức phân tích theo các trạng thái trung gian, không hàm ý ba nguồn luôn độc lập thống kê.

## 5. Sai số dữ liệu và độ nhạy của bài toán

Một bài toán có thể rất nhạy với thay đổi nhỏ ở đầu vào. Khi đó, dù dữ liệu chỉ sai một lượng nhỏ, đầu ra vẫn có thể sai đáng kể.

Xét:

\[
y=f(x)
\]

và đầu vào bị nhiễu:

\[
\widetilde{x}=x+\Delta x
\]

Nếu \(f\) khả vi và \(\Delta x\) nhỏ, khai triển bậc nhất cho:

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x
\]

Do đó:

\[
\Delta y\approx f'(x)\Delta x
\]

Lấy độ lớn:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|
\]

Độ lớn đạo hàm phản ánh độ nhạy tuyệt đối cục bộ.

### Số điều kiện tương đối

Khi \(x\ne0\) và \(f(x)\ne0\), số điều kiện tương đối cục bộ của hàm một biến thường được định nghĩa:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x f'(x)}{f(x)}\right|
}
\]

Với nhiễu nhỏ:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_{\mathrm{rel}}(x)
\frac{|\Delta x|}{|x|}
\]

Nếu \(\kappa_{\mathrm{rel}}\) lớn, một sai số tương đối nhỏ ở đầu vào có thể tạo ra sai số tương đối lớn ở đầu ra. Bài toán được gọi là kém điều kiện (ill-conditioned) tại vùng đó.

Nếu \(\kappa_{\mathrm{rel}}\) nhỏ hoặc vừa phải, bài toán nhạy ít hơn với nhiễu tương đối.

### Ví dụ khuếch đại sai số

Xét:

\[
f(x)=\frac{1}{x}
\]

Ta có:

\[
f'(x)=-\frac{1}{x^2}
\]

và:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(-1/x^2)}{1/x}\right|=1
\]

Nhiễu tương đối nhỏ ở \(x\) tạo ra sai số tương đối xấp xỉ cùng cỡ ở \(1/x\), khi \(x\ne0\) và nhiễu đủ nhỏ.

Ngược lại, xét:

\[
f(x)=x-1
\]

khi \(x\) rất gần 1. Đầu ra rất gần 0 trong khi sai số tuyệt đối của đầu vào vẫn có thể đáng kể so với đầu ra. Số điều kiện tương đối:

\[
\kappa_{\mathrm{rel}}(x)=\left|\frac{x}{x-1}\right|
\]

tăng rất lớn khi \(x\to1\). Bài toán tính hiệu \(x-1\) theo sai số tương đối ở đầu ra trở nên nhạy gần điểm đó.

## 6. Độ điều kiện của hệ phương trình tuyến tính

Xét hệ:

\[
Ax=b
\]

với \(A\) khả nghịch. Nghiệm chính xác là:

\[
x=A^{-1}b
\]

Nếu \(b\) bị nhiễu thành \(b+\Delta b\), nghiệm thay đổi thành \(x+\Delta x\). Khi đó:

\[
A\Delta x=\Delta b
\]

Suy ra:

\[
\Delta x=A^{-1}\Delta b
\]

Với một chuẩn ma trận tương thích:

\[
\|\Delta x\|
\le\|A^{-1}\|\,\|\Delta b\|
\]

Kết hợp với \(b=Ax\), ta có:

\[
\|b\|\le\|A\|\,\|x\|
\]

Do đó:

\[
\boxed{
\frac{\|\Delta x\|}{\|x\|}
\le
\kappa(A)\frac{\|\Delta b\|}{\|b\|}
}
\]

trong đó:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|}
\]

là số điều kiện của ma trận \(A\).

Số điều kiện lớn cho biết nghiệm nhạy với nhiễu tương đối của dữ liệu. Nó là tính chất của bài toán và ma trận, không phải chỉ số đánh giá thuật toán giải.

## 7. Sai số rời rạc hóa và sai số cắt cụt

Nhiều đại lượng được định nghĩa bằng giới hạn, tích phân hoặc phương trình liên tục. Máy tính cần một biểu thức hữu hạn để thực hiện, nên ta thay phép toán chính xác bằng xấp xỉ.

### Xấp xỉ đạo hàm bằng sai phân tiến

Đạo hàm:

\[
f'(x)=\lim_{h\to0}
\frac{f(x+h)-f(x)}{h}
\]

có thể được xấp xỉ bằng:

\[
\boxed{
D_h^+f(x)=\frac{f(x+h)-f(x)}{h}
}
\]

Theo khai triển Taylor:

\[
f(x+h)=f(x)+hf'(x)+\frac{h^2}{2}f''(\xi)
\]

với \(\xi\) nằm giữa \(x\) và \(x+h\), nếu các điều kiện trơn phù hợp. Suy ra:

\[
D_h^+f(x)-f'(x)
=\frac{h}{2}f''(\xi)
\]

Nếu đạo hàm bậc hai bị chặn, sai số cắt cụt có cấp:

\[
\boxed{E_{\mathrm{trunc}}=O(h)}
\]

Giảm \(h\) làm sai số rời rạc hóa giảm theo tỷ lệ bậc nhất, trong vùng mà khai triển Taylor áp dụng.

### Xấp xỉ đạo hàm bằng sai phân trung tâm

Một công thức thường chính xác hơn là:

\[
\boxed{
D_h^0f(x)=\frac{f(x+h)-f(x-h)}{2h}
}
\]

Khai triển Taylor hai phía cho thấy các số hạng bậc hai triệt tiêu, và sai số đầu tiên thường có cấp \(h^2\):

\[
E_{\mathrm{trunc}}=O(h^2)
\]

Nếu hàm đủ trơn, sai phân trung tâm có thể đạt độ chính xác cao hơn sai phân tiến với cùng bước \(h\).

### Ví dụ

Với \(f(x)=x^2\), đạo hàm chính xác là \(2x\). Sai phân tiến:

\[
\frac{(x+h)^2-x^2}{h}=2x+h
\]

Sai số bằng \(h\), đúng cấp \(O(h)\).

Sai phân trung tâm:

\[
\frac{(x+h)^2-(x-h)^2}{2h}=2x
\]

Trong ví dụ đa thức bậc hai này, sai phân trung tâm cho kết quả chính xác với mọi \(h\ne0\), vì đạo hàm bậc ba bằng 0.

## 8. Sai số rời rạc hóa trong tính tích phân

Xét tích phân:

\[
I=\int_a^b f(x)\,dx
\]

Một cách xấp xỉ là chia đoạn thành các khoảng nhỏ và cộng diện tích hình chữ nhật hoặc hình thang.

### Quy tắc hình thang ghép

Chia đoạn \([a,b]\) thành \(n\) khoảng bằng nhau, với:

\[
h=\frac{b-a}{n},\qquad x_i=a+ih
\]

Quy tắc hình thang ghép:

\[
\boxed{
T_n=h\left[
\frac{f(x_0)+f(x_n)}{2}
+\sum_{i=1}^{n-1}f(x_i)
\right]
}
\]

Nếu \(f\) có đạo hàm bậc hai liên tục và \(|f''(x)|\le M\) trên \([a,b]\), sai số thỏa:

\[
\boxed{
|I-T_n|\le\frac{(b-a)}{12}Mh^2
}
\]

Do đó sai số có cấp \(O(h^2)\).

### Quy tắc Simpson ghép

Khi số khoảng \(n\) chẵn và hàm đủ trơn, quy tắc Simpson ghép xấp xỉ tích phân bằng các parabol qua các điểm liên tiếp:

\[
S_n=\frac{h}{3}\left[
f(x_0)+f(x_n)
+4\sum_{\substack{i=1\\i\text{ lẻ}}}^{n-1}f(x_i)
+2\sum_{\substack{i=2\\i\text{ chẵn}}}^{n-2}f(x_i)
\right]
\]

Nếu \(f\) có đạo hàm bậc bốn liên tục và \(|f^{(4)}(x)|\le M\), sai số có cận:

\[
|I-S_n|\le\frac{(b-a)}{180}Mh^4
\]

Quy tắc Simpson có cấp sai số \(O(h^4)\) trong điều kiện áp dụng nêu trên.

Các cận này mô tả sai số rời rạc hóa trong số học chính xác. Khi thực hiện trên máy tính, phép cộng và phép nhân còn tạo thêm sai số tính toán.

## 9. Sai số trong phương pháp số giải phương trình vi phân

Xét phương trình vi phân ban đầu:

\[
y'(t)=F(t,y(t)),\qquad y(t_0)=y_0
\]

Phương pháp Euler tiến dùng bước thời gian \(h\):

\[
\boxed{
y_{k+1}=y_k+hF(t_k,y_k)
}
\]

Thay đổi liên tục của nghiệm được mô phỏng bằng các bước rời rạc. Sai số địa phương của Euler tiến thường có cấp \(O(h^2)\), còn sai số toàn cục trên một khoảng thời gian hữu hạn thường có cấp \(O(h)\), dưới các giả thiết ổn định và trơn phù hợp.

Điều này cho thấy cần phân biệt:

- **Sai số địa phương:** sai khác được tạo ra trong một bước, khi bắt đầu từ giá trị chính xác.
- **Sai số toàn cục:** sai khác tích lũy tại thời điểm sau nhiều bước so với nghiệm chính xác.

Giảm bước thời gian thường làm giảm sai số rời rạc hóa, nhưng làm tăng số bước tính và có thể khiến sai số làm tròn tích lũy nhiều hơn.

## 10. Mô hình số học dấu phẩy động

Máy tính biểu diễn số thực bằng một tập hữu hạn các số. Trong dạng nhị phân chuẩn hóa, một số có thể được biểu diễn khái quát:

\[
x=(-1)^s\times m\times2^e
\]

trong đó \(s\) là bit dấu, \(m\) là phần định trị và \(e\) là số mũ.

Do số bit hữu hạn, không phải mọi số thực đều biểu diễn chính xác. Khi một kết quả không nằm đúng trong tập số máy, nó được làm tròn về một số biểu diễn được.

### Mô hình sai số làm tròn

Với một phép toán cơ bản \(\circ\), mô hình thường dùng là:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),\qquad|\delta|\le u
}
\]

Trong đó:

- \(\operatorname{fl}\) là kết quả máy tính lưu sau khi làm tròn.
- \(u\) là unit roundoff, đơn vị làm tròn của định dạng số.
- \(\delta\) là sai số tương đối riêng của phép toán.

Mô hình này áp dụng khi kết quả chính xác nằm trong vùng biểu diễn bình thường, không tràn số hoặc rơi vào các tình huống đặc biệt như underflow; các quy tắc xử lý ngoại lệ cần được xét riêng.

Với định dạng nhị phân có \(p\) bit chính xác trong phần định trị và làm tròn về số gần nhất, unit roundoff thường là:

\[
u=2^{-p}
\]

Đây là một cận cho sai số tương đối của một phép làm tròn, không phải cận cho tổng sai số của cả chương trình.

### Các tình huống đặc biệt

- **Overflow:** kết quả có độ lớn vượt miền biểu diễn hữu hạn.
- **Underflow:** kết quả quá nhỏ so với vùng số chuẩn hóa; có thể chuyển sang số dưới chuẩn hoặc về 0.
- **NaN:** biểu diễn kết quả không phải số, chẳng hạn một số phép toán không xác định.
- **Infinity:** biểu diễn vô cực trong một số định dạng số thực.

Một thuật toán cần kiểm tra khả năng xuất hiện các tình huống này, đặc biệt khi tính lũy thừa, tích nhiều số hoặc chia cho đại lượng rất nhỏ.

## 11. Sai số làm tròn tích lũy

Một phép toán đơn lẻ thường chỉ tạo sai số nhỏ, nhưng thuật toán có thể thực hiện hàng triệu phép toán. Các sai số có thể cộng dồn, khuếch đại hoặc triệt tiêu nhau.

Nếu mỗi bước tạo sai số tương đối không quá \(u\), sau \(n\) phép nhân liên tiếp trong điều kiện đơn giản, hệ số sai lệch có thể được chặn bởi tích:

\[
(1+\delta_1)(1+\delta_2)\cdots(1+\delta_n)
\]

với \(|\delta_i|\le u\).

Một cận thường gặp khi \(nu<1\) là:

\[
\gamma_n=\frac{nu}{1-nu}
\]

Cận này xuất hiện trong phân tích sai số của một số chuỗi phép toán dấu phẩy động. Nó cho thấy sai số tích lũy có thể tăng theo số phép toán, nhưng cận thực tế còn phụ thuộc cấu trúc thuật toán và dữ liệu.

Không nên kết luận rằng mọi thuật toán có \(n\) phép toán đều có sai số chính xác bằng \(nu\); đây chỉ là dạng cận trong những giả thiết cụ thể.

## 12. Hiện tượng triệt tiêu số học

**Triệt tiêu số học** (cancellation) xảy ra khi trừ hai số gần bằng nhau. Các chữ số có nghĩa đầu tiên có thể bị loại bỏ, khiến sai số làm tròn tương đối của kết quả lớn.

Ví dụ, nếu hai số được lưu gần:

\[
a=1.000001,\qquad b=1.000000
\]

thì hiệu:

\[
a-b=0.000001
\]

nhỏ hơn rất nhiều so với từng số ban đầu. Một sai số nhỏ ở \(a\) hoặc \(b\) có thể chiếm tỷ lệ lớn trong hiệu.

### Ví dụ công thức không ổn định

Xét:

\[
g(x)=\sqrt{1+x^2}-1
\]

Khi \(x\) rất nhỏ, \(\sqrt{1+x^2}\) gần bằng 1. Phép trừ hai số gần bằng nhau có thể làm mất nhiều chữ số có nghĩa.

Ta nhân cả tử và mẫu với biểu thức liên hợp:

\[
\begin{aligned}
g(x)
&=\sqrt{1+x^2}-1\\
&=\frac{(\sqrt{1+x^2}-1)(\sqrt{1+x^2}+1)}
{\sqrt{1+x^2}+1}\\
&=\boxed{\frac{x^2}{\sqrt{1+x^2}+1}}
\end{aligned}
\]

Hai biểu thức bằng nhau về mặt toán học, nhưng dạng thứ hai tránh phép trừ trực tiếp hai số gần nhau và thường ổn định hơn khi \(x\) nhỏ.

### Cách giảm tác động của triệt tiêu

- Biến đổi đại số sang dạng ổn định hơn.
- Dùng công thức chuyên biệt như **log1p(x)** để tính \(\log(1+x)\) khi \(x\) nhỏ, nếu thư viện cung cấp.
- Tránh trừ hai giá trị gần nhau khi có cách tính tương đương tốt hơn.
- Phân tích sai số tương đối của đại lượng cuối, không chỉ sai số từng phép toán.

## 13. Sai số khi cộng nhiều số

Giả sử cần tính:

\[
S=\sum_{i=1}^{n}x_i
\]

Cách cộng tuần tự:

\[
s_1=x_1,\qquad
s_k=\operatorname{fl}(s_{k-1}+x_k)
\]

có thể tích lũy sai số qua nhiều bước. Nếu các số có độ lớn chênh lệch rất lớn, một số hạng nhỏ có thể bị làm tròn mất khi cộng với số hạng lớn.

### Ví dụ

Trong số học có độ chính xác hữu hạn, nếu \(a\) rất lớn và \(b\) rất nhỏ, phép cộng \(a+b\) có thể được làm tròn thành \(a\). Khi đó cộng \(b\) trước với một số nhỏ khác rồi mới cộng \(a\) có thể cho kết quả khác.

### Cộng theo cặp

Pairwise summation chia các số thành nhóm, cộng từng cặp rồi tiếp tục cộng các tổng nhóm. Cách này thường giảm độ sâu tích lũy sai số so với cộng tuần tự, với chi phí tổ chức phép tính tương ứng.

### Bù sai số Kahan

Một kỹ thuật khác là cộng bù (Kahan summation), theo dõi phần nhỏ bị mất do làm tròn để đưa trở lại ở bước sau. Phương pháp này có thể cải thiện độ chính xác của tổng, dù không loại bỏ mọi nguồn sai số và vẫn chịu giới hạn của định dạng số.

## 14. Sai số rời rạc hóa và sai số làm tròn có thể đối nghịch

Một bước lưới \(h\) nhỏ thường làm giảm sai số rời rạc hóa. Nhưng nếu công thức chứa phép trừ hai số gần nhau rồi chia cho \(h\), sai số làm tròn có thể tăng khi \(h\) quá nhỏ.

Với sai phân tiến:

\[
D_h^+f(x)=\frac{f(x+h)-f(x)}{h}
\]

một mô hình sai số tổng quát thường có dạng:

\[
\boxed{
E(h)\approx C_1h+\frac{C_2u}{h}
}
\]

Trong đó:

- \(C_1h\) đại diện sai số cắt cụt bậc nhất.
- \(C_2u/h\) đại diện sai số làm tròn bị khuếch đại bởi phép chia cho bước nhỏ.
- \(u\) là unit roundoff.

Nếu giảm \(h\), số hạng đầu giảm nhưng số hạng thứ hai tăng. Chọn \(h\) quá nhỏ không nhất thiết cải thiện kết quả.

Để tìm bước tối ưu theo mô hình này, ta lấy đạo hàm:

\[
E'(h)=C_1-\frac{C_2u}{h^2}
\]

Cho \(E'(h)=0\):

\[
h_{\mathrm{opt}}=\sqrt{\frac{C_2u}{C_1}}
\]

Vì vậy, bậc độ lớn tối ưu thường là:

\[
\boxed{h_{\mathrm{opt}}=O(\sqrt{u})}
\]

nếu các hệ số \(C_1,C_2\) không phụ thuộc vào \(u\).

Với sai phân trung tâm, sai số cắt cụt thường là \(O(h^2)\), nên mô hình:

\[
E(h)\approx C_1h^2+\frac{C_2u}{h}
\]

cho bước tối ưu có bậc:

\[
\boxed{h_{\mathrm{opt}}=O(u^{1/3})}
\]

Các công thức này là quy tắc định hướng; bước tối ưu thực tế phụ thuộc độ lớn hàm, đạo hàm, miền số học và cách cài đặt.

## 15. Độ ổn định của thuật toán

Cần phân biệt **độ điều kiện của bài toán** và **độ ổn định của thuật toán**.

- Độ điều kiện mô tả bài toán nhạy đến mức nào với nhiễu dữ liệu.
- Độ ổn định mô tả thuật toán có kiểm soát sai số trong quá trình tính hay không.

Một bài toán có thể rất kém điều kiện dù thuật toán tốt. Khi đó, dữ liệu đầu vào thay đổi rất nhỏ vẫn có thể làm nghiệm thay đổi mạnh; không có thuật toán nào có thể loại bỏ sự nhạy vốn có của bài toán.

Ngược lại, một bài toán có điều kiện tốt vẫn có thể được giải bằng thuật toán không ổn định, khiến sai số tính toán bị khuếch đại không cần thiết.

### Ổn định ngược

Một thuật toán được gọi là ổn định ngược (backward stable) nếu kết quả tính được có thể được xem là nghiệm chính xác của một bài toán hơi nhiễu ở dữ liệu đầu vào, với mức nhiễu nhỏ theo thước đo phù hợp.

Ví dụ, thuật toán giải hệ tuyến tính trả về \(\widehat{x}\). Ta xét phần dư:

\[
r=b-A\widehat{x}
\]

Nếu phần dư nhỏ so với quy mô của \(A,b,\widehat{x}\), thì \(\widehat{x}\) có thể là nghiệm chính xác của một hệ gần với hệ ban đầu. Tuy nhiên, phần dư nhỏ không luôn đồng nghĩa sai số nghiệm nhỏ nếu ma trận rất kém điều kiện.

### Liên hệ sai số xuôi và sai số ngược

- **Sai số xuôi (forward error):** chênh lệch giữa kết quả tính và nghiệm chính xác.
- **Sai số ngược (backward error):** mức nhiễu nhỏ nhất ở dữ liệu hoặc bài toán để kết quả tính trở thành nghiệm chính xác của bài toán đã nhiễu.

Trong nhiều bài toán, sai số xuôi được chặn bởi tích giữa độ điều kiện và sai số ngược, dưới các giả thiết thích hợp. Vì vậy, một thuật toán ổn định ngược có thể vẫn cho sai số xuôi lớn nếu bài toán kém điều kiện.

## 16. Ví dụ tổng hợp: giải hệ tuyến tính

Xét:

\[
Ax=b
\]

Có ba vấn đề riêng biệt:

1. Nếu \(b\) đến từ phép đo, nó có sai số dữ liệu.
2. Nếu \(A,b\) được tạo từ lưới hoặc mô hình gần đúng, chúng có thể mang sai số rời rạc hóa.
3. Nếu thuật toán khử Gauss thực hiện trên số dấu phẩy động, các phép toán tạo sai số làm tròn.

Một quy trình đánh giá tốt gồm:

- Kiểm tra số điều kiện \(\kappa(A)\) để hiểu độ nhạy của nghiệm.
- Dùng thuật toán giải ổn định, chẳng hạn phân tích LU có pivoting khi phù hợp.
- Tính phần dư \(r=b-A\widehat{x}\).
- Ước lượng sai số xuôi từ phần dư và số điều kiện nếu có cận phù hợp.
- Thay đổi độ chính xác số hoặc phương pháp để kiểm tra độ tin cậy khi cần.

Nếu phần dư nhỏ nhưng \(\kappa(A)\) rất lớn, nghiệm vẫn có thể không chính xác nhiều chữ số. Phần dư đánh giá mức độ thỏa mãn hệ phương trình; số điều kiện đánh giá độ nhạy của nghiệm đối với nhiễu.

## 17. Chữ số có nghĩa và độ chính xác báo cáo

Một kết quả tính được có thể chứa nhiều chữ số hiển thị nhưng không phải tất cả đều đáng tin cậy.

Ví dụ, nếu phép đo có sai số khoảng \(0.1\), báo cáo:

\[
12.3456789
\]

có thể tạo cảm giác chính xác giả. Cần báo cáo số chữ số phù hợp với độ bất định đầu vào và sai số phương pháp.

### Chữ số có nghĩa

Chữ số có nghĩa là những chữ số góp phần thể hiện độ chính xác của giá trị. Quy tắc làm tròn phụ thuộc quy ước và định dạng báo cáo, nhưng nguyên tắc quan trọng là không báo nhiều chữ số hơn mức bằng chứng hỗ trợ.

### Độ chính xác và độ đúng

- **Precision (độ chụm):** các kết quả lặp lại gần nhau đến mức nào.
- **Accuracy (độ đúng):** kết quả gần giá trị đúng đến mức nào.

Một cảm biến có thể cho kết quả lặp lại rất ổn định nhưng luôn lệch khỏi giá trị thực do sai lệch hiệu chuẩn. Khi đó độ chụm cao nhưng độ đúng thấp.

## 18. Lập ngân sách sai số

Trong một quy trình đo lường hoặc tính toán, nên đặt giới hạn sai số cho từng giai đoạn.

Ví dụ, tổng sai số mục tiêu không vượt quá \(\varepsilon_{\mathrm{total}}\). Ta phân bổ:

\[
\varepsilon_{\mathrm{input}}
+\varepsilon_{\mathrm{discretization}}
+\varepsilon_{\mathrm{computation}}
\le\varepsilon_{\mathrm{total}}
\]

Một cách tổ chức:

| Nguồn sai số | Cách kiểm soát | Cách đánh giá |
|---|---|---|
| Dữ liệu đầu vào | Hiệu chuẩn, đo lặp, lọc nhiễu, tăng độ phân giải | Độ bất định phép đo, sai số chuẩn |
| Rời rạc hóa | Giảm bước lưới, tăng bậc phương pháp, tinh chỉnh mô hình | Cận lý thuyết, kiểm tra hội tụ |
| Tính toán | Thuật toán ổn định, độ chính xác phù hợp, tránh triệt tiêu | Phân tích sai số, phần dư, so sánh độ chính xác |
| Mô hình | Bổ sung cơ chế bị bỏ qua, kiểm chứng với dữ liệu thực | Phân tích phần dư mô hình, kiểm định độc lập |

Nếu các sai số là đại lượng có dấu và độc lập thống kê, một số trường hợp có thể kết hợp theo căn tổng bình phương. Nhưng khi không có giả thiết độc lập hoặc cần một bảo đảm chắc chắn, cộng các cận trị tuyệt đối là cách thận trọng hơn.

## 19. Kiểm tra hội tụ khi tinh chỉnh lưới

Khi chưa biết nghiệm chính xác, ta có thể tính với nhiều bước lưới:

\[
h,\quad \frac h2,\quad \frac h4
\]

Gọi kết quả tương ứng là:

\[
Q_h,\quad Q_{h/2},\quad Q_{h/4}
\]

Nếu phương pháp có sai số toàn cục dạng:

\[
Q_h=Q+Ch^p+o(h^p)
\]

thì khi giảm bước một nửa, sai số chính giảm xấp xỉ \(2^p\) lần. Từ hai kết quả liên tiếp:

\[
Q_{h/2}-Q_h
\]

ta có thể ước lượng xu hướng hội tụ và bậc \(p\), nếu đã ở vùng tiệm cận và các giả thiết phương pháp được đáp ứng.

### Richardson extrapolation

Nếu biết hoặc ước lượng bậc \(p\), có thể kết hợp hai kết quả để loại bỏ số hạng sai số chính:

\[
\boxed{
Q_{\mathrm{R}}
=\frac{2^pQ_{h/2}-Q_h}{2^p-1}
}
\]

Kết quả này thường có sai số bậc cao hơn nếu khai triển sai số đúng dạng giả thiết. Đây là kỹ thuật tăng độ chính xác mà không nhất thiết phải giảm lưới rất sâu.

Kiểm tra hội tụ không chứng minh tuyệt đối kết quả đúng; nó là bằng chứng thực nghiệm về hành vi của phương pháp trong vùng bước đang khảo sát.

## 20. Quy trình phân tích sai số trong một bài toán số

Một quy trình thực hành có thể gồm:

1. **Xác định đại lượng mục tiêu:** ghi rõ giá trị toán học muốn tính và đơn vị.
2. **Xác định dữ liệu đầu vào:** ghi nguồn dữ liệu, độ phân giải, sai số đo và cách làm tròn.
3. **Kiểm tra độ nhạy:** ước lượng số điều kiện hoặc đạo hàm theo đầu vào.
4. **Chọn mô hình rời rạc:** xác định lưới, bước thời gian, công thức xấp xỉ và bậc sai số.
5. **Ước lượng sai số rời rạc hóa:** dùng khai triển Taylor, cận lý thuyết hoặc tinh chỉnh lưới.
6. **Chọn số học và thuật toán:** xét độ chính xác dấu phẩy động, khả năng tràn/thiếu số và tính ổn định.
7. **Theo dõi sai số tính toán:** xem phần dư, phép trừ gần nhau, phép cộng nhiều số và độ nhạy với thứ tự tính.
8. **Lập ngân sách sai số:** kết hợp các cận theo giả thiết phù hợp.
9. **Kiểm tra độc lập:** so sánh với phương pháp khác, độ chính xác cao hơn hoặc trường hợp có nghiệm đã biết.
10. **Báo cáo kết quả:** ghi số chữ số đáng tin cậy, giả thiết, cận sai số và giới hạn của mô hình.

## 21. Những lỗi thường gặp

- **Đồng nhất ba nguồn sai số:** sai số đo, sai số rời rạc hóa và sai số làm tròn có nguyên nhân và cách xử lý khác nhau.
- **Chỉ tăng độ chính xác dấu phẩy động:** điều này không sửa được dữ liệu đo sai hoặc mô hình rời rạc hóa thô.
- **Giảm bước lưới vô hạn:** bước quá nhỏ có thể làm sai số làm tròn tăng, đặc biệt trong công thức có phép trừ rồi chia cho bước.
- **Nhầm độ điều kiện với độ ổn định:** độ điều kiện thuộc về bài toán; độ ổn định thuộc về thuật toán.
- **Dùng sai số tương đối khi giá trị đúng gần 0:** mẫu số nhỏ làm thước đo mất ý nghĩa hoặc trở nên rất lớn.
- **Cho rằng nhiều chữ số hiển thị đồng nghĩa chính xác:** chữ số cuối có thể chỉ là kết quả của phép làm tròn.
- **Bỏ qua triệt tiêu:** phép trừ hai số gần nhau có thể làm mất chữ số có nghĩa.
- **Xem phần dư nhỏ là nghiệm chính xác:** hệ kém điều kiện có thể có sai số xuôi lớn dù phần dư nhỏ.
- **Không phân biệt sai số địa phương và toàn cục:** một bước chính xác không bảo đảm toàn bộ mô phỏng chính xác.
- **Coi kiểm tra hội tụ là chứng minh tuyệt đối:** kết quả ổn định khi tinh chỉnh lưới là bằng chứng hữu ích nhưng vẫn phụ thuộc giả thiết và vùng tiệm cận.
- **Cộng sai số theo căn tổng bình phương khi không có giả thiết độc lập:** cần chọn cách kết hợp phù hợp với mô hình bất định.
- **Báo cáo quá nhiều chữ số:** độ chính xác báo cáo phải phù hợp với độ bất định của dữ liệu và phương pháp.

## 22. Tự kiểm tra

**Bài 1.** Giá trị đúng là 50, giá trị gần đúng là 49.5. Sai số tuyệt đối và tương đối là bao nhiêu?

\[
E_{\mathrm{abs}}=|49.5-50|=0.5
\]

\[
E_{\mathrm{rel}}=\frac{0.5}{50}=0.01=1\%
\]

**Bài 2.** Ba nguồn sai số chính trong tính toán số là gì?

Sai số dữ liệu đầu vào, sai số rời rạc hóa và sai số tính toán/làm tròn.

**Bài 3.** Vì sao giảm bước \(h\) không phải lúc nào cũng làm kết quả tốt hơn?

Vì sai số rời rạc hóa thường giảm khi \(h\) nhỏ, nhưng sai số làm tròn trong phép trừ gần nhau rồi chia cho \(h\) có thể tăng.

**Bài 4.** Sai phân tiến của \(f(x)=x^2\) có sai số gì?

\[
\frac{(x+h)^2-x^2}{h}=2x+h
\]

Đạo hàm chính xác là \(2x\), nên sai số bằng \(h\), có cấp \(O(h)\).

**Bài 5.** Độ điều kiện lớn cho biết điều gì?

Bài toán nhạy với nhiễu đầu vào; sai số tương đối nhỏ của dữ liệu có thể tạo sai số tương đối lớn ở kết quả.

**Bài 6.** Phân biệt độ điều kiện và độ ổn định thuật toán.

Độ điều kiện mô tả độ nhạy vốn có của bài toán; độ ổn định mô tả cách thuật toán kiểm soát sai số trong quá trình tính.

**Bài 7.** Vì sao biểu thức \(\sqrt{1+x^2}-1\) có thể kém chính xác khi \(x\) nhỏ?

Vì nó trừ hai số gần bằng nhau, gây triệt tiêu chữ số có nghĩa. Có thể dùng dạng tương đương:

\[
\frac{x^2}{\sqrt{1+x^2}+1}
\]

**Bài 8.** Phần dư nhỏ của hệ \(Ax=b\) có luôn bảo đảm nghiệm tính được gần nghiệm chính xác không?

Không. Nếu \(A\) có số điều kiện lớn, nghiệm có thể nhạy và sai số xuôi vẫn lớn.

**Bài 9.** Nếu phương pháp có sai số \(O(h^2)\), giảm \(h\) một nửa thì sai số chính giảm xấp xỉ bao nhiêu lần trong vùng tiệm cận?

Giảm xấp xỉ \(2^2=4\) lần.

**Bài 10.** Khi nào nên dùng sai số tuyệt đối thay cho sai số tương đối?

Khi giá trị đúng bằng 0 hoặc rất gần 0, hoặc khi sai số theo đơn vị thực tế là tiêu chí quan trọng hơn tỷ lệ.

Một kết quả số đáng tin cậy đòi hỏi phân biệt đúng nguồn sai số và đánh giá chúng cùng nhau. Dữ liệu đầu vào quyết định độ chính xác ban đầu, rời rạc hóa quyết định mức độ xấp xỉ mô hình liên tục, còn số học hữu hạn quyết định sai số phát sinh khi thực hiện phép tính. Độ điều kiện cho biết bài toán nhạy đến đâu; tính ổn định cho biết thuật toán có kiểm soát sai số hay không. Kết hợp các khái niệm này giúp chọn bước lưới, phương pháp tính, độ chính xác và cách báo cáo phù hợp với yêu cầu thực tế.