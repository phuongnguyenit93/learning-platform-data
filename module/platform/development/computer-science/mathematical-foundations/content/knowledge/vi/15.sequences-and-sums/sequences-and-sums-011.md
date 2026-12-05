# Bất đẳng thức cơ bản và đánh giá cận của tổng

Khi phân tích một dãy hoặc một thuật toán, ta thường không cần biết chính xác tổng có giá trị bao nhiêu. Nhiều khi chỉ cần chứng minh tổng không vượt quá một cận trên, không nhỏ hơn một cận dưới, hoặc tăng theo cấp độ nào khi kích thước đầu vào lớn. Bất đẳng thức cung cấp công cụ để thực hiện các lập luận đó.

Trong toán rời rạc và khoa học máy tính, đánh giá cận của tổng xuất hiện khi đếm số lần lặp, phân tích vòng lặp lồng nhau, ước lượng số phép toán, chứng minh giới hạn bộ nhớ và so sánh tốc độ tăng trưởng. Bài học này trình bày các quy tắc bất đẳng thức thường dùng, các công thức tổng cơ bản và cách kết hợp chúng để tìm cận.

## 1. Quy tắc biến đổi bất đẳng thức

### 1.1. Cộng cùng một số

Với các số thực \(a,b,c\), nếu:

\[
a\leq b,
\]

thì:

\[
a+c\leq b+c.
\]

Cộng hoặc trừ cùng một số ở hai vế không làm đổi chiều bất đẳng thức.

Ví dụ, từ \(n\leq 2n+3\), ta có thể trừ \(n\) ở hai vế để được \(0\leq n+3\).

### 1.2. Nhân hoặc chia với số dương

Nếu \(a\leq b\) và \(c>0\), thì:

\[
ac\leq bc,\qquad \frac{a}{c}\leq\frac{b}{c}.
\]

Chiều bất đẳng thức được giữ nguyên khi nhân hoặc chia với số dương.

### 1.3. Nhân hoặc chia với số âm

Nếu \(a\leq b\) và \(c<0\), thì:

\[
ac\geq bc.
\]

Chiều bất đẳng thức bị đảo khi nhân hoặc chia với số âm.

Ví dụ:

\[
2<5\quad\Longrightarrow\quad -2>-5.
\]

Một lỗi thường gặp là nhân hai vế với biểu thức chứa biến mà không xét dấu của biểu thức đó. Trước khi nhân hoặc chia, phải xác định biểu thức dương, âm hay có thể bằng 0.

### 1.4. Lấy nghịch đảo

Nếu \(0<a\leq b\), thì:

\[
\frac1a\geq\frac1b.
\]

Trên các số dương, hàm \(1/x\) giảm: số ban đầu càng lớn thì nghịch đảo càng nhỏ.

Ví dụ, với \(k\geq1\):

\[
\frac1{k+1}\leq\frac1k.
\]

### 1.5. Bình phương

Nếu \(0\leq a\leq b\), thì:

\[
a^2\leq b^2.
\]

Điều kiện không âm rất quan trọng. Nếu cho phép số âm, bình phương không bảo toàn thứ tự trên toàn trục số: chẳng hạn \(-3<-2\) nhưng \(9>4\).

### 1.6. So sánh từng phần tử rồi cộng

Nếu:

\[
a_k\leq b_k\qquad (1\leq k\leq n),
\]

thì:

\[
\sum_{k=1}^{n}a_k\leq
\sum_{k=1}^{n}b_k.
\]

Đây là nguyên tắc so sánh tổng quan trọng nhất: chỉ cần chặn từng số hạng theo cùng một chiều rồi cộng lại.

Nếu \(0\leq a_k\leq b_k\), tổng của các số hạng không âm cũng thỏa:

\[
0\leq\sum_{k=1}^{n}a_k
\leq\sum_{k=1}^{n}b_k.
\]

## 2. Bất đẳng thức tam giác và so sánh trị tuyệt đối

### 2.1. Trị tuyệt đối

Với số thực \(x\):

\[
|x|=
\begin{cases}
x,&x\geq0,\\
-x,&x<0.
\end{cases}
\]

Trị tuyệt đối biểu diễn khoảng cách từ \(x\) đến 0. Một số tính chất cơ bản:

\[
|x|\geq0,\qquad |-x|=|x|,\qquad |xy|=|x||y|.
\]

