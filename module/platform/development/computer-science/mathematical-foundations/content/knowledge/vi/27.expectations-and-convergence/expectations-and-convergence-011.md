# Cận Chernoff và hiện tượng tập trung xác suất

Khi một đại lượng ngẫu nhiên là tổng của nhiều biến nhỏ độc lập, tổng thường tập trung quanh kỳ vọng của nó. Các **cận Chernoff** định lượng hiện tượng này: xác suất tổng lệch đáng kể khỏi kỳ vọng giảm theo hàm mũ của số lượng quan sát hoặc của kỳ vọng tổng.

Ý tưởng cốt lõi là biến một xác suất đuôi khó tính thành kỳ vọng của hàm mũ, rồi dùng bất đẳng thức Markov và tính độc lập để tách kỳ vọng thành tích. Với tổng các biến Bernoulli độc lập, ta thu được các cận đuôi trên và dưới theo sai lệch tương đối. Những cận này đặc biệt hữu ích khi phân tích thuật toán ngẫu nhiên, tải của bảng băm, số cạnh trong đồ thị ngẫu nhiên và độ tin cậy của các phép thử lặp.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối kỳ vọng, xác suất có điều kiện, độc lập và phân tích thuật toán. Bài học xây dựng phương pháp Chernoff từ bất đẳng thức Markov, chứng minh các dạng cận thường dùng, so sánh với cận Hoeffding và Chebyshev, rồi áp dụng vào các mô hình tính toán.

## 1. Hiện tượng tập trung xác suất

Một biến ngẫu nhiên \(X\) có kỳ vọng:

\[
\mu=\mathbb E[X]
\]

Kỳ vọng cho biết giá trị trung bình theo xác suất, nhưng tự nó không cho biết \(X\) thường nằm gần \(\mu\) đến mức nào. Hai biến có cùng kỳ vọng có thể có mức phân tán rất khác nhau.

Ta nói \(X\) **tập trung quanh kỳ vọng** nếu xác suất sai lệch lớn, chẳng hạn:

\[
\mathbb P(|X-\mu|\ge t)
\]

nhỏ khi \(t\) đủ lớn so với độ phân tán đặc trưng.

Một bất đẳng thức tập trung cho ta cận trên của xác suất này mà không cần tính chính xác toàn bộ phân phối.

### 1.1. Vì sao tổng của nhiều biến độc lập thường tập trung?

Xét các biến ngẫu nhiên độc lập:

\[
X_1,X_2,\ldots,X_n
\]

và tổng:

\[
S=\sum_{i=1}^{n}X_i
\]

Nếu mỗi \(X_i\) chỉ đóng góp một lượng nhỏ, tổng \(S\) thường ít biến động tương đối hơn từng thành phần. Đặc biệt, khi \(X_i\) là các biến chỉ báo Bernoulli độc lập, \(S\) đếm số lần một sự kiện xảy ra.

Đặt:

\[
\mu=\mathbb E[S]=\sum_{i=1}^{n}\mathbb E[X_i]
\]

Nếu \(X_i\in\{0,1\}\), ta có thể viết:

\[
\mathbb E[X_i]=p_i,\qquad
\mu=\sum_{i=1}^{n}p_i
\]

Các cận Chernoff cho biết xác suất \(S\) lớn hơn hoặc nhỏ hơn \(\mu\) theo một tỷ lệ nhất định thường giảm theo hàm mũ của \(\mu\).

### 1.2. Biến chỉ báo

Với một sự kiện \(A_i\), biến chỉ báo của nó là:

\[
X_i=\mathbf 1_{A_i}=
\begin{cases}
1,&A_i\text{ xảy ra}\\
0,&A_i\text{ không xảy ra}
\end{cases}
\]

Khi đó:

\[
\mathbb E[X_i]=\mathbb P(A_i)
\]

và:

\[
S=\sum_{i=1}^{n}\mathbf 1_{A_i}
\]

đếm số sự kiện xảy ra. Nếu các sự kiện \(A_i\) độc lập thì các biến chỉ báo cũng độc lập. Đây là dạng mô hình phổ biến nhất khi áp dụng cận Chernoff.

## 2. Bất đẳng thức Markov và phương pháp hàm mũ

Cận Chernoff được xây dựng từ một ý tưởng tổng quát: thay vì xét trực tiếp \(S\), ta xét biến \(e^{\theta S}\), vì hàm mũ khuếch đại các giá trị lớn.

### 2.1. Bất đẳng thức Markov

Nếu \(Y\) là biến ngẫu nhiên không âm và \(a>0\), thì:

\[
\boxed{
\mathbb P(Y\ge a)\le\frac{\mathbb E[Y]}{a}
}
\]

