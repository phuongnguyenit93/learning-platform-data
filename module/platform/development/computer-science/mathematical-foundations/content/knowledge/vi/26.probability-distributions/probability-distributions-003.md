# Phân phối hình học và số lần chờ đầu tiên

Trong nhiều quá trình ngẫu nhiên, ta lặp lại cùng một phép thử cho đến khi lần đầu nhận được kết quả thành công. Một gói tin được gửi lại cho đến khi được xác nhận, một thuật toán thử các ứng viên cho đến khi tìm thấy nghiệm, hoặc một cảm biến lấy mẫu cho đến khi phát hiện tín hiệu. Câu hỏi tự nhiên là: cần chờ bao nhiêu lần thử để thành công lần đầu?

**Phân phối hình học** mô hình hóa số lần thử cho đến thành công đầu tiên khi mỗi lần thử có cùng xác suất thành công và các lần thử độc lập. Đây là phân phối rời rạc cơ bản, có công thức xác suất đơn giản, kỳ vọng dễ tính và một tính chất đáng chú ý gọi là **không nhớ**.

Bài học thuộc chương **Phân phối xác suất** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Xác định khi nào một quá trình có thể được mô hình hóa bằng phân phối hình học.
- Phân biệt số lần thử đến thành công đầu tiên với số lần thất bại trước thành công đầu tiên.
- Viết hàm khối xác suất, hàm phân phối tích lũy và xác suất chờ lâu hơn một số lần thử.
- Tính kỳ vọng, phương sai và các phân vị của thời gian chờ.
- Chứng minh và giải thích tính chất không nhớ.
- Dùng phân phối hình học để đánh giá số lần thử, số lần truyền lại và thời gian chờ trong thuật toán.
- Mô phỏng một biến ngẫu nhiên hình học và kiểm tra kết quả thực nghiệm.
- Nhận biết các giả định khiến mô hình hình học không còn phù hợp.

## 1. Mô hình thử Bernoulli lặp lại

Một **phép thử Bernoulli** có đúng hai kết quả theo cách phân loại của bài toán:

- Thành công, ký hiệu \(S\).
- Thất bại, ký hiệu \(F\).

Gọi \(p\) là xác suất thành công trong một lần thử. Khi đó xác suất thất bại là:

\[
q=1-p.
\]

Ta xét một dãy phép thử thỏa mãn:

1. Các lần thử độc lập với nhau.
2. Xác suất thành công ở mỗi lần đều bằng \(p\).
3. Quá trình tiếp tục cho đến khi thành công lần đầu.

Điều kiện thứ nhất bảo đảm kết quả các lần trước không làm thay đổi xác suất thành công của lần sau. Điều kiện thứ hai bảo đảm xác suất không thay đổi theo thời gian. Cả hai đều cần thiết cho mô hình hình học chuẩn.

### 1.1. Biến ngẫu nhiên đếm số lần thử

Định nghĩa:

\[
X=\text{số lần thử cho đến thành công đầu tiên}.
\]

Nếu thành công ngay ở lần đầu, \(X=1\). Nếu lần đầu thất bại và lần thứ hai thành công, \(X=2\). Nếu phải thất bại ba lần rồi mới thành công, \(X=4\).

Vì vậy miền giá trị là:

\[
X\in\{1,2,3,\ldots\}.
\]

Với \(0<p\leq1\), \(X\) có **phân phối hình học với tham số \(p\)**, ký hiệu:

\[
X\sim\operatorname{Geom}(p).
\]

Trong bài này, ký hiệu \(\operatorname{Geom}(p)\) luôn đếm số lần thử, tính cả lần thành công đầu tiên.

### 1.2. Hai cách định nghĩa thường gặp

Một số tài liệu định nghĩa biến hình học là số lần thất bại trước thành công đầu tiên. Khi đó biến có miền giá trị \(\{0,1,2,\ldots\}\).

| Cách đếm | Biến | Miền giá trị | Giá trị trung bình |
|---|---|---|---|
| Số lần thử, gồm lần thành công | \(X\) | \(1,2,\ldots\) | \(1/p\) |
| Số lần thất bại trước thành công | \(Y=X-1\) | \(0,1,\ldots\) | \((1-p)/p\) |

Hai cách dùng cùng một quá trình ngẫu nhiên, chỉ khác điểm bắt đầu đếm. Khi đọc công thức trong sách hoặc thư viện, cần kiểm tra quy ước để tránh lệch một đơn vị.

## 2. Hàm khối xác suất

Để \(X=k\), ta cần:

- \(k-1\) lần đầu đều thất bại.
- Lần thứ \(k\) thành công.

Vì các lần thử độc lập, xác suất của chuỗi kết quả đó là tích các xác suất:

