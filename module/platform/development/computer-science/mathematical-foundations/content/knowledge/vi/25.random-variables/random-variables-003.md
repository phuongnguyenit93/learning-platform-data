# Biến ngẫu nhiên liên tục và hàm mật độ

Trong một hệ thống máy tính, thời gian phản hồi, độ trễ mạng, dung lượng dữ liệu đo được hoặc sai số cảm biến thường nhận giá trị trên một khoảng liên tục. Ta không thể mô tả đầy đủ các đại lượng này chỉ bằng cách liệt kê từng giá trị có thể xảy ra. Thay vào đó, ta dùng **biến ngẫu nhiên liên tục** và **hàm mật độ xác suất** để mô tả xác suất trên các khoảng giá trị.

Hàm mật độ không cho biết xác suất tại một điểm bằng chính giá trị của nó. Xác suất được tính bằng diện tích dưới đường mật độ trên một khoảng. Cách nhìn này dẫn đến hàm phân phối tích lũy, xác suất khoảng, kỳ vọng, phương sai và các phép biến đổi biến ngẫu nhiên.

Bài học xây dựng các khái niệm đó từ định nghĩa, giải các ví dụ có tính toán và chỉ ra cách dùng mật độ trong mô hình hóa dữ liệu, thời gian và sai số.

## 1. Biến ngẫu nhiên là gì?

Một **biến ngẫu nhiên** \(X\) là một hàm gán cho mỗi kết quả của một thí nghiệm ngẫu nhiên một giá trị thực:

\[
X:\Omega\to\mathbb{R}
\]

Trong đó \(\Omega\) là không gian mẫu. Biến ngẫu nhiên biến kết quả của thí nghiệm thành một đại lượng số để ta có thể tính xác suất và các đặc trưng thống kê.

Ví dụ:

- Tung một đồng xu nhiều lần, \(X\) có thể là số lần xuất hiện mặt ngửa.
- Gửi một gói tin, \(X\) có thể là thời gian truyền tính bằng mili giây.
- Đo nhiệt độ, \(X\) có thể là giá trị cảm biến ghi nhận.
- Chạy một thuật toán trên đầu vào ngẫu nhiên, \(X\) có thể là thời gian chạy hoặc số phép toán.

Một biến ngẫu nhiên có thể là rời rạc hoặc liên tục. Biến rời rạc nhận một tập giá trị hữu hạn hoặc đếm được; biến liên tục có thể nhận giá trị trên một khoảng thực.

## 2. Biến ngẫu nhiên liên tục

Trong bài học này, ta tập trung vào biến ngẫu nhiên liên tục **có hàm mật độ**. Một biến ngẫu nhiên \(X\) là liên tục theo nghĩa có mật độ nếu tồn tại hàm \(f_X(x)\) sao cho với mọi tập giá trị phù hợp \(S\):

\[
P(X\in S)=\int_S f_X(x)\,dx
\]

Hàm \(f_X\) được gọi là **hàm mật độ xác suất** (probability density function, PDF).

Trong nhiều giáo trình nhập môn, thuật ngữ “biến ngẫu nhiên liên tục” thường được dùng theo nghĩa có mật độ này. Về mặt lý thuyết độ đo, có những phân phối có hàm phân phối liên tục nhưng không có mật độ; chúng nằm ngoài phạm vi các phép tính mật độ cơ bản của bài học.

### Đặc điểm của giá trị liên tục

Một biến ngẫu nhiên liên tục có thể nhận vô số giá trị trong một khoảng. Chẳng hạn, thời gian phản hồi có thể là \(10.1\), \(10.12\), \(10.123\) mili giây hoặc các giá trị thực khác.

Ta thường không hỏi xác suất biến ngẫu nhiên bằng chính xác một số thực cụ thể, mà hỏi xác suất nó nằm trong một khoảng:

\[
P(a\le X\le b)
\]

Đây là điểm khác biệt quan trọng so với biến ngẫu nhiên rời rạc, nơi xác suất tại từng giá trị có thể dương.