Bất đẳng thức này không yêu cầu \(Y\) có phân phối cụ thể. Nó chỉ cần \(Y\ge0\) và kỳ vọng hữu hạn.

### 2.2. Áp dụng Markov cho hàm mũ

Với \(\theta>0\), hàm \(e^{\theta S}\) tăng theo \(S\). Do đó:

\[
S\ge a
\iff
e^{\theta S}\ge e^{\theta a}
\]

Áp dụng Markov:

\[
\boxed{
\mathbb P(S\ge a)
\le
e^{-\theta a}\mathbb E[e^{\theta S}]
}
\]

Cận đúng với mọi \(\theta>0\). Ta có thể chọn \(\theta\) để vế phải nhỏ nhất:

\[
\boxed{
\mathbb P(S\ge a)
\le
\inf_{\theta>0}
e^{-\theta a}\mathbb E[e^{\theta S}]
}
\]

Đây là dạng tổng quát của phương pháp Chernoff.

### 2.3. Hàm sinh mômen

Hàm sinh mômen (moment-generating function, MGF) của biến \(X\) là:

\[
M_X(\theta)=\mathbb E[e^{\theta X}]
\]

nếu kỳ vọng tồn tại tại giá trị \(\theta\) đang xét.

Phương pháp Chernoff sử dụng MGF vì MGF của tổng các biến độc lập phân tích thành tích:

\[
\begin{aligned}
M_S(\theta)
&=\mathbb E\left[e^{\theta\sum_iX_i}\right]\\
&=\mathbb E\left[\prod_i e^{\theta X_i}\right]\\
&=\prod_i\mathbb E[e^{\theta X_i}]
\end{aligned}
\]

Suy ra:

\[
\boxed{
M_S(\theta)=\prod_{i=1}^{n}M_{X_i}(\theta)
}
\]

Tính chất này là lý do độc lập đóng vai trò quan trọng trong các cận Chernoff.

## 3. Cận Chernoff cho tổng các biến Bernoulli độc lập

Giả sử:

\[
X_1,\ldots,X_n
\]

là các biến Bernoulli độc lập, với:

\[
\mathbb P(X_i=1)=p_i,\qquad
\mathbb P(X_i=0)=1-p_i
\]

Đặt:

\[
S=\sum_{i=1}^{n}X_i,\qquad
\mu=\mathbb E[S]=\sum_{i=1}^{n}p_i
\]

Các \(p_i\) không cần bằng nhau. Vì thế kết quả áp dụng cho cả tổng nhị thức và tổng Bernoulli độc lập có xác suất thành công khác nhau.

### 3.1. MGF của một biến Bernoulli

Với mỗi \(X_i\):

\[
\begin{aligned}
\mathbb E[e^{\theta X_i}]
&=(1-p_i)e^0+p_ie^\theta\\
&=1-p_i+p_ie^\theta\\
&=1+p_i(e^\theta-1)
\end{aligned}
\]

Dùng bất đẳng thức \(1+u\le e^u\), ta có:

\[
\mathbb E[e^{\theta X_i}]
\le
e^{p_i(e^\theta-1)}
\]

Do các biến độc lập:

\[
\begin{aligned}
\mathbb E[e^{\theta S}]
&=\prod_{i=1}^{n}
\mathbb E[e^{\theta X_i}]\\
&\le
\prod_{i=1}^{n}e^{p_i(e^\theta-1)}\\
&=
e^{(e^\theta-1)\sum_i p_i}
\end{aligned}
\]

Vậy:

\[
\boxed{
\mathbb E[e^{\theta S}]
\le e^{\mu(e^\theta-1)}
}
\]

### 3.2. Cận đuôi trên

Xét ngưỡng:

\[
S\ge(1+\delta)\mu,\qquad \delta\ge0
\]

Với mọi \(\theta>0\), theo Markov:

\[
\begin{aligned}
\mathbb P(S\ge(1+\delta)\mu)
&\le
e^{-\theta(1+\delta)\mu}
\mathbb E[e^{\theta S}]\\
&\le
e^{-\theta(1+\delta)\mu+\mu(e^\theta-1)}
\end{aligned}
\]

Ta chọn \(\theta\) để tối ưu biểu thức. Đặt đạo hàm của số mũ bằng 0:

\[
-(1+\delta)\mu+\mu e^\theta=0
\]

Suy ra:

\[
e^\theta=1+\delta
\]

và:

\[
\theta=\ln(1+\delta)
\]

Thay vào cận trên:

\[
\begin{aligned}
&-\theta(1+\delta)\mu+\mu(e^\theta-1)\\
&=-(1+\delta)\mu\ln(1+\delta)+\delta\mu
\end{aligned}
\]

Do đó:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le
\left(
\frac{e^\delta}{(1+\delta)^{1+\delta}}
\right)^\mu
}
\]

