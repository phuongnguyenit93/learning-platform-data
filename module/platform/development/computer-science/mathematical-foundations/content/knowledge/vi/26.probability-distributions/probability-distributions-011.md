# Phân phối beta, gamma và quan hệ với các mô hình xác suất

Phân phối **Beta** mô tả một đại lượng ngẫu nhiên nằm trong khoảng \((0,1)\), nên đặc biệt phù hợp để biểu diễn xác suất chưa biết, tỷ lệ thành công hoặc một tham số phần trăm. Phân phối **Gamma** mô tả đại lượng dương, thường được dùng cho tốc độ xảy ra sự kiện, cường độ, thời gian chờ và các đại lượng có miền giá trị từ 0 đến vô hạn.

Hai phân phối này liên hệ chặt chẽ với nhiều mô hình xác suất. Beta là phân phối tiên nghiệm liên hợp của xác suất thành công trong mô hình Bernoulli và nhị thức; Gamma là phân phối tiên nghiệm liên hợp của tốc độ trong mô hình Poisson. Khi kết hợp với dữ liệu, chúng cho phân phối hậu nghiệm có cùng dạng, giúp cập nhật suy luận bằng cách cộng số đếm hoặc lượng quan sát vào các tham số. Ngoài ra, tỷ số của hai biến Gamma độc lập tạo ra biến Beta, còn tổng của chúng vẫn có phân phối Gamma.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, các phân phối này cung cấp công cụ để mô hình hóa bất định, suy luận từ dữ liệu và phân tích các quá trình ngẫu nhiên. Bài học trình bày định nghĩa, hàm chuẩn hóa, kỳ vọng, phương sai, các trường hợp đặc biệt, quan hệ giữa Beta và Gamma, cùng ứng dụng trong mô hình Bernoulli, nhị thức, Poisson và thời gian chờ.

## 1. Phân phối Beta

Một biến ngẫu nhiên \(X\) có phân phối Beta với hai tham số hình dạng \(\alpha,\beta>0\), ký hiệu:

\[
X\sim\operatorname{Beta}(\alpha,\beta)
\]

nếu mật độ xác suất của nó là:

\[
\boxed{
f_X(x)=
\frac{x^{\alpha-1}(1-x)^{\beta-1}}
{B(\alpha,\beta)},\quad 0<x<1
}
\]

và bằng 0 ngoài khoảng \((0,1)\).

Hai tham số \(\alpha,\beta\) điều khiển hình dạng của mật độ:

- \(\alpha\) ảnh hưởng đến xu hướng khối xác suất gần 1.
- \(\beta\) ảnh hưởng đến xu hướng khối xác suất gần 0.
- Khi hai tham số bằng nhau, mật độ đối xứng quanh \(1/2\).
- Khi cả hai tham số lớn, phân phối thường tập trung hơn quanh giá trị trung tâm.

Phân phối Beta phù hợp với đại lượng bị chặn giữa 0 và 1, chẳng hạn xác suất một yêu cầu được xử lý thành công, tỷ lệ lỗi, tỷ lệ chuyển đổi hoặc phần dữ liệu thuộc một nhóm.

### 1.1. Hàm Beta

Hàm Beta được định nghĩa bằng tích phân:

\[
\boxed{
B(\alpha,\beta)=
\int_0^1x^{\alpha-1}(1-x)^{\beta-1}\,dx
}
\]

Với \(\alpha,\beta>0\), tích phân hội tụ và có giá trị dương. Hệ số \(1/B(\alpha,\beta)\) bảo đảm tổng diện tích dưới mật độ bằng 1:

\[
\int_0^1 f_X(x)\,dx=1
\]

Hàm Beta có liên hệ với hàm Gamma:

\[
\boxed{
B(\alpha,\beta)=
\frac{\Gamma(\alpha)\Gamma(\beta)}
{\Gamma(\alpha+\beta)}
}
\]

Nhờ công thức này, ta có thể tính hệ số chuẩn hóa của phân phối Beta từ hàm Gamma.

### 1.2. Kỳ vọng và phương sai

Nếu \(X\sim\operatorname{Beta}(\alpha,\beta)\), kỳ vọng là:

\[
\boxed{
\mathbb E[X]=\frac{\alpha}{\alpha+\beta}
}
\]

Phương sai là:

\[
\boxed{
\operatorname{Var}(X)=
\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}
}
\]

Tổng \(\alpha+\beta\) ảnh hưởng mạnh đến độ tập trung của phân phối. Khi giữ tỷ lệ \(\alpha/(\alpha+\beta)\) cố định và tăng cả hai tham số theo cùng tỷ lệ, kỳ vọng không đổi nhưng phương sai giảm.

Mômen bậc \(r\), với \(r\) là số nguyên không âm, có dạng:

\[
\mathbb E[X^r]
=
\frac{B(\alpha+r,\beta)}{B(\alpha,\beta)}
=
\frac{(\alpha)_r}{(\alpha+\beta)_r}
\]

Trong đó \((a)_r=a(a+1)\cdots(a+r-1)\) là ký hiệu giai thừa tăng, và \((a)_0=1\).

### 1.3. Hình dạng và các trường hợp đặc biệt

Một số trường hợp thường gặp:

| Phân phối | Đặc điểm |
|---|---|
| \(\operatorname{Beta}(1,1)\) | Phân phối đều trên \((0,1)\) |
| \(\operatorname{Beta}(2,2)\) | Đối xứng, tập trung quanh \(1/2\) |
| \(\operatorname{Beta}(5,2)\) | Khối xác suất nghiêng về các giá trị lớn |
| \(\operatorname{Beta}(2,5)\) | Khối xác suất nghiêng về các giá trị nhỏ |
| \(\operatorname{Beta}(1/2,1/2)\) | Mật độ tăng mạnh gần hai biên 0 và 1 |

Khi \(\alpha>1,\beta>1\), mật độ có mode bên trong khoảng:

\[
\boxed{
\operatorname{mode}(X)=
\frac{\alpha-1}{\alpha+\beta-2}
}
\]

Nếu một trong hai tham số nhỏ hơn hoặc bằng 1, mật độ có thể đạt cực đại ở biên hoặc có dạng chữ U; không nên áp dụng công thức mode bên trong một cách máy móc.

Ví dụ:

- \(\operatorname{Beta}(1,1)\) gán mật độ đồng đều cho mọi giá trị trong \((0,1)\).
- \(\operatorname{Beta}(8,2)\) tập trung nhiều hơn gần 1.
- \(\operatorname{Beta}(2,8)\) tập trung nhiều hơn gần 0.
- \(\operatorname{Beta}(1/2,1/2)\) có mật độ lớn gần 0 và 1, nhỏ hơn ở giữa.

## 2. Phân phối Beta trong mô hình Bernoulli và nhị thức

### 2.1. Mô hình Bernoulli

Một phép thử Bernoulli có hai kết quả:

- Thành công, ký hiệu 1, với xác suất \(p\).
- Thất bại, ký hiệu 0, với xác suất \(1-p\).

Biến ngẫu nhiên \(X\) có phân phối Bernoulli:

\[
\mathbb P(X=x\mid p)
=p^x(1-p)^{1-x},
\qquad x\in\{0,1\}
\]

Tham số \(p\) chưa biết nhưng phải nằm trong \([0,1]\). Trong suy luận Bayes, ta mô hình hóa \(p\) như một biến ngẫu nhiên và gán cho nó phân phối tiên nghiệm Beta:

\[
p\sim\operatorname{Beta}(\alpha,\beta)
\]

Điều này thể hiện bất định trước khi quan sát dữ liệu về xác suất thành công.

### 2.2. Cập nhật Beta sau các quan sát Bernoulli

Giả sử quan sát \(n\) phép thử độc lập có cùng xác suất thành công \(p\). Gọi:

- \(s\) là số lần thành công.
- \(f\) là số lần thất bại.
- \(n=s+f\).

Hàm hợp lý (likelihood) theo \(p\), bỏ qua hệ số không phụ thuộc \(p\), là:

\[
L(p)\propto p^s(1-p)^f
\]

Phân phối tiên nghiệm:

\[
\pi(p)\propto p^{\alpha-1}(1-p)^{\beta-1}
\]

Theo định lý Bayes, phân phối hậu nghiệm tỷ lệ với tích của likelihood và prior:

\[
\begin{aligned}
\pi(p\mid\text{data})
&\propto L(p)\pi(p)\\
&\propto p^s(1-p)^f
p^{\alpha-1}(1-p)^{\beta-1}\\
&\propto p^{\alpha+s-1}
(1-p)^{\beta+f-1}
\end{aligned}
\]

Đây chính là dạng mật độ Beta. Do đó:

\[
\boxed{
p\mid\text{data}
\sim
\operatorname{Beta}(\alpha+s,\beta+f)
}
\]

Beta là **prior liên hợp** (conjugate prior) của mô hình Bernoulli: dạng phân phối hậu nghiệm vẫn thuộc họ Beta như phân phối tiên nghiệm.

Cách cập nhật rất đơn giản:

- Cộng số lần thành công \(s\) vào tham số \(\alpha\).
- Cộng số lần thất bại \(f\) vào tham số \(\beta\).

### 2.3. Ví dụ cập nhật xác suất chuyển đổi

Một hệ thống ghi nhận một lượt truy cập có chuyển đổi hoặc không chuyển đổi. Gọi \(p\) là xác suất chuyển đổi chưa biết.

Ban đầu chọn:

\[
p\sim\operatorname{Beta}(2,3)
\]

Kỳ vọng tiên nghiệm:

\[
\mathbb E[p]=\frac2{2+3}=0.4
\]

Sau khi quan sát 20 lượt truy cập, có 7 lượt chuyển đổi và 13 lượt không chuyển đổi. Khi đó:

\[
s=7,\qquad f=13
\]

Phân phối hậu nghiệm:

\[
p\mid\text{data}
\sim\operatorname{Beta}(2+7,3+13)
\]

\[
\boxed{
p\mid\text{data}\sim\operatorname{Beta}(9,16)
}
\]

Kỳ vọng hậu nghiệm:

\[
\mathbb E[p\mid\text{data}]
=\frac9{9+16}
=0.36
\]

Dữ liệu làm thay đổi ước lượng xác suất chuyển đổi từ 0.4 xuống 0.36. Hậu nghiệm vẫn thể hiện độ bất định về \(p\), thay vì chỉ đưa ra một con số duy nhất.

### 2.4. Diễn giải tham số như số đếm giả

Kỳ vọng của prior Beta là:

\[
\frac{\alpha}{\alpha+\beta}
\]

Ta có thể hình dung \(\alpha,\beta\) như lượng thông tin ban đầu tương ứng với số đếm thành công và thất bại, theo cách diễn giải “số đếm giả”. Sau khi quan sát dữ liệu, các số đếm thực được cộng vào hai tham số.

