# Cận Chernoff và điều kiện độc lập phù hợp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô hình hóa số lần một sự kiện xảy ra bằng tổng các biến Bernoulli.
- Phát biểu cận Chernoff cho đuôi trên, đuôi dưới và sai lệch hai phía.
- Dẫn xuất cận từ hàm moment sinh và bất đẳng thức Markov.
- Giải thích vai trò của tính độc lập đồng thời và vì sao độc lập từng cặp chưa đủ.
- Phân biệt biến Bernoulli độc lập, biến độc lập có điều kiện và các biến phụ thuộc.
- Dùng union bound để kiểm soát nhiều sự kiện mà không cần các sự kiện đó độc lập với nhau.
- Áp dụng cận Chernoff cho số lần thành công, tải ngăn, lấy mẫu và phân tích thuật toán ngẫu nhiên.
- Chọn công cụ xác suất thay thế khi điều kiện Chernoff không thỏa mãn.

## 1. Vì sao cần cận Chernoff?

Trong phân tích thuật toán, nhiều đại lượng là tổng của các kết quả ngẫu nhiên nhỏ. Ví dụ:

- Số lần một thử nghiệm thành công trong \(n\) lần thử.
- Số phần tử rơi vào một ngăn khi phân phối ngẫu nhiên.
- Số cạnh xuất hiện trong một đồ thị ngẫu nhiên.
- Số yêu cầu được gán cho một máy trong hệ thống cân bằng tải.
- Số mẫu thỏa một thuộc tính khi lấy mẫu độc lập.

Kỳ vọng cho biết giá trị trung bình của đại lượng, nhưng không mô tả đầy đủ khả năng xuất hiện sai lệch lớn. Hai biến ngẫu nhiên có cùng kỳ vọng có thể có xác suất lệch xa kỳ vọng rất khác nhau.

Cận Chernoff cung cấp một cách kiểm soát xác suất đuôi. Với tổng các biến Bernoulli độc lập, xác suất lệch tương đối khỏi kỳ vọng thường giảm theo hàm mũ của kỳ vọng và mức sai lệch.

Điều này đặc biệt hữu ích khi cần chứng minh rằng một sự kiện xấu rất hiếm, hoặc khi phải bảo đảm nhiều điều kiện cùng đúng với xác suất cao.

## 2. Mô hình tổng các biến Bernoulli

Một biến ngẫu nhiên Bernoulli \(X_i\) chỉ nhận hai giá trị:

\[
X_i=
\begin{cases}
1, & \text{nếu thử nghiệm }i\text{ thành công},\\
0, & \text{nếu thử nghiệm }i\text{ thất bại}.
\end{cases}
\]

Đặt:

\[
Pr(X_i=1)=p_i,\qquad Pr(X_i=0)=1-p_i.
\]

Tổng số lần thành công trong \(n\) thử nghiệm là:

\[
X=\sum_{i=1}^{n}X_i.
\]

Kỳ vọng của tổng luôn bằng tổng các kỳ vọng:

\[
\mu=E[X]=\sum_{i=1}^{n}p_i.
\]

Đẳng thức này không đòi hỏi độc lập. Tuy nhiên, các cận Chernoff chuẩn dưới đây sử dụng giả định các \(X_i\) độc lập đồng thời.

Nếu mọi thử nghiệm có cùng xác suất thành công \(p\), thì \(X\) có phân phối nhị thức \(Binomial(n,p)\) và:

\[
\mu=np.
\]

Nếu các xác suất khác nhau, \(X\) có phân phối Poisson-binomial. Cận Chernoff vẫn áp dụng miễn các biến Bernoulli độc lập.

## 3. Các dạng cận Chernoff thường dùng

Giả sử \(X_1,\ldots,X_n\) là các biến Bernoulli độc lập và:

\[
X=\sum_iX_i,\qquad \mu=E[X].
\]

Các công thức có tham số \(\delta\) dưới đây được hiểu với \(\mu>0\). Nếu \(\mu=0\), mọi \(X_i\) đều bằng 0 gần như chắc chắn và \(X=0\); khi đó hãy xét trực tiếp sự kiện cần hỏi, vì ngưỡng \((1+\delta)\mu\) cũng bằng 0.

Với \(\delta>0\), cận đuôi trên là:

\[
Pr(X\geq(1+\delta)\mu)
\leq
\left(\frac{e^\delta}{(1+\delta)^{1+\delta}}\right)^\mu.
\]

Một dạng đơn giản hơn thường dùng là:

\[
\boxed{
Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
}
\]

Với \(0<\delta<1\), cận đuôi dưới là:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\left(\frac{e^{-\delta}}{(1-\delta)^{1-\delta}}\right)^\mu.
\]

Dạng mũ quen thuộc:

\[
\boxed{
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2}\right)
}
\]

Kết hợp hai phía, với \(0<\delta<1\):

\[
\boxed{
Pr(|X-\mu|\geq\delta\mu)
\leq
2\exp\left(-\frac{\mu\delta^2}{3}\right)
}
\]