\[
P(X=k)=
\underbrace{q\cdot q\cdots q}_{k-1\text{ lần}}\cdot p.
\]

Do đó:

\[
\boxed{
P(X=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
}
\]

Đây là **hàm khối xác suất** (probability mass function, PMF).

### 2.1. Ví dụ tính xác suất đúng lần thử thứ \(k\)

Giả sử mỗi lần thử thành công với xác suất:

\[
p=0.2,\qquad q=0.8.
\]

Xác suất thành công lần đầu ở lần thử thứ tư là:

\[
\begin{aligned}
P(X=4)
&=(0.8)^3(0.2)\\
&=0.1024.
\end{aligned}
\]

Có 10.24% khả năng quá trình thất bại ở ba lần đầu rồi thành công ở lần thứ tư.

### 2.2. Kiểm tra tổng xác suất bằng 1

Một phân phối xác suất hợp lệ phải có tổng xác suất trên mọi giá trị bằng 1:

\[
\begin{aligned}
\sum_{k=1}^{\infty}P(X=k)
&=\sum_{k=1}^{\infty}q^{k-1}p\\
&=p\sum_{j=0}^{\infty}q^j.
\end{aligned}
\]

Với \(0<p\leq1\), ta có \(0\leq q<1\). Tổng cấp số nhân là:

\[
\sum_{j=0}^{\infty}q^j=\frac{1}{1-q}=\frac1p.
\]

Vì vậy:

\[
\sum_{k=1}^{\infty}P(X=k)=p\cdot\frac1p=1.
\]

Điều này xác nhận PMF đã phân bổ toàn bộ xác suất cho các khả năng chờ hữu hạn.

### 2.3. Quy luật giảm theo số lần thử

Với hai giá trị liên tiếp:

\[
P(X=k+1)=qP(X=k).
\]

Nếu \(p\) cố định và \(0<p<1\), xác suất thành công lần đầu ở lần thử càng xa càng giảm theo cấp số nhân. Mỗi lần dịch sang một vị trí muộn hơn, xác suất được nhân thêm \(q=1-p\).

## 3. Hàm phân phối tích lũy

Hàm phân phối tích lũy (cumulative distribution function, CDF) là:

\[
F_X(k)=P(X\leq k).
\]

Sự kiện \(X\leq k\) có nghĩa là thành công xuất hiện trong tối đa \(k\) lần thử.

Ta có thể tính bằng cách cộng PMF:

\[
\begin{aligned}
P(X\leq k)
&=\sum_{j=1}^{k}q^{j-1}p\\
&=p(1+q+\cdots+q^{k-1})\\
&=1-q^k.
\end{aligned}
\]

Vì thế, với số nguyên \(k\geq1\):

\[
\boxed{
P(X\leq k)=1-(1-p)^k.
}
\]

Nếu viết CDF trên trục số thực:

\[
F_X(x)=
\begin{cases}
0,&x<1,\\
1-(1-p)^{\lfloor x\rfloor},&x\geq1.
\end{cases}
\]

Hàm này là hàm bậc thang vì \(X\) chỉ nhận giá trị nguyên dương.

### 3.1. Ví dụ xác suất thành công trong tối đa năm lần

Với \(p=0.2\):

\[
\begin{aligned}
P(X\leq5)
&=1-(1-0.2)^5\\
&=1-0.8^5\\
&=1-0.32768\\
&=0.67232.
\end{aligned}
\]

Xác suất có thành công trong tối đa năm lần là 67.232%.

## 4. Xác suất phải chờ lâu hơn

Đôi khi câu hỏi không phải “thành công trước lần thứ \(k\) hay không?” mà là “có phải chờ quá \(k\) lần hay không?”.

Sự kiện \(X>k\) có nghĩa là \(k\) lần thử đầu đều thất bại. Do tính độc lập:

\[
\boxed{
P(X>k)=q^k=(1-p)^k,\qquad k=0,1,2,\ldots
}
\]

Tương tự:

\[
P(X\geq k)=q^{k-1},\qquad k=1,2,\ldots
\]

Cần phân biệt hai biểu thức:

- \(P(X>k)\): thất bại trong \(k\) lần đầu.
- \(P(X\geq k)\): thất bại trong \(k-1\) lần đầu, nên lần thành công sớm nhất có thể là lần \(k\).

### 4.1. Ví dụ

Với \(p=0.2\), xác suất phải chờ hơn năm lần thử là:

\[
P(X>5)=0.8^5=0.32768.
\]

Do đó:

\[
P(X\leq5)=1-P(X>5)=0.67232.
\]

Hai kết quả cộng lại bằng 1, như phải có đối với hai sự kiện đối nhau.

### 4.2. Cận mũ cho xác suất chờ lâu

Với \(0<p<1\), bất đẳng thức:

\[
1-p\leq e^{-p}
\]

cho:

\[
\boxed{
P(X>k)=(1-p)^k\leq e^{-pk}.
}
\]

Cận này hữu ích khi muốn chọn số lần thử đủ lớn để xác suất vẫn chưa thành công nhỏ hơn một ngưỡng \(\delta\).

Muốn bảo đảm:

\[
P(X>k)\leq\delta,
\]

chỉ cần chọn \(k\) sao cho:

\[
e^{-pk}\leq\delta.
\]

Với \(0<\delta<1\), một điều kiện đủ là:

\[
k\geq\frac{\ln(1/\delta)}p.
\]

Cận mũ thường đơn giản để phân tích, dù có thể lỏng hơn công thức chính xác \(q^k\).

## 5. Kỳ vọng: số lần thử trung bình

Với biến ngẫu nhiên nguyên dương, có công thức tổng đuôi:

\[
E[X]=\sum_{k=0}^{\infty}P(X>k).
\]

Trong phân phối hình học:

\[
P(X>k)=q^k.
\]

Do đó:

\[
\begin{aligned}
E[X]
&=\sum_{k=0}^{\infty}q^k\\
&=\frac1{1-q}\\
&=\frac1p.
\end{aligned}
\]

Vậy:

\[
\boxed{E[X]=\frac1p.}
\]

Kết quả có cách diễn giải trực tiếp: nếu xác suất thành công mỗi lần là 0.2, số lần thử trung bình đến thành công đầu tiên là 5.

### 5.1. Ví dụ so sánh các xác suất thành công

| Xác suất thành công \(p\) | Số lần thử kỳ vọng \(1/p\) |
|---:|---:|
| 0.5 | 2 |
| 0.25 | 4 |
| 0.2 | 5 |
| 0.1 | 10 |
| 0.02 | 50 |
| 0.01 | 100 |

Khi xác suất thành công giảm một nửa, số lần thử kỳ vọng tăng gấp đôi.

### 5.2. Kỳ vọng không phải thời hạn bảo đảm

Nếu \(E[X]=5\), điều đó không có nghĩa chắc chắn thành công trong năm lần thử. Một số lần chạy có thể thành công ngay, một số khác có thể cần hàng chục lần.

Phân phối hình học có đuôi kéo dài vô hạn khi \(0<p<1\). Với mọi số nguyên hữu hạn \(k\), xác suất phải chờ lâu hơn \(k\) vẫn dương:

\[
P(X>k)=q^k>0.
\]

Vì vậy, kỳ vọng mô tả trung bình qua nhiều lần vận hành, không phải giới hạn tối đa của một lần vận hành.

## 6. Phương sai và độ phân tán

Phương sai đo mức độ biến động quanh kỳ vọng. Với phân phối hình học đếm số lần thử:

\[
\boxed{
\operatorname{Var}(X)=\frac{1-p}{p^2}
=\frac q{p^2}.
}
\]

Độ lệch chuẩn là:

\[
\boxed{
\sigma_X=\frac{\sqrt{1-p}}p.
}
\]

### 6.1. Suy ra bằng hàm sinh xác suất

Hàm sinh xác suất (probability generating function, PGF) của \(X\) là:

\[
\begin{aligned}
G_X(z)
&=E[z^X]\\
&=\sum_{k=1}^{\infty}z^kq^{k-1}p\\
&=\frac{pz}{1-qz},
\end{aligned}
\]

với miền hội tụ thích hợp.

Các đạo hàm tại \(z=1\) cho:

\[
G_X'(1)=E[X]=\frac1p
\]

và:

\[
G_X''(1)=E[X(X-1)]=\frac{2q}{p^2}.
\]

Sử dụng:

\[
E[X^2]=E[X(X-1)]+E[X],
\]

ta được:

\[
E[X^2]=\frac{2q}{p^2}+\frac1p
=\frac{2-p}{p^2}.
\]

Vì:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2,
\]

