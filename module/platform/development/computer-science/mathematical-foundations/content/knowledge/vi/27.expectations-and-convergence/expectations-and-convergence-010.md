# Bất đẳng thức Chebyshev và giới hạn từ phương sai

Kỳ vọng mô tả giá trị trung bình của một biến ngẫu nhiên, còn phương sai đo mức độ phân tán quanh kỳ vọng. Khi chỉ biết hai đại lượng này mà chưa biết đầy đủ phân phối, ta vẫn có thể giới hạn xác suất biến ngẫu nhiên lệch xa khỏi giá trị trung bình bằng **bất đẳng thức Chebyshev**. Đây là công cụ quan trọng để chứng minh một dãy biến ngẫu nhiên hội tụ theo xác suất và để suy ra luật số lớn yếu.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Bất đẳng thức Chebyshev giúp định lượng độ tin cậy của trung bình mẫu, phân tích sai số trong thuật toán ngẫu nhiên và chứng minh kết quả ổn định khi số lượng phép thử tăng.

## 1. Kỳ vọng, phương sai và độ lệch khỏi trung bình

Cho biến ngẫu nhiên \(X\) có kỳ vọng hữu hạn:

\[
\mu=E[X].
\]

Phương sai của \(X\) được định nghĩa:

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2].}
\]

Nếu phương sai hữu hạn, độ lệch chuẩn là:

\[
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

Kỳ vọng cho biết vị trí trung tâm theo nghĩa trung bình; phương sai cho biết bình phương độ lệch trung bình quanh vị trí đó. Phương sai luôn không âm.

Với biến rời rạc:

\[
\operatorname{Var}(X)
=\sum_x (x-\mu)^2P(X=x).
\]

Với biến liên tục có mật độ \(f_X\):

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

Khi \(E[X^2]\) hữu hạn, ta cũng có công thức:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Chebyshev sử dụng phương sai để kiểm soát xác suất của sự kiện \(X\) cách xa \(\mu\). Điểm đáng chú ý là ta không cần biết \(X\) có phân phối chuẩn, nhị thức hay một phân phối cụ thể nào khác.

## 2. Bất đẳng thức Markov

Bước đầu để chứng minh bất đẳng thức Chebyshev là bất đẳng thức Markov.

**Bất đẳng thức Markov:** Nếu \(Z\) là biến ngẫu nhiên không âm và \(a>0\), thì:

\[
\boxed{P(Z\geq a)\leq\frac{E[Z]}{a}.}
\]

### Chứng minh

Vì \(Z\geq0\), trên biến cố \(Z\geq a\), giá trị của \(Z\) ít nhất bằng \(a\). Do đó:

\[
Z\geq a\,\mathbf 1_{\{Z\geq a\}},
\]

trong đó \(\mathbf 1_A\) là biến chỉ báo, bằng 1 nếu biến cố \(A\) xảy ra và bằng 0 nếu không.

Lấy kỳ vọng hai vế:

\[
E[Z]\geq aE[\mathbf 1_{\{Z\geq a\}}].
\]

Vì kỳ vọng của biến chỉ báo bằng xác suất của biến cố:

\[
E[\mathbf 1_{\{Z\geq a\}}]=P(Z\geq a).
\]

Suy ra:

\[
E[Z]\geq aP(Z\geq a),
\]

hay:

\[
P(Z\geq a)\leq\frac{E[Z]}{a}.
\]

### Ví dụ Markov

Giả sử \(Z\) là số lỗi trong một lô xử lý, \(Z\geq0\) và \(E[Z]=4\). Markov cho:

\[
P(Z\geq20)\leq\frac{4}{20}=0,2.
\]

Ta chỉ biết trung bình là 4, nhưng vẫn có thể kết luận xác suất có ít nhất 20 lỗi không vượt quá 0,2. Cận này có thể chưa chặt, nhưng không cần giả định dạng phân phối của \(Z\).

## 3. Bất đẳng thức Chebyshev

**Bất đẳng thức Chebyshev:** Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), thì với mọi \(a>0\):

