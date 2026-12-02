# Phân phối chuẩn và chuẩn hóa

Khi đo một đại lượng có nhiều tác động nhỏ, kết quả có thể tập trung quanh một giá trị trung tâm và giảm dần về hai phía. Phân phối chuẩn là một mô hình quan trọng cho dạng biến động đó. Nó cũng xuất hiện trong phân tích tổng và trung bình của nhiều biến ngẫu nhiên.

Để tính xác suất với những trung bình và độ lệch chuẩn khác nhau, ta đưa đại lượng về cùng một thang đo bằng phép **chuẩn hóa**. Tuy nhiên, đưa dữ liệu về trung bình 0 và phương sai 1 không tự biến mọi phân phối thành phân phối chuẩn. Đây là sự phân biệt cần giữ xuyên suốt bài học.

## 1. Định nghĩa phân phối chuẩn

Một biến ngẫu nhiên thực X có phân phối chuẩn với trung bình \(\mu\) và phương sai \(\sigma^2\), ký hiệu:

\[
X\sim\mathcal N(\mu,\sigma^2),
\]

khi có mật độ:

\[
\boxed{
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right),
\qquad x\in\mathbb R,
}
\]

với \(\mu\in\mathbb R\), \(\sigma>0\).

Các tham số có ý nghĩa:

- \(\mu=\mathbb E[X]\): vị trí trung tâm.
- \(\sigma^2=\operatorname{Var}(X)\): phương sai.
- \(\sigma\): độ lệch chuẩn, cùng đơn vị với X.

Trong bài này, tham số thứ hai của \(\mathcal N(\mu,\sigma^2)\) luôn là **phương sai**. Nếu viết \(X\sim\mathcal N(100,225)\), độ lệch chuẩn là 15, không phải 225.

Khi dùng công cụ tính toán, cần kiểm tra giao diện nhận phương sai hay độ lệch chuẩn. Cách ký hiệu toán học của bài không tự xác định cách truyền tham số của mọi công cụ.

### 1.1. Hình dạng và vai trò tham số

Mật độ đối xứng qua \(x=\mu\). Với phân phối chuẩn, trung bình, trung vị và vị trí đạt mật độ lớn nhất đều bằng \(\mu\).

Đổi \(\mu\) làm đường mật độ dịch sang trái hoặc phải. Tăng \(\sigma\) làm phân phối trải rộng hơn và đỉnh thấp hơn; giảm \(\sigma\) làm nó tập trung hơn quanh trung tâm. Tổng diện tích dưới đường mật độ luôn bằng 1.

Phân phối chuẩn có giá trị trên toàn trục thực. Với một đại lượng chỉ có thể không âm, mô hình chuẩn cần được hiểu như một xấp xỉ thích hợp nếu phần xác suất ở vùng không thể xảy ra đủ nhỏ đối với mục đích nghiên cứu.

## 2. Mật độ khác với xác suất tại một điểm

X là biến liên tục nên:

\[
P(X=x)=0
\]

với mọi số thực x. Xác suất của một khoảng được tính bằng diện tích:

\[
\boxed{P(a\le X\le b)=\int_a^b f_X(x)\,dx.}
\]

Do các điểm riêng lẻ có xác suất 0, trong mô hình chuẩn:

\[
P(a<X<b)=P(a\le X\le b).
\]

Điều này khác với biến rời rạc, nơi một điểm biên có thể chứa khối xác suất dương.

Giá trị \(f_X(x)\) là độ cao mật độ, không phải \(P(X=x)\). Mật độ có thể lớn hơn 1 mà vẫn hợp lệ, vì đại lượng phải nằm trong \([0,1]\) là diện tích xác suất. Ví dụ, với \(\sigma=0.1\), mật độ tại trung tâm xấp xỉ 3.989, nhưng tổng diện tích vẫn bằng 1.

Nếu X đo bằng giây, mật độ có đơn vị nghịch đảo giây; khi nhân với độ dài theo giây trong tích phân, ta thu được xác suất không có đơn vị.

## 3. Phân phối chuẩn tắc

Phân phối chuẩn tắc, hay chuẩn tiêu chuẩn, là:

\[
Z\sim\mathcal N(0,1).
\]

Mật độ chuẩn tắc được ký hiệu:

\[
\boxed{\varphi(z)=\frac1{\sqrt{2\pi}}e^{-z^2/2}.}
\]