## 3. Hàm mật độ xác suất (PDF)

Hàm mật độ \(f_X(x)\) mô tả mức độ tập trung xác suất quanh các giá trị của \(X\). Để là một hàm mật độ hợp lệ, \(f_X\) phải thỏa:

### Không âm

\[
f_X(x)\ge0
\]

Mật độ không thể âm.

### Tổng diện tích bằng 1

\[
\boxed{\int_{-\infty}^{+\infty}f_X(x)\,dx=1}
\]

Toàn bộ xác suất của biến ngẫu nhiên bằng 1, nên diện tích dưới đồ thị mật độ trên toàn trục số phải bằng 1.

### Xác suất trên một khoảng

Với \(a\le b\):

\[
\boxed{P(a\le X\le b)=\int_a^b f_X(x)\,dx}
\]

Nếu \(f_X\) liên tục, đây là diện tích hình phẳng nằm dưới đường \(y=f_X(x)\), phía trên trục hoành và giữa \(a,b\). Công thức vẫn đúng với mật độ khả tích tổng quát, kể cả khi hàm có điểm gián đoạn.

### Mật độ không phải xác suất tại một điểm

Với biến ngẫu nhiên có mật độ:

\[
\boxed{P(X=a)=0}
\]

với mọi số thực \(a\). Vì một điểm đơn lẻ có độ dài bằng 0, tích phân của mật độ trên tập chỉ gồm điểm đó bằng 0.

Do đó:

\[
P(a<X<b)=P(a\le X\le b)
\]

Các xác suất khác nhau ở việc có lấy hai đầu mút hay không đều bằng nhau đối với biến ngẫu nhiên có mật độ.

### Mật độ có thể lớn hơn 1

Giá trị \(f_X(x)\) không phải xác suất, nên không bắt buộc nằm trong đoạn \([0,1]\). Ví dụ, phân phối đều trên đoạn rất ngắn có mật độ lớn hơn 1. Điều kiện cần là mật độ không âm và tích phân trên toàn miền bằng 1.

## 4. Hàm phân phối tích lũy (CDF)

Hàm phân phối tích lũy của biến ngẫu nhiên \(X\) được định nghĩa:

\[
\boxed{F_X(x)=P(X\le x)}
\]

CDF cho biết xác suất biến ngẫu nhiên nhận giá trị không vượt quá \(x\).

Nếu \(X\) có mật độ \(f_X\), thì:

\[
\boxed{F_X(x)=\int_{-\infty}^{x}f_X(t)\,dt}
\]

Ngược lại, nếu \(F_X\) khả vi tại \(x\), mật độ tại điểm đó được xác định bởi:

\[
f_X(x)=F_X'(x)
\]

Đối với mật độ tổng quát, đẳng thức đạo hàm đúng gần như khắp nơi; thay đổi giá trị của mật độ tại một số điểm riêng lẻ không làm thay đổi phân phối.

### Các tính chất của CDF

Với mọi biến ngẫu nhiên:

1. \(F_X(x)\) không giảm khi \(x\) tăng.
2. \(0\le F_X(x)\le1\).
3. \(\lim_{x\to-\infty}F_X(x)=0\).
4. \(\lim_{x\to+\infty}F_X(x)=1\).
5. \(F_X\) liên tục phải.

Với biến ngẫu nhiên có mật độ, CDF liên tục trên toàn trục số.

### Tính xác suất khoảng bằng CDF

Với \(a<b\):

\[
P(a<X\le b)=F_X(b)-F_X(a)
\]

Vì biến ngẫu nhiên có mật độ nên xác suất tại hai đầu mút bằng 0, do đó:

\[
P(a\le X\le b)
=F_X(b)-F_X(a)
\]

Đây là cách tính thuận tiện khi đã biết CDF.

## 5. Ví dụ: xác định hằng số của một mật độ

Cho hàm:

\[
f_X(x)=
\begin{cases}
cx,&0<x<2\\
0,&\text{ngoài khoảng đó}
\end{cases}
\]

Tìm \(c\) để \(f_X\) là mật độ hợp lệ.

Điều kiện tích phân bằng 1:

\[
\int_{-\infty}^{+\infty}f_X(x)\,dx=1
\]

Vì mật độ chỉ khác 0 trên \((0,2)\):

\[
\int_0^2cx\,dx=1
\]

Tính tích phân:

\[
c\left[\frac{x^2}{2}\right]_0^2=1
\]

\[
2c=1\Rightarrow\boxed{c=\frac12}
\]

Vậy mật độ là:

\[
f_X(x)=
\begin{cases}
\frac{x}{2},&0<x<2\\
0,&\text{ngoài khoảng đó}
\end{cases}
\]

Ta có thể kiểm tra mật độ không âm và diện tích toàn phần bằng 1.

### Tính xác suất trên một khoảng

Tính \(P(0.5<X<1.5)\):

\[
\begin{aligned}
P(0.5<X<1.5)
&=\int_{0.5}^{1.5}\frac{x}{2}\,dx\\
&=\left[\frac{x^2}{4}\right]_{0.5}^{1.5}\\
&=\frac{2.25-0.25}{4}\\
&=\boxed{0.5}
\end{aligned}
\]

Vậy xác suất \(X\) nằm giữa 0.5 và 1.5 bằng 50%.

### Tìm CDF

Với \(x\le0\), mật độ chưa tích lũy xác suất:

\[
F_X(x)=0
\]

Với \(0<x<2\):

\[
F_X(x)=\int_0^x\frac{t}{2}\,dt
=\frac{x^2}{4}
\]

Với \(x\ge2\), toàn bộ xác suất đã được tích lũy:

\[
F_X(x)=1
\]

Do đó:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x\le0\\
\frac{x^2}{4},&0<x<2\\
1,&x\ge2
\end{cases}}
\]

Kiểm tra tại \(x=2\): giới hạn từ bên trái bằng \(2^2/4=1\), trùng với giá trị phía bên phải. CDF liên tục.

## 6. Phân phối đều liên tục

Biến ngẫu nhiên \(X\) có phân phối đều trên đoạn \([a,b]\), với \(a<b\), nếu mật độ không đổi trên đoạn đó:

\[
\boxed{
f_X(x)=
\begin{cases}
\frac1{b-a},&a\le x\le b\\
0,&\text{ngoài đoạn}
\end{cases}}
\]

Ký hiệu:

\[
X\sim U(a,b)
\]

Mật độ có chiều cao \(1/(b-a)\), nên diện tích hình chữ nhật bằng:

\[
(b-a)\frac1{b-a}=1
\]

### CDF của phân phối đều

\[
F_X(x)=
\begin{cases}
0,&x<a\\
\frac{x-a}{b-a},&a\le x\le b\\
1,&x>b
\end{cases}
\]

### Xác suất trên một khoảng con

Với \(a\le c\le d\le b\):

\[
P(c\le X\le d)=\frac{d-c}{b-a}
\]

Xác suất tỷ lệ với độ dài khoảng.

Ví dụ, nếu thời điểm hoàn tất một thao tác được mô hình hóa đều từ 2 đến 8 giây, thì:

\[
P(3\le X\le5)=\frac{5-3}{8-2}=\frac13
\]

### Kỳ vọng và phương sai

Với \(X\sim U(a,b)\):

\[
\boxed{E[X]=\frac{a+b}{2}}
\]

và:

\[
\boxed{\operatorname{Var}(X)=\frac{(b-a)^2}{12}}
\]

Kỳ vọng là trung điểm của đoạn, còn phương sai tăng theo bình phương độ rộng của đoạn.

## 7. Phân phối mũ

Phân phối mũ thường dùng để mô hình hóa thời gian chờ giữa các sự kiện xảy ra với tốc độ trung bình ổn định trong một mô hình Poisson.