\[
\boxed{
P(|X-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}.
}
\]

Phát biểu này giới hạn xác suất \(X\) lệch khỏi kỳ vọng ít nhất \(a\) đơn vị.

### Chứng minh từ Markov

Xét biến ngẫu nhiên:

\[
Z=(X-\mu)^2.
\]

Ta có \(Z\geq0\) và:

\[
E[Z]=E[(X-\mu)^2]=\sigma^2.
\]

Với \(a>0\):

\[
\begin{aligned}
P(|X-\mu|\geq a)
&=P((X-\mu)^2\geq a^2)\\
&\leq\frac{E[(X-\mu)^2]}{a^2}\\
&=\frac{\sigma^2}{a^2}.
\end{aligned}
\]

Bất đẳng thức cuối là Markov áp dụng cho \(Z=(X-\mu)^2\) với ngưỡng \(a^2\). Vậy Chebyshev được chứng minh.

### Dạng chuẩn hóa theo độ lệch chuẩn

Nếu \(\sigma>0\), đặt \(a=k\sigma\), với \(k>0\). Khi đó:

\[
\boxed{
P(|X-\mu|\geq k\sigma)\leq\frac{1}{k^2}.
}
\]

Ta có thể diễn giải rằng xác suất nằm ngoài khoảng \(k\) độ lệch chuẩn quanh kỳ vọng không vượt quá \(1/k^2\).

Nếu \(\sigma=0\), thì \(E[(X-\mu)^2]=0\), suy ra \(X=\mu\) gần như chắc chắn. Khi đó \(X\) bằng kỳ vọng với xác suất 1.

### Dạng xác suất nằm trong khoảng

Lấy biến cố đối:

\[
\boxed{
P(|X-\mu|<a)\geq1-\frac{\sigma^2}{a^2}.
}
\]

Vế phải có thể âm nếu \(a<\sigma\), khi đó cận này không cung cấp thông tin hữu ích; xác suất vẫn luôn không âm. Một cách viết có ý nghĩa trong mọi trường hợp là:

\[
P(|X-\mu|<a)
\geq\max\left(0,1-\frac{\sigma^2}{a^2}\right).
\]

## 4. Đọc và diễn giải cận Chebyshev

Giả sử một biến ngẫu nhiên có độ lệch chuẩn \(\sigma\). Một số cận thường dùng:

| Khoảng quanh kỳ vọng | Cận xác suất nằm ngoài | Cận xác suất nằm trong |
|---|---:|---:|
| \(2\sigma\) | \(\leq 1/4=25\%\) | \(\geq 3/4=75\%\) |
| \(3\sigma\) | \(\leq 1/9\approx11,11\%\) | \(\geq 8/9\approx88,89\%\) |
| \(4\sigma\) | \(\leq 1/16=6,25\%\) | \(\geq 15/16=93,75\%\) |
| \(5\sigma\) | \(\leq 1/25=4\%\) | \(\geq 24/25=96\%\) |

Ví dụ, với mọi phân phối có phương sai hữu hạn, ít nhất 75% xác suất nằm trong khoảng mở cách kỳ vọng dưới \(2\sigma\), theo cận Chebyshev.

Các con số này là **cận bảo đảm**, không phải xác suất chính xác. Phân phối cụ thể có thể tập trung hơn nhiều.

### So sánh với quy tắc 68–95–99,7

Với phân phối chuẩn, khoảng một, hai và ba độ lệch chuẩn quanh trung bình lần lượt chứa xấp xỉ 68%, 95% và 99,7% xác suất. Những tỷ lệ này dựa trên hình dạng phân phối chuẩn.

Chebyshev chỉ cần phương sai hữu hạn nên áp dụng cho nhiều phân phối hơn, nhưng cận thường rộng hơn. Chẳng hạn, ở khoảng \(2\sigma\), Chebyshev chỉ bảo đảm ít nhất 75%, không bảo đảm 95% nếu chưa có giả định phân phối chuẩn.

## 5. Ví dụ tính cận từ kỳ vọng và phương sai