Hàm phân phối tích lũy là:

\[
\boxed{
\Phi(z)=P(Z\le z)=\int_{-\infty}^{z}\varphi(u)\,du.
}
\]

Cần phân biệt \(\varphi\), mật độ, với \(\Phi\), xác suất tích lũy. Các xác suất được tính bằng bảng chuẩn, tích phân số hoặc công cụ tính CDF; không có nguyên hàm sơ cấp thông thường cho mật độ chuẩn.

Do đối xứng:

\[
\Phi(0)=\frac12,
\]

\[
\boxed{\Phi(-z)=1-\Phi(z).}
\]

Một số giá trị thường dùng:

| z | \(\Phi(z)\), xấp xỉ |
|---|---:|
| 0 | 0.5000 |
| 1 | 0.8413 |
| 1.5 | 0.9332 |
| 1.645 | 0.9500 |
| 1.96 | 0.9750 |
| 2 | 0.9772 |
| 2.326 | 0.9900 |
| 3 | 0.9987 |

Các số trong bảng đã làm tròn, nên kết quả xác suất suy ra từ bảng cũng là xấp xỉ.

## 4. Chuẩn hóa một biến có phân phối chuẩn

Nếu:

\[
X\sim\mathcal N(\mu,\sigma^2),
\]

thì:

\[
\boxed{Z=\frac{X-\mu}{\sigma}\sim\mathcal N(0,1).}
\]

Phép trừ \(\mu\) đưa trung tâm về 0; phép chia cho \(\sigma\) đo độ lệch theo số độ lệch chuẩn.

Một giá trị:

\[
z=\frac{x-\mu}{\sigma}
\]

thường được gọi là điểm chuẩn hóa, hay z-score. Nếu z bằng 2, x cao hơn trung bình đúng hai độ lệch chuẩn. Nếu z bằng \(-1.5\), x thấp hơn trung bình một độ lệch chuẩn rưỡi.

### 4.1. Vì sao phép biến đổi cho chuẩn tắc?

Ta có \(X=\mu+\sigma Z\), với \(\sigma>0\). Công thức đổi biến mật độ cho:

\[
\begin{aligned}
f_Z(z)
&=\sigma f_X(\mu+\sigma z)\\
&=\frac1{\sqrt{2\pi}}e^{-z^2/2}\\
&=\varphi(z).
\end{aligned}
\]

Vì vậy mọi phân phối chuẩn với tham số khác nhau đều có thể được quy về cùng một CDF \(\Phi\).

### 4.2. Chuẩn hóa đúng đơn vị

Phải chia cho độ lệch chuẩn \(\sigma\), không phải phương sai \(\sigma^2\). X và \(\mu\) cùng đơn vị; \(\sigma\) cũng cùng đơn vị, nên z-score không có đơn vị.

Nếu đổi X từ mili giây sang giây, đồng thời đổi cả \(\mu\) và \(\sigma\), z-score giữ nguyên. Nếu chỉ đổi một trong ba đại lượng, phép chuẩn hóa sẽ sai.

Trường hợp \(\sigma=0\) là một biến hằng theo nghĩa gần như chắc chắn, không có mật độ chuẩn như trên và không thể chuẩn hóa bằng cách chia cho \(\sigma\).

## 5. Công thức tính xác suất sau chuẩn hóa

Vì \(\sigma>0\), các bất đẳng thức giữ chiều khi chia cho \(\sigma\):

\[
\boxed{
P(X\le b)=\Phi\left(\frac{b-\mu}{\sigma}\right).
}
\]

Đuôi phải:

\[
\boxed{
P(X>b)=1-\Phi\left(\frac{b-\mu}{\sigma}\right).
}
\]

Một khoảng:

\[
\boxed{
P(a\le X\le b)
=\Phi\left(\frac{b-\mu}{\sigma}\right)
-\Phi\left(\frac{a-\mu}{\sigma}\right).
}
\]

Không lấy trực tiếp \(\Phi(b)-\Phi(a)\) nếu a, b chưa nằm trên thang chuẩn tắc.

### 5.1. Ví dụ thời gian xử lý

Giả sử trong một mô hình minh họa, thời gian xử lý T tính bằng mili giây được xấp xỉ bởi:

\[
T\sim\mathcal N(100,15^2).
\]