Với tham số \(\lambda>0\), mật độ là:

\[
\boxed{
f_X(x)=
\begin{cases}
\lambda e^{-\lambda x},&x\ge0\\
0,&x<0
\end{cases}}
\]

Ký hiệu:

\[
X\sim\operatorname{Exp}(\lambda)
\]

Tham số \(\lambda\) là tốc độ sự kiện trung bình trên một đơn vị thời gian. Kỳ vọng thời gian chờ là \(1/\lambda\).

### CDF

Với \(x\ge0\):

\[
\begin{aligned}
F_X(x)
&=\int_0^x\lambda e^{-\lambda t}\,dt\\
&=1-e^{-\lambda x}
\end{aligned}
\]

Do đó:

\[
F_X(x)=
\begin{cases}
0,&x<0\\
1-e^{-\lambda x},&x\ge0
\end{cases}
\]

### Xác suất vượt quá một ngưỡng

\[
P(X>t)=1-F_X(t)=e^{-\lambda t}
\quad(t\ge0)
\]

Ví dụ, nếu thời gian chờ có phân phối mũ với tốc độ \(\lambda=0.5\) sự kiện/giây, xác suất phải chờ hơn 2 giây là:

\[
P(X>2)=e^{-0.5\cdot2}=e^{-1}\approx0.3679
\]

### Tính không nhớ

Phân phối mũ có tính chất không nhớ:

\[
P(X>s+t\mid X>s)=P(X>t)
\]

với \(s,t\ge0\).

Điều này có nghĩa là trong mô hình mũ, sau khi đã chờ \(s\) đơn vị thời gian mà sự kiện chưa xảy ra, thời gian chờ thêm có cùng phân phối như lúc bắt đầu. Đây là giả thiết mô hình, không phải tính chất đúng cho mọi loại thời gian chờ thực tế.

Kỳ vọng và phương sai:

\[
E[X]=\frac1\lambda,\qquad
\operatorname{Var}(X)=\frac1{\lambda^2}
\]

## 8. Phân phối chuẩn

Phân phối chuẩn (normal distribution) thường được dùng để mô hình hóa sai số đo, nhiễu và nhiều đại lượng chịu ảnh hưởng tổng hợp của các yếu tố nhỏ.

Với kỳ vọng \(\mu\in\mathbb{R}\) và độ lệch chuẩn \(\sigma>0\), mật độ là:

\[
\boxed{
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)
}
\]

Ký hiệu:

\[
X\sim N(\mu,\sigma^2)
\]

Trong đó:

- \(\mu\) xác định tâm đối xứng và kỳ vọng.
- \(\sigma\) đo độ phân tán.
- \(\sigma^2\) là phương sai.

Đồ thị mật độ có dạng hình chuông, đối xứng quanh \(\mu\). Diện tích dưới đường cong bằng 1.

### Chuẩn hóa

Nếu \(X\sim N(\mu,\sigma^2)\), biến:

\[
Z=\frac{X-\mu}{\sigma}
\]

có phân phối chuẩn tắc:

\[
Z\sim N(0,1)
\]

CDF của chuẩn tắc được ký hiệu \(\Phi(z)\). Do đó:

\[
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right)
\]

CDF chuẩn không có biểu thức sơ cấp đơn giản; trong thực hành ta dùng bảng, phần mềm hoặc thư viện thống kê để tính.

### Quy tắc 68–95–99.7

Với phân phối chuẩn:

- Khoảng \([\mu-\sigma,\mu+\sigma]\) chứa xấp xỉ 68% xác suất.
- Khoảng \([\mu-2\sigma,\mu+2\sigma]\) chứa xấp xỉ 95% xác suất.
- Khoảng \([\mu-3\sigma,\mu+3\sigma]\) chứa xấp xỉ 99.7% xác suất.

Đây là các giá trị gần đúng để ghi nhớ hình dạng phân phối, không phải các đẳng thức chính xác.