Đây là dạng cận Chernoff đuôi trên chính xác hơn thường dùng. Viết bằng hàm:

\[
h(\delta)=(1+\delta)\ln(1+\delta)-\delta
\]

ta có:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu h(\delta)}
}
\]

### 3.3. Dạng đơn giản của cận đuôi trên

Với \(\delta\ge0\), có bất đẳng thức:

\[
h(\delta)\ge\frac{\delta^2}{2+\delta}
\]

Suy ra dạng dễ nhớ:

\[
\boxed{
\mathbb P(S\ge(1+\delta)\mu)
\le
\exp\left(
-\frac{\mu\delta^2}{2+\delta}
\right)
}
\]

Dạng này ít sắc hơn biểu thức dùng \(h(\delta)\), nhưng thuận tiện khi cần đánh giá nhanh xác suất đuôi trên.

Một vài trường hợp:

- Nếu \(0\le\delta\le1\), ta có \(2+\delta\le3\), nên:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu\delta^2/3}
\]

- Nếu \(\delta\) lớn, số mũ \(-\mu\delta^2/(2+\delta)\) vẫn giảm nhanh theo \(\delta\), xấp xỉ \(-\mu\delta\) khi \(\delta\) rất lớn.

## 4. Cận Chernoff cho đuôi dưới

Ta xét xác suất tổng nhỏ hơn kỳ vọng một tỷ lệ \(\delta\):

\[
S\le(1-\delta)\mu
\]

với \(0\le\delta\le1\).

Vì \(\theta<0\), hàm \(e^{\theta S}\) giảm theo \(S\). Khi \(S\le a\), ta có \(e^{\theta S}\ge e^{\theta a}\). Áp dụng Markov cho biến không âm này:

\[
\mathbb P(S\le a)
\le e^{-\theta a}\mathbb E[e^{\theta S}]
\]

với \(\theta<0\). Chọn \(a=(1-\delta)\mu\), dùng cận MGF ở trên:

\[
\mathbb P(S\le(1-\delta)\mu)
\le
e^{-\theta(1-\delta)\mu+\mu(e^\theta-1)}
\]

Tối ưu theo \(\theta<0\) cho:

\[
e^\theta=1-\delta
\]

nên:

\[
\theta=\ln(1-\delta)
\]

Với \(0\le\delta<1\), thay vào ta được:

\[
\boxed{
\mathbb P(S\le(1-\delta)\mu)
\le
\exp\left(
-\mu[\delta+(1-\delta)\ln(1-\delta)]
\right)
}
\]

Tại \(\delta=1\), biểu thức được hiểu theo giới hạn và cho cận \(e^{-\mu}\).

Ta dùng bất đẳng thức:

\[
\delta+(1-\delta)\ln(1-\delta)
\ge\frac{\delta^2}{2}
\]

để thu được dạng quen thuộc:

\[
\boxed{
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
}
\]

Đuôi dưới có cận đơn giản mạnh hơn đuôi trên trong khoảng sai lệch tương đối \(0\le\delta\le1\).

## 5. Cận hai phía

Kết hợp cận đuôi trên và đuôi dưới, với \(0<\delta\le1\):

\[
\begin{aligned}
&\mathbb P(|S-\mu|\ge\delta\mu)\\
&\le
\mathbb P(S\ge(1+\delta)\mu)
+
\mathbb P(S\le(1-\delta)\mu)
\end{aligned}
\]

Dùng các cận đơn giản:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le e^{-\mu\delta^2/3}
\]

và:

\[
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
\le e^{-\mu\delta^2/3}
\]

Suy ra:

\[
\boxed{
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3},
\quad 0<\delta\le1
}
\]

Đây là một trong những dạng cận Chernoff thường gặp nhất. Nó cho thấy nếu kỳ vọng \(\mu\) lớn, xác suất sai lệch tương đối ít nhất \(\delta\) giảm theo hàm mũ của \(\mu\delta^2\).

## 6. Cận Chernoff theo ngưỡng tuyệt đối

Đôi khi ta biết ngưỡng \(a\) thay vì viết ngưỡng dưới dạng \((1+\delta)\mu\). Nếu \(a>\mu\), đặt:

\[
\delta=\frac a\mu-1
\]

thì cận đuôi trên trở thành:

\[
\boxed{
\mathbb P(S\ge a)
\le
\exp\left(
-a\ln\frac a\mu+a-\mu
\right)
}
\]

với \(\mu>0\) và \(a>\mu\).

Dạng này hữu ích khi bài toán hỏi xác suất số sự kiện vượt một ngưỡng cố định.

Nếu \(\mu=0\) và \(S\) là tổng các biến Bernoulli không âm, mọi \(p_i=0\), nên \(S=0\) gần như chắc chắn. Khi đó các xác suất đuôi dương đều bằng 0 và không cần dùng công thức chia cho \(\mu\).