Đây là giả định mô hình, không phải tính chất mặc định của mọi hệ thống xử lý.

Xác suất vượt 130 mili giây:

\[
z=\frac{130-100}{15}=2,
\]

\[
P(T>130)=1-\Phi(2)\approx0.0228.
\]

Xác suất nằm từ 85 đến 115 mili giây:

\[
\begin{aligned}
P(85\le T\le115)
&=\Phi(1)-\Phi(-1)\\
&=2\Phi(1)-1\\
&\approx0.6827.
\end{aligned}
\]

Xác suất không vượt 122.5 mili giây:

\[
P(T\le122.5)=\Phi(1.5)\approx0.9332.
\]

Ba bài toán dùng cùng CDF chuẩn tắc, sau khi chuyển đúng các ngưỡng về z-score.

## 6. Quy tắc 68–95–99.7

Với phân phối chuẩn, các khoảng đối xứng quanh trung bình có xác suất gần:

| Khoảng | Xác suất bên trong | Xác suất bên ngoài |
|---|---:|---:|
| \(\mu\pm\sigma\) | 0.6827 | 0.3173 |
| \(\mu\pm2\sigma\) | 0.9545 | 0.0455 |
| \(\mu\pm3\sigma\) | 0.9973 | 0.0027 |

Chẳng hạn:

\[
P(|X-\mu|\le2\sigma)=P(|Z|\le2)\approx0.9545.
\]

Cách gọi “68–95–99.7” là một quy tắc làm tròn. Khoảng hai độ lệch chuẩn có xác suất khoảng 95.45%, không phải chính xác 95%.

Tính đối xứng chia đều phần xác suất ngoài khoảng cho hai đuôi. Với ba độ lệch chuẩn, tổng hai đuôi khoảng 0.0027, nên một đuôi khoảng 0.00135.

Các tỉ lệ này là tính chất của phân phối chuẩn. Không áp dụng chúng cho mọi dữ liệu chỉ vì đã tính được trung bình và độ lệch chuẩn.

## 7. Đi ngược từ xác suất đến ngưỡng: phân vị

Cho \(0<\alpha<1\). Phân vị bậc \(\alpha\) của chuẩn tắc là số \(z_\alpha\) thỏa:

\[
\Phi(z_\alpha)=\alpha.
\]

Khi đó phân vị của X là:

\[
\boxed{x_\alpha=\mu+\sigma z_\alpha.}
\]

### 7.1. Ngưỡng một phía

Muốn có ngưỡng b sao cho \(P(X\le b)=0.95\), dùng \(z_{0.95}\approx1.645\):

\[
b=\mu+1.645\sigma.
\]

Trong ví dụ thời gian xử lý:

\[
b\approx100+1.645\cdot15\approx124.7\text{ ms}.
\]

Phân vị 99% dùng \(z_{0.99}\approx2.326\), cho ngưỡng khoảng 134.9 ms.

### 7.2. Khoảng hai phía đối xứng

Muốn khoảng trung tâm chứa xác suất \(1-\alpha\), mỗi đuôi có xác suất \(\alpha/2\). Khoảng là:

\[
\boxed{
\mu\pm z_{1-\alpha/2}\sigma.
}
\]

Với xác suất trung tâm 95%, \(z_{0.975}\approx1.96\). Trong ví dụ:

\[
100\pm1.96\cdot15=[70.6,129.4]\text{ ms}.
\]

Ngưỡng trên một phía 95% dùng 1.645, còn khoảng trung tâm hai phía 95% dùng 1.96. Việc chọn hệ số phụ thuộc câu hỏi đang chia xác suất vào một đuôi hay hai đuôi.

Khoảng trên mô tả giá trị của T khi các tham số mô hình đã được cho. Việc ước lượng một tham số chưa biết từ dữ liệu là một bài toán suy luận thống kê riêng.

## 8. Chuẩn hóa không tự tạo ra phân phối chuẩn

Với bất kỳ biến X có kỳ vọng \(\mu\), phương sai hữu hạn \(\sigma^2>0\), phép biến đổi:

\[
Z=\frac{X-\mu}{\sigma}
\]

luôn cho:

\[
\mathbb E[Z]=0,\qquad\operatorname{Var}(Z)=1.
\]