Cận hai phía được tạo bằng cách cộng xác suất đuôi trên và đuôi dưới. Hệ số 2 xuất hiện vì có hai sự kiện sai lệch cần kiểm soát.

## 4. Ý nghĩa của các tham số

Trong các công thức trên:

- \(X\) là tổng số lần thành công.
- \(\mu\) là số lần thành công kỳ vọng.
- \(\delta\) là mức sai lệch tương đối so với kỳ vọng.
- \(e\) là cơ số của logarit tự nhiên.

Ví dụ:

- \(\delta=0.1\): ngưỡng đuôi trên là \(1.1\mu\), cao hơn kỳ vọng 10%.
- \(\delta=0.5\): ngưỡng là \(1.5\mu\), cao hơn kỳ vọng 50%.
- \(\delta=1\): ngưỡng là \(2\mu\), gấp đôi kỳ vọng.

Cận càng nhỏ khi:

- Kỳ vọng \(\mu\) tăng.
- Mức sai lệch tương đối \(\delta\) tăng, trong phạm vi áp dụng.
- Các thử nghiệm độc lập cung cấp nhiều đóng góp nhỏ thay vì một biến duy nhất chi phối tổng.

Cần phân biệt cận xác suất với xác suất chính xác. Chernoff thường cho một cận trên dễ tính, có thể lớn hơn xác suất thật. Nếu cận bằng \(10^{-6}\), ta biết xác suất không vượt quá mức đó; không có nghĩa xác suất đúng bằng \(10^{-6}\).

## 5. Hàm moment sinh

Công cụ chính trong chứng minh Chernoff là hàm moment sinh:

\[
M_X(\lambda)=E[e^{\lambda X}].
\]

Với tổng \(X=\sum_iX_i\), nếu các biến độc lập thì:

\[
\begin{aligned}
M_X(\lambda)
&=E\left[e^{\lambda\sum_iX_i}\right]\\
&=E\left[\prod_i e^{\lambda X_i}\right]\\
&=\prod_iE[e^{\lambda X_i}].
\end{aligned}
\]

Bước cuối sử dụng tính độc lập đồng thời. Đây là nơi giả định độc lập đi vào chứng minh.

Với một biến Bernoulli:

\[
\begin{aligned}
E[e^{\lambda X_i}]
&=(1-p_i)e^0+p_ie^\lambda\\
&=1-p_i+p_ie^\lambda\\
&=1+p_i(e^\lambda-1).
\end{aligned}
\]

Dùng bất đẳng thức:

\[
1+z\leq e^z
\]

với \(z=p_i(e^\lambda-1)\), ta có:

\[
E[e^{\lambda X_i}]
\leq
\exp(p_i(e^\lambda-1)).
\]

Nhân các biểu thức và dùng \(\sum_i p_i=\mu\):

\[
\boxed{
E[e^{\lambda X}]
\leq
\exp(\mu(e^\lambda-1))
}
\]

Cận moment sinh này đúng với mọi \(\lambda\) thực. Để chứng minh đuôi trên, chọn \(\lambda>0\); để chứng minh đuôi dưới, dùng moment sinh với tham số âm hoặc tương đương dùng \(e^{-tX}\) với \(t>0\).

## 6. Dẫn xuất cận đuôi trên

Xét sự kiện:

\[
X\geq(1+\delta)\mu,\qquad \delta>0.
\]

Với \(\lambda>0\), hàm \(e^{\lambda X}\) tăng theo \(X\). Do đó:

\[
X\geq(1+\delta)\mu
\implies
e^{\lambda X}\geq e^{\lambda(1+\delta)\mu}.
\]

Áp dụng bất đẳng thức Markov cho biến không âm \(e^{\lambda X}\):

\[
\begin{aligned}
Pr(X\geq(1+\delta)\mu)
&\leq
\frac{E[e^{\lambda X}]}
{e^{\lambda(1+\delta)\mu}}\\
&\leq
\exp\left(
\mu(e^\lambda-1)-\lambda(1+\delta)\mu
\right).
\end{aligned}
\]

Ta được quyền chọn \(\lambda\) để làm cận nhỏ nhất. Lấy:

\[
\lambda=\ln(1+\delta).
\]

Khi đó \(e^\lambda=1+\delta\), và:

\[
\begin{aligned}
Pr(X\geq(1+\delta)\mu)
&\leq
\exp\left(
\mu\delta-\mu(1+\delta)\ln(1+\delta)
\right)\\
&=
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu.
\end{aligned}
\]

Đây là dạng Chernoff chính xác thường dùng cho đuôi trên. Từ bất đẳng thức giải tích:

\[
(1+\delta)\ln(1+\delta)-\delta
\geq\frac{\delta^2}{2+\delta},
\]

suy ra dạng đơn giản:

\[
Pr(X\geq(1+\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right).
\]

## 7. Dẫn xuất cận đuôi dưới

Xét:

\[
X\leq(1-\delta)\mu,\qquad 0<\delta<1.
\]

Chọn \(t>0\). Khi \(X\) nhỏ, \(e^{-tX}\) lớn. Cụ thể:

\[
X\leq(1-\delta)\mu
\implies
e^{-tX}\geq e^{-t(1-\delta)\mu}.
\]

Áp dụng Markov:

\[
Pr(X\leq(1-\delta)\mu)
\leq
e^{t(1-\delta)\mu}E[e^{-tX}].
\]

Từ cận moment sinh với \(\lambda=-t\):

\[
E[e^{-tX}]
\leq
\exp(\mu(e^{-t}-1)).
\]

Vì vậy:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(
\mu[t(1-\delta)+e^{-t}-1]
\right).
\]

Chọn:

\[
t=-\ln(1-\delta).
\]

Khi đó \(e^{-t}=1-\delta\), nên:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(
-\mu[\delta+(1-\delta)\ln(1-\delta)]
\right).
\]

Dùng bất đẳng thức:

\[
\delta+(1-\delta)\ln(1-\delta)
\geq\frac{\delta^2}{2},
\]

ta nhận được:

\[
Pr(X\leq(1-\delta)\mu)
\leq
\exp\left(-\frac{\mu\delta^2}{2}\right).
\]

Điều kiện \(\delta<1\) bảo đảm ngưỡng dưới \((1-\delta)\mu\) không âm. Khi \(\delta=1\), có thể xét riêng sự kiện \(X=0\), với cận \(Pr(X=0)\leq e^{-\mu}\), mạnh hơn \(e^{-\mu/2}\).

## 8. Cận sai lệch cộng

Đôi khi đề bài cho sai lệch tuyệt đối \(t\), không phải sai lệch tương đối \(\delta\).

Đặt:

\[
t=\delta\mu,\qquad \delta=\frac{t}{\mu}.
\]

Thay vào cận đuôi trên:

\[
\boxed{
Pr(X\geq\mu+t)
\leq
\exp\left(-\frac{t^2}{2\mu+t}\right)
}
\]

Với \(0<t<\mu\), cận đuôi dưới trở thành:

\[
\boxed{
Pr(X\leq\mu-t)
\leq
\exp\left(-\frac{t^2}{2\mu}\right)
}
\]

Hai công thức này hữu ích khi cần giới hạn số lần thành công vượt hoặc thấp hơn kỳ vọng một lượng cố định.

Nếu \(t\) lớn so với \(\mu\), cận đuôi trên vẫn dùng được. Đuôi dưới chỉ có ý nghĩa đến khi ngưỡng \(\mu-t\) không âm.

## 9. Ví dụ: số lần thành công trong 1000 thử nghiệm

Giả sử có 1000 thử nghiệm độc lập, mỗi thử nghiệm thành công với xác suất \(p=0.1\).

Đặt \(X\) là số lần thành công. Khi đó:

\[
X\sim Binomial(1000,0.1),
\qquad \mu=100.
\]

Ta muốn giới hạn xác suất có ít nhất 150 lần thành công.

Vì:

\[
150=(1+0.5)\cdot100,
\]

nên \(\delta=0.5\).

Dùng dạng đơn giản của Chernoff:

\[
\begin{aligned}
Pr(X\geq150)
&\leq
\exp\left(-\frac{100(0.5)^2}{2+0.5}\right)\\
&=\exp(-10)\\
&\approx4.54\times10^{-5}.
\end{aligned}
\]

Dùng dạng chính xác hơn:

\[
Pr(X\geq150)
\leq
\exp\left(
-100[1.5\ln(1.5)-0.5]
\right),
\]

xấp xỉ \(1.99\times10^{-5}\).

Hai kết quả đều là cận trên. Dạng chính xác hơn cho cận chặt hơn, còn dạng đơn giản thuận tiện cho tính toán và chứng minh.

## 10. Ví dụ: xác suất số lần thành công thấp bất thường

Vẫn xét 1000 thử nghiệm độc lập với \(p=0.1\), nên \(\mu=100\).

Ta muốn giới hạn xác suất có không quá 80 lần thành công:

\[
80=(1-0.2)\cdot100.
\]

Do đó \(\delta=0.2\). Dùng cận đuôi dưới:

\[
\begin{aligned}
Pr(X\leq80)
&\leq
\exp\left(-\frac{100(0.2)^2}{2}\right)\\
&=\exp(-2)\\
&\approx0.1353.
\end{aligned}
\]

Cận này chưa quá nhỏ, nhưng vẫn cho một giới hạn có chứng minh. Nếu số thử nghiệm tăng trong khi xác suất thành công giữ nguyên, kỳ vọng tăng và cận cho cùng mức sai lệch tương đối giảm theo hàm mũ.

Ví dụ này cũng cho thấy không nên chỉ nhìn vào \(\delta\). Xác suất đuôi phụ thuộc cả \(\mu\) và \(\delta\).