Cách diễn giải này hữu ích để hiểu cơ chế làm trơn xác suất, nhưng không có nghĩa mọi prior Beta đều bắt buộc phải được tạo ra từ một tập dữ liệu thực có \(\alpha+\beta\) quan sát. Đây là cách diễn giải đại số của tham số prior.

## 3. Phân phối Beta-binomial

Giả sử \(p\) có phân phối Beta và, khi biết \(p\), số lần thành công \(K\) trong \(m\) phép thử có phân phối nhị thức:

\[
K\mid p\sim\operatorname{Binomial}(m,p)
\]

Nếu ta tích phân bỏ tham số chưa biết \(p\), phân phối biên của \(K\) là phân phối **Beta-binomial**.

Ta có:

\[
\begin{aligned}
\mathbb P(K=k)
&=\int_0^1
\mathbb P(K=k\mid p)\pi(p)\,dp\\
&=\int_0^1
\binom mkp^k(1-p)^{m-k}
\frac{p^{\alpha-1}(1-p)^{\beta-1}}
{B(\alpha,\beta)}\,dp
\end{aligned}
\]

Gom các lũy thừa của \(p\) và \(1-p\):

\[
\boxed{
\mathbb P(K=k)=
\binom mk
\frac{B(\alpha+k,\beta+m-k)}
{B(\alpha,\beta)}
}
\]

với \(k=0,1,\ldots,m\).

Đây là phân phối dự báo cho số lần thành công trong một nhóm phép thử mới khi xác suất thành công chung \(p\) còn bất định.

### 3.1. Kỳ vọng và phương sai Beta-binomial

Với \(K\) có phân phối Beta-binomial:

\[
\boxed{
\mathbb E[K]=m\frac{\alpha}{\alpha+\beta}
}
\]

Phương sai:

\[
\boxed{
\operatorname{Var}(K)=
\frac{m\alpha\beta(\alpha+\beta+m)}
{(\alpha+\beta)^2(\alpha+\beta+1)}
}
\]

Phương sai này lớn hơn hoặc bằng phương sai nhị thức với xác suất cố định bằng kỳ vọng của Beta, trừ các trường hợp suy biến hoặc giới hạn tham số. Nguyên nhân là sự bất định về \(p\) được tính vào phương sai dự báo.

### 3.2. Vì sao mô hình Beta-binomial hữu ích?

Nếu nhiều nhóm dữ liệu có xác suất thành công khác nhau, hoặc xác suất chung chưa biết và được chia sẻ giữa các phép thử, giả thiết nhị thức với \(p\) cố định có thể đánh giá thấp biến thiên giữa các nhóm.

Beta-binomial mô hình hóa hai lớp bất định:

1. Chọn xác suất thành công \(p\) từ phân phối Beta.
2. Với \(p\) đó, lấy số lần thành công theo phân phối nhị thức.

Mô hình này xuất hiện trong phân tích tỷ lệ chuyển đổi, dữ liệu đếm thành công/thất bại có biến thiên lớn và mô hình Bayes phân cấp.

## 4. Phân phối Gamma

Một biến ngẫu nhiên \(T\) có phân phối Gamma với tham số hình dạng \(k>0\) và tham số tốc độ \(\lambda>0\), ký hiệu:

\[
T\sim\operatorname{Gamma}(k,\lambda)
\]

theo quy ước **shape–rate**, nếu mật độ là:

\[
\boxed{
f_T(t)=
\frac{\lambda^k}{\Gamma(k)}
t^{k-1}e^{-\lambda t},
\quad t>0
}
\]

và bằng 0 khi \(t\le0\).

Phân phối Gamma phù hợp với đại lượng dương, không bị chặn trên. Các ví dụ gồm thời gian chờ, lượng mưa tích lũy trong mô hình đơn giản, cường độ sự kiện, tốc độ yêu cầu đến hoặc tham số tỷ lệ trong mô hình Poisson.

### 4.1. Hàm Gamma

Hàm Gamma được định nghĩa:

\[
\boxed{
\Gamma(k)=
\int_0^\infty t^{k-1}e^{-t}\,dt,
\qquad k>0
}
\]

Hàm Gamma mở rộng khái niệm giai thừa sang các số thực dương. Với số nguyên dương \(n\):

\[
\Gamma(n)=(n-1)!
\]

Một tính chất quan trọng:

\[
\boxed{\Gamma(k+1)=k\Gamma(k)}
\]

Với \(k=1\):

\[
\Gamma(1)=1
\]

Do đó phân phối Gamma với shape bằng 1 trở thành phân phối mũ.

### 4.2. Kỳ vọng, phương sai và mode

Nếu \(T\sim\operatorname{Gamma}(k,\lambda)\) theo quy ước shape–rate, thì:

\[
\boxed{
\mathbb E[T]=\frac{k}{\lambda}
}
\]

\[
\boxed{
\operatorname{Var}(T)=\frac{k}{\lambda^2}
}
\]

Nếu \(k>1\), mode là:

\[
\boxed{
\operatorname{mode}(T)=\frac{k-1}{\lambda}
}
\]

Nếu \(0<k\le1\), mật độ có thể tăng mạnh về phía 0 và mode nằm ở biên 0 theo nghĩa giới hạn của mật độ.

Mômen bậc \(r\), khi \(r>-k\), là:

\[
\mathbb E[T^r]
=
\frac{\Gamma(k+r)}
{\Gamma(k)\lambda^r}
\]

### 4.3. Quy ước shape–scale