Nhưng hai mômen này không xác định toàn bộ phân phối. Nếu X không chuẩn, Z nói chung cũng không chuẩn.

Ví dụ, X nhận 0 và 1 với xác suất bằng nhau. Khi đó:

\[
\mu=\frac12,\qquad\sigma=\frac12,
\]

nên:

\[
Z=2X-1.
\]

Z chỉ nhận \(-1\) và 1, mỗi giá trị xác suất \(1/2\). Nó có trung bình 0 và phương sai 1, nhưng là biến rời rạc, không thể có phân phối chuẩn tắc liên tục.

Phép chuẩn hóa dịch và đổi thang đo. Nó giữ lại những đặc điểm như tính rời rạc, độ lệch hoặc quan hệ phụ thuộc; không thực hiện một phép biến đổi hình dạng tùy ý để tạo đường cong chuẩn.

### 8.1. Chuẩn hóa dữ liệu hữu hạn

Với các quan sát \(x_1,\ldots,x_n\), người ta có thể tính:

\[
z_i=\frac{x_i-\bar x}{s},
\]

với \(\bar x\) là trung bình mẫu và \(s>0\) là một độ lệch chuẩn được tính theo quy ước đã chọn.

Các giá trị này đo độ lệch so với trung tâm và thang đo của dữ liệu mẫu. Chúng không phải bằng chứng dữ liệu ban đầu có phân phối chuẩn; cũng không tự biến mỗi quan sát thành một biến chuẩn tắc với các tham số mô hình đã biết.

Khi so sánh hai tập dữ liệu hoặc áp dụng phép đổi thang đo cho dữ liệu mới, phải nói rõ dùng bộ tham số nào. Chuẩn hóa mỗi nhóm bằng trung bình riêng làm thay đổi ý nghĩa của việc so sánh vị trí giữa các nhóm.

## 9. Biến đổi affine và tổng các biến chuẩn

### 9.1. Biến đổi affine của một biến chuẩn

Nếu \(X\sim\mathcal N(\mu,\sigma^2)\) và a, b là các hằng số, với \(a\ne0\), thì:

\[
\boxed{aX+b\sim\mathcal N(a\mu+b,a^2\sigma^2).}
\]

Độ lệch chuẩn mới là \(|a|\sigma\). Hệ số góc âm đảo chiều trục nhưng vẫn cho một phân phối chuẩn vì hình dạng đối xứng.

Nếu \(a=0\), biến đổi cho một hằng số b; nó không có mật độ chuẩn với độ lệch chuẩn dương như định nghĩa chính của bài.

### 9.2. Tổng các biến chuẩn độc lập

Cho \(X_1,\ldots,X_n\) độc lập, với:

\[
X_i\sim\mathcal N(\mu_i,\sigma_i^2).
\]

Với các hệ số cố định \(a_i\) và b, tổ hợp không hằng:

\[
S=b+\sum_{i=1}^{n}a_iX_i
\]

có phân phối:

\[
\boxed{
S\sim\mathcal N\left(
 b+\sum_i a_i\mu_i,
 \sum_i a_i^2\sigma_i^2
\right).
}
\]

Các phương sai được cộng theo bình phương hệ số, không cộng các độ lệch chuẩn.

Ví dụ, thời gian hai giai đoạn độc lập được mô hình hóa bởi:

\[
X\sim\mathcal N(100,15^2),
\qquad Y\sim\mathcal N(50,10^2).
\]

Nếu tổng thời gian là \(T=X+Y\), thì:

\[
T\sim\mathcal N(150,325),
\qquad\sigma_T=\sqrt{325}\approx18.03.
\]

Không lấy độ lệch chuẩn bằng \(15+10=25\).

Nếu các thành phần phụ thuộc, phương sai tổng còn có các hiệp phương sai. Hơn nữa, việc mỗi thành phần riêng có phân phối chuẩn chưa đủ để kết luận mọi tổ hợp tuyến tính đều chuẩn; một điều kiện đủ khác là cả vectơ có phân phối chuẩn đồng thời. Phải giữ đúng giả định của công thức đang dùng.

## 10. Trung bình mẫu và vai trò của định lý giới hạn trung tâm

Nếu \(X_1,\ldots,X_n\) độc lập, cùng có phân phối \(\mathcal N(\mu,\sigma^2)\), trung bình:

\[
\bar X=\frac1n\sum_{i=1}^{n}X_i
\]

