# Phân phối beta, gamma và quan hệ với các mô hình xác suất

Một tham số xác suất luôn nằm trong đoạn từ 0 đến 1. Một tốc độ xuất hiện sự kiện hoặc một thời gian chờ lại phải không âm. Khi cần mô hình hóa những đại lượng này, phân phối chuẩn trên toàn trục thực không luôn phù hợp với miền giá trị của bài toán.

**Phân phối beta** và **phân phối gamma** cung cấp hai họ mô hình linh hoạt: beta cho đại lượng nằm giữa 0 và 1, gamma cho đại lượng dương. Chúng còn liên hệ có cấu trúc với Bernoulli, nhị thức, Poisson và thời gian chờ. Các liên hệ đó giúp chuyển một mô hình thành các công thức có thể suy ra, thay vì chỉ chọn tên phân phối theo hình dạng dữ liệu.

## 1. Hai miền giá trị, hai vai trò thường gặp

| Họ phân phối | Miền liên tục chính | Vai trò minh họa |
|---|---|---|
| Beta | \((0,1)\) | Một tỉ lệ liên tục; sự chưa biết về tham số xác suất p |
| Gamma | \((0,\infty)\) | Thời gian chờ dương; sự chưa biết về tốc độ sự kiện \(\rho\) |

Có thể mô tả hỗ trợ bằng các khoảng đóng tại biên, nhưng các phân phối beta và gamma thông thường trong bài không đặt một khối xác suất tại 0 hoặc 1. Từng điểm riêng lẻ đều có xác suất bằng 0.

Bảng trên nêu những vai trò phổ biến, không khẳng định mọi tỉ lệ đều beta hay mọi thời gian chờ đều gamma. Cần xác định cơ chế sinh đại lượng và mục đích mô hình hóa.

Một phân biệt khác cũng quan trọng:

- Nếu p là một hằng số đã biết, một lần thành công/thất bại có thể được mô hình hóa bằng Bernoulli với tham số p.
- Nếu p chưa biết và ta biểu diễn sự chưa biết bằng một phân bố trên các giá trị p, beta có thể đóng vai trò phân bố của tham số đó.

Biến thành công/thất bại và tham số xác suất của nó là hai đối tượng khác nhau.

## 2. Hàm gamma và hàm beta làm hằng số chuẩn hóa

Hai họ phân phối dùng hai hàm toán học để bảo đảm tổng diện tích mật độ bằng 1.

### 2.1. Hàm gamma

Với \(a>0\):

\[
\boxed{\Gamma(a)=\int_0^\infty t^{a-1}e^{-t}\,dt.}
\]

Hàm này thỏa:

\[
\Gamma(a+1)=a\Gamma(a),\qquad\Gamma(1)=1.
\]

Đẳng thức truy hồi có thể suy ra bằng tích phân từng phần. Với số nguyên dương n:

\[
\boxed{\Gamma(n)=(n-1)!.}
\]

Hàm gamma vì vậy mở rộng vai trò của giai thừa sang những tham số dương không nhất thiết nguyên.

### 2.2. Hàm beta

Với \(a,b>0\):

\[
\boxed{B(a,b)=\int_0^1 u^{a-1}(1-u)^{b-1}\,du.}
\]

Quan hệ giữa hai hàm là:

\[
\boxed{B(a,b)=\frac{\Gamma(a)\Gamma(b)}{\Gamma(a+b)}.}
\]

Nếu a, b là số nguyên dương:

\[
B(a,b)=\frac{(a-1)!(b-1)!}{(a+b-1)!}.
\]

Các hàm \(\Gamma\) và B không phải biến ngẫu nhiên. Chúng nhận tham số và trả về những hằng số dùng trong mật độ, mômen hoặc công thức xác suất.

## 3. Phân phối beta

Một biến ngẫu nhiên U có phân phối beta với hai tham số hình dạng \(a,b>0\), ký hiệu:

\[
U\sim\operatorname{Beta}(a,b),
\]

nếu mật độ trên \(0<u<1\) là:

\[
\boxed{
f_U(u)=\frac{u^{a-1}(1-u)^{b-1}}{B(a,b)}.
}
\]

Mật độ bằng 0 ngoài đoạn \([0,1]\). Giá trị mật độ tại hai đầu mút không ảnh hưởng xác suất vì các điểm riêng lẻ có xác suất 0. Với một số tham số, mật độ có thể tiến tới vô hạn khi đến biên mà tổng diện tích vẫn hữu hạn.

Theo định nghĩa B:

\[
\int_0^1f_U(u)\,du=1.
\]

Xác suất một khoảng được tính bằng tích phân:

\[
P(c<U<d)=\frac1{B(a,b)}\int_c^d u^{a-1}(1-u)^{b-1}\,du
\]

với \(0\le c<d\le1\). Mật độ tại u không phải xác suất U bằng u.

### 3.1. Hình dạng của beta

| Tham số | Dạng mật độ |
|---|---|
| \(a=b=1\) | Đều trên \([0,1]\) |
| \(a=b>1\) | Đối xứng, tập trung hơn quanh \(1/2\) |
| \(a>1,b>1\) | Có một đỉnh trong khoảng, tại \((a-1)/(a+b-2)\) |
| \(a<1,b<1\) | Tập trung về hai đầu, dạng chữ U |
| \(a>1,b\le1\) | Tăng về phía 1 |
| \(a\le1,b>1\) | Giảm từ phía 0 |

Nếu \(a=b\), mật độ đối xứng quanh \(1/2\). Nếu đổi hai tham số, phân phối được phản chiếu:

\[
U\sim\operatorname{Beta}(a,b)
\Longrightarrow 1-U\sim\operatorname{Beta}(b,a).
\]

Mật độ lớn gần 0 không có nghĩa xác suất đúng bằng 0 là dương. Nếu bài toán cần một xác suất riêng cho tình huống U bằng đúng 0 hoặc 1, phải bổ sung khối điểm hoặc một mô hình hỗn hợp thích hợp.

## 4. Trung bình, phương sai và mức tập trung của beta

Các mômen cơ bản là:

\[
\boxed{\mathbb E[U]=\frac{a}{a+b},}
\]

\[
\boxed{\operatorname{Var}(U)=\frac{ab}{(a+b)^2(a+b+1)}.}
\]

Ta có thể suy ra kỳ vọng bằng cách nhận ra một tích phân beta khác:

\[
\begin{aligned}
\mathbb E[U]
&=\frac1{B(a,b)}\int_0^1u^a(1-u)^{b-1}\,du\\
&=\frac{B(a+1,b)}{B(a,b)}\\
&=\frac{a}{a+b}.
\end{aligned}
\]

Tương tự:

\[
\mathbb E[U^2]=\frac{a(a+1)}{(a+b)(a+b+1)},
\]

rồi trừ bình phương kỳ vọng để được phương sai.

Đặt:

\[
m=\frac{a}{a+b},\qquad s=a+b.
\]

Khi đó \(a=ms\), \(b=(1-m)s\) và:

\[
\operatorname{Var}(U)=\frac{m(1-m)}{s+1}.
\]

Giữ m cố định và tăng s làm phân phối tập trung hơn quanh cùng một trung bình. Chẳng hạn, \(\operatorname{Beta}(2,2)\) và \(\operatorname{Beta}(20,20)\) cùng có trung bình \(1/2\), nhưng phân phối thứ hai có phương sai nhỏ hơn.

### 4.1. Ví dụ beta đơn giản

Với \(U\sim\operatorname{Beta}(2,2)\):

\[
B(2,2)=\frac16,
\qquad f_U(u)=6u(1-u).
\]

Trung bình bằng \(1/2\), phương sai bằng \(1/20\). Tính:

\[
\begin{aligned}
P\left(\frac14<U<\frac34\right)
&=\left[3u^2-2u^3\right]_{1/4}^{3/4}\\
&=\frac{11}{16}=0.6875.
\end{aligned}
\]