nên:

\[
\operatorname{Var}(X)
=\frac{2-p}{p^2}-\frac1{p^2}
=\frac{1-p}{p^2}.
\]

### 6.2. Ví dụ với \(p=0.2\)

Ta có:

\[
E[X]=\frac1{0.2}=5.
\]

Phương sai:

\[
\operatorname{Var}(X)=\frac{0.8}{0.2^2}=20.
\]

Độ lệch chuẩn:

\[
\sigma_X=\sqrt{20}\approx4.472.
\]

Độ lệch chuẩn khá lớn so với kỳ vọng, cho thấy thời gian chờ có thể dao động đáng kể.

## 7. Tính chất không nhớ

Tính chất đặc biệt của phân phối hình học là **không nhớ** (memoryless property).

Sau khi đã thất bại \(m\) lần, số lần thử bổ sung cần chờ đến thành công có cùng phân phối như lúc bắt đầu. Quá trình không “ghi nhớ” số lần thất bại đã trải qua.

Với \(m,n\geq0\):

\[
\boxed{
P(X>m+n\mid X>m)=P(X>n).
}
\]

### 7.1. Chứng minh

Theo định nghĩa xác suất có điều kiện:

\[
P(X>m+n\mid X>m)
=
\frac{P(X>m+n\cap X>m)}{P(X>m)}.
\]