### 2.2. Bất đẳng thức tam giác

Với hai số thực hoặc hai số phức \(a,b\):

\[
\boxed{|a+b|\leq|a|+|b|.}
\]

Áp dụng lặp lại cho \(n\) số:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sum_{k=1}^{n}|a_k|.
\]

Vì:

\[
-|a_k|\leq a_k\leq|a_k|,
\]

nên tổng cũng thỏa:

\[
-\sum_{k=1}^{n}|a_k|
\leq\sum_{k=1}^{n}a_k
\leq\sum_{k=1}^{n}|a_k|.
\]

### 2.3. Ứng dụng khi các số hạng có dấu

Nếu tổng có cả số hạng dương và âm, không thể chỉ cộng các cận trên của từng số hạng dương mà bỏ qua số hạng âm. Bất đẳng thức tam giác cho một cận trên an toàn:

\[
\left|a_1+a_2+\cdots+a_n\right|
\leq |a_1|+|a_2|+\cdots+|a_n|.
\]

Cận này đôi khi chưa chặt, vì nó bỏ qua khả năng triệt tiêu giữa các số hạng trái dấu. Tuy nhiên, nó luôn hữu ích khi cần một cận đơn giản.

## 3. Bất đẳng thức trung bình cộng – trung bình nhân

### 3.1. Phát biểu

Với \(n\) số thực không âm \(x_1,\ldots,x_n\):

\[
\boxed{
\frac{x_1+x_2+\cdots+x_n}{n}
\geq
\sqrt[n]{x_1x_2\cdots x_n}.
}
\]

Đây là bất đẳng thức **trung bình cộng – trung bình nhân** (AM–GM).

Viết tương đương:

\[
\sum_{k=1}^{n}x_k
\geq n\sqrt[n]{\prod_{k=1}^{n}x_k}.
\]

Dấu bằng xảy ra khi và chỉ khi các số \(x_1,\ldots,x_n\) bằng nhau.

### 3.2. Trường hợp hai số

Với \(a,b\geq0\):

\[
\frac{a+b}{2}\geq\sqrt{ab}.
\]

Bình phương hai vế không âm, ta được:

\[
\frac{(a+b)^2}{4}\geq ab
\]

hay:

\[
(a-b)^2\geq0.
\]

Đẳng thức xảy ra khi \(a=b\).

### 3.3. Dùng AM–GM để chặn tổng

Giả sử \(x_1,\ldots,x_n>0\) và tích của chúng đã biết:

\[
\prod_{k=1}^{n}x_k=P.
\]

AM–GM cho:

\[
\sum_{k=1}^{n}x_k\geq nP^{1/n}.
\]

Đây là cận dưới của tổng. Ví dụ, nếu \(x_1x_2x_3x_4=16\), thì:

\[
x_1+x_2+x_3+x_4
\geq4\sqrt[4]{16}=8.
\]

### 3.4. Ứng dụng để chặn biểu thức dạng \(x+n/x\)

Với \(x>0\) và \(n>0\):

\[
x+\frac{n}{x}
\geq2\sqrt{x\cdot\frac{n}{x}}
=2\sqrt n.
\]

AM–GM giúp tìm cận dưới mà không cần giải bài toán tối ưu bằng đạo hàm.

## 4. Bất đẳng thức Cauchy–Schwarz

### 4.1. Phát biểu

Với hai dãy số thực \(a_1,\ldots,a_n\) và \(b_1,\ldots,b_n\):

\[
\boxed{
\left(\sum_{k=1}^{n}a_kb_k\right)^2
\leq
\left(\sum_{k=1}^{n}a_k^2\right)
\left(\sum_{k=1}^{n}b_k^2\right).
}
\]

Đây là bất đẳng thức **Cauchy–Schwarz**.

Một trường hợp đặc biệt, chọn \(b_k=1\):

\[
\boxed{
\left(\sum_{k=1}^{n}a_k\right)^2
\leq n\sum_{k=1}^{n}a_k^2.
}
\]

Do đó:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sqrt{n\sum_{k=1}^{n}a_k^2}.
\]

### 4.2. Ví dụ

Cho \(a_1,\ldots,a_n\) là các số thực. Nếu:

\[
\sum_{k=1}^{n}a_k^2\leq M,
\]

thì:

\[
\left|\sum_{k=1}^{n}a_k\right|
\leq\sqrt{nM}.
\]

Ta đã chuyển một cận về tổng bình phương thành cận về trị tuyệt đối của tổng.

### 4.3. Dấu bằng

Dấu bằng trong Cauchy–Schwarz xảy ra khi hai vector \((a_1,\ldots,a_n)\) và \((b_1,\ldots,b_n)\) phụ thuộc tuyến tính, tức một vector là bội của vector kia (bao gồm trường hợp vector không).

Trong trường hợp đặc biệt \(b_k=1\), dấu bằng xảy ra khi mọi \(a_k\) bằng nhau.

### 4.4. Khi nào dùng?

Cauchy–Schwarz hữu ích khi:

- Cần chặn tổng của tích hai dãy.
- Biết tổng bình phương nhưng cần chặn tổng thường.
- Phân tích sai số hoặc tổng các thành phần.
- Chuyển một biểu thức nhiều biến thành tích của hai đại lượng dễ đánh giá.

## 5. Bất đẳng thức Bernoulli và logarit

### 5.1. Bất đẳng thức Bernoulli

Với số nguyên \(n\geq0\) và số thực \(x\geq-1\):

\[
\boxed{(1+x)^n\geq1+nx.}
\]

Ví dụ, với \(x\geq0\):

\[
(1+x)^n\geq1+nx.
\]

Bất đẳng thức này thường được dùng để chặn lũy thừa hoặc chứng minh một dãy tăng.

### 5.2. Hai cận logarit cơ bản

Với \(x>-1\):

\[
\boxed{\ln(1+x)\leq x.}
\]

Với \(x\geq0\), ta còn có:

\[
\boxed{\frac{x}{1+x}\leq\ln(1+x)\leq x.}
\]

Các cận này cho phép thay logarit bằng biểu thức hữu tỉ đơn giản hơn khi cần đánh giá tổng.

Thay \(x=1/k\), với \(k\geq1\):

\[
\frac{1}{k+1}
\leq\ln\left(1+\frac1k\right)
\leq\frac1k.
\]

Đây là một bước then chốt để đánh giá tổng điều hòa.

### 5.3. Cận cho hàm mũ

Với mọi số thực \(x\):

\[
1+x\leq e^x.
\]

Đặc biệt, với \(x\geq0\), lũy thừa \((1+x)^n\) có thể được chặn trên bởi \(e^{nx}\):

\[
(1+x)^n\leq e^{nx}.
\]

Kết hợp với Bernoulli:

\[
1+nx\leq(1+x)^n\leq e^{nx}
\qquad(x\geq0).
\]

Các cận này hữu ích khi phân tích tích nhiều thừa số gần 1 hoặc xác suất và tăng trưởng theo từng bước.

## 6. Tổng cấp số cộng

### 6.1. Tổng các số tự nhiên đầu tiên

Tổng:

\[
S_n=1+2+\cdots+n
\]

có công thức:

\[
\boxed{S_n=\frac{n(n+1)}2.}
\]

Một cách chứng minh là ghép số đầu và số cuối:

\[
1+n=2+(n-1)=\cdots=n+1.
\]

Có \(n\) số hạng; ghép theo cặp cho tổng \(n(n+1)\), rồi chia đôi vì mỗi số hạng được tính hai lần.

### 6.2. Tổng một cấp số cộng bất kỳ

Với cấp số cộng có số hạng đầu \(a\), công sai \(d\), và \(n\) số hạng:

\[
a+(a+d)+\cdots+(a+(n-1)d)
=\frac{n}{2}\left(2a+(n-1)d\right).
\]

### 6.3. Cận tăng trưởng

Với \(n\geq1\):

\[
\frac{n^2}{2}
\leq\frac{n(n+1)}2
\leq n^2.
\]

Vì vậy:

\[
\sum_{k=1}^{n}k=\Theta(n^2).
\]

Ở đây \(\Theta(n^2)\) nghĩa là tổng bị chặn dưới và trên bởi các hằng số dương nhân với \(n^2\), khi \(n\) đủ lớn.

## 7. Tổng bình phương và tổng lập phương

### 7.1. Tổng bình phương

Ta có:

\[
\boxed{
\sum_{k=1}^{n}k^2
=1^2+2^2+\cdots+n^2
=\frac{n(n+1)(2n+1)}6.
}
\]