Đây là xác suất của một khoảng có diện tích dương dưới mật độ. Xác suất U bằng chính xác \(1/2\) vẫn bằng 0.

## 5. Quan hệ beta với Bernoulli và nhị thức

Giả sử \(\Theta\) là tham số xác suất thành công chưa biết. Ta dùng một mô hình phân cấp:

\[
\Theta\sim\operatorname{Beta}(a,b),
\]

và khi biết \(\Theta=\theta\), n phép thử độc lập, mỗi phép thử thành công với xác suất \(\theta\). Nếu S là số thành công:

\[
S\mid\Theta=\theta\sim\operatorname{Bin}(n,\theta).
\]

Phân bố beta ở đây biểu diễn sự chưa biết về xác suất; phân bố nhị thức mô tả dữ liệu số đếm khi đã biết xác suất ấy.

### 5.1. Cập nhật sau khi quan sát

Quan sát s thành công và \(n-s\) thất bại. Phần phụ thuộc \(\theta\) của hàm hợp lý là:

\[
L(\theta)\propto\theta^s(1-\theta)^{n-s}.
\]

Nhân với mật độ beta ban đầu:

\[
\begin{aligned}
\pi(\theta\mid\text{dữ liệu})
&\propto\theta^{a-1}(1-\theta)^{b-1}
\theta^s(1-\theta)^{n-s}\\
&=\theta^{a+s-1}(1-\theta)^{b+n-s-1}.
\end{aligned}
\]

Nhận ra dạng mật độ beta:

\[
\boxed{
\Theta\mid\text{dữ liệu}
\sim\operatorname{Beta}(a+s,b+n-s).
}
\]

Đây là tính **liên hợp**: sau khi cập nhật, phân phối tham số vẫn thuộc cùng một họ, với các tham số được thay đổi theo dữ liệu. Ký hiệu \(\pi\) nhấn mạnh đây là mật độ của tham số, không phải xác suất tại một điểm riêng lẻ.

Ví dụ, ban đầu dùng \(\operatorname{Beta}(2,3)\). Sau 8 thành công và 2 thất bại:

\[
\Theta\mid\text{dữ liệu}\sim\operatorname{Beta}(10,5).
\]

Trung bình ban đầu là 0.4, còn trung bình sau cập nhật là \(10/15=2/3\). Nó nằm giữa trung bình ban đầu và tỉ lệ thành công quan sát \(8/10=0.8\).

Có thể diễn giải a, b là những tham số điều khiển mức ảnh hưởng ban đầu, nhưng không bắt buộc chúng là số đếm nguyên hoặc dữ liệu thật đã quan sát. Chọn chúng là một quyết định của mô hình.

### 5.2. Dự đoán phép thử tiếp theo

Với cùng cơ chế xác suất, xác suất dự đoán thành công ở lần tiếp theo là trung bình của tham số sau cập nhật:

\[
\boxed{
P(\text{thành công tiếp theo}\mid\text{dữ liệu})
=\frac{a+s}{a+b+n}.
}
\]

Mô hình này giả sử các phép thử chia sẻ cùng một tham số \(\Theta\) và độc lập khi biết tham số. Nếu cơ chế thay đổi theo thời gian hoặc còn phụ thuộc khác, quy tắc cập nhật trên không áp dụng tự động.

Các phép thử độc lập **khi biết \(\Theta\)** không nhất thiết độc lập khi chưa biết \(\Theta\). Tham số chung chưa biết có thể làm các kết quả liên hệ với nhau trong mô hình dự đoán.

### 5.3. Phân phối beta–nhị thức

Nếu cộng gộp sự chưa biết về \(\Theta\), PMF của số thành công S là:

\[
\boxed{
P(S=s)=\binom ns\frac{B(a+s,b+n-s)}{B(a,b)},
\qquad s=0,\ldots,n.
}
\]

Công thức đến từ tích phân:

\[
P(S=s)=\int_0^1P(S=s\mid\Theta=\theta)\pi(\theta)\,d\theta.
\]

