# Mômen (moment) và hàm sinh xác suất

Kỳ vọng và phương sai tóm tắt một phần hành vi của biến ngẫu nhiên. Muốn mô tả thêm hình dạng phân phối hoặc tính toán với tổng các số đếm, ta cần những công cụ tổ chức thông tin rộng hơn.

**Mômen** là các kỳ vọng của lũy thừa hoặc những biểu thức liên quan của biến ngẫu nhiên. **Hàm sinh xác suất** gói các xác suất của một biến nguyên không âm thành hệ số của một chuỗi lũy thừa. Từ hàm đó, ta có thể đọc lại xác suất, tính các mômen giai thừa và biến bài toán cộng các biến độc lập thành phép nhân hàm.

Bài học tập trung vào biến đếm và các phân phối rời rạc thường gặp, đồng thời làm rõ giới hạn tồn tại của mômen và sự khác biệt giữa hàm sinh xác suất với hàm sinh mômen.

## 1. Mômen thường: kỳ vọng của lũy thừa

Mômen thường bậc \(r\), hay mômen quanh 0, là:

\[
m_r'=\mathbb E[X^r],
\qquad r=1,2,\ldots,
\]

khi kỳ vọng đó được xác định. Nếu muốn mômen hữu hạn theo nghĩa thông thường, điều kiện an toàn là:

\[
\mathbb E[|X|^r]<\infty.
\]

Những trường hợp đầu:

| Bậc | Mômen | Ý nghĩa cơ bản |
|---:|---|---|
| 1 | \(\mathbb E[X]\) | Kỳ vọng |
| 2 | \(\mathbb E[X^2]\) | Trung bình bình phương giá trị |
| 3 | \(\mathbb E[X^3]\) | Thông tin bậc cao về phân phối |

Nếu \(X\) rời rạc:

\[
\mathbb E[X^r]=\sum_x x^rP(X=x).
\]

Nếu \(X\) có mật độ và điều kiện tích phân phù hợp:

\[
\mathbb E[X^r]=\int_{-\infty}^{\infty}x^rf_X(x)\,dx.
\]

Mômen bậc cao nhấn mạnh những giá trị có độ lớn cao hơn. Một xác suất nhỏ ở rất xa có thể ảnh hưởng ít tới mômen bậc nhất nhưng rất mạnh tới mômen bậc hai hoặc bậc cao hơn.

## 2. Mômen trung tâm: đo độ lệch quanh kỳ vọng

Nếu \(\mu=\mathbb E[X]\), mômen trung tâm bậc \(r\) là:

\[
\mu_r=\mathbb E[(X-\mu)^r],
\]

khi tồn tại phù hợp.

Các trường hợp quan trọng:

\[
\mu_1=\mathbb E[X-\mu]=0,
\]

\[
\mu_2=\mathbb E[(X-\mu)^2]=\operatorname{Var}(X).
\]

Liên hệ giữa mômen thường và phương sai:

\[
\boxed{\operatorname{Var}(X)=m_2'-(m_1')^2.}
\]

Mômen trung tâm bậc ba và bậc bốn có thể được dùng để xây dựng thước đo độ lệch và độ nhọn khi các mômen cần thiết hữu hạn và phương sai dương. Không nên diễn giải mọi mômen cao như một chỉ số hình dạng đã được chuẩn hóa: đơn vị và hệ số chuẩn hóa còn phải được xác định.

### 2.1. Đơn vị mômen

Nếu \(X\) đo bằng giây, mômen bậc \(r\) có đơn vị giây mũ \(r\). Hai mômen bậc khác nhau không phải các số cùng đơn vị để so sánh trực tiếp.

Mômen thường phụ thuộc cả vị trí trung tâm lẫn độ phân tán. Mômen trung tâm loại bỏ sự dịch chuyển cố định bằng cách trừ kỳ vọng trước khi lấy lũy thừa.

## 3. Biết vài mômen chưa biết toàn bộ phân phối