Vì \(X>m+n\) kéo theo \(X>m\), giao ở tử số chính là \(X>m+n\). Do đó:

\[
\begin{aligned}
P(X>m+n\mid X>m)
&=\frac{P(X>m+n)}{P(X>m)}\\
&=\frac{q^{m+n}}{q^m}\\
&=q^n\\
&=P(X>n).
\end{aligned}
\]

Vậy tính chất không nhớ được chứng minh.

### 7.2. Diễn giải bằng một tình huống

Giả sử mỗi lần gửi gói tin có xác suất được xác nhận là 0.1, độc lập với các lần trước.

Sau 8 lần chưa nhận xác nhận, xác suất phải gửi thêm hơn 5 lần nữa vẫn là:

\[
P(X>5)=0.9^5.
\]

Nó không phải \(P(X>13)\), vì điều kiện đã biết rằng 8 lần đầu thất bại. Khi đã điều kiện hóa trên việc chờ ít nhất 8 lần, phần chờ bổ sung có phân phối như một quá trình mới.

Tính không nhớ không có nghĩa lịch sử không quan trọng trong mọi hệ thống. Nó đúng vì mô hình giả định xác suất thành công ở mỗi lần cố định và các lần thử độc lập.

### 7.3. Dạng điều kiện cho số lần thử còn lại

Nếu biết \(X>m\), số lần thử bổ sung đến thành công là \(X-m\). Với \(k\geq1\):

\[
P(X-m=k\mid X>m)
=
P(X=k).
\]

Vì vậy:

\[
X-m\mid(X>m)\sim\operatorname{Geom}(p).
\]

Đây là cách phát biểu đầy đủ hơn: không chỉ xác suất đuôi, mà toàn bộ phân phối của thời gian chờ còn lại giống phân phối ban đầu.

## 8. Tỷ lệ nguy cơ thành công không đổi

Một cách nhìn khác về tính không nhớ là **tỷ lệ nguy cơ** (hazard rate).

Xác suất thành công ở lần \(k\), với điều kiện chưa thành công trước lần đó, là:

\[
P(X=k\mid X\geq k).
\]

Ta có:

\[
P(X=k)=q^{k-1}p,\qquad
P(X\geq k)=q^{k-1}.
\]

Do đó:

\[
\boxed{
P(X=k\mid X\geq k)=p.
}
\]

Ở mỗi lần thử, nếu quá trình vẫn chưa thành công, xác suất thành công ngay lần kế tiếp luôn bằng \(p\), bất kể đã chờ bao lâu.

Điều này giải thích tại sao phân phối hình học không nhớ. Trong nhiều mô hình thời gian chờ khác, nguy cơ có thể tăng hoặc giảm theo thời gian, dẫn đến tính chất không nhớ không còn đúng.

## 9. Tìm số lần thử cần thiết để đạt một mức xác suất

Một câu hỏi thực tế là cần thử tối đa bao nhiêu lần để xác suất đã thành công đạt ít nhất một mức \(\alpha\).

Ta cần tìm số nguyên nhỏ nhất \(k\) sao cho:

\[
P(X\leq k)\geq\alpha.
\]

Dùng CDF:

\[
1-q^k\geq\alpha.
\]

Suy ra:

\[
q^k\leq1-\alpha.
\]

Với \(0<p<1\), lấy logarit:

\[
k\ln q\leq\ln(1-\alpha).
\]

Vì \(\ln q<0\), khi chia hai vế cho \(\ln q\), chiều bất đẳng thức đổi:

\[
k\geq\frac{\ln(1-\alpha)}{\ln q}.
\]

Vậy số lần thử tối thiểu là:

\[
\boxed{
k_{\min}
=
\left\lceil
\frac{\ln(1-\alpha)}{\ln(1-p)}
\right\rceil.
}
\]

Công thức áp dụng cho \(0<p<1\) và \(0<\alpha<1\). Nếu \(p=1\), chỉ cần một lần thử.

### 9.1. Ví dụ đạt ít nhất 95% khả năng thành công

Giả sử \(p=0.1\) và muốn xác suất thành công trong tối đa \(k\) lần đạt ít nhất 95%.

\[
\begin{aligned}
k_{\min}
&=\left\lceil
\frac{\ln(0.05)}{\ln(0.9)}
\right\rceil\\
&=\lceil28.43\ldots\rceil\\
&=29.
\end{aligned}
\]