Đây là phân phối beta–nhị thức. S vẫn là số đếm rời rạc; \(\Theta\) là đại lượng liên tục. Không được gọi chính số thành công S là một biến beta.

## 6. Phân phối gamma và quy ước tham số

Trong bài này, gamma dùng tham số **hình dạng** \(k>0\) và **tốc độ** \(r>0\):

\[
X\sim\operatorname{Gamma}(k,\text{rate}=r).
\]

Mật độ là:

\[
\boxed{
f_X(x)=\frac{r^k}{\Gamma(k)}x^{k-1}e^{-rx},
\qquad x>0.
}
\]

Đổi biến \(u=rx\) trong tích phân mật độ đưa về định nghĩa \(\Gamma(k)\), nên tổng diện tích bằng 1.

Một quy ước phổ biến khác dùng tham số **tỉ lệ** hay *scale*:

\[
\theta=\frac1r.
\]

Khi đó:

\[
f_X(x)=\frac{x^{k-1}e^{-x/\theta}}{\Gamma(k)\theta^k}.
\]

| Quy ước | Tham số thứ hai | Kỳ vọng | Phương sai |
|---|---|---|---|
| Hình dạng–tốc độ | r | \(k/r\) | \(k/r^2\) |
| Hình dạng–tỉ lệ | \(\theta=1/r\) | \(k\theta\) | \(k\theta^2\) |

Tốc độ và tỉ lệ là nghịch đảo, không phải hai tên cho cùng một số. Luôn ghi rõ quy ước khi đọc công thức hoặc truyền tham số cho công cụ tính toán.

Nếu X đo thời gian, r có đơn vị nghịch đảo thời gian và \(\theta\) có đơn vị thời gian. Tham số hình dạng k không cần là số nguyên.

## 7. Trung bình, phương sai và hình dạng của gamma

Các mômen là:

\[
\boxed{\mathbb E[X]=\frac kr,
\qquad\operatorname{Var}(X)=\frac{k}{r^2}.}
\]

Có thể suy ra bằng:

\[
\mathbb E[X^m]
=\frac{\Gamma(k+m)}{\Gamma(k)r^m}
\]

với các số nguyên \(m\ge0\). Lấy m bằng 1, 2 rồi dùng truy hồi gamma cho hai công thức trên.

Hình dạng phụ thuộc k:

- \(k=1\): mật độ giảm theo hàm mũ, chính là phân phối mũ tốc độ r.
- \(k>1\): có đỉnh tại \((k-1)/r\).
- \(0<k<1\): mật độ tăng vô hạn khi tiến tới 0 từ bên phải nhưng vẫn tích phân được.

Với k cố định, tăng r làm đại lượng X tập trung ở những giá trị nhỏ hơn. Độ lệch chuẩn chia cho kỳ vọng là:

\[
\frac{\sqrt{\operatorname{Var}(X)}}{\mathbb E[X]}
=\frac1{\sqrt k}.
\]

Vì vậy k điều khiển mức phân tán tương đối. Một giá trị gamma quan sát vẫn có thể lớn hơn kỳ vọng rất nhiều; miền giá trị không bị chặn trên.

Nếu \(c>0\) và \(X\sim\operatorname{Gamma}(k,\text{rate}=r)\), thì:

\[
cX\sim\operatorname{Gamma}(k,\text{rate}=r/c).
\]

Điều này phù hợp với việc đổi đơn vị: nhân thời gian lên c lần làm tốc độ theo đơn vị mới giảm c lần.

## 8. Gamma, phân phối mũ và số sự kiện Poisson

Trong một quá trình Poisson đồng nhất tốc độ r, thời gian giữa các sự kiện liên tiếp độc lập và có phân phối mũ tốc độ r.

Gọi \(T_n\) là thời gian đến sự kiện thứ n, với số nguyên \(n\ge1\). Nó bằng tổng n thời gian chờ mũ độc lập:

\[
\boxed{T_n\sim\operatorname{Gamma}(n,\text{rate}=r).}
\]

Gamma có hình dạng nguyên dương trong vai trò này còn được gọi là phân phối Erlang.