### Ví dụ 1: thời gian xử lý

Thời gian xử lý một yêu cầu là biến ngẫu nhiên \(T\), có:

\[
E[T]=50\text{ ms},\qquad
\operatorname{Var}(T)=16\text{ ms}^2.
\]

Tính cận trên cho xác suất thời gian lệch khỏi 50 ms ít nhất 10 ms.

Ta có:

\[
\begin{aligned}
P(|T-50|\geq10)
&\leq\frac{16}{10^2}\\
&=0,16.
\end{aligned}
\]

Vậy xác suất này không vượt quá 16%. Tương đương:

\[
P(40<T<60)\geq0,84.
\]

Kết luận là một bảo đảm từ hai moment đầu; xác suất thật có thể thấp hơn 16%.

### Ví dụ 2: số lỗi trong một lô

Số lỗi \(X\) trong một lô có kỳ vọng 12 và phương sai 9. Độ lệch chuẩn là:

\[
\sigma=\sqrt9=3.
\]

Xác suất số lỗi lệch khỏi 12 ít nhất 6 được giới hạn:

\[
P(|X-12|\geq6)
\leq\frac{9}{36}=\frac14.
\]

Do đó:

\[
P(6<X<18)\geq0,75.
\]

Nếu \(X\) chỉ nhận giá trị nguyên, sự kiện trong khoảng này tương đương \(X\in\{7,8,\ldots,17\}\).

### Ví dụ 3: chọn ngưỡng để đạt độ tin cậy

Giả sử muốn bảo đảm:

\[
P(|X-\mu|\geq a)\leq0,05
\]

và biết \(\sigma^2=25\). Cần chọn \(a\) sao cho:

\[
\frac{25}{a^2}\leq0,05.
\]

Suy ra:

\[
a^2\geq500,\qquad a\geq\sqrt{500}\approx22,36.
\]

Vì vậy, chọn \(a\geq22,36\) sẽ bảo đảm xác suất lệch ít nhất \(a\) không vượt quá 5%.

## 6. Vì sao phương sai nhỏ làm biến ngẫu nhiên tập trung?

Từ Chebyshev:

\[
P(|X-\mu|\geq\varepsilon)
\leq\frac{\operatorname{Var}(X)}{\varepsilon^2}.
\]

Với một ngưỡng sai lệch \(\varepsilon>0\) cố định, nếu phương sai càng nhỏ thì cận xác suất nằm ngoài khoảng quanh kỳ vọng càng nhỏ.

Giả sử có một dãy biến ngẫu nhiên \(X_n\), mỗi biến có cùng kỳ vọng \(\mu\), và:

\[
\operatorname{Var}(X_n)\longrightarrow0.
\]

Với mọi \(\varepsilon>0\):

\[
\begin{aligned}
P(|X_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(X_n)}{\varepsilon^2}\\
&\longrightarrow0.
\end{aligned}
\]

Đây chính là cơ chế cơ bản để suy ra hội tụ theo xác suất.

### Ví dụ dãy biến ngẫu nhiên

Cho \(X_n\) có:

\[
E[X_n]=7,\qquad
\operatorname{Var}(X_n)=\frac{4}{n}.
\]

Với \(\varepsilon=0,5\):

\[
\begin{aligned}
P(|X_n-7|\geq0,5)
&\leq\frac{4/n}{0,5^2}\\
&=\frac{16}{n}.
\end{aligned}
\]

Khi \(n\to\infty\), cận tiến về 0. Do đó \(X_n\) hội tụ theo xác suất về 7.

Lưu ý: cận \(16/n\) có thể lớn hơn 1 với \(n\) nhỏ; xác suất thật luôn không vượt quá 1. Cận chỉ trở nên hữu ích khi \(n\) đủ lớn.

## 7. Hội tụ theo xác suất

Một dãy biến ngẫu nhiên \(X_n\) **hội tụ theo xác suất** về hằng số \(a\), ký hiệu:

\[
X_n\xrightarrow{P}a,
\]

nếu với mọi \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}P(|X_n-a|\geq\varepsilon)=0.
}
\]