## 11. Cần độc lập ở mức nào?

Công thức Chernoff chuẩn cho tổng Bernoulli sử dụng đẳng thức:

\[
E\left[\prod_i e^{\lambda X_i}\right]
=
\prod_iE[e^{\lambda X_i}].
\]

Đẳng thức này được bảo đảm bởi **độc lập đồng thời** (mutual independence), nghĩa là phân phối chung của mọi tập con biến có thể phân tích thành tích các phân phối biên.

Không cần các biến có cùng xác suất thành công. Có thể có:

\[
p_1\ne p_2\ne\cdots\ne p_n.
\]

Điều quan trọng là tính độc lập giữa các biến, không phải tính đồng nhất của chúng.

Cần phân biệt:

- **Độc lập đồng thời:** đủ cho dẫn xuất Chernoff chuẩn.
- **Độc lập từng cặp:** mọi cặp biến độc lập, nhưng tập ba biến trở lên có thể phụ thuộc.
- **Độc lập có điều kiện:** các biến độc lập khi đã cố định một thông tin hoặc trạng thái nào đó; cần áp dụng cận có điều kiện và kiểm soát kỳ vọng có điều kiện.
- **Phụ thuộc âm hoặc dương:** có cấu trúc phụ thuộc đặc biệt; có thể có các định lý đuôi tương ứng nhưng phải kiểm tra đúng điều kiện.

Không được thay cụm “độc lập đồng thời” bằng “độc lập từng cặp” khi viện dẫn cận Chernoff chuẩn.

## 12. Phản ví dụ: độc lập từng cặp chưa đủ

Ta xây dựng một ví dụ cho thấy các biến Bernoulli có thể độc lập từng cặp nhưng tổng vẫn có đuôi lớn hơn nhiều so với cận Chernoff độc lập.

Lấy một trường hữu hạn \(\mathbb{F}_q\), với \(q\) là số nguyên tố. Chọn hai giá trị \(a,b\) độc lập và đều trong \(\mathbb{F}_q\). Với mỗi \(i\in\mathbb{F}_q\), định nghĩa:

\[
X_i=
\begin{cases}
1, & ai+b=0,\\
0, & ai+b\ne0.
\end{cases}
\]

Với mỗi \(i\), phương trình \(ai+b=0\) có xác suất \(1/q\), nên:

\[
E[X_i]=\frac1q.
\]

Với hai chỉ số khác nhau \(i\ne j\), hệ:

\[
ai+b=0,\qquad aj+b=0
\]

chỉ có nghiệm \(a=b=0\). Vì \(a,b\) được chọn đều trong \(q^2\) cặp, ta có:

\[
Pr(X_i=1,X_j=1)=\frac1{q^2}
=Pr(X_i=1)Pr(X_j=1).
\]

Các biến độc lập từng cặp.

Tuy nhiên, tổng:

\[
X=\sum_{i\in\mathbb{F}_q}X_i
\]

có hành vi đặc biệt:

- Nếu \(a=b=0\), mọi \(X_i=1\), nên \(X=q\).
- Nếu \(a=0,b\ne0\), mọi \(X_i=0\), nên \(X=0\).
- Nếu \(a\ne0\), phương trình \(ai+b=0\) có đúng một nghiệm, nên \(X=1\).

Sự kiện \(X=q\) xảy ra với xác suất:

\[
Pr(X=q)=\frac1{q^2}.
\]

Trong khi đó:

\[
E[X]=q\cdot\frac1q=1.
\]

Với các biến độc lập đồng thời có cùng kỳ vọng tổng bằng 1, cận Chernoff cho \(X=q\) giảm theo hàm mũ theo \(q\), nhỏ hơn nhiều so với \(1/q^2\) khi \(q\) đủ lớn. Ví dụ này chứng minh độc lập từng cặp không đủ để suy ra cận đuôi mũ chuẩn.

Cụ thể, nếu giả sử các biến độc lập và dùng cận đơn giản cho ngưỡng \(q=(1+\delta)\mu\), thì \(\mu=1\), \(\delta=q-1\) cho:

\[
Pr(X\geq q)
\leq
\exp\left(-\frac{(q-1)^2}{q+1}\right).
\]

Vế phải giảm theo hàm mũ theo \(q\), trong khi xác suất thực tế trong ví dụ là \(1/q^2\). Với \(q\) đủ lớn, xác suất thực tế lớn hơn rất nhiều cận giả định độc lập này.

Độc lập từng cặp vẫn hữu ích: nó làm các hiệp phương sai bằng 0, nên có thể tính phương sai tổng bằng tổng phương sai. Từ đó có thể dùng Chebyshev, nhưng cận thường yếu hơn Chernoff.

## 13. Khi các thử nghiệm độc lập có điều kiện

Trong một số thuật toán ngẫu nhiên, kết quả ở bước sau phụ thuộc vào trạng thái đã tạo bởi các bước trước. Khi đó, các biến chỉ thị có thể không độc lập vô điều kiện.