Nếu \(N(t)\) là số sự kiện đã xảy ra đến thời điểm t, ta có quan hệ biến cố:

\[
\{T_n>t\}=\{N(t)\le n-1\}.
\]

Do \(N(t)\sim\operatorname{Pois}(rt)\):

\[
\boxed{
P(T_n>t)=e^{-rt}\sum_{j=0}^{n-1}\frac{(rt)^j}{j!},
\qquad t\ge0.
}
\]

Đây là cầu nối trực tiếp giữa một số đếm và một thời gian chờ: “chưa đến sự kiện thứ n” tương đương “mới có nhiều nhất n-1 sự kiện”.

### 8.1. Ví dụ chờ yêu cầu thứ ba

Các yêu cầu đến theo quá trình Poisson tốc độ 2 yêu cầu mỗi phút. Thời gian T tới yêu cầu thứ ba có phân phối:

\[
T\sim\operatorname{Gamma}(3,\text{rate}=2).
\]

Kỳ vọng là \(3/2=1.5\) phút; phương sai là \(3/4\) phút bình phương. Xác suất sau một phút vẫn chưa có yêu cầu thứ ba:

\[
P(T>1)=e^{-2}\left(1+2+\frac{2^2}{2}\right)
=5e^{-2}\approx0.6767.
\]

T không có phân phối Poisson: nó đo thời gian liên tục. Số yêu cầu trong một phút mới là một biến Poisson.

Với k không nguyên, gamma vẫn là một phân phối hợp lệ, nhưng không còn diễn giải trực tiếp là thời gian tới “sự kiện thứ k” trong quá trình đếm thông thường.

### 8.2. Cộng các biến gamma

Nếu X, Y độc lập, cùng tham số tốc độ r:

\[
X\sim\operatorname{Gamma}(a,\text{rate}=r),
\qquad Y\sim\operatorname{Gamma}(b,\text{rate}=r),
\]

thì:

\[
\boxed{X+Y\sim\operatorname{Gamma}(a+b,\text{rate}=r).}
\]

Tính chất này đúng cho các hình dạng dương, không chỉ số nguyên. Có thể chứng minh bằng tích chập và đổi biến u bằng x chia tổng; hằng số tích phân thu được là \(B(a,b)\).

Điều kiện độc lập và cùng tốc độ là thiết yếu cho công thức này. Hai biến gamma có tốc độ khác nhau không cho tổng gamma theo quy tắc cộng hình dạng đơn giản đó.

## 9. Gamma làm phân bố cho tốc độ Poisson chưa biết

Giả sử \(\rho\) là tốc độ xuất hiện sự kiện chưa biết, và ta biểu diễn sự chưa biết bằng:

\[
\rho\sim\operatorname{Gamma}(a,\text{rate}=b).
\]

Ở đây gamma là phân bố của **tốc độ**, khác với gamma mô tả thời gian chờ ở phần trước.

Quan sát x sự kiện trong khoảng dài t, với mô hình có điều kiện:

\[
X\mid\rho\sim\operatorname{Pois}(\rho t).
\]

Phần phụ thuộc \(\rho\) của hàm hợp lý là:

\[
L(\rho)\propto\rho^x e^{-t\rho}.
\]

Nhân với mật độ gamma ban đầu:

\[
\pi(\rho\mid x,t)
\propto\rho^{a+x-1}e^{-(b+t)\rho}.
\]

Do đó:

\[
\boxed{
\rho\mid x,t
\sim\operatorname{Gamma}(a+x,\text{rate}=b+t).
}
\]

Gamma liên hợp với mô hình Poisson cho tốc độ. Với nhiều khoảng quan sát độc lập có điều kiện theo cùng \(\rho\), thay x bằng tổng số sự kiện và t bằng tổng thời gian theo dõi.

### 9.1. Kiểm tra đơn vị

Nếu \(\rho\) đo bằng sự kiện mỗi phút, tham số b của mật độ trên \(\rho\) có đơn vị phút để \(b\rho\) không có đơn vị. Vì thế phép cộng \(b+t\) hợp lệ về đơn vị.