Một số tài liệu dùng tham số hình dạng \(k\) và tham số tỷ lệ (scale) \(\theta>0\), thay vì rate \(\lambda\). Khi đó:

\[
\theta=\frac1\lambda
\]

và mật độ được viết:

\[
f_T(t)=
\frac{1}{\Gamma(k)\theta^k}
t^{k-1}e^{-t/\theta}
\]

Các công thức kỳ vọng và phương sai trở thành:

\[
\mathbb E[T]=k\theta,\qquad
\operatorname{Var}(T)=k\theta^2
\]

Hai cách viết mô tả cùng một họ phân phối. Khi đọc tài liệu hoặc dùng thư viện lập trình, cần kiểm tra tham số thứ hai là rate hay scale để tránh đảo nghịch đảo.

## 5. Các trường hợp đặc biệt của phân phối Gamma

### 5.1. Phân phối mũ

Khi \(k=1\):

\[
T\sim\operatorname{Gamma}(1,\lambda)
\]

có mật độ:

\[
\boxed{
f_T(t)=\lambda e^{-\lambda t},
\quad t>0
}
\]

Đây là phân phối mũ với rate \(\lambda\). Nó mô tả thời gian chờ đến sự kiện tiếp theo trong quá trình Poisson đồng nhất.

Kỳ vọng và phương sai:

\[
\mathbb E[T]=\frac1\lambda,\qquad
\operatorname{Var}(T)=\frac1{\lambda^2}
\]

Phân phối mũ có tính không nhớ (memoryless):

\[
\mathbb P(T>s+t\mid T>s)
=\mathbb P(T>t)
\]

Ý nghĩa: nếu thời gian chờ có phân phối mũ, việc đã chờ \(s\) đơn vị thời gian mà sự kiện chưa xảy ra không làm thay đổi phân phối của thời gian chờ còn lại.

### 5.2. Phân phối Erlang

Khi \(k\) là số nguyên dương, phân phối Gamma thường được gọi là Erlang trong bối cảnh thời gian chờ. Nó mô tả thời gian chờ cho đến sự kiện thứ \(k\) trong quá trình Poisson đồng nhất có rate \(\lambda\).

Ví dụ, thời gian chờ đến sự kiện thứ ba có phân phối:

\[
T_3\sim\operatorname{Gamma}(3,\lambda)
\]

với mật độ:

\[
f_{T_3}(t)=
\frac{\lambda^3t^2e^{-\lambda t}}{2},
\quad t>0
\]

### 5.3. Phân phối chi bình phương

Phân phối chi bình phương với \(\nu\) bậc tự do là trường hợp đặc biệt của Gamma:

\[
\boxed{
\chi^2_\nu
\sim
\operatorname{Gamma}\left(\frac\nu2,\frac12\right)
}
\]

theo quy ước shape–rate.

Khi đó:

\[
\mathbb E[\chi^2_\nu]=\nu,\qquad
\operatorname{Var}(\chi^2_\nu)=2\nu
\]

Phân phối chi bình phương xuất hiện trong suy luận thống kê, kiểm định độ phù hợp và phân phối của tổng bình phương các biến chuẩn tắc độc lập.

## 6. Tổng các biến Gamma độc lập

Một tính chất hữu ích là tổng các biến Gamma độc lập có cùng tham số rate vẫn là biến Gamma.

Giả sử:

\[
X\sim\operatorname{Gamma}(\alpha,\lambda)
\]

\[
Y\sim\operatorname{Gamma}(\beta,\lambda)
\]

và \(X,Y\) độc lập. Khi đó:

\[
\boxed{
X+Y\sim\operatorname{Gamma}(\alpha+\beta,\lambda)
}
\]

Rate \(\lambda\) được giữ nguyên, còn shape được cộng lại.

Tổng quát, nếu \(X_1,\ldots,X_n\) độc lập và:

\[
X_i\sim\operatorname{Gamma}(k_i,\lambda)
\]

với cùng rate \(\lambda\), thì:

\[
\boxed{
\sum_{i=1}^nX_i
\sim
\operatorname{Gamma}
\left(\sum_{i=1}^nk_i,\lambda\right)
}
\]

Điều kiện cùng rate là quan trọng. Nếu các biến có rate khác nhau, tổng nói chung không còn có phân phối Gamma đơn giản.

Tính chất này có thể chứng minh bằng hàm sinh mômen hoặc phép tích chập. Hàm sinh mômen của Gamma là:

\[
M_X(t)=\left(\frac{\lambda}{\lambda-t}\right)^k,
\qquad t<\lambda
\]

Vì \(X,Y\) độc lập:

\[
M_{X+Y}(t)=M_X(t)M_Y(t)
=\left(\frac{\lambda}{\lambda-t}\right)^{\alpha+\beta}
\]

Đây chính là hàm sinh mômen của \(\operatorname{Gamma}(\alpha+\beta,\lambda)\).

## 7. Phân phối Gamma trong mô hình Poisson

### 7.1. Mô hình Poisson

Giả sử số sự kiện \(N\) xuất hiện trong khoảng thời gian hoặc vùng quan sát có độ dài \(T\) tuân theo phân phối Poisson với tốc độ \(\lambda>0\):

\[
N\mid\lambda\sim\operatorname{Poisson}(\lambda T)
\]

Hàm khối xác suất:

\[
\boxed{
\mathbb P(N=n\mid\lambda)
=
\frac{(\lambda T)^n e^{-\lambda T}}{n!}
}
\]