Hai biến có thể có cùng kỳ vọng và phương sai nhưng phân phối khác nhau.

Ví dụ:

- \(X\) nhận 0 và 2, mỗi giá trị xác suất \(1/2\).
- \(Y\) nhận 0, 1, 3 với xác suất tương ứng \(1/3,1/2,1/6\).

Ta có:

\[
\mathbb E[X]=1,
\qquad\mathbb E[X^2]=2,
\]

\[
\mathbb E[Y]=\frac12+3\times\frac16=1,
\]

\[
\mathbb E[Y^2]=\frac12+9\times\frac16=2.
\]

Cả hai có phương sai 1. Nhưng:

\[
P(X=1)=0,
\qquad P(Y=1)=\frac12.
\]

Vì vậy kỳ vọng và phương sai không đủ để khôi phục toàn bộ phân phối.

Trong lý thuyết tổng quát, ngay cả việc biết mọi mômen hữu hạn cũng cần điều kiện bổ sung để bảo đảm xác định duy nhất phân phối. Không nên đồng nhất một danh sách mômen với một mô tả phân phối đầy đủ mà bỏ qua phạm vi áp dụng.

Với biến nguyên không âm, hàm sinh xác suất cung cấp một cách mã hóa toàn bộ các xác suất trực tiếp bằng hệ số chuỗi.

## 4. Mômen giai thừa: dạng phù hợp với biến đếm

Với \(r\ge1\), định nghĩa lũy thừa giai thừa giảm:

\[
(X)_r=X(X-1)\cdots(X-r+1).
\]

Mômen giai thừa bậc \(r\) là:

\[
\mathbb E[(X)_r].
\]

Ví dụ:

\[
(X)_1=X,
\]

\[
(X)_2=X(X-1)=X^2-X,
\]

\[
(X)_3=X^3-3X^2+2X.
\]

Do đó:

\[
\boxed{\mathbb E[X^2]=\mathbb E[X(X-1)]+\mathbb E[X].}
\]

Nếu \(X\) là số đối tượng được chọn, \(X(X-1)\) đếm số cặp có thứ tự gồm hai đối tượng khác nhau, còn:

\[
\binom X2=\frac{X(X-1)}2
\]

đếm số cặp không thứ tự. Đây là lý do mômen giai thừa tự nhiên xuất hiện trong phân tích va chạm và đếm các nhóm con.

Với biến nguyên không âm, các biểu thức \((X)_r\) không âm: nếu \(X<r\), tích chứa một thừa số 0; nếu \(X\ge r\), mọi thừa số dương.

## 5. Định nghĩa hàm sinh xác suất

Giả sử:

\[
X\in\{0,1,2,\ldots\},
\qquad p_k=P(X=k).
\]

**Hàm sinh xác suất**, viết tắt là PGF, được định nghĩa bởi:

\[
\boxed{
G_X(s)=\mathbb E[s^X]
=\sum_{k=0}^{\infty}p_ks^k.
}
\]

Trong bài, trước hết xét \(0\le s\le1\). Trên khoảng này, các số hạng không âm và:

\[
0\le p_ks^k\le p_k,
\]

nên chuỗi hội tụ và \(0\le G_X(s)\le1\).

Trong chuỗi lũy thừa, số hạng bậc 0 là hằng số \(p_0\), kể cả tại \(s=0\). Cách viết \(\mathbb E[s^X]\) ở \(s=0\) được hiểu nhất quán theo quy ước số hạng này.

### 5.1. Những giá trị đọc được ngay

\[
\boxed{G_X(0)=P(X=0),}
\]

\[
\boxed{G_X(1)=\sum_{k=0}^{\infty}p_k=1.}
\]

Đặc biệt:

\[
P(X\ge1)=1-G_X(0).
\]

Hàm sinh không phải CDF. Biến \(s\) là biến phụ trợ của chuỗi, không phải một ngưỡng mà \(X\) cần nhỏ hơn.

### 5.2. Tên gọi có ý nghĩa gì?