Không đọc b như tốc độ xuất hiện sự kiện chỉ vì nó được gọi là tham số rate của phân phối gamma. Nó là tham số tốc độ của **mật độ trên đại lượng \(\rho\)**.

### 9.2. Ví dụ cập nhật tốc độ

Ban đầu:

\[
\rho\sim\operatorname{Gamma}(2,\text{rate}=1),
\]

với thời gian đo bằng phút. Quan sát 6 sự kiện trong 2 phút:

\[
\rho\mid\text{dữ liệu}\sim\operatorname{Gamma}(8,\text{rate}=3).
\]

Trung bình tốc độ sau cập nhật là:

\[
\mathbb E[\rho\mid\text{dữ liệu}]=\frac83
\]

sự kiện mỗi phút. Nó nằm giữa trung bình ban đầu 2 và tốc độ quan sát \(6/2=3\).

Số sự kiện tương lai vẫn là đại lượng rời rạc. Nếu tích phân bỏ sự chưa biết về tốc độ, phân phối dự đoán có thể biến động mạnh hơn một Poisson có tốc độ cố định; không được thay tham số bằng trung bình rồi coi đó luôn là phân phối dự đoán đầy đủ.

## 10. Quan hệ beta–gamma qua tổng và tỷ số

Một liên hệ cấu trúc nối trực tiếp hai họ phân phối. Giả sử:

\[
X\sim\operatorname{Gamma}(a,\text{rate}=r),
\quad
Y\sim\operatorname{Gamma}(b,\text{rate}=r),
\]

với X, Y độc lập và cùng r. Đặt:

\[
S=X+Y,
\qquad U=\frac{X}{X+Y}.
\]

Khi đó:

\[
\boxed{
S\sim\operatorname{Gamma}(a+b,\text{rate}=r),
\qquad U\sim\operatorname{Beta}(a,b),
}
\]

và S, U độc lập.

U biểu diễn phần tỷ trọng của X trong tổng hai đại lượng dương. Tổng S giữ thông tin về quy mô; tỷ số U giữ thông tin về cách chia tổng.

### 10.1. Vì sao mật độ tách thành hai phần?

Đổi ngược:

\[
x=us,\qquad y=(1-u)s,
\qquad 0<u<1,\ s>0.
\]

Trị tuyệt đối Jacobian của phép đổi biến là s. Mật độ chung mới là:

\[
\begin{aligned}
f_{U,S}(u,s)
&=\frac{r^{a+b}}{\Gamma(a)\Gamma(b)}
 u^{a-1}(1-u)^{b-1}s^{a+b-1}e^{-rs}\\
&=\left[\frac{u^{a-1}(1-u)^{b-1}}{B(a,b)}\right]
\left[\frac{r^{a+b}}{\Gamma(a+b)}s^{a+b-1}e^{-rs}\right].
\end{aligned}
\]

Hai ngoặc lần lượt là mật độ beta theo u và mật độ gamma theo s. Mật độ chung tách thành tích nên U và S độc lập.

Lập luận cũng giải thích công thức hằng số \(B(a,b)=\Gamma(a)\Gamma(b)/\Gamma(a+b)\). Không phải mọi tỷ số của hai biến dương đều beta; các điều kiện gamma độc lập và cùng tốc độ là cơ sở của kết quả này.

## 11. Những liên hệ cần giữ đúng điều kiện

| Mô hình đầu vào | Kết quả | Điều kiện chính |
|---|---|---|
| \(\operatorname{Beta}(1,1)\) | Đều trên \([0,1]\) | Beta theo tham số hình dạng |
| Beta cho xác suất, dữ liệu nhị thức | Beta sau cập nhật | Cùng tham số xác suất, phép thử độc lập khi biết tham số |
| \(\operatorname{Gamma}(1,\text{rate}=r)\) | Phân phối mũ | Quy ước tốc độ r |
| Thời gian tới sự kiện thứ n của quá trình Poisson | Gamma hình dạng n | Quá trình Poisson đồng nhất, n nguyên dương |
| Tổng các biến gamma | Gamma với tổng hình dạng | Độc lập và cùng tốc độ |
| Gamma cho tốc độ, dữ liệu Poisson | Gamma sau cập nhật | Cùng tốc độ sự kiện và đúng thời gian quan sát |
| \(X/(X+Y)\) | Beta | X, Y gamma độc lập, cùng tốc độ |