Ở đây \(\lambda\) là số sự kiện kỳ vọng trên một đơn vị thời gian hoặc đơn vị phơi nhiễm. Đại lượng \(\lambda T\) là số sự kiện kỳ vọng trong toàn khoảng quan sát.

Nếu \(\lambda\) chưa biết, ta có thể gán prior Gamma:

\[
\lambda\sim\operatorname{Gamma}(\alpha,\beta)
\]

với \(\beta\) là rate, không phải scale.

### 7.2. Cập nhật Gamma sau dữ liệu Poisson

Mật độ prior:

\[
\pi(\lambda)
=
\frac{\beta^\alpha}{\Gamma(\alpha)}
\lambda^{\alpha-1}e^{-\beta\lambda}
\]

Likelihood khi quan sát \(n\) sự kiện trong thời gian \(T\), bỏ qua các hằng số không phụ thuộc \(\lambda\):

\[
L(\lambda)\propto
\lambda^n e^{-T\lambda}
\]

Theo Bayes:

\[
\begin{aligned}
\pi(\lambda\mid n)
&\propto L(\lambda)\pi(\lambda)\\
&\propto
\lambda^n e^{-T\lambda}
\lambda^{\alpha-1}e^{-\beta\lambda}\\
&\propto
\lambda^{\alpha+n-1}
e^{-(\beta+T)\lambda}
\end{aligned}
\]

Đây là dạng mật độ Gamma. Vì vậy:

\[
\boxed{
\lambda\mid N=n
\sim
\operatorname{Gamma}(\alpha+n,\beta+T)
}
\]

Gamma là prior liên hợp của rate trong mô hình Poisson.

Cách cập nhật:

- Cộng số sự kiện quan sát \(n\) vào shape.
- Cộng thời gian hoặc lượng phơi nhiễm \(T\) vào rate.

Nếu có nhiều khoảng quan sát độc lập với tổng số sự kiện \(n_{\mathrm{tot}}\) và tổng thời gian \(T_{\mathrm{tot}}\), posterior có dạng:

\[
\lambda\mid\text{data}
\sim
\operatorname{Gamma}
(\alpha+n_{\mathrm{tot}},\beta+T_{\mathrm{tot}})
\]

### 7.3. Ví dụ ước lượng tốc độ sự kiện

Giả sử tốc độ yêu cầu đến một dịch vụ là \(\lambda\) yêu cầu mỗi giờ. Ta chọn prior:

\[
\lambda\sim\operatorname{Gamma}(2,1)
\]

với shape 2 và rate 1. Kỳ vọng tiên nghiệm:

\[
\mathbb E[\lambda]=\frac21=2
\]

Sau 4 giờ, hệ thống ghi nhận 8 yêu cầu. Khi đó:

\[
n=8,\qquad T=4
\]

Posterior:

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(2+8,1+4)
\]

\[
\boxed{
\lambda\mid\text{data}
\sim\operatorname{Gamma}(10,5)
}
\]

Kỳ vọng hậu nghiệm:

\[
\mathbb E[\lambda\mid\text{data}]
=\frac{10}{5}=2
\]

Dữ liệu trong ví dụ có tốc độ thực nghiệm \(8/4=2\) yêu cầu mỗi giờ, trùng với kỳ vọng prior nên kỳ vọng posterior không đổi. Tuy vậy, phân phối posterior hẹp hơn, thể hiện mức bất định giảm sau khi có quan sát.

## 8. Dự báo số sự kiện: phân phối Poisson–Gamma

Khi rate \(\lambda\) chưa biết và có posterior Gamma, số sự kiện trong một khoảng tương lai có phân phối dự báo thu được bằng cách tích phân theo \(\lambda\).

Giả sử posterior hiện tại:

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(a,b)
\]

theo shape–rate. Với khoảng quan sát tương lai có độ dài \(t\):

\[
K\mid\lambda\sim\operatorname{Poisson}(\lambda t)
\]

Phân phối dự báo:

\[
\begin{aligned}
\mathbb P(K=k\mid\text{data})
&=\int_0^\infty
\mathbb P(K=k\mid\lambda)
f(\lambda\mid\text{data})\,d\lambda\\
&=\int_0^\infty
\frac{(\lambda t)^k e^{-\lambda t}}{k!}
\frac{b^a}{\Gamma(a)}
\lambda^{a-1}e^{-b\lambda}\,d\lambda
\end{aligned}
\]

Gom các thành phần theo \(\lambda\) và dùng định nghĩa hàm Gamma:

\[
\boxed{
\mathbb P(K=k\mid\text{data})
=
\frac{\Gamma(a+k)}{\Gamma(a)k!}
\left(\frac{b}{b+t}\right)^a
\left(\frac{t}{b+t}\right)^k
}
\]

Đây là một dạng phân phối nhị thức âm (negative binomial), với quy ước tham số được thể hiện trực tiếp trong công thức.

Phân phối dự báo này tính đến bất định về tốc độ \(\lambda\). Nếu thay \(\lambda\) bằng một ước lượng điểm rồi dùng Poisson, ta bỏ qua biến thiên do chưa biết tốc độ và có thể đánh giá thấp độ phân tán của số sự kiện tương lai.

## 9. Quan hệ giữa Beta và Gamma

Beta và Gamma không chỉ có liên hệ qua hàm chuẩn hóa. Ta còn có thể xây dựng một biến Beta từ hai biến Gamma độc lập.

Giả sử:

\[
U\sim\operatorname{Gamma}(\alpha,1),\qquad
V\sim\operatorname{Gamma}(\beta,1)
\]

độc lập, theo quy ước shape–rate. Đặt:

\[
X=\frac{U}{U+V},\qquad S=U+V
\]

Khi đó:

\[
\boxed{
X\sim\operatorname{Beta}(\alpha,\beta)
}
\]

và:

\[
\boxed{
S\sim\operatorname{Gamma}(\alpha+\beta,1)
}
\]

Hơn nữa, \(X\) và \(S\) độc lập.

### 9.1. Ý tưởng biến đổi

Ta có phép biến đổi ngược:

\[
U=SX,\qquad V=S(1-X)
\]

với \(s>0\), \(0<x<1\). Định thức Jacobian có trị tuyệt đối bằng \(s\).

Mật độ chung của \(U,V\) là:

\[
f_{U,V}(u,v)
=
\frac{u^{\alpha-1}v^{\beta-1}e^{-(u+v)}}
{\Gamma(\alpha)\Gamma(\beta)}
\]

Thay \(u=sx\), \(v=s(1-x)\) và nhân Jacobian:

\[
\begin{aligned}
f_{X,S}(x,s)
={}&
\frac{(sx)^{\alpha-1}
(s(1-x))^{\beta-1}e^{-s}}
{\Gamma(\alpha)\Gamma(\beta)}s\\
={}&
\frac{x^{\alpha-1}(1-x)^{\beta-1}}
{B(\alpha,\beta)}
\cdot
\frac{s^{\alpha+\beta-1}e^{-s}}
{\Gamma(\alpha+\beta)}
\end{aligned}
\]

Mật độ phân tích thành tích của một mật độ Beta theo \(x\) và một mật độ Gamma theo \(s\). Vì vậy \(X,S\) độc lập và có các phân phối đã nêu.

### 9.2. Ý nghĩa

Có thể hiểu:

- \(U,V\) là hai lượng dương độc lập.
- \(S=U+V\) là tổng lượng.
- \(X=U/(U+V)\) là tỷ phần của \(U\) trong tổng.

Tỷ phần nằm trong \((0,1)\), nên có phân phối Beta. Tổng vẫn có phân phối Gamma.

Cấu trúc này xuất hiện trong mô hình hóa tỷ lệ, phân tích thành phần, mô phỏng phân phối và suy luận Bayes.

## 10. Phân phối Dirichlet: mở rộng nhiều chiều của Beta

Beta mô tả tỷ lệ giữa hai thành phần. Nếu có \(K\) thành phần không âm có tổng bằng 1, ta dùng phân phối Dirichlet.

Vector:

\[
(P_1,\ldots,P_K)
\]

có phân phối Dirichlet với các tham số \(\alpha_1,\ldots,\alpha_K>0\) nếu mật độ trên simplex là:

\[
\boxed{
f(p_1,\ldots,p_K)
=
\frac{\Gamma(\alpha_0)}
{\prod_{i=1}^{K}\Gamma(\alpha_i)}
\prod_{i=1}^{K}p_i^{\alpha_i-1}
}
\]

với:

\[
p_i>0,\qquad
\sum_{i=1}^{K}p_i=1,\qquad
\alpha_0=\sum_{i=1}^{K}\alpha_i
\]

Kỳ vọng mỗi thành phần:

\[
\mathbb E[P_i]=\frac{\alpha_i}{\alpha_0}
\]

Dirichlet là prior liên hợp của xác suất phân loại trong mô hình categorical và multinomial. Khi quan sát số lần thuộc từng nhóm \(n_1,\ldots,n_K\), posterior là:

\[
(P_1,\ldots,P_K)\mid\text{data}
\sim
\operatorname{Dirichlet}
(\alpha_1+n_1,\ldots,\alpha_K+n_K)
\]

Với \(K=2\), nếu đặt \(P_2=1-P_1\), phân phối Dirichlet trở thành phân phối Beta:

\[
P_1\sim\operatorname{Beta}(\alpha_1,\alpha_2)
\]

Do đó Beta là trường hợp hai thành phần của Dirichlet.

Ngoài ra, nếu \(G_i\) độc lập và:

\[
G_i\sim\operatorname{Gamma}(\alpha_i,1)
\]

thì chuẩn hóa:

\[
P_i=\frac{G_i}{\sum_{j=1}^{K}G_j}
\]

tạo ra vector có phân phối Dirichlet. Đây là cách mô phỏng Dirichlet từ các biến Gamma độc lập.

## 11. So sánh Beta và Gamma trong mô hình xác suất

| Đặc điểm | Beta | Gamma |
|---|---|---|
| Miền giá trị | \(0<x<1\) | \(t>0\) |
| Tham số | Hai shape \(\alpha,\beta\) | Shape \(k\), rate \(\lambda\) hoặc scale \(\theta\) |
| Hàm chuẩn hóa | Hàm Beta \(B(\alpha,\beta)\) | Hàm Gamma \(\Gamma(k)\) |
| Kỳ vọng | \(\alpha/(\alpha+\beta)\) | \(k/\lambda\) theo shape–rate |
| Phương sai | \(\alpha\beta/[(\alpha+\beta)^2(\alpha+\beta+1)]\) | \(k/\lambda^2\) theo shape–rate |
| Mô hình liên hợp tiêu biểu | Bernoulli, nhị thức | Poisson với rate chưa biết |
| Đại lượng thường mô tả | Xác suất, tỷ lệ, phần trăm | Tốc độ, cường độ, thời gian chờ, lượng dương |
| Mở rộng liên quan | Dirichlet | Tổng các biến Gamma |