Một hướng phân tích là cố định hoặc điều kiện hóa theo trạng thái ban đầu \(Z\). Nếu sau khi biết \(Z\), các biến \(X_i\) độc lập và có kỳ vọng có điều kiện:

\[
\mu_Z=E[X\mid Z],
\]

thì có thể áp dụng Chernoff có điều kiện:

\[
Pr(X\geq(1+\delta)\mu_Z\mid Z)
\leq
\exp\left(-\frac{\mu_Z\delta^2}{2+\delta}\right).
\]

Để suy ra cận không điều kiện, lấy kỳ vọng hai vế theo \(Z\). Nếu \(\mu_Z\) thay đổi mạnh theo trạng thái, không thể tùy tiện thay \(\mu_Z\) bằng \(E[X]\) trong số mũ. Cần có cận dưới hoặc cận trên phù hợp cho \(\mu_Z\), hoặc phân tích riêng các trạng thái.

Nếu chỉ biết các xác suất biên mà không có cấu trúc phụ thuộc, Chernoff chuẩn không tự động áp dụng.

## 14. Phụ thuộc âm và các dạng mở rộng

Một số hệ thống tạo ra biến phụ thuộc nhưng không có xu hướng cùng tăng. Ví dụ, khi một vật được đặt vào đúng một ngăn, số lượng ở các ngăn khác nhau bị ràng buộc bởi tổng số vật.

Trong các mô hình như vậy, các biến chỉ thị có thể có tính **phụ thuộc âm** (negative association). Một số định lý Chernoff mở rộng cho phép thu được cận đuôi tương tự dưới điều kiện phụ thuộc âm thích hợp.

Tuy nhiên, phải dùng đúng định lý cho đúng loại biến và đúng loại đuôi. Không nên suy ra rằng mọi biến có hiệp phương sai không dương đều thỏa Chernoff. Hiệp phương sai từng cặp không mô tả đầy đủ mọi phụ thuộc bậc cao.

Một quy trình an toàn là:

1. Xác định chính xác quan hệ phụ thuộc.
2. Kiểm tra định nghĩa phụ thuộc âm hoặc tính chất cấu trúc mà định lý yêu cầu.
3. Kiểm tra các biến là chỉ thị hoặc bị chặn trong miền nào.
4. Chọn phiên bản cận tương ứng.
5. Ghi rõ điều kiện trong kết luận.

## 15. Khi nào nên dùng martingale thay cho Chernoff độc lập?

Nếu quá trình có tính thích nghi, kết quả bước sau phụ thuộc vào lịch sử, mô hình martingale có thể phù hợp hơn.

Một dãy \(M_0,M_1,\ldots,M_n\) là martingale theo lịch sử \(\mathcal{F}_i\) nếu:

\[
E[M_i\mid\mathcal{F}_{i-1}]=M_{i-1}.
\]

Đặt sai phân:

\[
D_i=M_i-M_{i-1}.
\]

Nếu các sai phân có kỳ vọng có điều kiện bằng 0 và bị chặn:

\[
|D_i|\leq c_i,
\]

thì bất đẳng thức Azuma-Hoeffding cho:

\[
Pr(M_n-M_0\geq t)
\leq
\exp\left(
-\frac{t^2}{2\sum_i c_i^2}
\right).
\]

Cận này kiểm soát tổng sai lệch của quá trình phụ thuộc theo lịch sử. Nó không phải cận Chernoff độc lập, nhưng có thể là công cụ phù hợp khi các bước được thực hiện tuần tự và phụ thuộc vào trạng thái trước đó.

Nếu biết thêm phương sai có điều kiện và giới hạn của từng sai phân, bất đẳng thức Freedman có thể cho cận chặt hơn trong một số bài toán.

## 16. So sánh với Markov và Chebyshev

Các bất đẳng thức xác suất cơ bản có yêu cầu khác nhau:

| Công cụ | Thông tin cần có | Dạng cận điển hình |
|---|---|---|
| Markov | Biến không âm và kỳ vọng | \(Pr(X\geq a)\leq E[X]/a\) |
| Chebyshev | Kỳ vọng và phương sai hữu hạn | \(Pr(|X-\mu|\geq t)\leq Var(X)/t^2\) |
| Chernoff | Thường là tổng biến Bernoulli độc lập hoặc mô hình có định lý mở rộng | Đuôi giảm theo hàm mũ |
| Azuma-Hoeffding | Martingale có sai phân bị chặn | Đuôi mũ theo \(t^2/\sum c_i^2\) |

Markov có thể dùng cho mọi biến không âm nhưng thường cho cận yếu. Chebyshev tận dụng phương sai và có thể dùng khi các biến độc lập từng cặp, vì phương sai của tổng khi đó dễ tính. Chernoff khai thác moment sinh và cấu trúc độc lập để cho cận mạnh hơn.

Không có một bất đẳng thức duy nhất phù hợp cho mọi mô hình. Hãy chọn công cụ theo thông tin thật sự có về biến ngẫu nhiên.

