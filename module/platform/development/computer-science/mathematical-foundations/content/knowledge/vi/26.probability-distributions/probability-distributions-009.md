# Phân phối chuẩn và chuẩn hóa

## 1. Vì sao phân phối chuẩn quan trọng?

Nhiều đại lượng đo lường trong khoa học và kỹ thuật có xu hướng tập trung quanh một mức trung tâm, trong khi các giá trị rất thấp hoặc rất cao xuất hiện ít hơn. Ví dụ có thể là sai số đo, dao động thời gian xử lý khi hệ thống hoạt động ổn định, hoặc chiều cao của một nhóm người trong một quần thể tương đối đồng nhất. Trong những mô hình phù hợp, phân phối chuẩn mô tả dạng biến thiên này bằng hai tham số: trung bình và độ lệch chuẩn.

Phân phối chuẩn còn quan trọng vì nó xuất hiện trong nhiều kết quả xác suất và thống kê, đặc biệt là định lý giới hạn trung tâm. Chuẩn hóa đưa một biến chuẩn bất kỳ về cùng một thang đo chuẩn, nhờ đó ta có thể dùng một bảng xác suất chung để tính xác suất, so sánh giá trị và tìm ngưỡng.

Không phải mọi dữ liệu có dạng chuông đều tuân theo phân phối chuẩn, và không phải mọi đại lượng đo được đều phù hợp với mô hình này. Cần hiểu các giả định trước khi dùng công thức.

## 2. Định nghĩa phân phối chuẩn

Một biến ngẫu nhiên liên tục \(X\) có **phân phối chuẩn** với trung bình \(\mu\) và phương sai \(\sigma^2\), ký hiệu

\[
X\sim\mathcal N(\mu,\sigma^2),
\]

nếu mật độ xác suất của nó là

\[
\boxed{
f_X(x)=\frac{1}{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right),
\quad -\infty<x<\infty
}
\]

trong đó \(\mu\in\mathbb R\) và \(\sigma>0\). Độ lệch chuẩn là \(\sigma\), tức căn bậc hai của phương sai.

Hai tham số có vai trò khác nhau:

- \(\mu\) xác định vị trí tâm của đường cong.
- \(\sigma\) xác định độ phân tán: \(\sigma\) càng lớn thì đường cong càng trải rộng và thấp hơn; \(\sigma\) càng nhỏ thì đường cong càng tập trung quanh \(\mu\).

### 2.1. Hình dạng và tính chất

Đường cong mật độ chuẩn có các đặc điểm:

1. Đối xứng qua đường thẳng \(x=\mu\).
2. Đạt cực đại tại \(x=\mu\), nơi trung bình, trung vị và mode cùng bằng \(\mu\).
3. Tổng diện tích dưới đường cong bằng 1.
4. Hai đuôi kéo dài vô hạn về hai phía; mật độ tiến dần về 0 nhưng không chạm trục hoành tại một giá trị hữu hạn.
5. Điểm uốn nằm tại \(\mu-\sigma\) và \(\mu+\sigma\).

Vì \(X\) là biến liên tục, xác suất tại một điểm đơn lẻ bằng 0:

\[
P(X=\mu)=0.
\]

Xác suất được tính bằng diện tích dưới đường cong trên một khoảng. Chẳng hạn:

\[
P(a\le X\le b)=\int_a^b f_X(x)\,dx.
\]

Với phân phối liên tục, dùng dấu nhỏ hơn hay nhỏ hơn hoặc bằng ở đầu mút không làm thay đổi xác suất.

### 2.2. Vai trò của hai tham số

Hai phân phối chuẩn có cùng \(\mu\) nhưng độ lệch chuẩn khác nhau có cùng tâm, song mức phân tán khác nhau. Hai phân phối có cùng \(\sigma\) nhưng \(\mu\) khác nhau có cùng hình dạng và độ rộng, nhưng nằm ở những vị trí khác nhau.

Ví dụ, nếu thời gian xử lý \(X\sim\mathcal N(100,10^2)\) mili giây, thì trung bình là 100 ms và độ lệch chuẩn là 10 ms. Nếu một hệ thống khác có thời gian \(Y\sim\mathcal N(100,20^2)\), cả hai có cùng mức trung bình nhưng \(Y\) biến động rộng hơn.

## 3. Phân phối chuẩn tắc

Một trường hợp đặc biệt của phân phối chuẩn là **phân phối chuẩn tắc** (*standard normal distribution*), có trung bình 0 và phương sai 1:

\[
\boxed{Z\sim\mathcal N(0,1).}
\]

Mật độ của \(Z\) là

\[
\phi(z)=\frac{1}{\sqrt{2\pi}}e^{-z^2/2}.
\]

Hàm phân phối tích lũy chuẩn tắc được ký hiệu \(\Phi(z)\):

\[
\boxed{
\Phi(z)=P(Z\le z)
=\frac{1}{\sqrt{2\pi}}\int_{-\infty}^{z}e^{-t^2/2}\,dt
}.
\]

Không có biểu thức sơ cấp đơn giản cho tích phân này. Trong thực hành, ta tra bảng chuẩn tắc hoặc dùng máy tính và phần mềm thống kê.

Do tính đối xứng quanh 0:

\[
\boxed{\Phi(-z)=1-\Phi(z).}
\]

Một số giá trị thường dùng:

| \(z\) | \(\Phi(z)=P(Z\le z)\) |
|---:|---:|
| \(-2\) | 0,0228 |
| \(-1,96\) | 0,0250 |
| \(-1\) | 0,1587 |
| \(0\) | 0,5000 |
| \(1\) | 0,8413 |
| \(1,645\) | 0,9500 |
| \(1,96\) | 0,9750 |
| \(2\) | 0,9772 |
| \(3\) | 0,9987 |

Các giá trị trong bảng được làm tròn. Khi cần độ chính xác cao, nên dùng công cụ tính toán với độ chính xác phù hợp.

## 4. Chuẩn hóa biến ngẫu nhiên

### 4.1. Công thức chuẩn hóa

Giả sử

\[
X\sim\mathcal N(\mu,\sigma^2).
\]

Ta định nghĩa biến chuẩn hóa:

\[
\boxed{Z=\frac{X-\mu}{\sigma}.}
\]

Khi đó

\[
\boxed{Z\sim\mathcal N(0,1).}
\]

Phép biến đổi thực hiện hai thao tác:

1. Trừ \(\mu\) để dịch tâm của phân phối về 0.
2. Chia cho \(\sigma\) để đo khoảng cách theo đơn vị độ lệch chuẩn.

Giá trị \(z\) cho biết quan sát \(x\) nằm cách trung bình bao nhiêu độ lệch chuẩn:

\[
z=\frac{x-\mu}{\sigma}.
\]

- \(z>0\): giá trị nằm cao hơn trung bình.
- \(z<0\): giá trị nằm thấp hơn trung bình.
- \(z=0\): giá trị đúng bằng trung bình.

Ví dụ, \(z=2\) nghĩa là giá trị cao hơn trung bình hai độ lệch chuẩn; \(z=-1,5\) nghĩa là thấp hơn trung bình 1,5 độ lệch chuẩn.

### 4.2. Vì sao trung bình và phương sai sau chuẩn hóa là 0 và 1?

Từ tính tuyến tính của kỳ vọng:

\[
E[Z]=E\left[\frac{X-\mu}{\sigma}\right]
=\frac{E[X]-\mu}{\sigma}=0.
\]

Phương sai khi nhân biến với hằng số \(c\) được nhân với \(c^2\). Do đó:

\[
\operatorname{Var}(Z)
=\operatorname{Var}\left(\frac{X-\mu}{\sigma}\right)
=\frac{\operatorname{Var}(X)}{\sigma^2}
=\frac{\sigma^2}{\sigma^2}=1.
\]

Vì \(X\) có phân phối chuẩn và phép biến đổi là tuyến tính, \(Z\) vẫn có phân phối chuẩn. Kết hợp kỳ vọng 0 và phương sai 1, ta được \(Z\sim\mathcal N(0,1)\).

Lưu ý: với một biến ngẫu nhiên bất kỳ có trung bình \(\mu\) và độ lệch chuẩn \(\sigma>0\), phép chuẩn hóa vẫn tạo biến có trung bình 0 và phương sai 1. Nhưng biến sau chuẩn hóa **không nhất thiết có phân phối chuẩn**. Kết luận chuẩn tắc chỉ đúng khi biến ban đầu có phân phối chuẩn.

### 4.3. Chuẩn hóa và đơn vị đo

Giá trị chuẩn hóa không có đơn vị vì tử số và mẫu số cùng mang đơn vị. Do đó ta có thể so sánh hai quan sát thuộc những thang đo khác nhau thông qua số độ lệch chuẩn mà chúng cách trung bình.

