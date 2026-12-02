# Hàm sinh mômen và cách dùng để đánh giá xác suất

Biết trung bình và phương sai giúp mô tả một biến ngẫu nhiên, nhưng có thể chưa đủ để đánh giá một sự kiện rất hiếm, chẳng hạn tổng chi phí vượt xa mức thông thường. Một công cụ mạnh hơn là xét kỳ vọng của hàm mũ của biến đó.

**Hàm sinh mômen** gom thông tin về các mômen vào một hàm theo tham số. Khi tồn tại trong miền phù hợp, nó vừa giúp tính các đại lượng như kỳ vọng, phương sai, vừa biến bài toán về tổng các biến độc lập thành phép nhân. Kết hợp với bất đẳng thức Markov, nó tạo ra các cận xác suất đuôi dạng mũ.

Trong chương **Kỳ vọng và hội tụ**, bài học này xây dựng định nghĩa, nhấn mạnh điều kiện tồn tại và suy ra phương pháp Chernoff. Các ví dụ cho thấy cách chọn tham số để có cận hữu ích trong phân tích số lần thành công và dao động của một tổng.

## 1. Định nghĩa và miền hữu hạn

Với biến ngẫu nhiên thực \(X\), xét:

\[
\boxed{M_X(t)=\mathbb E[e^{tX}],\qquad t\in\mathbb R.}
\]

Hàm này gọi là **hàm sinh mômen**, viết tắt MGF. Vì \(e^{tX}>0\), kỳ vọng luôn có nghĩa như một giá trị không âm mở rộng, nhưng có thể bằng \(+\infty\).

Đặt miền hữu hạn:

\[
D_X=\{t\in\mathbb R:M_X(t)<\infty\}.
\]

Ta luôn có:

\[
M_X(0)=\mathbb E[1]=1.
\]

Việc hữu hạn tại 0 tự nó chưa cho thông tin mạnh. Trong cách nói “MGF tồn tại” theo nghĩa thông dụng của lý thuyết mômen, thường yêu cầu có \(\varepsilon>0\) sao cho:

\[
M_X(t)<\infty\quad\text{với mọi }t\in(-\varepsilon,\varepsilon).
\]

Cần phân biệt điều kiện này với việc chỉ hữu hạn ở một vài giá trị \(t\).

### 1.1. Công thức tính trong các mô hình quen thuộc

Nếu \(X\) rời rạc:

\[
M_X(t)=\sum_xe^{tx}P(X=x),
\]

khi tổng hữu hạn.

Nếu \(X\) có mật độ \(f_X\):

\[
M_X(t)=\int_{-\infty}^{\infty}e^{tx}f_X(x)\,dx,
\]

khi tích phân hữu hạn.

MGF là một hàm theo \(t\), không phải một mật độ theo \(x\). Nó không bắt buộc nằm trong \([0,1]\) và không cần có tổng hay tích phân bằng 1 theo tham số \(t\).

### 1.2. Đơn vị của tham số

Số mũ \(tX\) cần không có đơn vị. Nếu \(X\) đo bằng mili giây, \(t\) có đơn vị nghịch đảo mili giây.

Khi thay thang đo của \(X\), miền và cách diễn giải của \(t\) cũng thay đổi tương ứng. Không trộn các đơn vị trong một tổng trước khi áp dụng MGF.

## 2. Vì sao gọi là “sinh mômen”?

Giả sử MGF hữu hạn trên một khoảng mở quanh 0. Khi đó có thể lấy đạo hàm trong miền phù hợp và:

\[
M_X^{(k)}(t)=\mathbb E[X^ke^{tX}].
\]

Đặc biệt:

\[
\boxed{M_X^{(k)}(0)=\mathbb E[X^k],\qquad k=1,2,\ldots.}
\]

Các kỳ vọng \(\mathbb E[X^k]\) là mômen bậc \(k\) quanh 0.

Suy ra:

\[
\mathbb E[X]=M_X'(0),
\]

\[
\mathbb E[X^2]=M_X''(0),
\]

\[
\boxed{\operatorname{Var}(X)=M_X''(0)-\bigl(M_X'(0)\bigr)^2.}
\]

Đạo hàm bậc hai của MGF tại 0 là mômen bậc hai, không phải phương sai trừ khi trung bình bằng 0.

### Vì sao cần điều kiện hữu hạn quanh 0?

Việc đổi thứ tự đạo hàm và kỳ vọng không phải một quy tắc tự động cho mọi hàm ngẫu nhiên. Khả năng kiểm soát kỳ vọng hàm mũ trong một lân cận của 0 bảo đảm các độ lớn cần thiết được khống chế.

Một cách nhìn là hàm mũ tăng đủ nhanh để kiểm soát mọi lũy thừa cố định. Nhưng nếu kỳ vọng hàm mũ đã vô hạn ở mọi \(t>0\), không thể dùng những lập luận đạo hàm này một cách máy móc.

## 3. Ví dụ Bernoulli và nhị thức

### 3.1. Một biến Bernoulli

Với \(I\sim\operatorname{Bernoulli}(p)\):

\[
P(I=1)=p,\qquad P(I=0)=1-p.
\]

Do đó:

\[
\boxed{M_I(t)=1-p+pe^t.}
\]

Hàm hữu hạn với mọi \(t\in\mathbb R\). Lấy đạo hàm:

\[
M_I'(t)=pe^t,
\qquad
M_I''(t)=pe^t.
\]

Tại 0:

\[
\mathbb E[I]=p,
\qquad
\mathbb E[I^2]=p,
\]

nên:

\[
\operatorname{Var}(I)=p-p^2=p(1-p).
\]

Điều này phù hợp với \(I^2=I\).

### 3.2. Một biến nhị thức

Nếu \(X\sim\operatorname{Bin}(n,p)\), từ công thức khối và khai triển nhị thức:

\[
\begin{aligned}
M_X(t)
&=\sum_{k=0}^{n}e^{tk}\binom nkp^k(1-p)^{n-k}\\
&=\sum_{k=0}^{n}\binom nk(pe^t)^k(1-p)^{n-k}\\
&=(1-p+pe^t)^n.
\end{aligned}
\]

Vì vậy:

\[
\boxed{M_X(t)=(1-p+pe^t)^n.}
\]

Công thức cũng phản ánh việc biến nhị thức là tổng của \(n\) biến Bernoulli độc lập cùng tham số.

## 4. Các MGF thường gặp và điều kiện của tham số

Bảng sau dùng các quy ước phân phối được ghi rõ.

| Biến ngẫu nhiên | MGF | Miền hữu hạn |
|---|---|---|
| Hằng \(X=c\) | \(e^{ct}\) | Mọi \(t\) thực |
| Bernoulli \(p\) | \(1-p+pe^t\) | Mọi \(t\) thực |
| Nhị thức \(n,p\) | \((1-p+pe^t)^n\) | Mọi \(t\) thực |
| Poisson trung bình \(\lambda\ge0\) | \(\exp(\lambda(e^t-1))\) | Mọi \(t\) thực |
| Mũ tốc độ \(\lambda>0\) | \(\lambda/(\lambda-t)\) | \(t<\lambda\) |
| Chuẩn \(N(\mu,\sigma^2)\) | \(\exp(\mu t+\sigma^2t^2/2)\) | Mọi \(t\) thực |

Ví dụ, với biến mũ:

\[
M_X(t)=\int_0^{\infty}e^{tx}\lambda e^{-\lambda x}\,dx
=\lambda\int_0^{\infty}e^{-(\lambda-t)x}\,dx.
\]

Tích phân chỉ hữu hạn khi \(t<\lambda\). Nếu \(t\ge\lambda\), không thể tiếp tục sử dụng biểu thức hữu hạn như thể không có điều kiện.

Với biến Poisson:

\[
\begin{aligned}
M_X(t)
&=\sum_{k=0}^{\infty}e^{tk}e^{-\lambda}\frac{\lambda^k}{k!}\\
&=e^{-\lambda}\exp(\lambda e^t)\\
&=\exp(\lambda(e^t-1)).
\end{aligned}
\]

Việc ghi miền hữu hạn ngay cạnh công thức là một phần của định nghĩa mô hình, đặc biệt khi ta tối ưu theo \(t\).

## 5. Biến đổi affine và tổng các biến độc lập

### 5.1. Dịch chuyển và đổi thang

Với \(Y=aX+b\), \(a,b\) cố định:

\[
\begin{aligned}
M_Y(t)
&=\mathbb E[e^{t(aX+b)}]\\
&=e^{bt}\mathbb E[e^{(at)X}].
\end{aligned}
\]

Do đó:

\[
\boxed{M_{aX+b}(t)=e^{bt}M_X(at).}
\]

Công thức hữu hạn khi \(at\in D_X\). Nếu \(a=0\), biến mới là hằng \(b\), với MGF \(e^{bt}\).

Đặc biệt, với \(\mu=\mathbb E[X]\) hữu hạn:

\[
M_{X-\mu}(t)=e^{-\mu t}M_X(t).
\]

Phép trừ trung bình thường làm biểu thức cận độ lệch dễ đọc hơn.

### 5.2. Tổng độc lập chuyển thành tích

Nếu \(X_1,\ldots,X_n\) độc lập tương hỗ và các MGF hữu hạn tại \(t\), thì:

\[
\begin{aligned}
M_{\sum_iX_i}(t)
&=\mathbb E\left[\prod_ie^{tX_i}\right]\\
&=\prod_i\mathbb E[e^{tX_i}].
\end{aligned}
\]

Tức là:

\[
\boxed{M_{\sum_iX_i}(t)=\prod_iM_{X_i}(t).}
\]

Nếu các biến còn cùng phân bố:

\[
M_{\sum_iX_i}(t)=M_X(t)^n.
\]

Đây là một ưu điểm lớn: có thể kiểm soát tổng mà không cần tính phân bố chập một cách tường minh.

Giả thiết độc lập tương hỗ không thể bỏ qua. Với hai biến phụ thuộc, thường không có \(\mathbb E[e^{tX}e^{tY}]=\mathbb E[e^{tX}]\mathbb E[e^{tY}]\). Độc lập từng đôi cũng chưa đủ để tách một tích gồm từ ba biến trở lên.

### 5.3. Nhận diện phân phối từ MGF

Hai biến có MGF hữu hạn và bằng nhau trên một khoảng mở quanh 0 thì có cùng phân phối. Ví dụ, tích MGF của các biến Poisson độc lập có dạng:

\[
\prod_i\exp(\lambda_i(e^t-1))
=\exp\left(\left(\sum_i\lambda_i\right)(e^t-1)\right),
\]

nên tổng có phân phối Poisson với trung bình \(\sum_i\lambda_i\).

Không chỉ so một vài đạo hàm tại 0 rồi kết luận hai phân phối giống nhau. Vài mômen đầu bằng nhau chưa xác định đầy đủ phân bố.

## 6. Từ Markov đến cận đuôi dạng mũ

Bất đẳng thức Markov cho biến không âm \(Z\):

\[
P(Z\ge c)\le\frac{\mathbb E[Z]}c,
\qquad c>0.
\]

Để đánh giá \(P(X\ge a)\), chọn \(t>0\) với \(M_X(t)<\infty\). Hàm mũ tăng nên:

\[
\{X\ge a\}=\{e^{tX}\ge e^{ta}\}.
\]

Áp dụng Markov:

\[
\boxed{P(X\ge a)\le e^{-ta}M_X(t).}
\]

Bất đẳng thức đúng với **mọi** \(t>0\) thuộc miền hữu hạn. Vì thế ta có thể chọn giá trị tốt nhất:

\[
\boxed{
P(X\ge a)
\le\min\left(1,
\inf_{t>0:\,M_X(t)<\infty}e^{-ta}M_X(t)
\right).
}
\]

Phương pháp dùng hàm mũ rồi tối ưu tham số thường được gọi là phương pháp Chernoff. Tên gọi có thể dùng cho cả nguyên lý tổng quát lẫn những cận cụ thể suy ra từ nó.

### 6.1. Vì sao hàm mũ giúp phát hiện đuôi?

Với \(t>0\), các giá trị lớn của \(X\) được khuếch đại mạnh trong \(e^{tX}\). Nếu kỳ vọng của hàm đã khuếch đại vẫn được kiểm soát, khối xác suất quá xa bên phải không thể quá lớn.

Nhưng khuếch đại quá mạnh cũng có thể làm kỳ vọng vô hạn hoặc làm cận tăng lên. Đó là lý do cần chọn \(t\) thay vì chỉ lấy một số lớn tùy ý.

### 6.2. Không cần MGF tồn tại quanh 0 cho một cận riêng lẻ

Để dùng bất đẳng thức trên tại một giá trị \(t>0\), chỉ cần \(\mathbb E[e^{tX}]<\infty\) tại giá trị đó. Điều kiện hữu hạn quanh 0 được dùng cho các kết quả sinh mọi mômen và nhận diện phân phối, không phải điều kiện tối thiểu cho mọi phép áp dụng Markov hàm mũ.

## 7. Đuôi trái và độ lệch hai phía

### 7.1. Đuôi trái dùng \(t<0\)

Nếu \(t<0\), hàm \(e^{tx}\) giảm theo \(x\). Khi đó:

\[
\{X\le a\}=\{e^{tX}\ge e^{ta}\}.
\]

Với \(M_X(t)<\infty\):

\[
\boxed{P(X\le a)\le e^{-ta}M_X(t),\qquad t<0.}
\]

Cùng hình thức đại số nhưng dấu của tham số gắn với hướng đuôi. Dùng \(t>0\) cho sự kiện \(X\le a\) mà giữ nguyên bước biến đổi sẽ làm sai chiều bất đẳng thức.

### 7.2. Hai phía dùng hai cận một phía

Với \(u>0\):

\[
\{|X-\mu|\ge u\}
=\{X-\mu\ge u\}\cup\{X-\mu\le-u\}.
\]

Cận hợp cho:

\[
P(|X-\mu|\ge u)
\le P(X-\mu\ge u)+P(X-\mu\le-u).
\]

Ta có thể tối ưu tham số riêng cho mỗi phía. Chỉ nhân đôi một cận đuôi khi đã có cùng một cận hợp lệ cho cả hai phía; phân bố không nhất thiết đối xứng.

## 8. Hàm sinh tích lũy và cách tối ưu

Khi MGF hữu hạn, đặt:

\[
K_X(t)=\log M_X(t).
\]

Hàm này thường gọi là hàm sinh tích lũy hoặc hàm sinh cumulant. Cận đuôi phải có dạng:

\[
P(X\ge a)\le\exp(K_X(t)-ta).
\]

Thay vì tối ưu một tích chứa hàm mũ lớn, ta tối ưu số mũ:

\[
K_X(t)-ta.
\]

Trong miền mở mà hàm hữu hạn, \(K_X\) lồi. Vì thế, nếu có điểm cực tiểu bên trong miền \(t>0\), nó thỏa:

\[
\boxed{K_X'(t)=a.}
\]

Không phải bài toán nào cũng có nghiệm dương bên trong. Cận tốt nhất có thể nằm ở giới hạn \(t\downarrow0\), thường cho cận 1, hoặc cần xét biên của miền hữu hạn.

### 8.1. Mômen qua logarit MGF

Nếu MGF hữu hạn quanh 0:

\[
K_X'(0)=\mathbb E[X],
\]

\[
\boxed{K_X''(0)=\operatorname{Var}(X).}
\]

Thật vậy:

\[
K_X''(t)=\frac{M_X''(t)}{M_X(t)}
-\left(\frac{M_X'(t)}{M_X(t)}\right)^2.
\]

Tại 0, \(M_X(0)=1\), nên nhận công thức phương sai. Đây là điểm khác biệt giữa đạo hàm bậc hai của \(M_X\) và của \(\log M_X\).

### 8.2. Tính ổn định khi tính số

Khi phân tích một tổng, dùng:

\[
K_{\sum_iX_i}(t)=\sum_iK_{X_i}(t)
\]

thường thuận tiện hơn nhân trực tiếp các MGF. Các tích và hàm mũ có thể gây tràn hoặc tràn xuống trong số máy dù số mũ cuối cùng vẫn tính được.

Tuy nhiên, tính trong miền log không sửa được việc dùng tham số ngoài miền tồn tại hoặc giả định độc lập sai.

## 9. Ví dụ tối ưu cận cho một tổng Bernoulli

Cho \(S\sim\operatorname{Bin}(100,1/2)\). Ta muốn đánh giá:

\[
P(S\ge75).
\]

MGF:

\[
M_S(t)=\left(\frac{1+e^t}{2}\right)^{100}.
\]

Với \(t>0\):

\[
P(S\ge75)
\le e^{-75t}\left(\frac{1+e^t}{2}\right)^{100}.
\]

Xét logarit của cận:

\[
g(t)=-75t+100\log\left(\frac{1+e^t}{2}\right).
\]

Đạo hàm:

\[
g'(t)=-75+100\frac{e^t}{1+e^t}.
\]

Cho \(g'(t)=0\):

\[
\frac{e^t}{1+e^t}=\frac34
\implies e^t=3
\implies t=\log3.
\]

Giá trị này dương và thuộc miền hữu hạn. Thay vào:

\[
\boxed{
P(S\ge75)
\le\frac{2^{100}}{3^{75}}
\approx2{,}08\cdot10^{-6}.
}
\]

Đây là cận trên, không phải giá trị chính xác. Xác suất chính xác là tổng các khối nhị thức từ 75 đến 100.

### 9.1. So sánh với các cận ít thông tin hơn

Ta có:

\[
\mathbb E[S]=50,
\qquad
\operatorname{Var}(S)=25.
\]

Markov trực tiếp cho:

\[
P(S\ge75)\le\frac{50}{75}=\frac23.
\]

Chebyshev cho:

\[
P(S\ge75)
\le P(|S-50|\ge25)
\le\frac{25}{25^2}=0{,}04.
\]

Cận MGF nhỏ hơn nhiều trong ví dụ này vì dùng cấu trúc đầy đủ của tổng các Bernoulli độc lập. Không kết luận phương pháp MGF luôn chặt hơn mọi phương pháp trong mọi bài toán; một cận tốt còn phụ thuộc phân bố, ngưỡng và cách tối ưu.

### 9.2. Dạng tổng quát cho nhị thức

Với \(S\sim\operatorname{Bin}(n,p)\), \(0<p<q<1\):

\[
P(S\ge nq)
\le\inf_{t>0}e^{-nqt}(1-p+pe^t)^n.
\]

Điểm tối ưu thỏa:

\[
e^t=\frac{q(1-p)}{p(1-q)}.
\]

Rút gọn cho:

\[
\boxed{P(S\ge nq)\le e^{-nD(q\Vert p)},}
\]

với:

\[
D(q\Vert p)
=q\log\frac qp+(1-q)\log\frac{1-q}{1-p}.
\]

Ở đây logarit là logarit tự nhiên. Vì \(S\) nguyên, sự kiện \(S\ge nq\) tự tương đương \(S\ge\lceil nq\rceil\). Khi chọn một ngưỡng nguyên cụ thể \(k\), có thể đặt \(q=k/n\) để giữ đúng ngưỡng cần phân tích.

Dạng số mũ làm rõ cách xác suất của một độ lệch tỷ lệ cố định giảm nhanh theo số phép thử, dưới các giả thiết đã nêu.

## 10. Ví dụ chuẩn và cận cho trung bình

Giả sử \(X\sim N(\mu,\sigma^2)\), với \(\sigma>0\). Biến đã trừ trung bình có:

\[
M_{X-\mu}(t)=e^{\sigma^2t^2/2}.
\]

Với \(u>0,t>0\):

\[
P(X-\mu\ge u)
\le\exp\left(\frac{\sigma^2t^2}{2}-tu\right).
\]

Số mũ đạt cực tiểu tại:

\[
t=\frac u{\sigma^2}.
\]

Suy ra:

\[
\boxed{P(X-\mu\ge u)\le e^{-u^2/(2\sigma^2)}.}
\]

Đuôi trái có cùng cận, nên:

\[
P(|X-\mu|\ge u)
\le\min\left(1,2e^{-u^2/(2\sigma^2)}\right).
\]

Ngay cả với phân phối chuẩn, đây vẫn là cận trên, không phải công thức chính xác của xác suất đuôi chuẩn.

### 10.1. Một giả thiết yếu hơn phân phối chuẩn

Giả sử các biến \(X_1,\ldots,X_n\) độc lập, cùng trung bình \(\mu\), và mỗi biến thỏa:

\[
\mathbb E[e^{t(X_i-\mu)}]\le e^{v t^2/2}
\quad\text{với mọi }t\in\mathbb R,
\]

với \(v>0\) cố định. Đây là một giả thiết khống chế MGF, thường gọi là một dạng dưới Gaussian.

Với trung bình \(\overline X_n\), dùng tích MGF và tối ưu như trên cho:

\[
\boxed{
P(|\overline X_n-\mu|\ge\varepsilon)
\le\min\left(1,2e^{-n\varepsilon^2/(2v)}\right).
}
\]

Không được suy giả thiết MGF này chỉ từ việc phương sai không vượt \(v\). Phương sai chỉ là thông tin bậc hai; cận hàm mũ kiểm soát đuôi mạnh hơn.

### 10.2. Chọn số mẫu từ một bảo đảm

Muốn cận trên không quá \(\delta\in(0,1)\), một điều kiện đủ là:

\[
2e^{-n\varepsilon^2/(2v)}\le\delta.
\]

Tương đương:

\[
\boxed{n\ge\frac{2v}{\varepsilon^2}\log\frac2\delta.}
\]

Đây là bảo đảm hữu hạn dưới giả thiết MGF, khác với một phát biểu chỉ nói hội tụ khi \(n\) tiến tới vô hạn. Nó cho thấy vai trò của dung sai \(\varepsilon\), mức rủi ro \(\delta\) và mức dao động được kiểm soát bởi \(v\).

## 11. Khi MGF không hữu hạn ở phía cần dùng

Không phải phân phối nào cũng có MGF hữu hạn quanh 0. Ví dụ, cho \(X\) có mật độ:

\[
f_X(x)=\frac3{x^4},\qquad x\ge1.
\]

Ta có:

\[
\mathbb E[X]=\frac32,
\qquad
\mathbb E[X^2]=3,
\qquad
\operatorname{Var}(X)=\frac34.
\]

Nhưng với mọi \(t>0\):

\[
M_X(t)=\int_1^{\infty}e^{tx}\frac3{x^4}\,dx=+\infty,
\]

vì hàm mũ tăng nhanh hơn mức suy giảm của lũy thừa.

Vậy trung bình và phương sai hữu hạn chưa bảo đảm tồn tại moment hàm mũ dương. Phương pháp Chernoff dựa trên MGF dương không cho cận đuôi phải hữu ích cho ví dụ này.

Ta vẫn có thể dùng thông tin khác, chẳng hạn xác suất đuôi từ mật độ, Markov với một lũy thừa có kỳ vọng hữu hạn hoặc Chebyshev. Một công cụ không áp dụng không có nghĩa bài toán không thể đánh giá.

Ở phía âm, \(X\ge1\) làm \(e^{tX}\) bị chặn khi \(t<0\), nên kỳ vọng tương ứng hữu hạn. Tính hữu hạn một phía có thể hỗ trợ cận một phía, dù không đủ cho mọi kết quả MGF quanh 0.

## 12. Quy trình dùng MGF để đánh giá xác suất

Một lời giải có thể kiểm tra theo trình tự:

1. **Định nghĩa biến và ngưỡng:** đang đánh giá \(P(S\ge a)\), \(P(S\le a)\) hay độ lệch quanh trung bình?
2. **Tìm MGF hoặc một cận cho MGF:** không bắt buộc phải biết công thức chính xác nếu một cận đủ tốt đã có.
3. **Ghi miền hữu hạn:** chọn tham số nằm trong miền đó và đúng dấu của đuôi.
4. **Xử lý tổng:** chỉ tách thành tích khi có độc lập phù hợp.
5. **Áp dụng Markov hàm mũ:** viết cận trước khi tối ưu.
6. **Tối ưu số mũ hoặc chọn tham số thuận tiện:** một lựa chọn không tối ưu vẫn cho cận hợp lệ.
7. **Chặn trên bởi 1 và diễn giải:** phân biệt rõ cận với xác suất chính xác.

Các phép kiểm tra hữu ích:

- \(M_X(0)=1\).
- Các đạo hàm tại 0 phải khớp moment khi điều kiện hữu hạn quanh 0 thỏa mãn.
- Với biến hằng \(c\), MGF phải là \(e^{ct}\).
- Số mũ được tối ưu phải dùng cùng đơn vị và cùng ngưỡng.
- Nếu không có tham số hữu hạn phù hợp, không tiếp tục dùng biểu thức như một số thực.

Một cận lớn hoặc chỉ bằng 1 không chứng minh xác suất thật lớn. Nó chỉ cho thấy lựa chọn công cụ hoặc mức thông tin hiện tại chưa đủ để chứng minh một bảo đảm nhỏ hơn.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| MGF là một mật độ nên phải nằm trong \([0,1]\) | MGF là kỳ vọng \(e^{tX}\), có thể lớn hơn 1 hoặc vô hạn. |
| Có phương sai hữu hạn thì MGF hữu hạn mọi nơi | Moment hàm mũ là yêu cầu mạnh hơn; có thể vô hạn với mọi \(t>0\). |
| \(M_X''(0)\) là phương sai | Nó là \(\mathbb E[X^2]\); cần trừ bình phương trung bình. |
| Tách MGF của tổng mà không có độc lập | Tích kỳ vọng chỉ được dùng khi có điều kiện phân tích phù hợp. |
| Dùng tham số dương cho cả hai hướng đuôi | Đuôi phải dùng \(t>0\); đuôi trái dùng \(t<0\) trong cách viết này. |
| Bỏ điều kiện \(t<\lambda\) của biến mũ | Ngoài miền đó, kỳ vọng không hữu hạn. |
| Chọn \(t\) càng lớn thì cận càng tốt | MGF cũng tăng theo cách phụ thuộc phân bố; cần cân bằng hoặc tối ưu. |
| Xem cận Chernoff là xác suất chính xác | Nó được suy ra từ Markov và thường là bất đẳng thức. |
| Dùng cận MGF dạng Gaussian chỉ vì biết phương sai | Cần một giả thiết hoặc chứng minh khống chế MGF riêng. |
| Đạo hàm hoặc đổi tổng vô hạn với kỳ vọng mà không xét hội tụ | Các phép đổi thứ tự cần điều kiện; tính hữu hạn quanh 0 là một giả thiết đủ trong phần sinh mômen. |

## 14. Bài tập tự kiểm tra

### Bài 1: MGF của biến hằng

Cho \(X=4\) với xác suất 1. Tính MGF và dùng đạo hàm để tìm trung bình, phương sai.

**Gợi ý đối chiếu:** \(M_X(t)=e^{4t}\), \(M_X'(0)=4\), \(M_X''(0)=16\), nên phương sai bằng 0.

### Bài 2: Dịch và đổi thang

Nếu \(M_X(t)\) đã biết, viết MGF của \(Y=3X-2\) và nêu điều kiện hữu hạn.

**Gợi ý đối chiếu:** \(M_Y(t)=e^{-2t}M_X(3t)\), hữu hạn khi \(3t\in D_X\).

### Bài 3: Tổng Poisson

Cho \(X,Y\) độc lập, có phân phối Poisson với trung bình 2 và 5. Tìm MGF và phân phối của \(X+Y\).

**Gợi ý đối chiếu:** MGF là \(\exp(7(e^t-1))\), nên tổng có phân phối Poisson trung bình 7.

### Bài 4: Chọn đúng miền

Với \(X\) mũ tốc độ 2, có được thế \(t=3\) vào \(2/(2-t)\) để tính một MGF âm không?

**Gợi ý đối chiếu:** Không. Công thức hữu hạn chỉ dùng khi \(t<2\). Với \(t=3\), kỳ vọng hàm mũ bằng \(+\infty\), không phải -2.

### Bài 5: Một lựa chọn tham số hợp lệ

Cho \(X\sim\operatorname{Poisson}(2)\). Dùng \(t=\log2\) để đánh giá \(P(X\ge4)\).

**Gợi ý đối chiếu:** \(M_X(t)=\exp(2(2-1))=e^2\), và \(e^{-4t}=2^{-4}\). Cận là \(e^2/16\), khoảng 0,462. Nó là cận trên, không phải khối \(P(X=4)\).

### Bài 6: Phân biệt thông tin moment

Một biến có trung bình 0 và phương sai 1. Có thể tự động dùng \(M_X(t)\le e^{t^2/2}\) với mọi \(t\) thực không?

**Gợi ý đối chiếu:** Không. Hai moment đầu không đủ để kiểm soát toàn bộ moment hàm mũ. Cần giả thiết hoặc chứng minh riêng.

### Bài 7: Đuôi trái

Với \(t<0\), sự kiện \(X\le a\) tương ứng \(e^{tX}\le e^{ta}\) hay \(e^{tX}\ge e^{ta}\)?

**Gợi ý đối chiếu:** Tương ứng dấu \(\ge\), vì hàm mũ theo \(x\) có hệ số \(t<0\) là hàm giảm. Đây là bước cho phép áp dụng Markov.

## 15. Những điều cần nắm vững

MGF là \(M_X(t)=\mathbb E[e^{tX}]\), kèm miền mà kỳ vọng hữu hạn. Khi hữu hạn quanh 0, các đạo hàm tại 0 sinh mômen; logarit MGF có đạo hàm bậc nhất là trung bình và bậc hai là phương sai.

MGF của tổng các biến độc lập là tích các MGF. Kết hợp với Markov trên \(e^{tX}\), ta có một họ cận đuôi và có thể tối ưu tham số để tìm cận Chernoff hữu ích. Dấu của tham số và miền hữu hạn là hai điều kiện phải giữ trong mọi bước.

Cận dạng mũ có thể mạnh khi cơ chế cho đủ khả năng khống chế đuôi, nhưng không tồn tại cho mọi phân bố chỉ vì trung bình hoặc phương sai hữu hạn. Một lời giải tốt nêu đúng giả thiết, phân biệt cận với giá trị chính xác và chọn công cụ phù hợp với thông tin thật sự có.