Kiểm tra:

\[
P(X\leq29)=1-0.9^{29}\approx0.9529.
\]

Trong 28 lần, xác suất vẫn chưa thành công là \(0.9^{28}\), nên xác suất thành công chưa đạt 95%. Vì thế 29 là số lần nhỏ nhất thỏa yêu cầu.

### 9.2. Trung vị của thời gian chờ

Trung vị là số lần thử nhỏ nhất \(k\) sao cho:

\[
P(X\leq k)\geq0.5.
\]

Nó có thể khác kỳ vọng \(1/p\). Ví dụ với \(p=0.2\), trung vị là:

\[
k_{\text{med}}
=
\left\lceil
\frac{\ln(0.5)}{\ln(0.8)}
\right\rceil
=4,
\]

trong khi kỳ vọng là 5.

Khi phân phối lệch phải và có đuôi dài, trung vị thường mô tả một lần chạy điển hình khác với kỳ vọng.

## 10. Phân phối hình học và số lần thất bại

Đặt:

\[
Y=\text{số lần thất bại trước thành công đầu tiên}.
\]

Khi đó:

\[
Y=X-1
\]

và miền giá trị là:

\[
Y\in\{0,1,2,\ldots\}.
\]

Để \(Y=k\), cần \(k\) lần thất bại rồi đến một lần thành công. Vì vậy:

\[
\boxed{
P(Y=k)=q^kp,\qquad k=0,1,2,\ldots
}
\]

Kỳ vọng:

\[
\boxed{E[Y]=\frac qp=\frac{1-p}{p}.}
\]

Phương sai không đổi khi trừ một hằng số:

\[
\boxed{\operatorname{Var}(Y)=\frac q{p^2}.}
\]

### 10.1. Ví dụ

Với \(p=0.2\), số lần thất bại kỳ vọng trước thành công là:

\[
E[Y]=\frac{0.8}{0.2}=4.
\]

Số lần thử kỳ vọng tính cả lần thành công là:

\[
E[X]=E[Y]+1=5.
\]

Hai kết quả không mâu thuẫn. Một kết quả đếm số lần thất bại, kết quả còn lại đếm cả lần thành công cuối cùng.

### 10.2. Bảng phân biệt công thức

| Đại lượng | Đếm lần thử \(X\) | Đếm lần thất bại \(Y\) |
|---|---|---|
| Miền giá trị | \(1,2,\ldots\) | \(0,1,\ldots\) |
| PMF | \(q^{k-1}p\) | \(q^kp\) |
| Kỳ vọng | \(1/p\) | \(q/p\) |
| Phương sai | \(q/p^2\) | \(q/p^2\) |
| Xác suất đuôi | \(P(X>k)=q^k\) | \(P(Y\geq k)=q^k\) |

Luôn xác định biến đang đếm điều gì trước khi áp dụng công thức.

## 11. Mô phỏng phân phối hình học

Có thể mô phỏng một biến hình học bằng cách lặp các phép thử Bernoulli cho đến khi thành công.

### 11.1. Mã giả

~~~text
sampleGeometric(p):
    trials = 0

    repeat:
        trials = trials + 1
        success = BernoulliTrial(p)
    until success

    return trials
~~~

Mỗi lần gọi hàm trả về số lần thử, tính cả lần thành công.

### 11.2. Cài đặt Python

~~~python
import random


def sample_geometric(p):
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")

    trials = 0

    while True:
        trials += 1
        if random.random() < p:
            return trials


p = 0.2
samples = [sample_geometric(p) for _ in range(100_000)]

sample_mean = sum(samples) / len(samples)
theoretical_mean = 1 / p

print("Sample mean:", sample_mean)
print("Theoretical mean:", theoretical_mean)
~~~

Kết quả mô phỏng sẽ thay đổi theo bộ sinh số ngẫu nhiên, nhưng khi số mẫu đủ lớn, trung bình mẫu thường gần \(1/p\).

### 11.3. So sánh tần suất với PMF lý thuyết

Có thể đếm tần suất số lần thử \(k\) trong mẫu rồi so sánh với:

\[
P(X=k)=q^{k-1}p.
\]

Ví dụ với \(p=0.2\):

| \(k\) | Xác suất lý thuyết |
|---:|---:|
| 1 | 0.20000 |
| 2 | 0.16000 |
| 3 | 0.12800 |
| 4 | 0.10240 |
| 5 | 0.08192 |

Các xác suất giảm theo hệ số 0.8. Tần suất thực nghiệm sẽ dao động quanh các giá trị này.

### 11.4. Giới hạn của mô phỏng