## 17. Union bound: nhiều sự kiện không cần độc lập

Giả sử cần bảo đảm các sự kiện \(A_1,\ldots,A_m\) đều không xảy ra. Union bound cho:

\[
Pr\left(\bigcup_{j=1}^{m}A_j\right)
\leq
\sum_{j=1}^{m}Pr(A_j).
\]

Do đó, nếu mỗi sự kiện có xác suất không vượt quá \(\varepsilon/m\), thì:

\[
Pr(\text{ít nhất một sự kiện xấu})
\leq\varepsilon.
\]

Union bound không yêu cầu các sự kiện \(A_j\) độc lập. Đây là điểm quan trọng khi dùng Chernoff cho nhiều ngăn, nhiều máy hoặc nhiều đỉnh trong cùng một đồ thị.

Quy trình thường dùng:

1. Xác định một sự kiện xấu cho từng đối tượng.
2. Dùng Chernoff để chặn xác suất của từng sự kiện.
3. Cộng các cận bằng union bound.
4. Chọn tham số để tổng xác suất không vượt ngân sách lỗi mong muốn.

Cần phân biệt tính độc lập trong mỗi lần áp dụng Chernoff với tính độc lập giữa các sự kiện được ghép bằng union bound.

## 18. Ví dụ: tải của các ngăn trong bài toán balls into bins

Giả sử có \(n\) quả bóng. Mỗi quả được đưa độc lập và đều vào một trong \(m\) ngăn.

Xét một ngăn cố định \(j\). Với mỗi quả bóng \(i\), đặt:

\[
X_{i,j}=
\begin{cases}
1, & \text{nếu bóng }i\text{ vào ngăn }j,\\
0, & \text{nếu không.}
\end{cases}
\]

Với ngăn cố định \(j\), các biến \(X_{1,j},\ldots,X_{n,j}\) độc lập vì quyết định của từng quả bóng là độc lập. Xác suất thành công của mỗi biến là \(1/m\).

Tải của ngăn \(j\):

\[
L_j=\sum_{i=1}^{n}X_{i,j}
\]

có kỳ vọng:

\[
\mu=\frac nm.
\]

Áp dụng Chernoff:

\[
Pr(L_j\geq(1+\delta)n/m)
\leq
\exp\left(
-\frac{(n/m)\delta^2}{2+\delta}
\right).
\]

Muốn kiểm soát tải lớn nhất của tất cả \(m\) ngăn, đặt sự kiện xấu \(A_j\) là ngăn \(j\) vượt ngưỡng. Dùng union bound:

\[
\boxed{
Pr\left(\max_jL_j\geq(1+\delta)\frac nm\right)
\leq
m\exp\left(
-\frac{(n/m)\delta^2}{2+\delta}
\right)
}
\]

Các tải \(L_1,\ldots,L_m\) không độc lập, vì tổng tải luôn bằng \(n\). Tuy nhiên, ta không cần giả định chúng độc lập: Chernoff được áp dụng riêng cho từng ngăn, nơi các chỉ thị theo từng quả bóng độc lập; sau đó union bound kết hợp các sự kiện.

Đây là một mẫu phân tích thường gặp trong cân bằng tải và bảng băm.

## 19. Chọn tham số để đạt xác suất lỗi nhỏ

Giả sử muốn:

\[
Pr(X\geq(1+\delta)\mu)\leq\varepsilon.
\]

Dùng cận Chernoff đơn giản, chỉ cần bảo đảm:

\[
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\leq\varepsilon.
\]

Lấy logarit:

\[
\frac{\mu\delta^2}{2+\delta}
\geq\ln\frac1\varepsilon.
\]

Đây là điều kiện thiết kế. Nó cho thấy:

- Với \(\delta\) cố định, cần \(\mu\) tăng theo \(\ln(1/\varepsilon)\) để giảm xác suất lỗi.
- Với \(\mu\) cố định, muốn xác suất lỗi rất nhỏ thì phải tăng ngưỡng, tức tăng \(\delta\).
- Khi có \(m\) sự kiện và dùng union bound, có thể đặt \(\varepsilon/m\) cho mỗi sự kiện, khiến số hạng log trở thành \(\ln(m/\varepsilon)\).

Trong ứng dụng, nên giải bất đẳng thức theo tham số hệ thống cần chọn: số mẫu, dung lượng, ngưỡng tải hoặc số lần thử.

## 20. Cận cao xác suất trong thuật toán ngẫu nhiên

Một thuật toán có thể có thời gian chạy ngẫu nhiên \(T\). Phân tích kỳ vọng cho biết \(E[T]\), còn cận cao xác suất cho biết khả năng thời gian vượt một ngưỡng.

Ví dụ, nếu một thuật toán thực hiện \(n\) thử nghiệm độc lập và mỗi thử nghiệm tạo một đơn vị công việc với xác suất \(p\), tổng số đơn vị là \(X\) có thể được chặn bằng Chernoff.