Ví dụ, thời gian phản hồi 130 ms trong hệ thống có trung bình 100 ms và độ lệch chuẩn 15 ms có điểm chuẩn hóa:

\[
z=\frac{130-100}{15}=2.
\]

Nếu một chỉ số khác cũng có \(z=2\), giá trị của nó cũng nằm cao hơn trung bình hai độ lệch chuẩn, dù đơn vị và quy mô ban đầu có thể khác.

## 5. Tính xác suất bằng bảng chuẩn tắc

Khi \(X\sim\mathcal N(\mu,\sigma^2)\), chuẩn hóa các ngưỡng về \(Z\sim\mathcal N(0,1)\). Với mọi \(a<b\):

\[
\boxed{
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right)
}.
\]

Các trường hợp thường gặp:

\[
P(X\le a)=\Phi\left(\frac{a-\mu}{\sigma}\right),
\]

\[
P(X>a)=1-\Phi\left(\frac{a-\mu}{\sigma}\right),
\]

\[
P(X<a)=P(X\le a)
\]

do phân phối liên tục.

### 5.1. Ví dụ: xác suất vượt ngưỡng

Giả sử thời gian phản hồi \(X\) của một dịch vụ được mô hình hóa bởi

\[
X\sim\mathcal N(100,15^2)\text{ ms}.
\]

Ta cần tính xác suất một yêu cầu mất hơn 130 ms. Chuẩn hóa ngưỡng:

\[
z=\frac{130-100}{15}=2.
\]

Do đó:

\[
\begin{aligned}
P(X>130)
&=P(Z>2)\\
&=1-\Phi(2)\\
&\approx1-0,9772\\
&=\boxed{0,0228}.
\end{aligned}
\]

Xác suất xấp xỉ 2,28%. Đây là xác suất một yêu cầu riêng lẻ vượt 130 ms theo mô hình đã giả định.

### 5.2. Ví dụ: xác suất nằm trong một khoảng

Vẫn với \(X\sim\mathcal N(100,15^2)\), tính xác suất thời gian phản hồi nằm trong khoảng từ 85 ms đến 115 ms:

\[
z_1=\frac{85-100}{15}=-1,\qquad
z_2=\frac{115-100}{15}=1.
\]

Vì vậy:

\[
\begin{aligned}
P(85\le X\le115)
&=\Phi(1)-\Phi(-1)\\
&\approx0,8413-0,1587\\
&=\boxed{0,6826}.
\end{aligned}
\]

Theo giá trị làm tròn thường dùng, xác suất này xấp xỉ 68,27%.

### 5.3. Ví dụ: xác suất ở phía dưới ngưỡng

Với cùng phân phối, xác suất thời gian phản hồi nhỏ hơn 70 ms là:

\[
z=\frac{70-100}{15}=-2.
\]

Do đó:

\[
P(X<70)=\Phi(-2)\approx0,0228.
\]

Tính đối xứng của phân phối chuẩn cho thấy xác suất thấp hơn trung bình hai độ lệch chuẩn bằng xác suất cao hơn trung bình hai độ lệch chuẩn.

## 6. Quy tắc 68–95–99,7

Đối với phân phối chuẩn, một quy tắc gần đúng hữu ích là:

| Khoảng quanh trung bình | Xác suất xấp xỉ |
|---|---:|
| \(\mu-\sigma\le X\le\mu+\sigma\) | 68% |
| \(\mu-2\sigma\le X\le\mu+2\sigma\) | 95% |
| \(\mu-3\sigma\le X\le\mu+3\sigma\) | 99,7% |

Quy tắc này thường được gọi là quy tắc thực nghiệm 68–95–99,7. Các xác suất chính xác hơn lần lượt xấp xỉ 68,27%, 95,45% và 99,73%.

Với ví dụ thời gian phản hồi có \(\mu=100\) ms và \(\sigma=15\) ms:

- Khoảng một độ lệch chuẩn: 85–115 ms.
- Khoảng hai độ lệch chuẩn: 70–130 ms.
- Khoảng ba độ lệch chuẩn: 55–145 ms.

Theo mô hình chuẩn, khoảng 95% yêu cầu có thời gian phản hồi trong khoảng 70–130 ms. Đây là mô tả xác suất theo mô hình; không có nghĩa mọi mẫu dữ liệu hữu hạn đều phải có đúng 95% quan sát nằm trong khoảng này.

## 7. Tìm ngưỡng từ xác suất