- Một lần mô phỏng hữu hạn không thể xác nhận chính xác phân phối.
- Các kết quả mô phỏng cần dùng nguồn ngẫu nhiên phù hợp.
- Khi \(p\) rất nhỏ, một mẫu có thể cần nhiều vòng lặp; thời gian chạy trung bình tăng theo \(1/p\).
- Với \(p=0\), vòng lặp không bao giờ kết thúc, nên hàm phải từ chối tham số này.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Truyền lại gói tin

Giả sử mỗi lần truyền lại một gói tin có xác suất nhận xác nhận thành công là \(p\), độc lập với các lần trước. Số lần truyền đến khi nhận xác nhận đầu tiên có phân phối hình học.

Nếu \(p=0.9\), số lần truyền kỳ vọng là:

\[
E[X]=\frac1{0.9}\approx1.111.
\]

Tuy nhiên, nếu xác suất thành công phụ thuộc chất lượng mạng thay đổi theo thời gian, mô hình hình học với \(p\) cố định có thể không còn phù hợp.

### 12.2. Thử ngẫu nhiên để tìm nghiệm

Một thuật toán sinh ứng viên ngẫu nhiên. Mỗi ứng viên độc lập có xác suất \(p\) vượt qua điều kiện kiểm tra. Số ứng viên cần thử đến khi gặp ứng viên đầu tiên đạt yêu cầu có kỳ vọng \(1/p\).

Ví dụ, nếu mỗi ứng viên có xác suất đạt yêu cầu 0.01, số ứng viên trung bình cần thử là 100.

Cần phân biệt giả định độc lập của các ứng viên với thực tế một bộ sinh có thể tạo ra các ứng viên tương quan hoặc lặp lại.

### 12.3. Thăm dò và kiểm tra hệ thống

Một phép kiểm tra ngẫu nhiên phát hiện lỗi với xác suất \(p\) trong mỗi lần kiểm tra độc lập. Số lượt kiểm tra đến lần phát hiện đầu tiên có thể được mô hình hóa bằng phân phối hình học.

Kết quả kỳ vọng \(1/p\) giúp ước lượng số lượt cần thiết, còn CDF cho biết xác suất phát hiện được lỗi trong một ngân sách lượt kiểm tra nhất định.

### 12.4. Giới hạn của mô hình khi có giới hạn thử

Một hệ thống thực tế có thể chỉ cho phép tối đa \(M\) lần thử rồi dừng. Khi đó thời gian chờ quan sát được có thể bị kiểm duyệt hoặc bị chặn:

- Nếu thành công trong \(M\) lần, ta ghi số lần thử thực tế.
- Nếu không thành công sau \(M\) lần, ta ghi nhận chưa thành công trong giới hạn cho phép.

Không nên tự động xem số lần thử bị chặn là một biến hình học chuẩn; cần mô hình hóa thêm trạng thái hết lượt hoặc biến quan sát phù hợp.

## 13. Khi nào không nên dùng phân phối hình học?

Phân phối hình học dựa trên xác suất thành công cố định và các phép thử độc lập. Nếu các giả định này không đúng, các công thức về PMF, kỳ vọng và tính không nhớ có thể sai.

### 13.1. Xác suất thành công thay đổi theo thời gian

Nếu xác suất thành công ở lần \(k\) là \(p_k\), xác suất thành công lần đầu tại \(k\) là:

\[
P(X=k)=
\left(\prod_{i=1}^{k-1}(1-p_i)\right)p_k,
\]

giả sử các lần thử độc lập nhưng xác suất có thể khác nhau.

Biểu thức này chỉ rút gọn thành \(q^{k-1}p\) khi mọi \(p_i=p\).

### 13.2. Các lần thử phụ thuộc nhau

Nếu thất bại trước làm thay đổi xác suất thành công sau, ta không thể nhân đơn giản các xác suất thất bại bằng cùng một \(q\).

Ví dụ, một hệ thống có thể tự phục hồi sau mỗi lần lỗi, khiến xác suất thành công tăng dần; hoặc một thiết bị nóng lên sau mỗi lần thử, khiến xác suất thành công giảm dần.

### 13.3. Có nhiều loại thành công

Nếu quá trình dừng khi gặp một trong nhiều loại kết quả, có thể gộp chúng thành “thành công” nếu xác suất tổng hợp cố định và các lần thử độc lập. Nếu từng loại thành công có ý nghĩa khác nhau hoặc tác động đến trạng thái tiếp theo, cần mô hình chi tiết hơn.

### 13.4. Thời gian giữa các lần thử không cố định

Phân phối hình học đếm **số lần thử**, không trực tiếp mô tả thời gian liên tục. Nếu các lần thử cách nhau các khoảng thời gian khác nhau, số lần thử đến thành công vẫn có thể hình học nhưng thời gian thực đến thành công không nhất thiết có phân phối hình học hay phân phối mũ.