Trong thuật toán phân tán:

- \(X_i\) có thể biểu diễn việc một tác vụ cần xử lý được gán cho máy \(i\).
- Tổng \(X\) là số tác vụ hoặc số va chạm.
- Cận đuôi trên kiểm soát quá tải.
- Union bound kiểm soát khả năng bất kỳ máy nào quá tải.

Trong thuật toán lấy mẫu:

- \(X_i\) biểu diễn mẫu thứ \(i\) có thỏa thuộc tính hay không.
- \(\mu\) là số mẫu thành công kỳ vọng.
- Cận đuôi dưới kiểm soát nguy cơ có quá ít mẫu thành công.
- Cận hai phía cho biết tần suất quan sát gần với giá trị kỳ vọng.

Khi áp dụng, phải kiểm tra từng chỉ thị thực sự độc lập hay chỉ có kỳ vọng giống nhau.

## 21. Chernoff cho ước lượng tỷ lệ từ mẫu

Giả sử một thuộc tính xuất hiện độc lập với xác suất \(p>0\) trong mỗi mẫu. Lấy \(n\) mẫu độc lập và đặt:

\[
\widehat p=\frac Xn,
\qquad E[X]=np.
\]

Cận Chernoff hai phía cho \(0<\delta<1\):

\[
Pr(|X-np|\geq\delta np)
\leq
2e^{-np\delta^2/3}.
\]

Chia cho \(n\), ta có:

\[
Pr(|\widehat p-p|\geq\delta p)
\leq
2e^{-np\delta^2/3}.
\]

Muốn xác suất sai lệch tương đối không vượt \(\varepsilon\), chỉ cần:

\[
n\geq
\frac{3}{p\delta^2}\ln\frac{2}{\varepsilon}.
\]

Đây là cận cho sai lệch tương đối so với \(p\). Nếu \(p\) rất nhỏ, số mẫu cần thiết có thể lớn. Nếu cần sai lệch tuyệt đối, có thể dùng Hoeffding hoặc các cận phù hợp với khoảng giá trị của mẫu.

## 22. Những giả định cần ghi trong một chứng minh

Một chứng minh Chernoff rõ ràng nên nêu:

1. Các biến \(X_i\) nhận giá trị Bernoulli 0 hoặc 1.
2. Các biến độc lập đồng thời, hoặc mô hình phụ thuộc thỏa định lý mở rộng được viện dẫn.
3. Kỳ vọng tổng \(\mu=\sum_i p_i\).
4. Sự kiện đuôi trên hay đuôi dưới.
5. Miền hợp lệ của tham số \(\delta\).
6. Dạng cận chính xác hay dạng đơn giản đang dùng.
7. Nếu ghép nhiều sự kiện, có dùng union bound hay không.
8. Xác suất cuối cùng được tính trên ngẫu nhiên của thuật toán, dữ liệu hay cả hai.

Nếu đầu vào cố định nhưng thuật toán có lựa chọn ngẫu nhiên, xác suất thường chỉ lấy trên các lựa chọn ngẫu nhiên của thuật toán. Nếu đầu vào cũng ngẫu nhiên, phải nói rõ kỳ vọng và xác suất được lấy trên nguồn ngẫu nhiên nào.

## 23. Những lỗi thường gặp

- **Dùng Chernoff chỉ vì biết kỳ vọng.** Kỳ vọng riêng lẻ không đủ; cần điều kiện độc lập hoặc cấu trúc phụ thuộc được chứng minh.
- **Nhầm độc lập từng cặp với độc lập đồng thời.** Hai điều kiện không tương đương.
- **Cho rằng các biến phải cùng phân phối.** Không cần đồng nhất; các Bernoulli độc lập có thể có \(p_i\) khác nhau.
- **Nhầm đuôi trên và đuôi dưới.** Công thức và miền tham số khác nhau.
- **Dùng \(\delta\geq1\) cho cận đuôi dưới.** Ngưỡng \((1-\delta)\mu\) không còn là ngưỡng dương.
- **Quên hệ số 2 trong cận hai phía.** Phải cộng xác suất của hai đuôi.
- **Dùng xác suất chính xác thay cho cận trên.** Chernoff chỉ bảo đảm xác suất không vượt giá trị tính được.
- **Giả định tải các ngăn độc lập.** Chúng thường phụ thuộc do tổng tải cố định; hãy dùng Chernoff riêng từng ngăn rồi union bound.
- **Cộng xác suất mà không kiểm tra số sự kiện.** Union bound cần nhân với số sự kiện hoặc cộng từng cận.
- **Thay kỳ vọng có điều kiện bằng kỳ vọng không điều kiện tùy tiện.** Cần kiểm soát sự thay đổi của kỳ vọng theo trạng thái.
- **Bỏ qua chi phí hoặc độ lệch của bộ sinh ngẫu nhiên.** Mô hình xác suất phải phù hợp với cách triển khai.
- **Diễn giải cận cao xác suất thành bảo đảm tuyệt đối.** Một xác suất rất nhỏ vẫn khác 0.