## 9. Kỳ vọng của biến ngẫu nhiên liên tục

Kỳ vọng (expected value) là giá trị trung bình theo trọng số xác suất của biến ngẫu nhiên.

Nếu \(X\) có mật độ \(f_X(x)\) và tích phân tồn tại tuyệt đối, kỳ vọng được định nghĩa:

\[
\boxed{E[X]=\int_{-\infty}^{+\infty}x f_X(x)\,dx}
\]

Không nhất thiết kỳ vọng phải là một giá trị mà \(X\) có thể nhận được. Nó là trung bình lý thuyết qua nhiều lần thực hiện thí nghiệm.

### Kỳ vọng của hàm theo biến ngẫu nhiên

Với hàm thích hợp \(g\):

\[
\boxed{E[g(X)]=\int_{-\infty}^{+\infty}g(x)f_X(x)\,dx}
\]

Ví dụ:

\[
E[X^2]=\int_{-\infty}^{+\infty}x^2f_X(x)\,dx
\]

Công thức này giúp tính phương sai và các moment mà không cần tìm phân phối riêng của \(g(X)\).

### Ví dụ tính kỳ vọng

Với mật độ ở phần 5:

\[
f_X(x)=\frac{x}{2},\quad0<x<2
\]

Ta có:

\[
\begin{aligned}
E[X]
&=\int_0^2x\frac{x}{2}\,dx\\
&=\frac12\left[\frac{x^3}{3}\right]_0^2\\
&=\boxed{\frac43}
\end{aligned}
\]

Kỳ vọng \(4/3\) nằm trong miền giá trị \((0,2)\), phù hợp với phân phối.

## 10. Phương sai và độ lệch chuẩn

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2]}
\]

với \(\mu=E[X]\).

Tương đương:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2}
\]

Nếu tích phân tồn tại:

\[
\operatorname{Var}(X)=
\int_{-\infty}^{+\infty}(x-\mu)^2f_X(x)\,dx
\]

**Độ lệch chuẩn** là căn bậc hai của phương sai:

\[
\sigma_X=\sqrt{\operatorname{Var}(X)}
\]

Phương sai có đơn vị bình phương đơn vị của \(X\), trong khi độ lệch chuẩn có cùng đơn vị với \(X\).

### Tiếp tục ví dụ ở phần 5

Ta đã có:

\[
E[X]=\frac43
\]

Tính moment bậc hai:

\[
\begin{aligned}
E[X^2]
&=\int_0^2x^2\frac{x}{2}\,dx\\
&=\frac12\left[\frac{x^4}{4}\right]_0^2\\
&=2
\end{aligned}
\]

Vậy:

\[
\begin{aligned}
\operatorname{Var}(X)
&=2-\left(\frac43\right)^2\\
&=2-\frac{16}{9}\\
&=\boxed{\frac29}
\end{aligned}
\]

Độ lệch chuẩn là:

\[
\sigma_X=\sqrt{\frac29}=\frac{\sqrt2}{3}
\]

## 11. Phân vị và trung vị

CDF cho phép xác định các ngưỡng phân vị. Với \(0<p<1\), một phân vị mức \(p\) thường được chọn là giá trị \(q_p\) sao cho:

\[
F_X(q_p)=p
\]

Nếu CDF không tăng nghiêm ngặt, có thể có nhiều giá trị thỏa điều kiện hoặc cần dùng định nghĩa phân vị tổng quát:

\[
q_p=\inf\{x:F_X(x)\ge p\}
\]

**Trung vị** là phân vị mức \(0.5\), chia phân phối thành hai phần xác suất không nhỏ hơn 0.5 theo định nghĩa thích hợp.

Ví dụ, với \(X\sim U(2,8)\):

\[
F_X(x)=\frac{x-2}{6},\quad2\le x\le8
\]

Trung vị \(m\) thỏa:

\[
\frac{m-2}{6}=0.5
\Rightarrow m=5
\]