Một cách chọn mô hình ban đầu:

- Nếu tham số cần mô hình hóa là xác suất hoặc tỷ lệ bị giới hạn trong \([0,1]\), Beta thường là lựa chọn tự nhiên.
- Nếu tham số hoặc đại lượng cần mô hình hóa là số dương không có giới hạn trên, Gamma có thể phù hợp.
- Nếu có nhiều xác suất thành phần có tổng bằng 1, Dirichlet là mở rộng nhiều chiều của Beta.
- Nếu cần mô tả số sự kiện trong một khoảng, Poisson là mô hình cho số đếm; Gamma có thể mô hình hóa rate chưa biết của Poisson.

Việc chọn phân phối vẫn cần dựa vào cơ chế sinh dữ liệu, miền giá trị và giả định của bài toán. Không nên chọn Beta hoặc Gamma chỉ vì chúng có dạng toán học thuận tiện.

## 12. Ứng dụng trong khoa học máy tính và phân tích dữ liệu

### 12.1. Ước lượng tỷ lệ chuyển đổi

Trong một hệ thống web, mỗi lượt truy cập có thể được xem là một phép thử Bernoulli:

- Thành công nếu người dùng thực hiện hành động mong muốn.
- Thất bại nếu hành động không xảy ra.

Phân phối Beta mô tả bất định về tỷ lệ chuyển đổi \(p\). Sau mỗi đợt quan sát, ta cộng số thành công và thất bại vào các tham số hậu nghiệm. Cách làm này giúp so sánh các phiên bản giao diện hoặc chiến lược phân phối nội dung, đồng thời thể hiện độ bất định của ước lượng.

### 12.2. Ước lượng tỷ lệ lỗi

Nếu một dịch vụ xử lý yêu cầu và mỗi yêu cầu có thể thành công hoặc thất bại, ta có thể mô hình hóa xác suất lỗi bằng Beta. Khi có thêm yêu cầu, posterior được cập nhật bằng số lỗi và số lần xử lý thành công.

Cần phân biệt xác suất lỗi của một yêu cầu với số lỗi trong một khoảng thời gian. Đại lượng thứ nhất nằm trong \([0,1]\) và có thể mô hình hóa bằng Beta; đại lượng thứ hai là số đếm và có thể dùng Poisson hoặc các mô hình đếm khác.

### 12.3. Mô hình hóa lưu lượng yêu cầu

Nếu số yêu cầu đến trong các khoảng thời gian có độ dài \(T\) được mô hình hóa bằng Poisson, tham số \(\lambda\) biểu diễn tốc độ yêu cầu. Gamma prior cho \(\lambda\) cho phép cập nhật tốc độ sau khi quan sát số lượng yêu cầu và thời gian ghi nhận.

Phân phối dự báo Poisson–Gamma giúp ước lượng số yêu cầu tương lai mà vẫn tính đến bất định của tốc độ, hữu ích khi lập kế hoạch tài nguyên hoặc phân tích tải hệ thống.

### 12.4. Mô phỏng Monte Carlo

Beta và Gamma đều có thể được lấy mẫu bằng các thuật toán sinh biến ngẫu nhiên. Chúng thường được dùng trong mô phỏng Monte Carlo:

- Sinh xác suất hoặc tỷ lệ ngẫu nhiên bằng Beta.
- Sinh tốc độ hoặc thời gian chờ bằng Gamma.
- Kết hợp các tham số được lấy mẫu với mô hình Bernoulli, nhị thức hoặc Poisson.
- Lặp lại mô phỏng để ước lượng phân phối của kết quả, xác suất rủi ro hoặc khoảng dự báo.

Trong mô phỏng, cần dùng đúng quy ước tham số của thư viện: Gamma có thể nhận shape–scale hoặc shape–rate, và hai tham số này là nghịch đảo của nhau.

## 13. Quy trình xây dựng mô hình với Beta và Gamma

Khi mô hình hóa dữ liệu, có thể thực hiện theo trình tự:

1. **Xác định đại lượng:** đó là xác suất, tỷ lệ, tốc độ, thời gian chờ hay số đếm?
2. **Xác định miền giá trị:** đại lượng có nằm trong \((0,1)\), dương hay là số nguyên không âm?
3. **Chọn mô hình dữ liệu:** Bernoulli/nhị thức cho kết quả thành công-thất bại; Poisson cho số sự kiện trong một khoảng.
4. **Chọn prior phù hợp:** Beta cho xác suất thành công; Gamma cho rate Poisson.
5. **Viết likelihood:** thể hiện xác suất dữ liệu theo tham số chưa biết.
6. **Nhân prior với likelihood:** dùng định lý Bayes để tìm dạng posterior.
7. **Chuẩn hóa:** nhận diện hàm Beta hoặc Gamma để xác định hằng số chuẩn hóa.
8. **Tính đại lượng cần báo cáo:** kỳ vọng, phương sai, mode, khoảng tin cậy Bayes hoặc phân phối dự báo.
9. **Kiểm tra giả định:** xem các phép thử có cùng xác suất không, dữ liệu có độc lập có điều kiện không, tốc độ có ổn định theo thời gian không.
10. **Diễn giải kết quả:** phân biệt ước lượng điểm với phân phối thể hiện bất định.

## 14. Những lỗi thường gặp