## 7. Cận KL cho tổng Bernoulli cùng phân phối

Một dạng sắc hơn có thể viết khi:

\[
X_i\overset{\mathrm{i.i.d.}}{\sim}\operatorname{Bernoulli}(p)
\]

Khi đó:

\[
S=\sum_{i=1}^{n}X_i\sim\operatorname{Binomial}(n,p)
\]

Với \(q>p\), cận Chernoff theo độ lệch KL là:

\[
\boxed{
\mathbb P(S\ge nq)
\le e^{-nD(q\|p)}
}
\]

với:

\[
D(q\|p)=
q\ln\frac qp+
(1-q)\ln\frac{1-q}{1-p}
\]

là **phân kỳ Kullback–Leibler** giữa hai phân phối Bernoulli có tham số \(q\) và \(p\).

Với \(q<p\), ta có cận đuôi dưới:

\[
\boxed{
\mathbb P(S\le nq)
\le e^{-nD(q\|p)}
}
\]

Trong các công thức này, \(q\in(0,1)\); các trường hợp biên có thể được hiểu bằng giới hạn. Nếu \(nq\) không nguyên, sự kiện vẫn có nghĩa theo bất đẳng thức số thực, tương đương với ngưỡng nguyên thích hợp.

Phân kỳ KL không âm và bằng 0 khi \(q=p\). Khi \(q\) càng xa \(p\), \(D(q\|p)\) càng lớn, khiến cận xác suất giảm nhanh hơn.

### 7.1. Vì sao xuất hiện phân kỳ KL?

Với biến Bernoulli cùng tham số \(p\), MGF của tổng là:

\[
\mathbb E[e^{\theta S}]
=(1-p+pe^\theta)^n
\]

Áp dụng Markov:

\[
\mathbb P(S\ge nq)
\le
e^{-\theta nq}(1-p+pe^\theta)^n
\]

Tối ưu theo \(\theta>0\) cho:

\[
e^\theta=\frac{q(1-p)}{p(1-q)}
\]

khi \(q>p\). Thay giá trị này vào biểu thức, ta thu được:

\[
e^{-nD(q\|p)}
\]

Vì thế KL là hàm đo mức độ khác biệt giữa tỷ lệ quan sát \(q\) và tỷ lệ kỳ vọng \(p\) trong cận đuôi nhị thức.

## 8. Ví dụ tính cận Chernoff

Giả sử thực hiện \(n=1000\) phép thử Bernoulli độc lập, mỗi phép thử thành công với xác suất:

\[
p=0.1
\]

Gọi \(S\) là tổng số lần thành công. Khi đó:

\[
S\sim\operatorname{Binomial}(1000,0.1)
\]

và:

\[
\mu=np=100
\]

Ta muốn chặn xác suất số lần thành công lệch khỏi kỳ vọng ít nhất 50%.

### 8.1. Đuôi trên

Ta xét:

\[
S\ge150=(1+0.5)\mu
\]

Ở đây \(\delta=0.5\). Cận Chernoff đơn giản:

\[
\begin{aligned}
\mathbb P(S\ge150)
&\le
\exp\left(-\frac{100(0.5)^2}{2+0.5}\right)\\
&=e^{-10}
\end{aligned}
\]

Do đó:

\[
\mathbb P(S\ge150)\le e^{-10}
\]

### 8.2. Đuôi dưới

Ta xét:

\[
S\le50=(1-0.5)\mu
\]

Cận đuôi dưới:

\[
\begin{aligned}
\mathbb P(S\le50)
&\le e^{-100(0.5)^2/2}\\
&=e^{-12.5}
\end{aligned}
\]

### 8.3. Cận hai phía

Theo bất đẳng thức hợp:

\[
\begin{aligned}
\mathbb P(|S-100|\ge50)
&\le e^{-10}+e^{-12.5}\\
&\le2e^{-10}
\end{aligned}
\]

Cận này cho thấy xác suất sai lệch lớn rất nhỏ. Nó là cận trên, không phải xác suất chính xác; xác suất thực tế có thể thấp hơn đáng kể.

## 9. Từ cận Chernoff đến hiện tượng tập trung

Cận hai phía:

\[
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3}
\]

cho phép suy ra một kết luận định lượng. Nếu muốn xác suất sai lệch tương đối không vượt \(\delta\) với xác suất ít nhất \(1-\eta\), chỉ cần chọn \(\mu\) sao cho:

\[
2e^{-\mu\delta^2/3}\le\eta
\]

Lấy logarit:

\[
-\frac{\mu\delta^2}{3}
\le\ln\frac{\eta}{2}
\]

Suy ra điều kiện đủ:

\[
\boxed{
\mu\ge
\frac{3}{\delta^2}\ln\frac2\eta
}
\]

Khi kỳ vọng tăng theo số lượng phép thử, sai lệch tương đối cố định trở nên ngày càng ít có khả năng xảy ra.

### 9.1. Độ lệch tuyệt đối và tương đối

- Sai lệch tuyệt đối là \(|S-\mu|\).
- Sai lệch tương đối là \(|S-\mu|/\mu\), khi \(\mu>0\).

Cận Chernoff dạng nhân thường kiểm soát sai lệch tương đối. Nếu \(\mu\) nhỏ, ngay cả sai lệch một vài đơn vị cũng có thể là sai lệch tương đối lớn. Nếu \(\mu\) lớn, sai lệch tuyệt đối lớn có thể vẫn chỉ là tỷ lệ nhỏ của kỳ vọng.

## 10. Cận Hoeffding và Chebyshev: khi nào dùng?

Chernoff không phải bất đẳng thức tập trung duy nhất. Hai công cụ thường được so sánh là Hoeffding và Chebyshev.

### 10.1. Bất đẳng thức Hoeffding

Nếu \(X_1,\ldots,X_n\) độc lập và:

\[
a_i\le X_i\le b_i
\]

thì với \(S=\sum_iX_i\), ta có:

\[
\boxed{
\mathbb P(S-\mathbb E[S]\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right)
}
\]

Tương tự cho đuôi dưới:

\[
\boxed{
\mathbb P(\mathbb E[S]-S\ge t)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right)
}
\]

Nếu mọi \(X_i\in[0,1]\), thì:

\[
\mathbb P(|S-\mathbb E[S]|\ge t)
\le2e^{-2t^2/n}
\]

Hoeffding áp dụng cho biến độc lập bị chặn, không yêu cầu chúng là Bernoulli. Chernoff dạng nhân thường tận dụng thêm cấu trúc biến chỉ báo và kỳ vọng tổng để cho cận phù hợp với số sự kiện hiếm.

### 10.2. Bất đẳng thức Chebyshev

Nếu \(X\) có phương sai hữu hạn, thì:

\[
\boxed{
\mathbb P(|X-\mathbb E[X]|\ge t)
\le\frac{\operatorname{Var}(X)}{t^2}
}
\]

Chebyshev không cần giả thiết độc lập giữa các thành phần nếu đã biết phương sai của tổng. Tuy nhiên, cận giảm theo \(1/t^2\), trong khi cận Chernoff và Hoeffding giảm theo hàm mũ khi các giả thiết phù hợp được thỏa mãn.

### 10.3. Bảng so sánh

| Công cụ | Giả thiết điển hình | Dạng giảm của cận |
|---|---|---|
| Chernoff | Tổng biến Bernoulli độc lập | Hàm mũ theo kỳ vọng và sai lệch tương đối |
| Hoeffding | Tổng biến độc lập, mỗi biến bị chặn | Hàm mũ theo bình phương sai lệch tuyệt đối |
| Chebyshev | Phương sai hữu hạn | Tỷ lệ nghịch với bình phương sai lệch |

Không có một bất đẳng thức luôn tốt nhất cho mọi bài toán. Hãy chọn công cụ dựa trên thông tin có sẵn: cấu trúc Bernoulli, miền bị chặn, phương sai và loại sai lệch cần kiểm soát.

## 11. Kết hợp với bất đẳng thức hợp

Một ứng dụng quan trọng của cận Chernoff là chứng minh nhiều điều kiện cùng đúng với xác suất cao.

Với các sự kiện \(A_1,\ldots,A_m\), bất đẳng thức hợp cho:

\[
\boxed{
\mathbb P\left(\bigcup_{j=1}^{m}A_j\right)
\le\sum_{j=1}^{m}\mathbb P(A_j)
}
\]

Không cần các sự kiện \(A_j\) độc lập.

Giả sử mỗi biến đếm \(S_j\) có kỳ vọng \(\mu_j\), và ta muốn tất cả đều không vượt quá \((1+\delta)\mu_j\). Nếu từng biến thỏa cận Chernoff:

\[
\mathbb P(S_j\ge(1+\delta)\mu_j)
\le e^{-\mu_j\delta^2/(2+\delta)}
\]

thì:

\[
\boxed{
\mathbb P\left(
\exists j:S_j\ge(1+\delta)\mu_j
\right)
\le
\sum_{j=1}^{m}
e^{-\mu_j\delta^2/(2+\delta)}
}
\]

Nếu mọi \(\mu_j\ge\mu_{\min}\), ta có:

\[
\mathbb P(\text{có ít nhất một vi phạm})
\le
m e^{-\mu_{\min}\delta^2/(2+\delta)}
\]