Khai triển cho thấy số hạng bậc cao nhất là \(n^3/3\). Do đó:

\[
\sum_{k=1}^{n}k^2=\Theta(n^3).
\]

### 7.2. Tổng lập phương

Một công thức đẹp là:

\[
\boxed{
\sum_{k=1}^{n}k^3
=\left(\frac{n(n+1)}2\right)^2.
}
\]

Vì tổng các số tự nhiên là \(\Theta(n^2)\), bình phương của tổng đó là \(\Theta(n^4)\). Do vậy:

\[
\sum_{k=1}^{n}k^3=\Theta(n^4).
\]

### 7.3. Tổng lũy thừa tổng quát

Với số thực cố định \(p\geq0\):

\[
\boxed{
\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).
}
\]

Kết quả này có thể chứng minh bằng cách so sánh với tích phân của hàm tăng \(x^p\). Ta sẽ dùng phương pháp tích phân ở phần sau.

## 8. Tổng cấp số nhân

### 8.1. Công thức tổng hữu hạn

Với \(r\ne1\):

\[
\boxed{
\sum_{k=0}^{n}r^k
=1+r+r^2+\cdots+r^n
=\frac{r^{n+1}-1}{r-1}.
}
\]

Nếu \(r=1\), tổng có \(n+1\) số hạng bằng 1, nên tổng là \(n+1\).

### 8.2. Trường hợp \(0\leq r<1\)

Với \(0\leq r<1\):

\[
1+r+\cdots+r^n
\leq\frac{1}{1-r}.
\]

Khi \(n\rightarrow\infty\), tổng tiến đến:

\[
\boxed{\sum_{k=0}^{\infty}r^k=\frac1{1-r}.}
\]

Đây là ví dụ về một tổng vô hạn có giá trị hữu hạn.

### 8.3. Trường hợp \(r>1\)

Với \(r>1\), tổng tăng cùng cấp với số hạng lớn nhất:

\[
\sum_{k=0}^{n}r^k=\Theta(r^n).
\]

Vì:

\[
r^n\leq\sum_{k=0}^{n}r^k
\leq\frac{r^{n+1}}{r-1}.
\]

Đối với phân tích thuật toán, một vòng lặp có số lần lặp tăng theo lũy thừa thường tạo ra chi phí tăng theo cấp số nhân.

## 9. Tổng điều hòa

### 9.1. Định nghĩa

Tổng điều hòa thứ \(n\) là:

\[
\boxed{
H_n=\sum_{k=1}^{n}\frac1k
=1+\frac12+\frac13+\cdots+\frac1n.
}
\]

Tổng này tăng chậm hơn mọi lũy thừa dương của \(n\), nhưng vẫn không bị chặn khi \(n\) tiến tới vô hạn.

### 9.2. Cận dưới bằng logarit

Từ:

\[
\ln\left(1+\frac1k\right)\leq\frac1k,
\]

cộng từ \(k=1\) đến \(n\):

\[
\sum_{k=1}^{n}\ln\left(1+\frac1k\right)
\leq H_n.
\]

Các logarit ở vế trái triệt tiêu theo tính chất logarit:

\[
\ln2+\ln\frac32+\cdots+\ln\frac{n+1}{n}
=\ln(n+1).
\]

Suy ra:

\[
\boxed{\ln(n+1)\leq H_n.}
\]

### 9.3. Cận trên bằng logarit

Với \(k\geq2\):

\[
\frac1k\leq\int_{k-1}^{k}\frac1x\,dx.
\]

Cộng từ \(k=2\) đến \(n\):

\[
\sum_{k=2}^{n}\frac1k
\leq\int_1^n\frac1x\,dx
=\ln n.
\]

Do đó:

\[
\boxed{H_n\leq1+\ln n.}
\]

Kết hợp hai cận:

\[
\boxed{\ln(n+1)\leq H_n\leq1+\ln n.}
\]

Vì vậy:

\[
H_n=\Theta(\log n).
\]

### 9.4. Ý nghĩa trong thuật toán

Tổng điều hòa thường xuất hiện khi vòng lặp trong chạy khoảng \(n/i\) lần ở vòng ngoài thứ \(i\):

\[
\sum_{i=1}^{n}\frac{n}{i}
=nH_n
=\Theta(n\log n).
\]