1. **Nhầm miền của Beta và Gamma:** Beta mô tả giá trị trong \((0,1)\); Gamma mô tả giá trị dương.
2. **Nhầm shape với rate hoặc scale:** trong Gamma, rate \(\lambda\) và scale \(\theta\) thỏa \(\theta=1/\lambda\).
3. **Dùng sai hệ số chuẩn hóa:** Beta cần \(B(\alpha,\beta)\), Gamma cần \(\Gamma(k)\).
4. **Quên điều kiện tham số:** các tham số hình dạng của Beta và Gamma phải dương.
5. **Dùng prior liên hợp mà không kiểm tra likelihood:** Beta liên hợp tự nhiên với Bernoulli/nhị thức; Gamma liên hợp tự nhiên với rate của Poisson theo mô hình phơi nhiễm đã nêu.
6. **Nhầm prior với dữ liệu:** tham số prior thể hiện thông tin trước quan sát, không nhất thiết là số đếm thực.
7. **Cho rằng posterior là một giá trị duy nhất:** posterior là phân phối xác suất, không chỉ là kỳ vọng hậu nghiệm.
8. **Bỏ qua bất định của tham số khi dự báo:** thay rate chưa biết bằng một giá trị điểm có thể làm phân phối dự báo quá hẹp.
9. **Cho rằng tổng Gamma luôn là Gamma:** tính chất cộng shape yêu cầu các biến độc lập có cùng rate.
10. **Nhầm Beta-binomial với nhị thức:** Beta-binomial tích phân bỏ xác suất \(p\) chưa biết theo prior Beta, nên tính đến bất định về \(p\).
11. **Nhầm Gamma với phân phối mũ:** phân phối mũ chỉ là trường hợp shape bằng 1 của Gamma.
12. **Chọn phân phối chỉ vì tiện tính:** cần xem xét cơ chế sinh dữ liệu và kiểm tra độ phù hợp của giả định.

## 15. Bài tập tự kiểm tra

**Bài 1.** Nếu \(X\sim\operatorname{Beta}(3,2)\), kỳ vọng của \(X\) bằng bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=\frac3{3+2}=\frac35
\]

**Bài 2.** Prior \(p\sim\operatorname{Beta}(2,4)\). Quan sát 6 lần thành công và 9 lần thất bại. Posterior là gì?

**Đáp án:**

\[
p\mid\text{data}
\sim\operatorname{Beta}(2+6,4+9)
=\operatorname{Beta}(8,13)
\]

**Bài 3.** Nếu \(T\sim\operatorname{Gamma}(4,2)\) theo shape–rate, kỳ vọng và phương sai là gì?

**Đáp án:**

\[
\mathbb E[T]=\frac42=2,\qquad
\operatorname{Var}(T)=\frac4{2^2}=1
\]

**Bài 4.** Một quá trình Poisson có prior rate \(\lambda\sim\operatorname{Gamma}(3,2)\). Quan sát 5 sự kiện trong 4 giờ. Posterior của \(\lambda\) là gì?

**Đáp án:**

\[
\lambda\mid\text{data}
\sim\operatorname{Gamma}(3+5,2+4)
=\operatorname{Gamma}(8,6)
\]

theo quy ước shape–rate.

**Bài 5.** Nếu \(U,V\) độc lập, \(U\sim\operatorname{Gamma}(\alpha,1)\) và \(V\sim\operatorname{Gamma}(\beta,1)\), phân phối của \(U/(U+V)\) là gì?

**Đáp án:**

\[
\frac{U}{U+V}\sim\operatorname{Beta}(\alpha,\beta)
\]

**Bài 6.** Tổng hai biến Gamma độc lập có còn là Gamma không?

**Đáp án:** Có nếu chúng có cùng rate. Nếu \(X\sim\operatorname{Gamma}(\alpha,\lambda)\), \(Y\sim\operatorname{Gamma}(\beta,\lambda)\) và độc lập, thì:

\[
X+Y\sim\operatorname{Gamma}(\alpha+\beta,\lambda)
\]

**Bài 7.** Phân phối nào là prior liên hợp cho xác suất thành công Bernoulli và rate Poisson?

**Đáp án:** Beta là prior liên hợp cho xác suất thành công Bernoulli; Gamma là prior liên hợp cho rate Poisson.

## Kết luận

Phân phối Beta mô tả các đại lượng bị giới hạn trong \((0,1)\), đặc biệt là xác suất và tỷ lệ. Phân phối Gamma mô tả các đại lượng dương như tốc độ sự kiện và thời gian chờ. Hai phân phối được chuẩn hóa bởi hàm Beta và hàm Gamma, có các công thức kỳ vọng, phương sai và trường hợp đặc biệt hữu ích.

Trong suy luận Bayes, Beta là prior liên hợp của xác suất thành công trong mô hình Bernoulli/nhị thức, còn Gamma là prior liên hợp của rate trong mô hình Poisson. Tích phân bỏ tham số chưa biết dẫn đến các phân phối dự báo như Beta-binomial và Poisson–Gamma (nhị thức âm). Quan hệ tỷ số và tổng của các biến Gamma giải thích vì sao Beta xuất hiện tự nhiên trong mô hình tỷ lệ, đồng thời Dirichlet mở rộng ý tưởng này cho nhiều thành phần.

Khi áp dụng, cần xác định đúng miền giá trị, likelihood và quy ước tham số. Đặc biệt, phải phân biệt rate với scale trong Gamma, prior với dữ liệu quan sát, và ước lượng điểm với phân phối hậu nghiệm thể hiện bất định.