có phân phối chuẩn chính xác:

\[
\boxed{\bar X\sim\mathcal N\left(\mu,\frac{\sigma^2}{n}\right).}
\]

Độ lệch chuẩn của trung bình là \(\sigma/\sqrt n\). Khi chuẩn hóa trung bình, mẫu số tương ứng là:

\[
\boxed{
Z_{\bar X}=\frac{\bar X-\mu}{\sigma/\sqrt n}.
}
\]

Không dùng nguyên độ lệch chuẩn của một quan sát riêng để chuẩn hóa trung bình của n quan sát.

Ví dụ, với mô hình thời gian \(\mathcal N(100,15^2)\), trung bình của 25 lượt độc lập có độ lệch chuẩn:

\[
\frac{15}{\sqrt{25}}=3\text{ ms}.
\]

Do đó:

\[
P(\bar X>106)=P(Z>2)\approx0.0228.
\]

Đây là xác suất về trung bình 25 lượt, khác với xác suất một lượt riêng lẻ vượt 106 ms.

### 10.1. Khi các quan sát ban đầu không chuẩn

Trong trường hợp các biến độc lập, cùng phân phối, có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2>0\), định lý giới hạn trung tâm cho:

\[
\frac{\bar X-\mu}{\sigma/\sqrt n}
\ \xrightarrow{\text{phân phối}}\ \mathcal N(0,1)
\qquad\text{khi }n\to\infty.
\]

Nó giải thích vì sao chuẩn có thể xấp xỉ phân phối của tổng hoặc trung bình, ngay cả khi một quan sát ban đầu không chuẩn.

Định lý không nói các dữ liệu ban đầu dần biến thành chuẩn. Mức xấp xỉ ở một n hữu hạn phụ thuộc hình dạng phân phối, phần đuôi và các điều kiện mô hình; không có một cỡ mẫu cố định bảo đảm chính xác cho mọi bài toán.

Nếu các lượt chạy phụ thuộc nhau, công thức \(\sigma/\sqrt n\) và phiên bản định lý trên không được áp dụng tự động. Các lượt cùng chịu tải chung hoặc trạng thái chung có thể cần một mô hình phụ thuộc riêng.

## 11. Khi dùng mô hình chuẩn cần xác định điều gì?

Trước một bài toán xác suất, nên xác định:

1. Đại lượng là một quan sát, một tổng, một hiệu hay một trung bình?
2. Phân phối chuẩn là giả định chính xác hay một xấp xỉ?
3. Các tham số cho sẵn là trung bình, phương sai hay độ lệch chuẩn?
4. Những đại lượng được cộng có độc lập hoặc có cấu trúc chuẩn đồng thời không?
5. Câu hỏi là đuôi trái, đuôi phải, khoảng trung tâm hay phân vị?

Trong bài toán máy tính, nhiều thời gian chờ hoặc chi phí có thể lệch phải, có đuôi dài hoặc bị giới hạn bởi cơ chế riêng. Một đường mật độ trông cân đối ở vùng giữa chưa bảo đảm xác suất đuôi rất xa được mô tả tốt bằng chuẩn.

Chuẩn hóa giúp viết câu hỏi trên một thang chung; lựa chọn phân phối vẫn phải dựa vào mô hình và dữ liệu phù hợp. Nếu bài toán đã giả sử chuẩn, có thể dùng giả thiết đó để tính mà không cần mở thêm một quy trình kiểm định.

## 12. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đọc tham số thứ hai trong \(\mathcal N(\mu,\sigma^2)\) như độ lệch chuẩn | Dùng sai thang đo | Lấy căn phương sai để có \(\sigma\) |
| Chuẩn hóa bằng cách chia cho \(\sigma^2\) | Sai đơn vị và sai phân phối | Chia cho \(\sigma\) |
| Dùng \(\varphi(z)\) thay \(\Phi(z)\) để tính xác suất tích lũy | Nhầm mật độ với diện tích | Dùng CDF hoặc tích phân |
| Quên lấy phần bù ở đuôi phải | Tính phần bên trái ngưỡng | Dùng \(1-\Phi(z)\) |
| Dùng 1.96 cho mọi yêu cầu 95% | Chưa phân biệt một phía và hai phía | Phân bổ đúng xác suất ở từng đuôi |
| Coi mọi biến có trung bình 0, phương sai 1 là chuẩn tắc | Hai mômen không xác định phân phối | Kiểm tra giả định hình dạng phân phối |
| Cộng độ lệch chuẩn của các biến độc lập | Công thức đúng cộng phương sai | Tính tổng các phương sai rồi lấy căn |
| Chuẩn hóa trung bình bằng \(\sigma\) | Nhầm thang biến động của quan sát với trung bình | Dùng \(\sigma/\sqrt n\) theo đúng giả định |
| Coi quy tắc 68–95–99.7 đúng cho mọi dữ liệu | Quy tắc thuộc phân phối chuẩn | Giữ điều kiện phân phối khi áp dụng |