Đây là một nguồn phổ biến của độ phức tạp \(O(n\log n)\).

## 10. Đánh giá tổng bằng tích phân

### 10.1. Nguyên tắc so sánh

Cho \(f(x)\geq0\) là hàm giảm trên \([1,\infty)\). Với mỗi số nguyên \(k\geq1\), trên đoạn \([k,k+1]\):

\[
f(k+1)\leq f(x)\leq f(k).
\]

Lấy tích phân và cộng các đoạn, ta thu được:

\[
\boxed{
\int_1^{n+1}f(x)\,dx
\leq\sum_{k=1}^{n}f(k)
\leq f(1)+\int_1^nf(x)\,dx.
}
\]

Đây là tiêu chuẩn tích phân cho cận tổng của hàm giảm không âm.

### 10.2. Ví dụ với tổng điều hòa

Chọn \(f(x)=1/x\), là hàm dương và giảm trên \([1,\infty)\). Ta nhận được:

\[
\int_1^{n+1}\frac1x\,dx
\leq H_n
\leq1+\int_1^n\frac1x\,dx.
\]

Do đó:

\[
\ln(n+1)\leq H_n\leq1+\ln n.
\]

### 10.3. Tổng nghịch đảo bình phương

Chọn \(f(x)=1/x^2\):

\[
\sum_{k=1}^{n}\frac1{k^2}
\leq1+\int_1^n\frac1{x^2}\,dx.
\]

Với \(n\geq1\):

\[
\int_1^n\frac1{x^2}\,dx
=1-\frac1n<1.
\]

Suy ra:

\[
\sum_{k=1}^{n}\frac1{k^2}<2.
\]

Như vậy tổng nghịch đảo bình phương bị chặn trên bởi một hằng số độc lập với \(n\). Tổng vô hạn \(\sum_{k=1}^{\infty}1/k^2\) hội tụ; việc chứng minh giá trị chính xác của nó không cần thiết để có cận trên này.

### 10.4. Tổng lũy thừa bằng tích phân

Trường hợp \(p=0\), tổng bằng \(n\), nên kết quả đúng. Với \(p>0\), hàm \(f(x)=x^p\) không giảm trên \([0,\infty)\). Trên đoạn \([k-1,k]\), ta có \(x^p\leq k^p\), nên:

\[
\int_0^n x^p\,dx
\leq\sum_{k=1}^{n}k^p.
\]

Mặt khác, trên \([k,k+1]\), \(x^p\geq k^p\), nên:

\[
\sum_{k=1}^{n}k^p
\leq\int_1^{n+1}x^p\,dx.
\]

Tính tích phân:

\[
\frac{n^{p+1}}{p+1}
\leq\sum_{k=1}^{n}k^p
\leq\frac{(n+1)^{p+1}-1}{p+1}.
\]

Hai cận đều có cấp \(n^{p+1}\), vì vậy:

\[
\sum_{k=1}^{n}k^p=\Theta(n^{p+1}).
\]

## 11. Tổng dạng telescoping

### 11.1. Ý tưởng triệt tiêu

Một tổng có dạng:

\[
\sum_{k=1}^{n}(a_k-a_{k+1})
\]

được gọi là tổng telescoping nếu các số hạng ở giữa triệt tiêu khi khai triển:

\[
(a_1-a_2)+(a_2-a_3)+\cdots+(a_n-a_{n+1})
=a_1-a_{n+1}.
\]

Do đó:

\[
\boxed{
\sum_{k=1}^{n}(a_k-a_{k+1})
=a_1-a_{n+1}.
}
\]

### 11.2. Ví dụ phân tích phân thức

Ta có:

\[
\frac1{k(k+1)}
=\frac1k-\frac1{k+1}.
\]

Vì vậy:

\[
\begin{aligned}
\sum_{k=1}^{n}\frac1{k(k+1)}
&=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right)\\
&=1-\frac1{n+1}\\
&=\frac{n}{n+1}.
\end{aligned}
\]

Suy ra tổng luôn nhỏ hơn 1 và tiến đến 1 khi \(n\) tăng vô hạn.

### 11.3. Khi nào tìm dạng telescoping?

Nếu số hạng có mẫu là tích của hai biểu thức liên tiếp, hoặc có dạng hiệu giữa hai phân thức gần giống nhau, hãy thử phân tích thành:

\[
a_k-a_{k+1}.
\]

Phương pháp này thường cho công thức chính xác, chặt hơn việc chặn từng số hạng riêng lẻ.

## 12. So sánh tổng theo số hạng

### 12.1. Cận trên đơn giản

Nếu \(0\leq a_k\leq M\) với mọi \(1\leq k\leq n\), thì:

\[
0\leq\sum_{k=1}^{n}a_k\leq nM.
\]

Nếu \(a_k\leq M_k\), ta có:

\[
\sum_{k=1}^{n}a_k\leq\sum_{k=1}^{n}M_k.
\]

Đây là cách chặn trực tiếp khi mỗi số hạng có một cận dễ tính.

### 12.2. Chia miền tổng thành các đoạn

Đôi khi một cận đơn lẻ không phù hợp cho mọi chỉ số. Ta có thể chia tổng:

\[
\sum_{k=1}^{n}a_k
=\sum_{k=1}^{m}a_k+\sum_{k=m+1}^{n}a_k
\]

và dùng hai cận khác nhau trên hai đoạn.

Ví dụ, nếu \(a_k\leq1\) với mọi \(k\), nhưng \(a_k\leq1/k\) khi \(k\geq m\), thì:

\[
\sum_{k=1}^{n}a_k
\leq m+\sum_{k=m+1}^{n}\frac1k.
\]

Việc chia đoạn hữu ích khi số hạng thay đổi hành vi theo ngưỡng.

### 12.3. Tách số hạng lớn nhất

Với các số không âm:

\[
\sum_{k=1}^{n}a_k
\leq n\max_{1\leq k\leq n}a_k.
\]

Đôi khi có thể dùng cận chặt hơn bằng cách tách số hạng lớn nhất hoặc một số ít số hạng đầu:

\[
\sum_{k=1}^{n}a_k
=a_1+\sum_{k=2}^{n}a_k.
\]

Các số hạng đầu có thể lớn, trong khi phần đuôi có thể giảm nhanh và dễ chặn bằng tích phân hoặc cấp số nhân.

## 13. Tổng trong phân tích thuật toán

### 13.1. Vòng lặp lồng nhau tuyến tính

Xét:

    count = 0
    for i in range(1, n + 1):
        for j in range(1, i + 1):
            count += 1

Vòng ngoài chạy \(n\) lần. Ở vòng ngoài thứ \(i\), vòng trong chạy \(i\) lần. Tổng số lần thực hiện thân vòng trong là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2).
\]

Không nên chỉ nhân số lần lặp tối đa của hai vòng là \(n\cdot n\) rồi kết luận chính xác; cách đếm theo tổng cho biết số lần thực tế và cấp tăng trưởng.

### 13.2. Vòng lặp có số lần lặp giảm theo chỉ số

Xét:

    count = 0
    for i in range(1, n + 1):
        for j in range(1, n // i + 1):
            count += 1

Vòng trong chạy \(\lfloor n/i\rfloor\) lần ở vòng ngoài thứ \(i\). Vì:

\[
\frac ni-1
\leq\left\lfloor\frac ni\right\rfloor
\leq\frac ni,
\]

nên:

\[
nH_n-n
\leq T(n)
\leq nH_n.
\]

Với \(H_n=\Theta(\log n)\), suy ra:

\[
T(n)=\Theta(n\log n).
\]

### 13.3. Vòng lặp nhân đôi

Xét:

    i = 1
    while i <= n:
        process(i)
        i *= 2

Sau \(k\) lần cập nhật, \(i=2^k\). Vòng lặp dừng khi:

\[
2^k>n.
\]

Suy ra:

\[
k>\log_2 n.
\]

Số lần lặp là \(\lfloor\log_2 n\rfloor+1\) với \(n\geq1\), nên:

\[
T(n)=\Theta(\log n).
\]

### 13.4. Tổng hình học trong thuật toán chia để trị

Nếu mỗi mức của một quá trình có chi phí giảm một nửa:

\[
n+\frac n2+\frac n4+\cdots+1,
\]

thì đây là tổng cấp số nhân với công bội \(1/2\), nên:

\[
n+\frac n2+\frac n4+\cdots+1<2n.
\]

Tổng chi phí của tất cả các mức là \(O(n)\), mặc dù có nhiều mức.

### 13.5. Tổng điều hòa trong các vòng lặp theo ước

Một mẫu thường gặp là:

    for i in range(1, n + 1):
        for j in range(i, n + 1, i):
            process(j)

Ở vòng ngoài thứ \(i\), vòng trong xử lý các bội của \(i\) không vượt quá \(n\), có \(\lfloor n/i\rfloor\) phần tử. Tổng số lần xử lý:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(n\log n).
\]