Hệ số của \(s^k\) chính là xác suất \(P(X=k)\). Hàm “sinh” ra dãy xác suất thông qua các hệ số, chứ không phải một thuật toán trực tiếp tạo số ngẫu nhiên.

Nó cũng là một hàm sinh thường của dãy \((p_0,p_1,p_2,\ldots)\), nhưng có các ràng buộc xác suất: hệ số không âm và tổng bằng 1.

## 6. Khôi phục xác suất từ hàm sinh

Với chuỗi:

\[
G_X(s)=p_0+p_1s+p_2s^2+\cdots,
\]

lấy đạo hàm tại 0 cho:

\[
G_X'(0)=p_1,
\qquad G_X''(0)=2!p_2.
\]

Tổng quát:

\[
\boxed{P(X=k)=\frac{G_X^{(k)}(0)}{k!}.}
\]

Với \(k=0\), hiểu công thức là \(P(X=0)=G_X(0)\).

PGF có chuỗi hội tụ tuyệt đối trên \(|s|<1\), nên có thể lấy đạo hàm từng số hạng trong miền bên trong đó. Vì các hệ số được xác định duy nhất, hai biến nguyên không âm có cùng PGF sẽ có cùng phân phối.

### Ví dụ một đa thức

Cho:

\[
G_X(s)=0{,}2+0{,}5s+0{,}3s^2.
\]

Ta đọc ngay:

\[
P(X=0)=0{,}2,\quad
P(X=1)=0{,}5,\quad
P(X=2)=0{,}3.
\]

Các hệ số không âm và tổng bằng 1, nên đây là một PGF hợp lệ. Một đa thức có giá trị 1 tại \(s=1\) nhưng có hệ số âm không thể là PGF của một biến nguyên không âm.

## 7. Đạo hàm tại 1 cho mômen giai thừa

Với \(0<s<1\), lấy đạo hàm:

\[
G_X'(s)=\sum_{k=1}^{\infty}kp_ks^{k-1}.
\]

Cho \(s\) tiến tới 1 từ bên trái:

\[
\boxed{G_X'(1^-)=\mathbb E[X].}
\]

Tương tự:

\[
G_X''(s)=\sum_{k=2}^{\infty}k(k-1)p_ks^{k-2},
\]

nên:

\[
\boxed{G_X''(1^-)=\mathbb E[X(X-1)].}
\]

Tổng quát:

\[
\boxed{G_X^{(r)}(1^-)=\mathbb E[(X)_r].}
\]

Các giới hạn một phía có thể bằng \(+\infty\). Khi mômen tương ứng hữu hạn, có thể dùng chúng như các đạo hàm biên hữu hạn. Cách viết gọn \(G_X'(1)\) trong các ví dụ sau được hiểu theo giá trị giới hạn phù hợp này.

### 7.1. Phân biệt đạo hàm bậc hai với mômen thường bậc hai

\[
G_X''(1)\ne\mathbb E[X^2]
\]

nói chung. Công thức đúng là:

\[
\boxed{\mathbb E[X^2]=G_X''(1)+G_X'(1).}
\]

Vì vậy, khi mômen bậc hai hữu hạn:

\[
\boxed{
\operatorname{Var}(X)
=G_X''(1)+G_X'(1)-(G_X'(1))^2.
}
\]

Đây là một lỗi dễ mắc: lấy đạo hàm PGF sinh ra giai thừa giảm, không sinh trực tiếp các lũy thừa thông thường.

### 7.2. Kiểm tra trên đa thức ví dụ

Với \(G_X(s)=0{,}2+0{,}5s+0{,}3s^2\):

\[
G_X'(s)=0{,}5+0{,}6s,
\qquad G_X''(s)=0{,}6.
\]

Do đó:

\[
\mathbb E[X]=1{,}1,
\]

\[
\mathbb E[X^2]=0{,}6+1{,}1=1{,}7,
\]

\[
\operatorname{Var}(X)=1{,}7-1{,}1^2=0{,}49.
\]

Có thể đối chiếu bằng cách cộng trực tiếp theo ba xác suất ban đầu.

## 8. PGF của một số phân phối cơ bản

### 8.1. Bernoulli

Nếu \(X\sim\operatorname{Bernoulli}(p)\):

\[
\boxed{G_X(s)=1-p+ps.}
\]

Ta có:

\[
G_X'(1)=p,
\qquad G_X''(1)=0.
\]

Suy ra kỳ vọng \(p\) và phương sai \(p-p^2=p(1-p)\).

Đạo hàm bậc hai bằng 0 vì một biến chỉ nhận 0 và 1 luôn có \(X(X-1)=0\).

### 8.2. Nhị thức

Nếu \(X\sim\operatorname{Binomial}(n,p)\), với \(n\) nguyên không âm, dùng nhị thức Newton:

\[
\begin{aligned}
G_X(s)
&=\sum_{k=0}^{n}\binom nkp^k(1-p)^{n-k}s^k\\
&=(1-p+ps)^n.
\end{aligned}
\]

Vậy:

\[
\boxed{G_X(s)=(1-p+ps)^n.}
\]

Với \(n\ge2\), đạo hàm cho:

\[
G_X'(1)=np,
\qquad G_X''(1)=n(n-1)p^2.
\]

Do đó:

\[
\operatorname{Var}(X)
=n(n-1)p^2+np-n^2p^2
=np(1-p).
\]

Kỳ vọng và phương sai tương tự vẫn đúng cho \(n=0,1\), xử lý trực tiếp đa thức tương ứng.

### 8.3. Poisson

Nếu \(X\sim\operatorname{Poisson}(\lambda)\), \(\lambda\ge0\), dùng chuỗi hàm mũ:

\[
\begin{aligned}
G_X(s)
&=\sum_{k=0}^{\infty}e^{-\lambda}\frac{\lambda^k}{k!}s^k\\
&=e^{-\lambda}e^{\lambda s}\\
&=e^{\lambda(s-1)}.
\end{aligned}
\]

Suy ra:

\[
\boxed{G_X(s)=e^{\lambda(s-1)}.}
\]

Các mômen giai thừa có dạng đặc biệt đơn giản:

\[
\boxed{\mathbb E[(X)_r]=\lambda^r.}
\]

Với bậc một và hai:

\[
\mathbb E[X]=\lambda,
\qquad\mathbb E[X(X-1)]=\lambda^2,
\]

\[
\operatorname{Var}(X)=\lambda^2+\lambda-\lambda^2=\lambda.
\]

### 8.4. Hình học: đếm số lượt đến thành công đầu tiên

Dùng quy ước \(X\in\{1,2,\ldots\}\), với \(0<p\le1\):

\[
P(X=k)=(1-p)^{k-1}p.
\]

Đặt \(q=1-p\). Khi đó:

\[
G_X(s)=\sum_{k=1}^{\infty}pq^{k-1}s^k
=ps\sum_{j=0}^{\infty}(qs)^j,
\]

nên:

\[
\boxed{G_X(s)=\frac{ps}{1-qs}.}
\]

Từ đạo hàm:

\[
G_X'(1)=\frac1p,
\qquad G_X''(1)=\frac{2q}{p^2}.
\]

Vì vậy:

\[
\operatorname{Var}(X)
=\frac{2q}{p^2}+\frac1p-\frac1{p^2}
=\frac q{p^2}.
\]

Nếu thay bằng biến đếm số thất bại trước thành công đầu tiên, giá trị bắt đầu từ 0 và PGF là \(p/(1-qs)\). Phải xác định quy ước trước khi dùng công thức.

## 9. Tổng các biến độc lập biến thành tích PGF

Cho \(X,Y\) nguyên không âm và độc lập. Đặt \(S=X+Y\). Với \(0<s\le1\):

\[
\begin{aligned}
G_S(s)
&=\mathbb E[s^{X+Y}]\\
&=\mathbb E[s^Xs^Y]\\
&=\mathbb E[s^X]\mathbb E[s^Y].
\end{aligned}
\]

Do đó:

\[
\boxed{G_{X+Y}(s)=G_X(s)G_Y(s).}
\]

Giá trị tại 0 cũng phù hợp bằng tính liên tục hoặc xét xác suất \(X+Y=0\).

Độc lập là điều kiện được dùng để tách kỳ vọng của tích. Tính tuyến tính của kỳ vọng không cho phép bước tách này nếu các biến phụ thuộc.

### 9.1. Hệ số tích chính là tích chập xác suất

Nhân hai chuỗi:

\[
G_X(s)G_Y(s)
=\sum_{k=0}^{\infty}
\left(\sum_{i=0}^{k}P(X=i)P(Y=k-i)\right)s^k.
\]

Vì hệ số của \(s^k\) là \(P(X+Y=k)\), ta thu được:

\[
P(X+Y=k)=\sum_{i=0}^{k}P(X=i)P(Y=k-i).
\]

PGF tổ chức phép tích chập bằng đại số của chuỗi lũy thừa.

### 9.2. Tổng Bernoulli độc lập

Nếu \(X_1,\ldots,X_n\) độc lập cùng Bernoulli\((p)\):

\[
G_{\sum_iX_i}(s)
=\prod_{i=1}^{n}(1-p+ps)
=(1-p+ps)^n.
\]

Đây là PGF nhị thức, nên tổng có phân phối nhị thức.

Nếu các tham số là \(p_1,\ldots,p_n\) khác nhau:

\[
G_{\sum_iX_i}(s)=\prod_{i=1}^{n}(1-p_i+p_is).
\]

Không mặc nhiên gọi đó là nhị thức với một tham số chung.

### 9.3. Tổng Poisson độc lập

Nếu \(X,Y\) độc lập, có tham số Poisson \(\lambda,\mu\):

\[
G_{X+Y}(s)
=e^{\lambda(s-1)}e^{\mu(s-1)}
=e^{(\lambda+\mu)(s-1)}.
\]

Do tính duy nhất của PGF:

\[
\boxed{X+Y\sim\operatorname{Poisson}(\lambda+\mu).}
\]

Nếu \(Y=X\), kết luận này sai nói chung: tổng chỉ nhận số chẵn, không giống một Poisson không suy biến. Biết từng biên là Poisson chưa đủ để nhân PGF.

## 10. Phép dịch và nhân giá trị nguyên

Nếu \(c\) là số nguyên không âm:

\[
G_{X+c}(s)=s^cG_X(s).
\]

Nếu \(a\) là số nguyên dương:

\[
G_{aX}(s)=G_X(s^a).
\]

Ví dụ, \(2X\) chỉ nhận giá trị chẵn. Thay \(s\) bằng \(s^2\) làm mọi số mũ trong chuỗi trở thành chẵn, thể hiện đúng miền đầu ra.

Cần phân biệt:

\[
G_{2X}(s)=G_X(s^2)
\]

với:

\[
G_{X_1+X_2}(s)=G_X(s)^2,
\]

trong trường hợp \(X_1,X_2\) là hai bản sao độc lập cùng phân phối với \(X\). Nhân đôi cùng một biến khác với cộng hai biến độc lập.

Nếu một phép biến đổi tạo giá trị âm hoặc không nguyên, PGF chuẩn trên số nguyên không âm không còn là biểu diễn trực tiếp phù hợp. Khi đó phải chọn một công cụ khác hoặc định nghĩa phép mã hóa phù hợp.

## 11. Tổng với số hạng ngẫu nhiên: phép hợp hàm sinh

Cho \(N\) là biến nguyên không âm. Cho \(Y_1,Y_2,\ldots\) độc lập cùng phân phối trên số nguyên không âm, và cả dãy độc lập với \(N\). Đặt:

\[
S=\sum_{i=1}^{N}Y_i,
\]

với tổng rỗng bằng 0 khi \(N=0\).

Khi đã biết \(N=n\), tổng có PGF:

\[
\mathbb E[s^S\mid N=n]=G_Y(s)^n.
\]

Dùng công thức toàn phần theo \(N\):

\[
\begin{aligned}
G_S(s)
&=\sum_{n=0}^{\infty}P(N=n)G_Y(s)^n\\
&=G_N(G_Y(s)).
\end{aligned}
\]

Do đó:

\[
\boxed{G_S(s)=G_N(G_Y(s)).}
\]

Các giả thiết độc lập nêu trên là một phần quan trọng của công thức, không được bỏ qua chỉ vì ta đang làm việc với hàm sinh.

### Ví dụ giữ lại các sự kiện Poisson

Giả sử \(N\sim\operatorname{Poisson}(\lambda)\). Mỗi sự kiện được giữ lại độc lập với xác suất \(p\), độc lập với \(N\). Gọi \(S\) là số sự kiện được giữ.

Mỗi chỉ báo giữ lại là Bernoulli, có PGF \(1-p+ps\). Vì vậy:

\[
\begin{aligned}
G_S(s)
&=\exp\bigl(\lambda((1-p+ps)-1)\bigr)\\
&=\exp\bigl(\lambda p(s-1)\bigr).
\end{aligned}
\]

Suy ra:

\[
S\sim\operatorname{Poisson}(\lambda p).
\]

Kết quả mô tả số lượng sự kiện sau một cơ chế chọn giữ ngẫu nhiên độc lập. Nếu việc giữ lại phụ thuộc số sự kiện hoặc các sự kiện được giữ theo nhóm, cần mô hình hóa lại.

## 12. PGF tồn tại không có nghĩa mọi mômen hữu hạn

Với mọi biến nguyên không âm, PGF luôn xác định trên \([0,1]\), vì \(0\le s^X\le1\). Nhưng các đạo hàm khi tiến tới 1 có thể vô hạn.

Ví dụ, cho \(X\in\{1,2,\ldots\}\) với:

\[
P(X=k)=\frac{c}{k^3},
\]

trong đó:

\[
c=\left(\sum_{k=1}^{\infty}\frac1{k^3}\right)^{-1}.
\]

Khi đó:

\[
\mathbb E[X]=c\sum_{k=1}^{\infty}\frac1{k^2}<\infty,
\]

nhưng:

\[
\mathbb E[X^2]=c\sum_{k=1}^{\infty}\frac1k=+\infty.
\]

PGF vẫn tồn tại, đạo hàm bậc nhất tại biên có giá trị hữu hạn, còn mômen bậc hai vô hạn. Không được thế vào công thức phương sai như thể mọi số hạng đều là số thực hữu hạn.

Đây là lý do cần kiểm tra mômen trước khi suy ra phương sai hoặc các thước đo dùng mômen cao.

## 13. Phân biệt PGF với hàm sinh mômen

**Hàm sinh mômen**, viết tắt là MGF, được định nghĩa bởi:

\[
M_X(t)=\mathbb E[e^{tX}],
\]

tại những \(t\) mà kỳ vọng hữu hạn.

Nếu \(X\) nguyên không âm và biểu thức có nghĩa hữu hạn:

\[
\boxed{M_X(t)=G_X(e^t).}
\]

Hai hàm khác nhau ở biến và loại đạo hàm:

| Đặc điểm | PGF \(G_X(s)\) | MGF \(M_X(t)\) |
|---|---|---|
| Biểu thức | \(\mathbb E[s^X]\) | \(\mathbb E[e^{tX}]\) |
| Phạm vi chuẩn | Biến nguyên không âm | Biến thực, khi kỳ vọng mũ tồn tại |
| Giá trị chuẩn hóa | \(G_X(1)=1\) | \(M_X(0)=1\) |
| Đạo hàm lấy mômen | Tại 1, cho mômen giai thừa | Tại 0, cho mômen thường khi đủ điều kiện |
| Tồn tại hữu hạn tự động? | Có trên \([0,1]\) | Không bảo đảm ở một lân cận của 0 |

Nếu MGF hữu hạn trong một khoảng mở chứa 0, có thể lấy các đạo hàm tại 0 để thu mômen thường:

\[
M_X^{(r)}(0)=\mathbb E[X^r].
\]

Không nhầm công thức này với đạo hàm của PGF. Cũng không suy ra MGF tồn tại tại mọi \(t>0\) chỉ vì PGF tồn tại trên \([0,1]\): khi \(t>0\), đối số \(e^t>1\), nằm ngoài đoạn được bảo đảm hội tụ của PGF.

## 14. Ý nghĩa tính toán trong khoa học máy tính

Nếu một biến có miền hữu hạn, PGF là đa thức. Các hệ số có thể được lưu như một mảng xác suất:

\[
[p_0,p_1,\ldots,p_m].
\]

Khi cộng hai biến độc lập, nhân đa thức chính là tích chập hai mảng. Nhờ vậy, một bài toán phân phối của tổng có thể chuyển thành phép toán trên hệ số.

Ví dụ:

\[
G_X(s)=0{,}5+0{,}5s,
\qquad G_Y(s)=0{,}8+0{,}2s.
\]

Tích là:

\[
G_{X+Y}(s)=0{,}4+0{,}5s+0{,}1s^2.
\]

Tổng nhận 0, 1, 2 với xác suất tương ứng \(0{,}4,0{,}5,0{,}1\).

Nhân trực tiếp hai đa thức có số hệ số lần lượt \(m+1\), \(n+1\) cần \(O((m+1)(n+1))\) phép nhân–cộng theo bậc lớn. Chi phí số học thực tế còn phụ thuộc kiểu số và độ chính xác.

Nếu chỉ cần kỳ vọng và phương sai, đạo hàm tại 1 có thể tránh việc khôi phục mọi hệ số. Nếu cần xác suất điểm hoặc một ngưỡng chính xác, vẫn phải tính các hệ số hoặc dùng một phương pháp phân phối phù hợp.

Với chuỗi vô hạn, việc cắt chuỗi tạo ra phần xác suất còn thiếu. Không chuẩn hóa lại tùy tiện mà quên rằng mình đã thay phân phối bằng một mô hình có điều kiện hoặc một xấp xỉ khác.

## 15. Quy trình giải một bài bằng hàm sinh

1. Xác định biến có nhận số nguyên không âm không.
2. Viết PMF hoặc cơ chế tạo biến, nêu rõ các giả thiết độc lập.
3. Xây PGF bằng tổng \(\sum p_ks^k\), hoặc từ quy tắc tổng, dịch, hợp hàm khi đúng điều kiện.
4. Kiểm tra \(G(0)\), \(G(1)\) và tính không âm của các hệ số.
5. Nếu cần xác suất, đọc hệ số hoặc đạo hàm tại 0.
6. Nếu cần kỳ vọng, mômen giai thừa hoặc phương sai, lấy đạo hàm tại 1 và kiểm tra tính hữu hạn.
7. Phân biệt PGF với MGF và không dùng đạo hàm sai điểm.

Một hàm sinh đẹp về đại số chưa đủ nếu nó được xây từ một giả thiết độc lập không có trong mô hình. Cần kiểm tra bước mô hình hóa trước khi thực hiện phép biến đổi.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| PGF là xác suất \(P(X\le s)\) | Đó là CDF; PGF là kỳ vọng \(s^X\) |
| \(G''(1)=\mathbb E[X^2]\) | Đó là \(\mathbb E[X(X-1)]\); cộng thêm \(G'(1)\) để được mômen thường bậc hai |
| \(G(1)=1\) đủ để là PGF | Còn cần cấu trúc chuỗi với các hệ số xác suất không âm |
| Luôn nhân PGF khi cộng hai biến | Cần độc lập hoặc một cấu trúc phân phối chung cho phép phép tách tương ứng |
| \(G_X(s)^2\) là PGF của \(2X\) | Nó là PGF của tổng hai bản sao độc lập; \(2X\) dùng \(G_X(s^2)\) |
| PGF hữu hạn trên \([0,1]\) nên mọi mômen hữu hạn | Đạo hàm ở biên 1 có thể vô hạn |
| MGF và PGF có cùng công thức đạo hàm | MGF tại 0 sinh mômen thường; PGF tại 1 sinh mômen giai thừa |
| Hai biến có cùng trung bình và phương sai thì cùng phân phối | Các mômen đầu không xác định mọi xác suất |
| Quên quy ước hình học bắt đầu ở 0 hay 1 | Xác định biến đếm thất bại hay đếm tổng số lượt |

## 17. Bài tập tự kiểm tra

### Bài 1: đọc hệ số

Cho \(G_X(s)=1/4+(1/2)s+(1/4)s^3\). Viết các xác suất khác 0 và tìm kỳ vọng.

**Gợi ý lời giải:** \(P(X=0)=1/4\), \(P(X=1)=1/2\), \(P(X=3)=1/4\). Kỳ vọng là \(1/2+3/4=5/4\).

### Bài 2: mômen bậc hai

Với PGF ở Bài 1, tìm \(G_X''(1)\), \(\mathbb E[X^2]\) và phương sai.

**Gợi ý lời giải:** \(G_X''(1)=3/2\). Mômen thường bậc hai bằng \(3/2+5/4=11/4\). Phương sai bằng \(11/4-25/16=19/16\).

### Bài 3: tổng Bernoulli khác tham số

Hai biến độc lập có tham số Bernoulli \(0{,}3\) và \(0{,}6\). Tìm PGF và phân phối của tổng.

**Gợi ý lời giải:** \((0{,}7+0{,}3s)(0{,}4+0{,}6s)=0{,}28+0{,}54s+0{,}18s^2\). Ba hệ số là các xác suất tương ứng 0, 1, 2.

### Bài 4: nhân đôi hay cộng độc lập

Cho \(X\sim\operatorname{Bernoulli}(1/2)\). So sánh PGF của \(2X\) với PGF của \(X_1+X_2\), trong đó \(X_1,X_2\) độc lập cùng phân phối với \(X\).

**Gợi ý lời giải:** PGF của \(2X\) là \((1+s^2)/2\). PGF tổng độc lập là \(((1+s)/2)^2\), có hệ số bậc một dương. Hai phân phối khác nhau.

### Bài 5: số cặp từ Poisson

Nếu \(X\sim\operatorname{Poisson}(\lambda)\), tìm kỳ vọng số cặp không thứ tự trong \(X\) đối tượng.

**Gợi ý lời giải:** \(\mathbb E[\binom X2]=\mathbb E[X(X-1)]/2=\lambda^2/2\).

### Bài 6: nhận diện hàm không hợp lệ

Hàm \(H(s)=0{,}7-0{,}2s+0{,}5s^2\) có \(H(1)=1\). Nó có thể là PGF không?

**Gợi ý lời giải:** Không. Hệ số bậc một bằng \(-0{,}2\) sẽ phải là \(P(X=1)\), vi phạm tính không âm.

## 18. Những điều cần nắm vững

Mômen thường là kỳ vọng của lũy thừa; mômen trung tâm tính quanh kỳ vọng; mômen giai thừa dùng các tích giảm và đặc biệt phù hợp với biến đếm. PGF mã hóa toàn bộ PMF của biến nguyên không âm bằng các hệ số chuỗi.

Đạo hàm PGF tại 0 khôi phục xác suất, còn tại 1 cho mômen giai thừa khi được hiểu với điều kiện tồn tại phù hợp. Phép nhân và hợp PGF giúp xử lý tổng độc lập và tổng ngẫu nhiên, nhưng các giả thiết mô hình phải được giữ rõ trước khi dùng đại số của hàm sinh.