Ý nghĩa: khi \(n\) tăng, xác suất \(X_n\) cách \(a\) ít nhất một sai số cố định bất kỳ tiến về 0.

### Định lý dùng phương sai để chứng minh hội tụ

Giả sử:

\[
E[X_n]=\mu_n,\qquad
\operatorname{Var}(X_n)=\sigma_n^2,
\]

và:

\[
\mu_n\to a,\qquad \sigma_n^2\to0.
\]

Khi đó:

\[
\boxed{X_n\xrightarrow{P}a.}
\]

### Chứng minh

Lấy \(\varepsilon>0\) tùy ý. Vì \(\mu_n\to a\), tồn tại \(N\) sao cho với mọi \(n\geq N\):

\[
|\mu_n-a|<\frac{\varepsilon}{2}.
\]

Theo bất đẳng thức tam giác:

\[
|X_n-a|
\leq|X_n-\mu_n|+|\mu_n-a|.
\]

Vì vậy, nếu \(|X_n-a|\geq\varepsilon\), thì:

\[
|X_n-\mu_n|>\frac{\varepsilon}{2}.
\]

Suy ra bao hàm biến cố:

\[
\{|X_n-a|\geq\varepsilon\}
\subseteq
\left\{|X_n-\mu_n|\geq\frac{\varepsilon}{2}\right\}.
\]

Áp dụng Chebyshev:

\[
\begin{aligned}
P(|X_n-a|\geq\varepsilon)
&\leq
P\left(|X_n-\mu_n|\geq\frac{\varepsilon}{2}\right)\\
&\leq\frac{4\sigma_n^2}{\varepsilon^2}.
\end{aligned}
\]

Do \(\sigma_n^2\to0\), vế phải tiến về 0. Vậy:

\[
P(|X_n-a|\geq\varepsilon)\to0.
\]

Điều này đúng với mọi \(\varepsilon>0\), nên \(X_n\xrightarrow{P}a\).

### Trường hợp kỳ vọng không đổi

Nếu \(E[X_n]=a\) với mọi \(n\), chỉ cần điều kiện:

\[
\operatorname{Var}(X_n)\to0
\]

để suy ra \(X_n\xrightarrow{P}a\). Đây là trường hợp thường gặp khi một đại lượng ước lượng không chệch có phương sai giảm dần theo kích thước mẫu.

## 8. Luật số lớn yếu

Luật số lớn yếu (Weak Law of Large Numbers, WLLN) nói rằng trung bình mẫu của các phép thử độc lập, cùng phân phối với kỳ vọng và phương sai hữu hạn sẽ hội tụ theo xác suất về kỳ vọng chung.

Cho \(X_1,X_2,\ldots\) độc lập và cùng phân phối, với:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Định nghĩa trung bình mẫu:

\[
\overline X_n=\frac{X_1+\cdots+X_n}{n}.
\]

Khi đó:

\[
\boxed{\overline X_n\xrightarrow{P}\mu.}
\]

### Chứng minh bằng Chebyshev

Trước tiên, dùng tính tuyến tính của kỳ vọng:

\[
E[\overline X_n]
=\frac1n\sum_{i=1}^{n}E[X_i]
=\mu.
\]

Vì các biến độc lập, phương sai của tổng bằng tổng phương sai:

\[
\begin{aligned}
\operatorname{Var}(\overline X_n)
&=\operatorname{Var}\left(
\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{n\sigma^2}{n^2}\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Áp dụng Chebyshev với mọi \(\varepsilon>0\):

\[
\begin{aligned}
P(|\overline X_n-\mu|\geq\varepsilon)
&\leq
\frac{\operatorname{Var}(\overline X_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

Vì \(\sigma^2\) và \(\varepsilon\) cố định:

\[
\frac{\sigma^2}{n\varepsilon^2}\to0.
\]

Do đó:

\[
\boxed{\overline X_n\xrightarrow{P}\mu.}
\]

### Vai trò của các giả định

- **Độc lập:** bảo đảm các hiệp phương sai giữa các \(X_i\) bằng 0, giúp phương sai trung bình giảm theo \(1/n\).
- **Cùng phân phối:** bảo đảm mọi biến có cùng kỳ vọng \(\mu\) và phương sai \(\sigma^2\).
- **Phương sai hữu hạn:** cho phép dùng Chebyshev và công thức phương sai.

Có những phiên bản luật số lớn yếu với giả định tổng quát hơn. Chứng minh ở đây chỉ cần các điều kiện độc lập, cùng phân phối và phương sai hữu hạn.

## 9. Ví dụ: tần suất thực nghiệm hội tụ về xác suất

Xét các phép thử Bernoulli độc lập, mỗi phép thử thành công với xác suất \(p\). Đặt:

\[
X_i=
\begin{cases}
1,&\text{nếu lần thử }i\text{ thành công},\\
0,&\text{nếu lần thử }i\text{ thất bại}.
\end{cases}
\]

Khi đó:

\[
E[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Tần suất thành công sau \(n\) lần thử là:

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Theo luật số lớn yếu:

\[
\boxed{\widehat p_n\xrightarrow{P}p.}
\]

Ta còn có cận sai số:

\[
\boxed{
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{p(1-p)}{n\varepsilon^2}.
}
\]

Vì \(p(1-p)\leq1/4\), không cần biết trước \(p\) vẫn có cận:

\[
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{1}{4n\varepsilon^2}.
\]

Ví dụ, muốn xác suất sai lệch ít nhất \(0,05\) không vượt quá \(0,05\), có thể chọn \(n\) thỏa:

\[
\frac{1}{4n(0,05)^2}\leq0,05.
\]

Suy ra:

\[
n\geq2000.
\]

Đây là cỡ mẫu đủ để đạt bảo đảm theo cận Chebyshev trong trường hợp xấu nhất của mô hình Bernoulli. Một phân tích sắc hơn có thể cho cỡ mẫu nhỏ hơn, nhưng cần dùng thêm thông tin hoặc bất đẳng thức khác.

## 10. Trung bình của các biến độc lập không cùng phân phối

Không nhất thiết mọi biến phải có cùng phân phối để phương sai của trung bình giảm về 0.

Giả sử \(X_1,\ldots,X_n\) độc lập, có:

\[
E[X_i]=\mu_i,\qquad
\operatorname{Var}(X_i)=\sigma_i^2<\infty.
\]

Trung bình mẫu:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

có:

\[
E[\overline X_n]=\frac1n\sum_{i=1}^{n}\mu_i
\]

và:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2.
\]

Nếu:

\[
\frac1n\sum_{i=1}^{n}\mu_i\to a
\quad\text{và}\quad
\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2\to0,
\]

thì định lý ở phần 7 cho:

\[
\overline X_n\xrightarrow{P}a.
\]

Đây là một dạng điều kiện đủ suy ra hội tụ từ trung bình và phương sai. Nếu các biến phụ thuộc, phải tính thêm các hiệp phương sai:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\sigma_i^2
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Không thể bỏ các số hạng hiệp phương sai nếu chưa có giả định độc lập hoặc không tương quan.

## 11. Ứng dụng trong khoa học máy tính

### Ước lượng xác suất bằng mô phỏng

Một thuật toán Monte Carlo có thể chạy \(n\) lần độc lập và ghi nhận thành công hoặc thất bại. Tỷ lệ thành công là trung bình của các biến chỉ báo Bernoulli. Luật số lớn yếu cho biết tỷ lệ này hội tụ theo xác suất về xác suất thành công thật khi số lần chạy tăng.

Chebyshev cung cấp cận:

\[
P(|\widehat p_n-p|\geq\varepsilon)
\leq\frac{p(1-p)}{n\varepsilon^2}.
\]

Nhờ đó có thể liên hệ số lần mô phỏng với sai số xác suất cần kiểm soát.

### Đo thời gian chạy

Giả sử thời gian chạy của các lần thực thi độc lập có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\). Trung bình thời gian của \(n\) lần đo có phương sai \(\sigma^2/n\). Vì vậy, trung bình đo có xu hướng tập trung quanh \(\mu\) khi số lần đo tăng.

Trong thực tế, các lần đo có thể không độc lập do cache, nhiệt độ CPU, tải nền hoặc trạng thái hệ thống. Cần thiết kế thí nghiệm để giảm các nguồn phụ thuộc trước khi dùng mô hình độc lập.

### Kiểm thử ngẫu nhiên

Một chương trình sinh dữ liệu ngẫu nhiên có thể ghi lại số trường hợp thỏa một thuộc tính. Tỷ lệ quan sát là ước lượng cho xác suất thuộc tính đúng dưới phân phối sinh dữ liệu. Chebyshev cho một bảo đảm đơn giản về sai số khi các mẫu độc lập và có cùng phân phối.

### Phân tích thuật toán ngẫu nhiên

Nếu chi phí \(C_n\) của một thuật toán có kỳ vọng \(\mu_n\) và phương sai giảm theo \(n\), Chebyshev có thể chứng minh chi phí thực tế tập trung quanh kỳ vọng. Điều này bổ sung cho phân tích kỳ vọng bằng cách đưa ra cận xác suất cho những lần chạy lệch xa.

## 12. Chebyshev bảo đảm điều gì và không bảo đảm điều gì?

Chebyshev là một cận tổng quát dựa trên hai moment đầu:

- Không cần biết dạng phân phối.
- Áp dụng cho biến ngẫu nhiên có phương sai hữu hạn.
- Kiểm soát xác suất lệch khỏi kỳ vọng ít nhất một ngưỡng.
- Có thể dùng để chứng minh hội tụ theo xác suất khi phương sai tiến về 0.

Nhưng Chebyshev không cho biết chính xác xác suất đuôi. Cận có thể khá lỏng nếu phân phối tập trung mạnh quanh kỳ vọng.

Nếu biết thêm cấu trúc phân phối hoặc điều kiện độc lập đặc biệt, có thể dùng các bất đẳng thức khác như Hoeffding, Chernoff hoặc Bernstein để có cận đuôi chặt hơn trong những điều kiện tương ứng. Không nên áp dụng các cận đó nếu chưa kiểm tra giả định của chúng.

Chebyshev cũng không tự chứng minh hội tụ gần như chắc chắn (almost sure convergence). Hội tụ theo xác suất và hội tụ gần như chắc chắn là hai khái niệm khác nhau; cần thêm lập luận để nâng mức hội tụ.

## 13. Những lỗi thường gặp

- **Dùng phương sai thay cho độ lệch chuẩn:** nếu ngưỡng là \(a\) đơn vị, mẫu số trong Chebyshev là \(a^2\), không phải \(a\).
- **Quên bình phương ngưỡng:** công thức đúng là \(\sigma^2/a^2\).
- **Dùng Markov trực tiếp cho biến có thể âm:** Markov yêu cầu biến không âm; khi chứng minh Chebyshev, ta dùng bình phương độ lệch.
- **Cho rằng cận là xác suất chính xác:** Chebyshev chỉ cung cấp cận trên cho xác suất đuôi.
- **Khẳng định phân phối chuẩn:** Chebyshev không yêu cầu phân phối chuẩn.
- **Quên điều kiện phương sai hữu hạn:** nếu phương sai vô hạn hoặc không tồn tại, không thể áp dụng công thức theo cách này.
- **Chỉ biết phương sai giảm mà bỏ qua kỳ vọng thay đổi:** để hội tụ về \(a\), cần kỳ vọng tiến về \(a\) hoặc có điều kiện khác kiểm soát độ lệch của kỳ vọng.
- **Tính phương sai trung bình như thể các biến luôn độc lập:** với biến phụ thuộc phải cộng cả hiệp phương sai.
- **Nhầm hội tụ theo xác suất với hội tụ gần như chắc chắn:** Chebyshev cùng điều kiện phương sai tiến về 0 cho kết luận hội tụ theo xác suất.
- **Dùng cận lớn hơn 1 như một xác suất:** xác suất không vượt quá 1; cận Chebyshev khi lớn hơn 1 chỉ là cận không hữu ích.

## 14. Bài tập tự kiểm tra

**Bài 1.** Biến ngẫu nhiên \(X\) có kỳ vọng 20 và phương sai 25. Dùng Chebyshev tìm cận trên của \(P(|X-20|\geq10)\).

**Bài 2.** Với \(X\) có độ lệch chuẩn \(\sigma\), tìm cận trên của xác suất \(X\) lệch khỏi kỳ vọng ít nhất \(4\sigma\).

**Bài 3.** Một biến ngẫu nhiên không âm có kỳ vọng 6. Dùng Markov tìm cận trên của xác suất biến đó ít nhất 30.

**Bài 4.** Dãy \(X_n\) có \(E[X_n]=3\) và \(\operatorname{Var}(X_n)=9/n\). Chứng minh \(X_n\) hội tụ theo xác suất về 3.

**Bài 5.** Các biến \(X_i\) độc lập, cùng phân phối, có kỳ vọng 5 và phương sai 16. Tính kỳ vọng và phương sai của trung bình mẫu \(\overline X_n\).

**Bài 6.** Với Bài 5, dùng Chebyshev tìm cận trên của \(P(|\overline X_n-5|\geq0,5)\) khi \(n=100\).

**Bài 7.** Tung đồng xu độc lập \(n\) lần, xác suất ngửa là \(p\). Viết cận Chebyshev cho sai lệch giữa tỷ lệ ngửa thực nghiệm và \(p\).

**Bài 8.** Vì sao không thể kết luận trung bình mẫu có phương sai \(\sigma^2/n\) nếu chưa biết các phép đo độc lập hoặc không tương quan?

**Bài 9.** Nếu \(E[X_n]\to4\) và \(\operatorname{Var}(X_n)\to0\), hãy nêu kết luận hội tụ theo xác suất.

### Đáp án gợi ý

1. \(P(|X-20|\geq10)\leq25/100=0,25\).
2. \(P(|X-\mu|\geq4\sigma)\leq1/16=0,0625\).
3. \(P(X\geq30)\leq6/30=0,2\).
4. Với mọi \(\varepsilon>0\), \(P(|X_n-3|\geq\varepsilon)\leq9/(n\varepsilon^2)\to0\), nên \(X_n\xrightarrow{P}3\).
5. \(E[\overline X_n]=5\), \(\operatorname{Var}(\overline X_n)=16/n\).
6. Cận là \((16/100)/(0,5)^2=0,64\).
7. Nếu \(\widehat p_n\) là tỷ lệ ngửa, thì \(P(|\widehat p_n-p|\geq\varepsilon)\leq p(1-p)/(n\varepsilon^2)\leq1/(4n\varepsilon^2)\).
8. Phương sai tổng quát còn chứa các hiệp phương sai giữa các phép đo. Chỉ khi các biến độc lập hoặc ít nhất không tương quan từng cặp, các số hạng đó mới bằng 0.
9. \(X_n\xrightarrow{P}4\), theo định lý dùng hội tụ của kỳ vọng và phương sai.

## Kết luận

Bất đẳng thức Chebyshev cho cận trên \(\sigma^2/a^2\) đối với xác suất một biến ngẫu nhiên lệch khỏi kỳ vọng ít nhất \(a\). Nó được suy ra trực tiếp từ Markov bằng cách xét bình phương độ lệch. Khi phương sai tiến về 0 và kỳ vọng tiến về một hằng số, biến ngẫu nhiên hội tụ theo xác suất về hằng số đó. Áp dụng kết quả này cho trung bình của các biến độc lập, cùng phân phối và có phương sai hữu hạn sẽ thu được luật số lớn yếu. Trong các ứng dụng tính toán, Chebyshev cung cấp một bảo đảm sai số tổng quát; cần kiểm tra giả định độc lập, phương sai hữu hạn và phân biệt cận xác suất với xác suất chính xác.