Trong mô hình thời gian liên tục với tốc độ xảy ra không đổi, phân phối mũ thường là mô hình tương ứng cho thời gian chờ.

## 14. Liên hệ với phân phối nhị thức âm

Phân phối hình học mô tả số lần thử đến thành công thứ nhất. Nếu thay vào đó ta tiếp tục cho đến khi đạt \(r\) lần thành công, số lần thử tổng cộng có phân phối **nhị thức âm**.

Khi \(r=1\), phân phối nhị thức âm trở thành phân phối hình học theo quy ước đếm số lần thử.

Điều này cho thấy phân phối hình học là trường hợp đơn giản nhất của một họ mô hình đếm số lần thử đến khi đạt số thành công mục tiêu.

Ví dụ:

- Chờ gói tin đầu tiên được xác nhận: phân phối hình học.
- Chờ đủ 5 gói tin được xác nhận thành công: phân phối nhị thức âm.

## 15. Quy trình giải bài toán phân phối hình học

Khi gặp bài toán thời gian chờ thành công đầu tiên, thực hiện:

1. **Xác định phép thử.** Mỗi lần thử có hai loại kết quả theo tiêu chí thành công/thất bại.
2. **Kiểm tra giả định.** Các lần thử độc lập và xác suất thành công có cố định không?
3. **Xác định cách đếm.** Biến đếm số lần thử gồm lần thành công hay chỉ số lần thất bại?
4. **Đặt tham số.** Gọi \(p\) là xác suất thành công, \(q=1-p\).
5. **Chọn công thức.** PMF cho đúng lần, CDF cho tối đa \(k\) lần, xác suất đuôi cho chờ lâu hơn \(k\) lần.
6. **Tính đại lượng trung tâm.** Kỳ vọng \(1/p\), phương sai \(q/p^2\) nếu biến đếm số lần thử.
7. **Xét tính không nhớ.** Chỉ dùng khi mô hình giữ nguyên xác suất và độc lập.
8. **Đọc kết quả theo ngữ cảnh.** Phân biệt trung bình, xác suất đạt hạn và giới hạn cứng.
9. **Kiểm tra miền giá trị.** \(0<p\leq1\), xác suất thuộc \([0,1]\), và biến \(X\) nhận số nguyên dương.

## 16. Những lỗi thường gặp

**Nhầm số lần thử với số lần thất bại.** Nếu \(X\) đếm cả lần thành công thì miền bắt đầu từ 1 và \(E[X]=1/p\). Nếu \(Y\) đếm số lần thất bại thì miền bắt đầu từ 0 và \(E[Y]=(1-p)/p\).

**Quên nhân xác suất thành công ở lần cuối.** Để thành công lần đầu tại \(k\), phải có \(k-1\) lần thất bại rồi một lần thành công: \(q^{k-1}p\).

**Dùng \(q^k\) làm xác suất thành công đúng lần \(k\).** \(q^k\) là xác suất thất bại trong \(k\) lần đầu, tức \(P(X>k)\).

**Nhầm \(P(X>k)\) với \(P(X\geq k)\).** Hai biểu thức lệch nhau một số mũ vì một bên yêu cầu thất bại \(k\) lần, bên kia chỉ cần thất bại \(k-1\) lần.

**Cho rằng các lần thử phải có xác suất thành công bằng 1/2.** Tham số \(p\) có thể là bất kỳ giá trị nào trong \((0,1]\).

**Dùng công thức hình học khi xác suất thay đổi.** Nếu \(p_k\) thay đổi theo lần thử, phải dùng tích các xác suất thất bại tương ứng.

**Giả định độc lập mà không kiểm tra.** Một lần thất bại có thể làm thay đổi trạng thái hoặc xác suất của lần tiếp theo.

**Hiểu kỳ vọng là số lần tối đa.** \(1/p\) là trung bình, không phải thời hạn bảo đảm.

**Áp dụng tính không nhớ cho mọi quá trình.** Tính không nhớ là tính chất đặc biệt của phân phối hình học trong mô hình Bernoulli lặp độc lập, xác suất không đổi.

**Dùng \(p=0\) trong công thức kỳ vọng.** Khi \(p=0\), thành công không bao giờ xảy ra; thời gian chờ hữu hạn không có phân phối hình học chuẩn và \(1/p\) không xác định.

**Bỏ qua quy ước của thư viện.** Một thư viện có thể trả về số lần thất bại trước thành công, trong khi tài liệu khác đếm cả lần thành công.

## 17. Bài tập tự kiểm tra

**Bài 1 — Nhận diện tham số.** Một lần gửi gói tin được xác nhận với xác suất 0.25, độc lập giữa các lần gửi. Xác định \(p\), \(q\) và miền giá trị của số lần gửi đến xác nhận đầu tiên.