Đây là một ví dụ cho thấy phân tích một thuật toán có thể cần kết hợp cận của số nguyên lấy phần nguyên với tổng điều hòa.

## 14. Chọn cận phù hợp

Khi cần đánh giá một tổng, hãy cân nhắc các công cụ theo đặc điểm của số hạng:

| Dạng tổng hoặc số hạng | Công cụ thường phù hợp | Cận hoặc kết quả điển hình |
|---|---|---|
| \(1+2+\cdots+n\) | Công thức cấp số cộng | \(\Theta(n^2)\) |
| \(1^2+2^2+\cdots+n^2\) | Công thức tổng bình phương | \(\Theta(n^3)\) |
| \(r^0+r^1+\cdots+r^n\) | Cấp số nhân | \(O(1)\) nếu \(0\leq r<1\); \(\Theta(r^n)\) nếu \(r>1\) cố định |
| \(\sum 1/k\) | So sánh tích phân hoặc logarit | \(\Theta(\log n)\) |
| \(\sum 1/k^p,\;p>1\) | So sánh tích phân | Bị chặn trên bởi hằng số |
| \(\sum k^p,\;p\geq0\) | So sánh tích phân | \(\Theta(n^{p+1})\) |
| \(\sum(a_k-a_{k+1})\) | Telescoping | Chỉ còn hai số hạng biên |
| Tổng có số hạng trái dấu | Bất đẳng thức tam giác | \(\left|\sum a_k\right|\leq\sum|a_k|\) |
| Tổng tích của hai dãy | Cauchy–Schwarz | Chặn bằng tích hai chuẩn bình phương |

Một cận tốt phải vừa đúng vừa đủ hữu ích. Cận quá lỏng vẫn có thể chứng minh được một giới hạn, nhưng có thể không đủ để xác định cấp tăng trưởng.

## 15. Quy trình đánh giá cận của tổng

Có thể giải một bài toán tổng theo trình tự:

1. **Xác định miền chỉ số:** tổng bắt đầu từ đâu, kết thúc ở đâu, có bỏ qua chỉ số nào không.
2. **Kiểm tra dấu:** các số hạng không âm hay có cả số âm; điều này quyết định có thể so sánh trực tiếp hay cần trị tuyệt đối.
3. **Tìm cấu trúc:** cấp số cộng, cấp số nhân, tổng lũy thừa, điều hòa, telescoping hay tổng có dạng khác.
4. **Chọn công cụ:** dùng công thức, so sánh từng số hạng, AM–GM, Cauchy–Schwarz, logarit hoặc tích phân.
5. **Tách đoạn nếu cần:** xử lý riêng các số hạng đầu và phần đuôi, hoặc chia tại một ngưỡng.
6. **Cộng các cận:** giữ đúng chiều bất đẳng thức và điều kiện áp dụng.
7. **Rút gọn cấp tăng trưởng:** bỏ các hằng số và số hạng bậc thấp khi mục tiêu là \(\Theta\), \(O\) hoặc \(\Omega\).
8. **Kiểm tra cận:** thử với các giá trị nhỏ và kiểm tra dấu bằng hoặc điều kiện biên để phát hiện lỗi chỉ số.

Khi chứng minh \(T(n)=\Theta(g(n))\), phải có cả cận trên và cận dưới:

\[
c_1g(n)\leq T(n)\leq c_2g(n)
\]

với các hằng số \(c_1,c_2>0\) và mọi \(n\) đủ lớn. Chỉ chứng minh một chiều thì mới có \(O\) hoặc \(\Omega\), chưa đủ để kết luận \(\Theta\).

## 16. Những lỗi thường gặp