## 13. Bài tập tự kiểm tra

### Bài 1: Đọc đúng tham số

Cho \(X\sim\mathcal N(50,16)\). Tìm độ lệch chuẩn và tính xấp xỉ \(P(X\le54)\).

**Lời giải:** \(\sigma=4\). Chuẩn hóa ngưỡng:

\[
z=\frac{54-50}{4}=1.
\]

Do đó \(P(X\le54)=\Phi(1)\approx0.8413\).

### Bài 2: Hai đuôi đối xứng

Với \(Z\sim\mathcal N(0,1)\), tính xấp xỉ \(P(Z<-1.5)\) và \(P(|Z|>1.96)\).

**Lời giải:**

\[
P(Z<-1.5)=1-\Phi(1.5)\approx0.0668,
\]

\[
P(|Z|>1.96)=2(1-\Phi(1.96))\approx0.05.
\]

### Bài 3: Phân vị một phía

Một biến chuẩn có trung bình 80 và độ lệch chuẩn 8. Tìm ngưỡng mà khoảng 95% giá trị không vượt quá.

**Lời giải:**

\[
x_{0.95}=80+1.645\cdot8\approx93.2.
\]

Đây là phân vị một phía nên dùng 1.645.

### Bài 4: Tổng các biến chuẩn độc lập

X và Y độc lập, \(X\sim\mathcal N(10,4)\), \(Y\sim\mathcal N(20,9)\). Tìm phân phối của \(X+Y\).

**Lời giải:**

\[
X+Y\sim\mathcal N(30,13).
\]

Độ lệch chuẩn tổng là \(\sqrt{13}\), không phải \(2+3\).

### Bài 5: Trung bình nhiều quan sát

Các quan sát độc lập cùng có phân phối \(\mathcal N(100,10^2)\). Với 25 quan sát, tính độ lệch chuẩn của trung bình và xác suất trung bình vượt 104.

**Lời giải:** Độ lệch chuẩn trung bình là \(10/5=2\). Ngưỡng 104 ứng với \(z=(104-100)/2=2\), nên xác suất khoảng 0.0228.

### Bài 6: Chuẩn hóa có đủ tạo chuẩn không?

X nhận 0 và 1 với xác suất bằng nhau. Sau chuẩn hóa, Z có trung bình 0 và phương sai 1. Có thể dùng \(\Phi\) để tính xác suất của Z như chuẩn tắc không?

**Lời giải:** Không. Z chỉ nhận \(-1\) và 1, mỗi giá trị xác suất \(1/2\). Nó không có phân phối chuẩn tắc dù hai mômen đầu trùng với chuẩn tắc.

## 14. Các điểm cần ghi nhớ

Phân phối chuẩn được xác định bởi trung bình \(\mu\) và phương sai \(\sigma^2\). Chuẩn hóa \((X-\mu)/\sigma\) đưa một biến chuẩn về \(\mathcal N(0,1)\), từ đó tính khoảng, đuôi và phân vị bằng CDF \(\Phi\).

Mật độ là độ cao, còn xác suất là diện tích. Phải phân biệt độ lệch chuẩn với phương sai, xác suất một phía với hai phía, và thang biến động của một quan sát với thang biến động của trung bình.

Chuẩn hóa mọi biến có phương sai dương đều tạo trung bình 0 và phương sai 1, nhưng chỉ hai tính chất đó không tạo ra phân phối chuẩn. Khi dùng chuẩn để mô hình hóa thuật toán hoặc dữ liệu hệ thống, cần giữ rõ giả định phân phối và quan hệ phụ thuộc của các đại lượng đang nghiên cứu.