**Bài 2 — PMF.** Với \(p=0.3\), tính xác suất thành công lần đầu ở lần thử thứ tư.

**Bài 3 — CDF.** Với \(p=0.2\), tính xác suất có thành công trong tối đa ba lần thử.

**Bài 4 — Xác suất đuôi.** Với \(p=0.1\), tính xác suất phải chờ hơn năm lần thử.

**Bài 5 — Kỳ vọng.** Một phép thử có xác suất thành công 0.04. Tính số lần thử kỳ vọng đến thành công đầu tiên.

**Bài 6 — Phương sai.** Với \(p=0.5\), tính phương sai và độ lệch chuẩn của số lần thử đến thành công đầu tiên.

**Bài 7 — Quy ước đếm.** Một quá trình có \(p=0.2\). Tính kỳ vọng số lần thất bại trước thành công và kỳ vọng số lần thử tính cả thành công.

**Bài 8 — Không nhớ.** Với \(p=0.1\), biết đã thất bại 7 lần. Tính xác suất cần thêm hơn 4 lần thử nữa mới thành công.

**Bài 9 — Đạt ngưỡng xác suất.** Với \(p=0.2\), cần ít nhất bao nhiêu lần thử để xác suất thành công trong giới hạn đó đạt tối thiểu 90%?

**Bài 10 — Cận đuôi.** Với \(p=0.05\), dùng \(P(X>k)\leq e^{-pk}\) để tìm một số nguyên \(k\) đủ bảo đảm xác suất chờ hơn \(k\) lần không vượt 0.01.

**Bài 11 — Kiểm tra giả định.** Một thiết bị có xác suất thành công tăng sau mỗi lần thất bại. Có thể dùng trực tiếp PMF hình học \(q^{k-1}p\) với một \(p\) cố định không? Giải thích.

**Bài 12 — Mô phỏng.** Viết hàm giả mã trả về số lần thử đến thành công đầu tiên. Nêu điều kiện tham số để thuật toán kết thúc với xác suất 1.

**Đáp án gợi ý:**

1. \(p=0.25\), \(q=0.75\), \(X\in\{1,2,3,\ldots\}\).
2. \(P(X=4)=0.7^3\cdot0.3=0.1029\).
3. \(P(X\leq3)=1-0.8^3=0.488\).
4. \(P(X>5)=0.9^5=0.59049\).
5. \(E[X]=1/0.04=25\) lần thử.
6. \(\operatorname{Var}(X)=0.5/0.5^2=2\); độ lệch chuẩn \(\sqrt2\).
7. \(E[Y]=0.8/0.2=4\) lần thất bại; \(E[X]=5\) lần thử.
8. Theo tính không nhớ, xác suất bằng \(P(X>4)=0.9^4=0.6561\).
9. Cần \(k=\left\lceil\ln(0.1)/\ln(0.8)\right\rceil=11\) lần thử.
10. Cần \(e^{-0.05k}\leq0.01\), nên \(k\geq\ln(100)/0.05\approx92.11\); chọn \(k=93\).
11. Không. Xác suất thay đổi theo số lần thử, nên cần mô hình với các tham số \(p_k\) hoặc một mô hình trạng thái phù hợp.
12. Lặp thử Bernoulli với xác suất \(p\), tăng bộ đếm sau mỗi lần và dừng khi thành công. Với \(0<p\leq1\), thuật toán kết thúc với xác suất 1; nếu \(p=0\), nó không bao giờ kết thúc.

## 18. Kết luận học tập

Phân phối hình học mô tả số lần thử độc lập cần thực hiện cho đến thành công đầu tiên, khi xác suất thành công \(p\) không đổi. Với biến \(X\) đếm cả lần thành công:

\[
P(X=k)=(1-p)^{k-1}p,\qquad k\geq1.
\]

Các công thức quan trọng là:

\[
P(X\leq k)=1-(1-p)^k,
\]

\[
P(X>k)=(1-p)^k,
\]

\[
E[X]=\frac1p,\qquad
\operatorname{Var}(X)=\frac{1-p}{p^2}.
\]

Tính chất không nhớ cho biết sau một số lần thất bại, phân phối của số lần thử bổ sung vẫn giống như lúc bắt đầu. Điều này xuất phát từ xác suất thành công cố định và tính độc lập giữa các lần thử.

Trong khoa học máy tính, mô hình hình học hỗ trợ ước lượng số lần truyền lại, thử ứng viên ngẫu nhiên và kiểm tra hệ thống. Trước khi áp dụng, hãy xác nhận phép thử có xác suất thành công ổn định, các lần thử độc lập và quy ước biến đang đếm có bao gồm lần thành công hay không.