Một liên hệ hữu ích khác: phân phối chi bình phương với \(\nu>0\) bậc tự do là trường hợp gamma:

\[
\chi^2_\nu=\operatorname{Gamma}(\nu/2,\text{rate}=1/2)
\]

theo nghĩa hai phân phối bằng nhau. Ký hiệu tương đương theo scale là \(\operatorname{Gamma}(\nu/2,\text{scale}=2)\). Việc cùng một họ có nhiều cách viết là lý do phải ghi rõ quy ước tham số.

## 12. Cách chọn mô hình trong bài toán máy tính

Trước khi dùng beta hoặc gamma, cần xác định:

1. **Đại lượng đang xét:** một xác suất chưa biết, một tỷ trọng, một thời gian chờ hay một tốc độ?
2. **Miền giá trị:** có bị chặn ở 0 và 1 không; có thể bằng đúng 0 với xác suất dương không?
3. **Vai trò của tham số:** là giá trị cố định đã cho hay một đại lượng được gán phân bố để biểu diễn sự chưa biết?
4. **Cơ chế quan sát:** số phép thử, số thành công, số sự kiện và thời gian theo dõi là những đại lượng nào?
5. **Các điều kiện phụ thuộc:** độc lập vô điều kiện hay chỉ độc lập khi biết một tham số chung?

Ví dụ, số kiểm tra thành công trong 20 lần là một biến đếm, không phải beta. Beta có thể mô tả tham số xác suất thành công. Tương tự, số yêu cầu trong một phút là một biến Poisson theo mô hình thích hợp; gamma có thể mô tả thời gian tới một yêu cầu xác định hoặc biểu diễn sự chưa biết về tốc độ.

Hai ứng dụng gamma này khác đơn vị và khác vai trò. Không thể chọn công thức chỉ từ tên phân phối mà bỏ qua ý nghĩa của biến.

Với dữ liệu thực nghiệm, một hình dạng phù hợp bằng mắt chưa đủ xác nhận mọi giả định như độc lập, tốc độ không đổi hoặc một tham số chung. Nếu đề bài đã đặt các giả định đó, ta có thể dùng chúng để suy luận trong phạm vi mô hình.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Nhầm rate với scale của gamma | Hai tham số là nghịch đảo | Ghi rõ quy ước và kiểm tra đơn vị |
| Gọi số thành công là biến beta | Beta liên tục, số thành công rời rạc | Phân biệt dữ liệu đếm với tham số xác suất |
| Gọi mọi thời gian dương là gamma | Miền giá trị chưa xác định hình dạng | Nêu cơ chế hoặc giả định mô hình |
| Coi mật độ gần biên lớn là khối điểm | Mật độ không phải xác suất tại điểm | Tính xác suất bằng tích phân |
| Diễn giải hình dạng gamma không nguyên là số thứ tự sự kiện | Số thứ tự đếm phải nguyên | Chỉ dùng diễn giải Erlang cho hình dạng nguyên |
| Cộng hình dạng gamma khi tốc độ khác nhau | Thiếu điều kiện của tính chất cộng | Kiểm tra cùng tốc độ và độc lập |
| Coi độc lập có điều kiện là độc lập vô điều kiện | Tham số chung tạo liên hệ dự đoán | Giữ rõ thông tin đang điều kiện hóa |
| Cập nhật gamma–Poisson chỉ bằng số sự kiện | Bỏ mất thời gian hoặc mức phơi nhiễm | Cộng cả số đếm và thời gian tương ứng |
| Thay tham số chưa biết bằng trung bình rồi coi là dự đoán đầy đủ | Bỏ qua biến động của tham số | Tích phân theo phân bố tham số khi cần |