Đây là cách chuyển một bảo đảm cho một biến đếm thành bảo đảm đồng thời cho nhiều biến đếm.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Tải của bảng băm và phân phối phần tử

Giả sử \(n\) khóa được băm độc lập, mỗi khóa được đưa vào một trong \(m\) ô với xác suất bằng nhau. Xét một ô cố định \(j\).

Đặt:

\[
X_i=
\begin{cases}
1,&\text{khóa }i\text{ được đưa vào ô }j\\
0,&\text{ngược lại}
\end{cases}
\]

Mỗi \(X_i\) là Bernoulli với:

\[
p_i=\frac1m
\]

Số khóa trong ô \(j\):

\[
L_j=\sum_{i=1}^{n}X_i
\]

có kỳ vọng:

\[
\mu=\frac nm
\]

Theo cận Chernoff:

\[
\mathbb P(L_j\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Nếu muốn mọi ô đều có tải không vượt ngưỡng, áp dụng bất đẳng thức hợp cho \(m\) ô:

\[
\mathbb P\left(
\max_jL_j\ge(1+\delta)\mu
\right)
\le
m\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Cận này giúp phân tích xác suất xuất hiện ô quá tải. Nó dựa trên giả thiết các lần băm độc lập và phân phối đều; nếu hàm băm có tương quan hoặc phân phối lệch, cần mô hình phù hợp hơn.

### 12.2. Bậc đỉnh trong đồ thị ngẫu nhiên

Trong đồ thị ngẫu nhiên \(G(n,p)\), mỗi cặp đỉnh khác nhau được nối cạnh độc lập với xác suất \(p\).

Bậc của một đỉnh \(v\):

\[
\deg(v)=\sum_{u\ne v}\mathbf 1_{\{\{u,v\}\in E\}}
\]

là tổng của \(n-1\) biến Bernoulli độc lập. Kỳ vọng:

\[
\mu=(n-1)p
\]

Vì thế:

\[
\mathbb P(\deg(v)\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Dùng bất đẳng thức hợp trên tất cả \(n\) đỉnh:

\[
\mathbb P\left(
\exists v:\deg(v)\ge(1+\delta)\mu
\right)
\le
n\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

Ta thu được một bảo đảm xác suất về bậc cực đại của đồ thị ngẫu nhiên.

### 12.3. Khuếch đại độ tin cậy của thuật toán ngẫu nhiên

Giả sử một thuật toán ngẫu nhiên độc lập chạy \(n\) lần, mỗi lần trả lời đúng với xác suất \(q>1/2\). Gọi \(X_i=1\) nếu lần chạy thứ \(i\) đúng và 0 nếu sai.

Khi đó:

\[
S=\sum_{i=1}^{n}X_i,\qquad
\mu=nq
\]

Nếu dùng kết quả đa số, thuật toán sai khi số lần đúng không vượt quá một nửa:

\[
S\le\frac n2
\]

Viết ngưỡng theo kỳ vọng:

\[
\frac n2=(1-\delta)\mu
\]

với:

\[
\delta=1-\frac1{2q}>0
\]

Theo cận đuôi dưới:

\[
\mathbb P\left(S\le\frac n2\right)
\le
\exp\left(-\frac{nq\delta^2}{2}\right)
\]

Do đó xác suất sai giảm theo hàm mũ khi tăng số lần chạy độc lập. Đây là nguyên lý khuếch đại xác suất thành công thường dùng trong thuật toán xác suất.

### 12.4. Phân tích lấy mẫu và ước lượng

Trong một thuật toán lấy mẫu, mỗi phần tử có thể được chọn hoặc không chọn. Số phần tử được chọn thường là tổng các biến chỉ báo Bernoulli. Cận Chernoff giúp xác định kích thước mẫu đủ lớn để số phần tử thu được gần kỳ vọng với xác suất cao.

Ví dụ, nếu lấy mẫu độc lập với xác suất \(p\) từ \(n\) phần tử, số phần tử được lấy có kỳ vọng \(np\). Cận Chernoff cho biết xác suất số mẫu lệch tương đối khỏi \(np\) ít nhất \(\delta\) không vượt quá:

\[
2e^{-np\delta^2/3}
\]

với \(0<\delta\le1\).

## 13. Các giới hạn và điều kiện cần nhớ

Cận Chernoff mạnh nhưng không thể áp dụng tùy ý.

- **Độc lập:** dạng cơ bản yêu cầu các biến Bernoulli độc lập. Chỉ biết các biến không tương quan chưa đủ.
- **Biến không âm và chỉ báo:** công thức nhân quen thuộc trong bài học được chứng minh cho tổng biến Bernoulli độc lập. Có các mở rộng cho biến bị chặn hoặc biến phụ thuộc có cấu trúc, nhưng cần định lý riêng.
- **Kỳ vọng:** phải xác định đúng \(\mu=\sum_i p_i\), không thay bằng một giá trị không có căn cứ.
- **Đuôi trên và đuôi dưới:** cận đuôi dưới dùng \(0\le\delta\le1\); nếu \(\delta>1\), ngưỡng \((1-\delta)\mu\) âm và sự kiện không thể xảy ra với tổng không âm.
- **Cận không phải xác suất chính xác:** một cận rất nhỏ chứng minh sự kiện hiếm, nhưng một cận lớn không có nghĩa sự kiện thực sự thường xuyên.
- **Phân phối không đồng nhất:** các biến Bernoulli không cần cùng xác suất, nhưng phải độc lập.
- **Bất đẳng thức hợp:** có thể dùng ngay cả khi các sự kiện vi phạm phụ thuộc nhau; không được nhân xác suất các sự kiện nếu chưa chứng minh độc lập.

## 14. Quy trình áp dụng cận Chernoff

Khi gặp một bài toán đếm ngẫu nhiên, hãy đi theo các bước:

1. **Xác định đại lượng cần đếm:** mô tả rõ sự kiện nào đóng góp 1 vào tổng.
2. **Định nghĩa biến chỉ báo:** viết \(X_i=1\) nếu sự kiện thứ \(i\) xảy ra, ngược lại bằng 0.
3. **Kiểm tra độc lập:** xác minh các biến chỉ báo độc lập theo mô hình.
4. **Tính kỳ vọng:** dùng tính tuyến tính \(\mu=\sum_i\mathbb E[X_i]\); tính tuyến tính này không đòi hỏi độc lập.
5. **Chọn loại sai lệch:** đuôi trên, đuôi dưới, hai phía hay ngưỡng tuyệt đối.
6. **Đổi ngưỡng về dạng tương đối:** viết \(a=(1+\delta)\mu\) hoặc \(a=(1-\delta)\mu\).
7. **Chọn cận:** dùng biểu thức Chernoff chính xác, dạng đơn giản hoặc cận KL nếu thích hợp.
8. **Kết hợp nhiều sự kiện:** dùng bất đẳng thức hợp để kiểm soát tất cả điều kiện cùng lúc.
9. **Diễn giải kết quả:** nêu rõ cận là xác suất tối đa và liệt kê các giả thiết đã dùng.

### 14.1. Bảng chọn công thức

| Mục tiêu | Cận thường dùng |
|---|---|
| Tổng vượt kỳ vọng một tỷ lệ \(\delta\) | \(e^{-\mu\delta^2/(2+\delta)}\) |
| Tổng thấp hơn kỳ vọng một tỷ lệ \(\delta\) | \(e^{-\mu\delta^2/2}\) |
| Sai lệch hai phía, \(0<\delta\le1\) | \(2e^{-\mu\delta^2/3}\) |
| Ngưỡng tuyệt đối \(a>\mu\) | \(\exp(-a\ln(a/\mu)+a-\mu)\) |
| Biến Bernoulli cùng tham số, ngưỡng tỷ lệ \(q\) | \(e^{-nD(q\|p)}\) |
| Biến độc lập bị chặn trong \([0,1]\) | Hoeffding: \(e^{-2t^2/n}\) cho một đuôi |

## 15. Những lỗi thường gặp

1. **Dùng cận Chernoff khi không có độc lập:** phải chứng minh hoặc có giả thiết độc lập cho các biến chỉ báo.
2. **Nhầm kỳ vọng tổng với số biến:** \(\mu=\sum_i p_i\), không nhất thiết bằng \(n\).
3. **Nhầm sai lệch tuyệt đối và tương đối:** nếu ngưỡng là \(\mu+t\), cần đặt \(\delta=t/\mu\) trước khi dùng dạng nhân.
4. **Dùng cận đuôi dưới với \(\delta>1\):** khi đó ngưỡng âm và sự kiện tổng không âm không thể xảy ra.
5. **Bỏ qua hướng của bất đẳng thức khi chọn \(\theta<0\):** với đuôi dưới, \(e^{\theta S}\) giảm theo \(S\), nên phải đảo cách chuyển sự kiện.
6. **Nhầm cận đơn giản với cận tối ưu:** \(e^{-\mu\delta^2/(2+\delta)}\) là dạng dễ nhớ; biểu thức chứa \(h(\delta)\) thường sắc hơn.
7. **Coi cận trên là xác suất chính xác:** cận chỉ bảo đảm xác suất không vượt quá một giá trị.
8. **Nhân xác suất các lỗi khi chưa có độc lập:** để kiểm soát xác suất có ít nhất một lỗi, dùng bất đẳng thức hợp.
9. **Quên kiểm tra tham số ở cận KL:** cần chọn \(q\) ở phía đuôi đang xét so với \(p\).
10. **Dùng Hoeffding và Chernoff như cùng một định lý:** chúng có giả thiết và dạng tham số khác nhau dù đều cho suy giảm hàm mũ.

## 16. Bài tập tự kiểm tra

**Bài 1.** Cho \(S\) là tổng của \(n\) biến Bernoulli độc lập với tổng kỳ vọng \(\mu\). Viết cận Chernoff cho sự kiện \(S\ge(1+\delta)\mu\).

**Đáp án:**

\[
\mathbb P(S\ge(1+\delta)\mu)
\le
\exp\left(-\frac{\mu\delta^2}{2+\delta}\right)
\]

với \(\delta\ge0\).

**Bài 2.** Viết cận cho sự kiện \(S\le(1-\delta)\mu\).

**Đáp án:**

\[
\mathbb P(S\le(1-\delta)\mu)
\le e^{-\mu\delta^2/2}
\]

với \(0\le\delta\le1\).

**Bài 3.** Một tổng có kỳ vọng \(\mu=200\). Dùng cận Chernoff đơn giản để chặn xác suất tổng vượt \(1.2\mu\).

**Đáp án:** \(\delta=0.2\), nên:

\[
\mathbb P(S\ge240)
\le
\exp\left(
-\frac{200(0.2)^2}{2.2}
\right)
=
e^{-40/11}
\]

**Bài 4.** Vì sao MGF của tổng các biến độc lập bằng tích các MGF?

**Đáp án:** Vì:

\[
e^{\theta\sum_iX_i}=\prod_i e^{\theta X_i}
\]

và tính độc lập cho phép kỳ vọng của tích phân tích thành tích các kỳ vọng.

**Bài 5.** Có thể dùng cận Chernoff cơ bản cho các biến chỉ không tương quan không?

**Đáp án:** Không. Không tương quan không bảo đảm MGF của tổng phân tích thành tích; cần độc lập hoặc một điều kiện phụ thuộc khác có định lý bảo đảm.

**Bài 6.** Một thuật toán chạy độc lập 9 lần, mỗi lần đúng với xác suất \(q=2/3\). Nếu quyết định theo đa số, hãy xác định \(\delta\) trong cận đuôi dưới cho số lần đúng.

**Đáp án:** \(\mu=9(2/3)=6\), ngưỡng đa số là \(9/2\). Từ \(9/2=(1-\delta)6\), suy ra:

\[
\delta=1-\frac{9}{12}=\frac14
\]

Cận Chernoff cho xác suất số lần đúng không vượt \(4.5\) là:

\[
\mathbb P(S\le4.5)
\le
\exp\left(-\frac{6(1/4)^2}{2}\right)
=e^{-3/16}
\]

Vì \(S\) nguyên, sự kiện \(S\le4.5\) chính là \(S\le4\), tức thuật toán đa số sai.

**Bài 7.** Khi cần kiểm soát \(m\) ô băm cùng lúc, công cụ nào cho phép kết hợp các cận xác suất riêng mà không cần các sự kiện quá tải độc lập?

**Đáp án:** Bất đẳng thức hợp:

\[
\mathbb P\left(\bigcup_{j=1}^{m}A_j\right)
\le\sum_{j=1}^{m}\mathbb P(A_j)
\]

## Kết luận

Cận Chernoff là công cụ mạnh để chứng minh tổng của các biến ngẫu nhiên độc lập tập trung quanh kỳ vọng. Với tổng Bernoulli \(S\) có kỳ vọng \(\mu\), các dạng thường dùng là:

\[
\mathbb P(S\ge(1+\delta)\mu)
\le
e^{-\mu\delta^2/(2+\delta)}
\]

\[
\mathbb P(S\le(1-\delta)\mu)
\le
e^{-\mu\delta^2/2}
\]

và với \(0<\delta\le1\):

\[
\mathbb P(|S-\mu|\ge\delta\mu)
\le2e^{-\mu\delta^2/3}
\]

Phương pháp được xây dựng bằng bất đẳng thức Markov áp dụng cho hàm mũ, sau đó khai thác MGF và tính độc lập để thu được cận giảm theo hàm mũ. Cận Hoeffding mở rộng ý tưởng sang biến độc lập bị chặn; cận Chebyshev dùng phương sai nhưng thường yếu hơn về tốc độ giảm.

Trong khoa học máy tính, Chernoff giúp phân tích tải bảng băm, bậc đỉnh của đồ thị ngẫu nhiên, kích thước mẫu và khuếch đại độ tin cậy của thuật toán ngẫu nhiên. Khi áp dụng, hãy định nghĩa đúng biến chỉ báo, kiểm tra độc lập, tính kỳ vọng, chọn đúng đuôi và phân biệt cận xác suất với xác suất chính xác.