## 24. Quy trình áp dụng cận Chernoff

Khi phân tích một thuật toán hoặc hệ thống ngẫu nhiên, hãy thực hiện:

1. Xác định đại lượng cần chặn, chẳng hạn số lần thành công hoặc tải một ngăn.
2. Viết đại lượng thành tổng các biến chỉ thị Bernoulli.
3. Tính kỳ vọng tổng \(\mu\).
4. Kiểm tra độc lập đồng thời; nếu không có, xác định cấu trúc phụ thuộc.
5. Chọn cận trên, cận dưới hoặc cận hai phía.
6. Chuyển ngưỡng bài toán thành \((1+\delta)\mu\), \((1-\delta)\mu\) hoặc \(\mu\pm t\).
7. Thay vào công thức và đơn giản hóa số mũ.
8. Nếu có nhiều đối tượng, dùng union bound và tính số sự kiện.
9. Giải bất đẳng thức để tìm số mẫu, dung lượng hoặc ngưỡng cần thiết.
10. Nếu độc lập không thỏa, cân nhắc Chebyshev, Azuma-Hoeffding, Freedman hoặc định lý cho phụ thuộc âm.
11. Ghi rõ nguồn ngẫu nhiên và điều kiện đầu vào.
12. Phân biệt kết quả kỳ vọng, cận xác suất và bảo đảm worst-case.

## 25. Tự kiểm tra

### Câu 1

Cho \(X=\sum_iX_i\), trong đó các \(X_i\) là Bernoulli độc lập với xác suất thành công \(p_i\). Kỳ vọng của \(X\) là bao nhiêu?

**Đáp án:**

\[
E[X]=\sum_i p_i.
\]

Các biến không cần có cùng xác suất thành công.

### Câu 2

Cận đơn giản cho xác suất \(X\geq(1+\delta)\mu\) là gì?

**Đáp án:** Với \(\delta>0\):

\[
Pr(X\geq(1+\delta)\mu)
\leq
e^{-\mu\delta^2/(2+\delta)}.
\]

### Câu 3

Vì sao độc lập đồng thời xuất hiện trong chứng minh bằng moment sinh?

**Đáp án:** Nó cho phép tách kỳ vọng của tích thành tích các kỳ vọng riêng:

\[
E\left[\prod_i e^{\lambda X_i}\right]
=\prod_iE[e^{\lambda X_i}].
\]

Nếu chỉ độc lập từng cặp, đẳng thức này không được bảo đảm cho tích của nhiều biến.

### Câu 4

Các biến Bernoulli độc lập từng cặp có luôn thỏa cận Chernoff chuẩn không?

**Đáp án:** Không. Độc lập từng cặp không loại bỏ phụ thuộc bậc cao. Ví dụ trên trường hữu hạn cho thấy tổng có thể có xác suất đa thức ở một giá trị cực lớn, trong khi cận Chernoff độc lập dự đoán đuôi giảm theo hàm mũ.

### Câu 5

Khi phân tích tải lớn nhất của \(m\) ngăn, có cần các tải ngăn độc lập để dùng union bound không?

**Đáp án:** Không. Có thể áp dụng Chernoff cho tải của từng ngăn nếu các lựa chọn của từng quả bóng độc lập, rồi dùng union bound. Union bound không yêu cầu các sự kiện quá tải giữa các ngăn độc lập.

### Câu 6

Nếu các bước của một thuật toán phụ thuộc vào lịch sử trước đó, công cụ nào có thể phù hợp hơn Chernoff độc lập?

**Đáp án:** Nếu có cấu trúc martingale và sai phân bị chặn, Azuma-Hoeffding có thể kiểm soát độ lệch. Nếu biết thêm phương sai có điều kiện, Freedman có thể phù hợp. Phải kiểm tra đúng giả định của từng bất đẳng thức.

## Kết luận

Cận Chernoff kiểm soát xác suất tổng các biến Bernoulli lệch xa kỳ vọng bằng hàm mũ. Chứng minh chuẩn dùng moment sinh và cần tính độc lập đồng thời để tách kỳ vọng của tích. Các biến không cần có cùng phân phối, nhưng độc lập từng cặp chưa đủ để bảo đảm đuôi mũ. Trong ứng dụng nhiều ngăn hoặc nhiều máy, có thể áp dụng Chernoff riêng cho từng đối tượng rồi dùng union bound, vốn không yêu cầu các sự kiện đó độc lập với nhau. Khi quá trình có phụ thuộc theo lịch sử, cần mô hình hóa điều kiện độc lập hoặc chuyển sang công cụ như Azuma-Hoeffding và Freedman. Một phân tích đúng phải nêu rõ biến ngẫu nhiên, kỳ vọng, cấu trúc phụ thuộc, loại đuôi và nguồn ngẫu nhiên được lấy trong xác suất.