## 14. Bài tập tự kiểm tra

### Bài 1: Mômen beta

Cho \(U\sim\operatorname{Beta}(3,2)\). Tính kỳ vọng và phương sai.

**Lời giải:**

\[
\mathbb E[U]=\frac35,
\qquad
\operatorname{Var}(U)=\frac{3\cdot2}{5^2\cdot6}=\frac1{25}.
\]

### Bài 2: Cập nhật xác suất thành công

Dùng phân bố ban đầu \(\operatorname{Beta}(1,1)\) cho xác suất thành công. Quan sát 4 thành công và 1 thất bại theo mô hình nhị thức. Tìm phân bố sau cập nhật và xác suất dự đoán thành công tiếp theo.

**Lời giải:** Phân bố sau cập nhật là \(\operatorname{Beta}(5,2)\). Xác suất dự đoán thành công tiếp theo bằng \(5/7\).

### Bài 3: Đổi rate và scale

X có phân phối gamma hình dạng 4, rate bằng 2. Viết scale tương ứng, kỳ vọng và phương sai.

**Lời giải:** Scale bằng \(1/2\), kỳ vọng \(4/2=2\), phương sai \(4/2^2=1\).

### Bài 4: Thời gian đến sự kiện thứ hai

Các sự kiện đến theo quá trình Poisson tốc độ 3 sự kiện mỗi phút. T là thời gian đến sự kiện thứ hai. Tìm phân phối của T và \(P(T>1)\).

**Lời giải:**

\[
T\sim\operatorname{Gamma}(2,\text{rate}=3),
\]

\[
P(T>1)=P(N(1)\le1)=e^{-3}(1+3)=4e^{-3}.
\]

### Bài 5: Cập nhật tốc độ

Tốc độ \(\rho\) có phân bố ban đầu \(\operatorname{Gamma}(3,\text{rate}=2)\). Quan sát 5 sự kiện trong 4 đơn vị thời gian theo mô hình Poisson. Tìm phân bố sau cập nhật và trung bình tốc độ.

**Lời giải:**

\[
\rho\mid\text{dữ liệu}\sim\operatorname{Gamma}(8,\text{rate}=6),
\qquad\mathbb E[\rho\mid\text{dữ liệu}]=\frac43.
\]

### Bài 6: Tỷ số gamma

X và Y độc lập, lần lượt có phân phối gamma hình dạng 2 và 5, cùng rate bằng 3. Tìm phân phối của \(X+Y\) và \(X/(X+Y)\).

**Lời giải:**

\[
X+Y\sim\operatorname{Gamma}(7,\text{rate}=3),
\]

\[
\frac{X}{X+Y}\sim\operatorname{Beta}(2,5).
\]

Tổng và tỷ số cũng độc lập. Nếu hai rate không bằng nhau, không được dùng nguyên kết quả này.

## 15. Các điểm cần ghi nhớ

Beta và gamma là hai họ phân phối liên tục với những miền giá trị khác nhau. Beta dùng hai tham số hình dạng để mô tả đại lượng giữa 0 và 1; gamma dùng hình dạng cùng tốc độ hoặc tỉ lệ để mô tả đại lượng dương. Quy ước rate–scale phải được xác định trước khi tính.

Các quan hệ với Bernoulli, nhị thức và Poisson giúp xây dựng mô hình có cấu trúc: beta liên hợp cho xác suất thành công, gamma liên hợp cho tốc độ Poisson, còn gamma hình dạng nguyên mô tả thời gian tới một sự kiện có số thứ tự xác định trong quá trình Poisson.

Tổng và tỷ số của hai biến gamma độc lập cùng tốc độ còn nối hai họ với nhau. Mỗi công thức đi kèm điều kiện về độc lập, tham số và vai trò của đại lượng; giữ những điều kiện đó rõ ràng là cơ sở để suy luận đúng trong các mô hình xác suất của khoa học máy tính.