Đôi khi ta biết xác suất cần đạt và muốn tìm ngưỡng tương ứng. Nếu \(X\sim\mathcal N(\mu,\sigma^2)\) và cần tìm phân vị bậc \(p\), ta tìm \(z_p\) thỏa mãn

\[
\Phi(z_p)=p.
\]

Khi đó phân vị của \(X\) là

\[
\boxed{x_p=\mu+\sigma z_p.}
\]

Ví dụ, phân vị 95% của thời gian phản hồi \(X\sim\mathcal N(100,15^2)\) là:

\[
x_{0,95}=100+15(1,645)\approx124,675\text{ ms}.
\]

Theo mô hình, khoảng 95% thời gian phản hồi không vượt quá xấp xỉ 124,7 ms; khoảng 5% vượt ngưỡng đó.

Nếu bài toán hỏi ngưỡng để chỉ có 5% giá trị nằm **bên dưới** ngưỡng, ta dùng \(z_{0,05}\approx-1,645\), không dùng \(+1,645\). Cần xác định rõ xác suất nằm bên trái hay bên phải trước khi tra bảng.

## 8. Phép biến đổi tuyến tính của biến chuẩn

Nếu

\[
X\sim\mathcal N(\mu,\sigma^2)
\]

và \(a,b\) là các hằng số với \(a\ne0\), thì

\[
\boxed{aX+b\sim\mathcal N(a\mu+b,a^2\sigma^2).}
\]

Độ lệch chuẩn mới là \(|a|\sigma\). Nếu \(a<0\), phép biến đổi còn đảo chiều trục giá trị, nhưng phân phối vẫn là chuẩn.

Chuẩn hóa là trường hợp đặc biệt với \(a=1/\sigma\), \(b=-\mu/\sigma\). Phép biến đổi tuyến tính cũng hữu ích khi đổi đơn vị hoặc tính tổng có trọng số của một biến chuẩn.

Nếu \(X_1,\ldots,X_n\) độc lập và mỗi biến có phân phối chuẩn, tổng có trọng số

\[
S=\sum_{i=1}^{n}a_iX_i+b
\]

cũng có phân phối chuẩn, với

\[
E[S]=\sum_{i=1}^{n}a_i\mu_i+b,
\qquad
\operatorname{Var}(S)=\sum_{i=1}^{n}a_i^2\sigma_i^2.
\]

Điều kiện độc lập giúp phương sai tổng không có các số hạng hiệp phương sai. Nếu các biến phụ thuộc, cần cộng thêm các số hạng \(2a_ia_j\operatorname{Cov}(X_i,X_j)\); tổng vẫn chuẩn trong một số mô hình chuẩn đa biến, nhưng không thể kết luận chỉ từ việc từng biến riêng lẻ có phân phối chuẩn.

## 9. Phân phối chuẩn và định lý giới hạn trung tâm

Một lý do phân phối chuẩn xuất hiện thường xuyên là định lý giới hạn trung tâm. Ở dạng cơ bản, nếu \(X_1,\ldots,X_n\) độc lập, cùng phân phối, có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2>0\), thì khi \(n\) đủ lớn, phân phối của trung bình mẫu

\[
\overline X_n=\frac{1}{n}\sum_{i=1}^{n}X_i
\]

sau chuẩn hóa

\[
\frac{\overline X_n-\mu}{\sigma/\sqrt n}
\]

xấp xỉ phân phối chuẩn tắc.

Định lý này nói về phân phối xấp xỉ của tổng hoặc trung bình khi số lượng biến độc lập đủ lớn dưới các điều kiện phù hợp. Nó không nói rằng dữ liệu gốc phải có phân phối chuẩn. Mức độ chính xác của xấp xỉ phụ thuộc vào phân phối ban đầu, kích thước mẫu và các điều kiện áp dụng.

Không nên dùng định lý giới hạn trung tâm như lý do để khẳng định mọi đại lượng trong hệ thống đều chuẩn, đặc biệt khi dữ liệu lệch mạnh, có đuôi nặng, phụ thuộc hoặc có quá nhiều giá trị ngoại lệ.

## 10. Khi nào mô hình chuẩn phù hợp?

Trước khi áp dụng phân phối chuẩn, cần xem xét:

1. Đại lượng có thể nhận giá trị trên một miền liên tục phù hợp hay không. Mô hình chuẩn có miền xác định toàn bộ trục số thực, nên không phù hợp trực tiếp với đại lượng luôn không âm nếu xác suất gán cho vùng âm là đáng kể.
2. Dữ liệu có hình dạng gần đối xứng, một đỉnh và tập trung quanh trung bình hay không.
3. Trung bình và độ lệch chuẩn có ổn định trong nhóm dữ liệu đang xét hay không.
4. Các quan sát có độc lập hoặc thỏa mãn giả định phụ thuộc mà mô hình yêu cầu hay không.
5. Có cơ chế tạo dữ liệu hoặc cơ sở lý thuyết hỗ trợ giả định chuẩn hay không.

Trong khoa học máy tính, thời gian phản hồi thường lệch phải vì phần lớn yêu cầu nhanh nhưng một số ít yêu cầu rất chậm. Khi đó phân phối chuẩn có thể không mô tả tốt phần đuôi. Có thể cần xem xét phân phối log-normal, gamma hoặc mô hình khác tùy dữ liệu.

Một biểu đồ histogram, biểu đồ Q–Q và kiểm tra phần dư có thể hỗ trợ đánh giá hình dạng phân phối. Không nên chỉ dựa vào trung bình và độ lệch chuẩn để quyết định dữ liệu có chuẩn hay không.

## 11. Quy trình giải bài toán phân phối chuẩn

Khi gặp một bài toán với \(X\sim\mathcal N(\mu,\sigma^2)\), hãy làm theo trình tự:

1. Ghi rõ \(\mu\), \(\sigma^2\) và suy ra \(\sigma=\sqrt{\sigma^2}\). Tránh nhầm phương sai với độ lệch chuẩn.
2. Xác định câu hỏi là xác suất bên trái, bên phải, trong một khoảng hay tìm phân vị.
3. Chuẩn hóa từng ngưỡng bằng \(z=(x-\mu)/\sigma\).
4. Dùng \(\Phi(z)\), tính đối xứng \(\Phi(-z)=1-\Phi(z)\), hoặc hiệu hai giá trị CDF để tính xác suất.
5. Kiểm tra kết quả nằm trong \([0,1]\) và có đúng chiều: xác suất bên phải là phần bù của CDF bên trái.
6. Diễn giải kết quả trong đơn vị và ngữ cảnh của bài toán.
7. Xem xét liệu giả định phân phối chuẩn có hợp lý với đại lượng đang mô hình hóa hay không.

## 12. Bài tập tự kiểm tra

**Bài 1.** Cho \(X\sim\mathcal N(50,4^2)\). Chuẩn hóa giá trị \(x=58\).

Ta có

\[
z=\frac{58-50}{4}=2.
\]

Giá trị 58 cao hơn trung bình hai độ lệch chuẩn.

**Bài 2.** Cho \(Z\sim\mathcal N(0,1)\). Tính \(P(Z\le1)\) và \(P(Z>1)\).

Tra bảng: \(\Phi(1)\approx0,8413\). Do đó

\[
P(Z\le1)=0,8413,\qquad
P(Z>1)=1-0,8413=0,1587.
\]

**Bài 3.** Thời gian xử lý \(X\sim\mathcal N(200,20^2)\) ms. Tính xác suất thời gian nằm trong khoảng 180–220 ms.

Chuẩn hóa hai đầu mút:

\[
z_1=\frac{180-200}{20}=-1,\qquad
z_2=\frac{220-200}{20}=1.
\]

Vậy

\[
P(180\le X\le220)
=\Phi(1)-\Phi(-1)
\approx0,8413-0,1587=0,6826.
\]

Xác suất xấp xỉ 68,27%.

**Bài 4.** Một biến chuẩn có trung bình 80 và độ lệch chuẩn 5. Tìm ngưỡng phân vị 95%, biết \(z_{0,95}\approx1,645\).

\[
x_{0,95}=80+5(1,645)=88,225.
\]

Khoảng 95% giá trị không vượt quá 88,225 theo mô hình.

**Bài 5.** Nếu \(X\) có trung bình 10 và độ lệch chuẩn 2 nhưng không có phân phối chuẩn, biến \(Z=(X-10)/2\) có chắc chắn là chuẩn tắc không?

Không. Chuẩn hóa bảo đảm \(E[Z]=0\) và \(\operatorname{Var}(Z)=1\), nhưng hình dạng phân phối không tự trở thành chuẩn. Cần biết thêm rằng \(X\) có phân phối chuẩn mới kết luận \(Z\sim\mathcal N(0,1)\).

Các bài tập kiểm tra cách chuẩn hóa, đọc CDF, tính xác suất khoảng, tìm phân vị và hiểu giới hạn của phép chuẩn hóa.