Phân vị thường được dùng để mô tả thời gian phản hồi: median latency là ngưỡng mà khoảng một nửa yêu cầu có thời gian không vượt quá ngưỡng đó.

## 12. Biến đổi biến ngẫu nhiên

Trong nhiều ứng dụng, ta quan tâm đến \(Y=g(X)\) thay vì \(X\). Chẳng hạn:

- Đổi đơn vị từ giây sang mili giây.
- Tính bình phương sai số.
- Chuyển thời gian chờ thành chi phí.

### Biến đổi tuyến tính

Nếu:

\[
Y=aX+b,\qquad a\ne0
\]

và \(X\) có mật độ \(f_X\), thì:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right)
}
\]

Hệ số \(1/|a|\) điều chỉnh mật độ để tổng diện tích vẫn bằng 1.

Kỳ vọng và phương sai biến đổi theo:

\[
E[Y]=aE[X]+b
\]

\[
\operatorname{Var}(Y)=a^2\operatorname{Var}(X)
\]

### Biến đổi khả nghịch và đơn điệu

Nếu \(Y=g(X)\), \(g\) khả vi và đơn điệu trên miền của \(X\), đồng thời có hàm ngược \(x=g^{-1}(y)\), thì:

\[
\boxed{
f_Y(y)=f_X(g^{-1}(y))
\left|\frac{d}{dy}g^{-1}(y)\right|
}
\]

trên miền giá trị hợp lệ của \(Y\), và bằng 0 bên ngoài miền đó.

Giá trị tuyệt đối của đạo hàm nghịch đảo bảo đảm mật độ không âm, kể cả khi \(g\) nghịch biến.

### Biến đổi không đơn điệu

Nếu một giá trị \(y\) có nhiều nghiệm \(x_i\) của phương trình \(g(x_i)=y\), thì phải cộng đóng góp từ mọi nhánh:

\[
f_Y(y)=\sum_{x_i:g(x_i)=y}
\frac{f_X(x_i)}{|g'(x_i)|}
\]

với các điều kiện khả vi và \(g'(x_i)\ne0\) tại những nghiệm đang xét. Không thể chỉ chọn một nhánh nếu nhiều giá trị của \(X\) cùng tạo ra một giá trị \(Y\).

## 13. Tổng của hai biến ngẫu nhiên độc lập

Nếu \(X,Y\) độc lập và có mật độ \(f_X,f_Y\), biến tổng:

\[
Z=X+Y
\]

có mật độ là tích chập:

\[
\boxed{
f_Z(z)=\int_{-\infty}^{+\infty}
f_X(x)f_Y(z-x)\,dx
}
\]

Đây là phiên bản liên tục của quy tắc tích chập trong hàm sinh và phân phối rời rạc.

Điều kiện độc lập rất quan trọng. Nếu \(X,Y\) phụ thuộc, không thể tự động dùng công thức tích chập trên; cần biết phân phối chung hoặc mật độ có điều kiện.

Với hai biến độc lập có kỳ vọng và phương sai hữu hạn:

\[
E[X+Y]=E[X]+E[Y]
\]

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
\]

Nếu chúng không độc lập, công thức phương sai còn có số hạng hiệp phương sai:

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

## 14. Mô hình hóa dữ liệu trong khoa học máy tính

### Thời gian phản hồi

Thời gian phản hồi của dịch vụ thường được mô hình hóa bằng biến ngẫu nhiên liên tục \(T\). Ta có thể quan tâm:

- \(P(T\le t)\): tỷ lệ yêu cầu hoàn tất không quá \(t\).
- \(P(a<T\le b)\): tỷ lệ yêu cầu có thời gian trong một khoảng.
- \(E[T]\): thời gian phản hồi trung bình.
- \(\operatorname{Var}(T)\): mức biến động thời gian.
- \(q_{0.95}\): phân vị 95%, một ngưỡng thời gian mà khoảng 95% yêu cầu không vượt quá.

Trung bình và phân vị cao trả lời các câu hỏi khác nhau. Một hệ thống có thời gian trung bình thấp vẫn có thể có một đuôi phân phối dài và nhiều yêu cầu rất chậm.

### Sai số đo và nhiễu

Sai số cảm biến hoặc nhiễu có thể được mô hình hóa bằng phân phối chuẩn khi giả thiết phù hợp. Khi đó \(\mu\) mô tả sai lệch trung bình, còn \(\sigma\) mô tả độ phân tán.

Trước khi dùng phân phối chuẩn, cần kiểm tra dữ liệu và giả thiết mô hình. Không phải mọi dữ liệu đo đều có phân phối chuẩn; thời gian chờ không âm thường cần một mô hình khác, chẳng hạn phân phối mũ hoặc log-normal.

### Ước lượng xác suất bằng mô phỏng

Nếu không thể tính tích phân chính xác, ta có thể mô phỏng nhiều lần và ước lượng:

\[
P(a\le X\le b)\approx
\frac{\text{số lần }X\text{ rơi vào }[a,b]}
{\text{tổng số lần mô phỏng}}
\]

Đây là tần suất tương đối, không phải xác suất chính xác. Khi số lần mô phỏng tăng, ước lượng thường ổn định hơn theo luật số lớn, với điều kiện mô phỏng được tạo đúng theo phân phối cần nghiên cứu.

## 15. Phân biệt phân phối rời rạc, liên tục và hỗn hợp

| Loại biến ngẫu nhiên | Cách mô tả xác suất | Xác suất tại một điểm |
|---|---|---|
| Rời rạc | Hàm khối xác suất \(p_X(x)=P(X=x)\) | Có thể dương |
| Liên tục có mật độ | Tích phân mật độ \(f_X\) trên tập | Bằng 0 |
| Hỗn hợp | Có cả khối xác suất tại điểm và phần mật độ | Có thể dương ở một số điểm |

Ví dụ về biến hỗn hợp: một yêu cầu có thể bị từ chối ngay với xác suất dương, còn nếu được chấp nhận thì thời gian xử lý là liên tục. Phân phối khi đó có một khối xác suất tại trạng thái “không xử lý” và một phần liên tục cho thời gian xử lý.

Không nên cố mô tả một biến hỗn hợp chỉ bằng một mật độ thông thường, vì mật độ tích phân không thể biểu diễn khối xác suất dương tại một điểm.

## 16. Những lỗi thường gặp

- **Xem \(f_X(x)\) là xác suất \(P(X=x)\):** mật độ là mức tập trung; xác suất phải được tính bằng tích phân.
- **Cho rằng mật độ luôn nhỏ hơn hoặc bằng 1:** mật độ có thể lớn hơn 1 nếu miền hỗ trợ đủ hẹp.
- **Quên chuẩn hóa:** tổng tích phân của mật độ phải bằng 1.
- **Tính xác suất tại điểm bằng cách đọc chiều cao mật độ:** với biến liên tục có mật độ, \(P(X=a)=0\).
- **Nhầm CDF với PDF:** CDF là xác suất tích lũy; PDF là đạo hàm của CDF gần như khắp nơi khi mật độ tồn tại.
- **Nhầm \(P(X\le b)\) với \(P(a\le X\le b)\):** xác suất khoảng cần lấy hiệu CDF hoặc tích phân trên khoảng.
- **Bỏ qua miền hỗ trợ:** mật độ thường bằng 0 ngoài miền mà biến ngẫu nhiên có thể nhận giá trị.
- **Dùng phân phối mũ cho mọi thời gian:** tính không nhớ chỉ phù hợp với giả thiết mô hình có tốc độ sự kiện không đổi.
- **Dùng phân phối chuẩn cho dữ liệu không phù hợp:** cần xét miền giá trị, hình dạng dữ liệu và giả thiết tạo sinh.
- **Quên điều kiện độc lập khi tính tổng:** tích chập mật độ yêu cầu hai biến độc lập.
- **Biến đổi mật độ thiếu Jacobian:** công thức đổi biến cần hệ số đạo hàm nghịch đảo và tổng các nhánh nếu biến đổi không đơn điệu.
- **Nhầm kỳ vọng với giá trị có xác suất cao nhất:** kỳ vọng là trung bình; mode là vị trí mật độ đạt cực đại (khi xác định được).

## 17. Quy trình giải bài toán mật độ

Khi gặp một bài toán về biến ngẫu nhiên liên tục:

1. Xác định biến ngẫu nhiên và đơn vị đo.
2. Xác định miền giá trị có thể xảy ra (miền hỗ trợ).
3. Kiểm tra hàm đề xuất có không âm và tích phân toàn miền bằng 1.
4. Tính CDF bằng cách tích phân mật độ từ \(-\infty\) đến \(x\).
5. Tính xác suất khoảng bằng tích phân hoặc hiệu CDF.
6. Dùng tích phân kỳ vọng và moment bậc hai để tính trung bình, phương sai.
7. Nếu cần đổi biến hoặc tính tổng, kiểm tra tính đơn điệu, đạo hàm và giả thiết độc lập.
8. Kiểm tra kết quả: xác suất nằm trong \([0,1]\), phương sai không âm, đơn vị của kỳ vọng phù hợp.

## 18. Tự kiểm tra

**Bài 1.** Điều kiện nào để một hàm \(f(x)\) là mật độ xác suất?

Hàm phải không âm và có tích phân trên toàn trục số bằng 1:

\[
f(x)\ge0,\qquad
\int_{-\infty}^{+\infty}f(x)\,dx=1
\]

**Bài 2.** Nếu \(X\) có mật độ, \(P(X=3)\) bằng bao nhiêu?

\[
P(X=3)=0
\]

**Bài 3.** Cho \(X\sim U(2,8)\). Tính \(P(3\le X\le5)\).

\[
P(3\le X\le5)=\frac{5-3}{8-2}=\frac13
\]

**Bài 4.** Với phân phối đều \(U(2,8)\), kỳ vọng và phương sai là gì?

\[
E[X]=\frac{2+8}{2}=5
\]

\[
\operatorname{Var}(X)=\frac{(8-2)^2}{12}=3
\]

**Bài 5.** Cho mật độ:

\[
f_X(x)=
\begin{cases}
\frac{x}{2},&0<x<2\\
0,&\text{còn lại}
\end{cases}
\]

Tính \(P(0<X<1)\).

\[
P(0<X<1)=\int_0^1\frac{x}{2}\,dx
=\left[\frac{x^2}{4}\right]_0^1
=\frac14
\]

**Bài 6.** Nếu \(X\sim\operatorname{Exp}(0.5)\), xác suất \(X>2\) là bao nhiêu?

\[
P(X>2)=e^{-0.5\cdot2}=e^{-1}\approx0.3679
\]

**Bài 7.** Vì sao không thể dùng công thức tích chập mật độ để tính phân phối của \(X+Y\) nếu chưa biết \(X,Y\) độc lập?

Vì công thức tích chập \(f_{X+Y}(z)=\int f_X(x)f_Y(z-x)\,dx\) được suy ra từ tính độc lập. Khi hai biến phụ thuộc, mật độ chung không nhất thiết bằng tích hai mật độ biên.

Biến ngẫu nhiên liên tục mô tả các đại lượng nhận giá trị trên miền thực, còn hàm mật độ cho biết xác suất được phân bố trên miền đó. Tích phân mật độ tạo ra xác suất khoảng và CDF; từ mật độ ta tiếp tục tính kỳ vọng, phương sai, phân vị và phân phối của các biến đổi. Khi áp dụng vào hệ thống máy tính, điều quan trọng là chọn mô hình phù hợp với miền giá trị, giả thiết độc lập và cách dữ liệu được sinh ra, rồi kiểm tra kết quả bằng các điều kiện xác suất cơ bản.