- **Nhân với biểu thức chưa biết dấu:** có thể làm đảo chiều bất đẳng thức.
- **Lấy nghịch đảo mà không yêu cầu số dương:** quy tắc nghịch đảo cần điều kiện thích hợp.
- **Bình phương hai vế có số âm:** bình phương không bảo toàn thứ tự trên toàn trục số.
- **Cộng cận sai chiều:** khi cộng các bất đẳng thức, phải giữ cùng hướng.
- **Bỏ qua trị tuyệt đối:** tổng có số hạng âm có thể triệt tiêu; nếu cần chặn độ lớn, dùng \(\left|\sum a_k\right|\leq\sum|a_k|\).
- **Nhầm tổng điều hòa với tổng nghịch đảo bình phương:** \(H_n\) tăng như \(\log n\), còn \(\sum 1/k^2\) bị chặn.
- **Áp dụng công thức cấp số nhân khi \(r=1\):** trường hợp này phải xử lý riêng.
- **Quên chỉ số bắt đầu:** tổng từ \(k=0\) có thể khác tổng từ \(k=1\) một số hạng.
- **Dùng tích phân mà không kiểm tra đơn điệu:** cận tích phân phụ thuộc hàm tăng hay giảm và miền xét.
- **Kết luận \(\Theta\) từ một cận:** cần cả cận trên lẫn cận dưới.
- **Dùng cận quá lỏng:** cận \(O(n^2)\) không thay thế được kết luận \(\Theta(n\log n)\) nếu cần cấp chính xác hơn.

## 17. Tự kiểm tra

1. Khi nhân hai vế bất đẳng thức với số âm, điều gì xảy ra?
2. Nếu \(0<a\leq b\), so sánh \(1/a\) và \(1/b\).
3. Phát biểu bất đẳng thức tam giác cho tổng \(n\) số.
4. AM–GM cho cận nào của tổng khi biết tích các số không âm?
5. Viết trường hợp đặc biệt của Cauchy–Schwarz với \(b_k=1\).
6. Tính \(1+2+\cdots+n\).
7. Tổng \(1+2+\cdots+n\) thuộc cấp tăng trưởng nào?
8. Tổng \(1+1/2+\cdots+1/n\) có cận trên và dưới logarit nào?
9. Vì sao tổng \(\sum_{k=1}^{n}1/k^2\) bị chặn trên độc lập với \(n\)?
10. Tổng telescoping \(\sum_{k=1}^{n}(a_k-a_{k+1})\) rút gọn thành gì?
11. Vì sao vòng lặp có số lần lặp trong là \(\lfloor n/i\rfloor\) tạo tổng \(\Theta(n\log n)\)?
12. Muốn kết luận \(T(n)=\Theta(g(n))\), cần chứng minh những gì?

**Gợi ý trả lời:**

1. Chiều bất đẳng thức bị đảo.
2. \(1/a\geq1/b\).
3. \(\left|\sum_{k=1}^{n}a_k\right|\leq\sum_{k=1}^{n}|a_k|\).
4. \(\sum x_k\geq n(\prod x_k)^{1/n}\).
5. \((\sum a_k)^2\leq n\sum a_k^2\).
6. \(n(n+1)/2\).
7. \(\Theta(n^2)\).
8. \(\ln(n+1)\leq H_n\leq1+\ln n\).
9. So sánh tích phân cho \(\sum 1/k^2<2\).
10. \(a_1-a_{n+1}\).
11. Vì tổng nằm giữa \(nH_n-n\) và \(nH_n\), mà \(H_n=\Theta(\log n)\).
12. Cả cận dưới \(c_1g(n)\leq T(n)\) và cận trên \(T(n)\leq c_2g(n)\) với các hằng số dương khi \(n\) đủ lớn.

## 18. Kết nối với các chủ đề tiếp theo

Bất đẳng thức cho phép thay một biểu thức khó xử lý bằng biểu thức đơn giản hơn nhưng vẫn kiểm soát được cận trên hoặc cận dưới. Khi kết hợp công thức tổng, so sánh từng số hạng, tích phân và phép triệt tiêu telescoping, ta có thể đánh giá nhiều tổng thường xuất hiện trong phân tích thuật toán.

Hãy chú ý điều kiện của từng bất đẳng thức, đặc biệt là dấu của biến và chiều của phép biến đổi. Trong phân tích độ phức tạp, một cận đúng nhưng quá lỏng có thể che khuất tốc độ tăng thật; mục tiêu là tìm cận đủ chặt để phân biệt tổng tuyến tính, logarit, đa thức và cấp số nhân.
