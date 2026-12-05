# Phương sai và độ phân tán quanh kỳ vọng

Kỳ vọng cho biết giá trị trung bình mà một đại lượng ngẫu nhiên hướng tới, nhưng chỉ biết kỳ vọng chưa đủ để mô tả mức độ biến động. Hai thuật toán có thể có cùng thời gian chạy kỳ vọng nhưng hành vi rất khác nhau: thuật toán thứ nhất thường chạy gần mức trung bình, còn thuật toán thứ hai thường rất nhanh nhưng đôi khi chậm hơn nhiều. **Phương sai** đo mức độ phân tán của đại lượng quanh kỳ vọng bằng cách lấy trung bình bình phương độ lệch.

Trong phân tích thuật toán, ta có thể xem thời gian chạy, số phép so sánh, số lần va chạm hoặc lượng bộ nhớ sử dụng là biến ngẫu nhiên. Kỳ vọng mô tả chi phí trung bình theo mô hình xác suất; phương sai và độ lệch chuẩn bổ sung thông tin về mức độ dao động. Các bất đẳng thức như Markov và Chebyshev giúp chuyển thông tin về kỳ vọng hoặc phương sai thành cận xác suất cho những trường hợp chi phí lệch xa giá trị trung bình.

Bài học này định nghĩa phương sai, độ lệch chuẩn và các moment; suy ra các tính chất khi cộng hằng số hoặc nhân biến ngẫu nhiên với hệ số; phân tích tổng của nhiều biến bằng hiệp phương sai; và trình bày các ví dụ Bernoulli, nhị thức, tổng biến chỉ báo cùng biến ngẫu nhiên mô tả thời gian chạy. Mục tiêu là biết khi nào kỳ vọng đủ để trả lời câu hỏi, khi nào cần xét độ phân tán và cách sử dụng các cận xác suất mà không đưa ra giả định độc lập sai.

## 1. Biến ngẫu nhiên và kỳ vọng

Một biến ngẫu nhiên \(X\) gán một giá trị số cho mỗi kết quả của một thí nghiệm ngẫu nhiên. Trong phân tích thuật toán, kết quả ngẫu nhiên có thể đến từ:

- Thuật toán tự chọn pivot hoặc lấy mẫu ngẫu nhiên.
- Dữ liệu đầu vào được mô hình hóa bằng một phân phối xác suất.
- Một chuỗi yêu cầu hoặc sự kiện được giả định phát sinh ngẫu nhiên.
- Hàm băm hoặc cơ chế ngẫu nhiên được dùng trong cấu trúc dữ liệu.

Với biến ngẫu nhiên rời rạc nhận các giá trị \(x\) có xác suất \(P(X=x)\), kỳ vọng là:

\[
\mathbb{E}[X]=\sum_x xP(X=x),
\]

miễn là tổng hội tụ tuyệt đối hoặc kỳ vọng được xác định hữu hạn theo mô hình đang xét.

Với biến ngẫu nhiên liên tục có mật độ xác suất \(f_X(x)\):

\[
\mathbb{E}[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx,
\]

nếu tích phân tồn tại.

Kỳ vọng là trung bình có trọng số theo xác suất. Nó không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận. Ví dụ, nếu \(X\) bằng 0 hoặc 1 với xác suất bằng nhau, \(\mathbb{E}[X]=1/2\), dù \(X\) không bao giờ nhận giá trị \(1/2\).

## 2. Vì sao kỳ vọng chưa mô tả đủ biến động?

Xét hai biến ngẫu nhiên:

- \(X\) luôn bằng 10.
- \(Y\) bằng 0 với xác suất \(1/2\) và bằng 20 với xác suất \(1/2\).

Cả hai có kỳ vọng:

\[
\mathbb{E}[X]=10,\qquad \mathbb{E}[Y]=10.
\]

Nhưng \(X\) không biến động, còn \(Y\) luôn lệch 10 đơn vị khỏi kỳ vọng. Nếu \(X\) và \(Y\) mô tả thời gian chạy của hai hệ thống, cùng thời gian chạy trung bình không có nghĩa chúng cung cấp mức độ ổn định giống nhau.

Ta cần một đại lượng đo độ lệch khỏi trung bình. Trung bình độ lệch có dấu không phù hợp vì các độ lệch dương và âm có thể triệt tiêu:

\[
\mathbb{E}[X-\mathbb{E}[X]]=0.
\]

Phương sai khắc phục điều đó bằng cách bình phương độ lệch trước khi lấy kỳ vọng.

## 3. Định nghĩa phương sai

Gọi:

\[
\mu=\mathbb{E}[X].
\]

Phương sai của \(X\) được định nghĩa:

\[
\boxed{\operatorname{Var}(X)
=\mathbb{E}\left[(X-\mu)^2\right].}
\]

Ta cũng ký hiệu phương sai là \(\sigma_X^2\). Vì bình phương luôn không âm:

\[
\operatorname{Var}(X)\ge0.
\]

Với biến rời rạc:

\[
\operatorname{Var}(X)
=\sum_x (x-\mu)^2P(X=x).
\]

Với biến liên tục:

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

Phương sai đo trung bình bình phương khoảng cách từ giá trị thực tế đến kỳ vọng. Đơn vị của phương sai là bình phương đơn vị của \(X\). Nếu \(X\) đo thời gian bằng mili giây, phương sai có đơn vị mili giây bình phương.

## 4. Công thức tính phương sai thuận tiện

Khai triển bình phương:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\mathbb{E}[(X-\mu)^2]\\
&=\mathbb{E}[X^2-2\mu X+\mu^2]\\
&=\mathbb{E}[X^2]-2\mu\mathbb{E}[X]+\mu^2\\
&=\mathbb{E}[X^2]-2\mu^2+\mu^2.
\end{aligned}
\]

Vì \(\mu=\mathbb{E}[X]\), ta thu được:

\[
\boxed{\operatorname{Var}(X)
=\mathbb{E}[X^2]-(\mathbb{E}[X])^2.}
\]

Đây thường là công thức nhanh hơn khi biết phân phối hoặc tính được moment bậc hai.

Lưu ý:

\[
\mathbb{E}[X^2]\ne(\mathbb{E}[X])^2
\]

trong trường hợp tổng quát. Hiệu của hai đại lượng này chính là phương sai.

## 5. Ví dụ tính phương sai trực tiếp

Giả sử \(X\) nhận các giá trị:

| Giá trị \(x\) | Xác suất |
|---:|---:|
| 0 | \(1/4\) |
| 2 | \(1/2\) |
| 4 | \(1/4\) |

Kỳ vọng:

\[
\mu=0\cdot\frac14+2\cdot\frac12+4\cdot\frac14=2.
\]

Phương sai:

\[
\begin{aligned}
\operatorname{Var}(X)
&=(0-2)^2\cdot\frac14
+(2-2)^2\cdot\frac12
+(4-2)^2\cdot\frac14\\
&=4\cdot\frac14+0+4\cdot\frac14\\
&=2.
\end{aligned}
\]

Kiểm tra bằng công thức moment:

\[
\mathbb{E}[X^2]
=0^2\cdot\frac14+2^2\cdot\frac12+4^2\cdot\frac14
=6.
\]

Do đó:

\[
\operatorname{Var}(X)=6-2^2=2.
\]

Hai cách tính cho cùng kết quả.

## 6. Độ lệch chuẩn

Vì phương sai có đơn vị bình phương, ta thường dùng căn bậc hai của phương sai để diễn giải độ phân tán:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

Đại lượng \(\sigma_X\) được gọi là **độ lệch chuẩn**. Nó có cùng đơn vị với \(X\).

Trong ví dụ trước:

\[
\sigma_X=\sqrt{2}\approx1.414.
\]

Độ lệch chuẩn càng lớn thì mức phân tán quanh kỳ vọng thường càng lớn. Tuy nhiên, nó không mô tả đầy đủ hình dạng phân phối. Hai phân phối có thể có cùng kỳ vọng và phương sai nhưng có xác suất đuôi hoặc cấu trúc nhiều đỉnh khác nhau.

Không nên diễn giải độ lệch chuẩn như một giới hạn tuyệt đối. Nếu độ lệch chuẩn là 5, điều đó không có nghĩa mọi giá trị đều cách kỳ vọng không quá 5. Muốn đưa ra cận xác suất, ta cần thêm định lý hoặc giả định về phân phối.

## 7. Phương sai bằng 0 khi nào?

Ta có:

\[
\operatorname{Var}(X)=0
\]

khi và chỉ khi:

\[
P(X=\mu)=1
\]

đối với biến ngẫu nhiên có phương sai hữu hạn. Nói cách khác, \(X\) bằng một hằng số gần như chắc chắn.

Nếu một thuật toán luôn thực hiện đúng 100 phép so sánh trên mọi lần chạy trong mô hình, biến số phép so sánh có phương sai bằng 0. Nếu số phép so sánh thay đổi theo lựa chọn ngẫu nhiên, phương sai có thể dương.

## 8. Tính chất khi cộng hằng số và nhân hệ số

Cho \(a,b\) là hằng số và \(X\) có phương sai hữu hạn.

### 8.1. Cộng một hằng số

Đặt \(Y=X+a\). Khi đó:

\[
\begin{aligned}
\operatorname{Var}(X+a)
&=\mathbb{E}[(X+a-(\mathbb{E}[X]+a))^2]\\
&=\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Vì vậy:

\[
\boxed{\operatorname{Var}(X+a)=\operatorname{Var}(X).}
\]

Tịnh tiến toàn bộ giá trị không làm thay đổi độ phân tán.

### 8.2. Nhân với một hằng số

Đặt \(Y=bX\). Ta có:

\[
\begin{aligned}
\operatorname{Var}(bX)
&=\mathbb{E}[(bX-b\mathbb{E}[X])^2]\\
&=b^2\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&=b^2\operatorname{Var}(X).
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{Var}(bX)=b^2\operatorname{Var}(X).}
\]

Độ lệch chuẩn biến đổi theo trị tuyệt đối:

\[
\sigma_{bX}=|b|\sigma_X.
\]

### 8.3. Biến đổi tuyến tính

Kết hợp hai tính chất:

\[
\boxed{\operatorname{Var}(a+bX)=b^2\operatorname{Var}(X).}
\]

Ví dụ, đổi đơn vị thời gian từ giây sang mili giây nhân giá trị với 1.000, nên phương sai nhân với \(1.000^2\), còn độ lệch chuẩn nhân với 1.000.

## 9. Hiệp phương sai

Để tính phương sai của tổng hai biến ngẫu nhiên, chỉ cộng phương sai của từng biến là chưa đủ nếu chúng có quan hệ với nhau. Ta cần **hiệp phương sai** (covariance).

Với hai biến \(X,Y\) có moment bậc hai hữu hạn, định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])].
}
\]

Khai triển:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y].
\]

Diễn giải:

- Hiệp phương sai dương thường cho biết hai biến có xu hướng cùng tăng hoặc cùng giảm.
- Hiệp phương sai âm thường cho biết một biến tăng khi biến kia giảm.
- Hiệp phương sai bằng 0 nghĩa là không có quan hệ tuyến tính được phản ánh bởi đại lượng này; nó không tự động chứng minh hai biến độc lập.

Hiệp phương sai có thể âm, bằng 0 hoặc dương. Khác với phương sai, nó không nhất thiết không âm.

## 10. Phương sai của tổng hai biến

Ta có:

\[
\operatorname{Var}(X+Y)
=\mathbb{E}\left[
((X-\mu_X)+(Y-\mu_Y))^2
\right].
\]

Khai triển:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=\mathbb{E}[(X-\mu_X)^2]\\
&\quad+\mathbb{E}[(Y-\mu_Y)^2]\\
&\quad+2\mathbb{E}[(X-\mu_X)(Y-\mu_Y)].
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Đối với hiệu:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

Không được bỏ hạng hiệp phương sai nếu chưa có lý do để kết luận nó bằng 0.

## 11. Biến độc lập và phương sai của tổng

Nếu \(X\) và \(Y\) độc lập, ta có:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y],
\]

nên:

\[
\operatorname{Cov}(X,Y)=0.
\]

Do đó:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

khi \(X,Y\) độc lập và có phương sai hữu hạn.

Độc lập là điều kiện đủ để hiệp phương sai bằng 0, nhưng không phải điều kiện cần. Hai biến có thể không độc lập mà vẫn không tương quan tuyến tính.

Ví dụ, nếu \(X\) đối xứng quanh 0 và \(Y=X^2\), có thể có \(\operatorname{Cov}(X,Y)=0\) trong khi \(Y\) được xác định hoàn toàn từ \(X\), nên hai biến rõ ràng không độc lập.

## 12. Phương sai của tổng nhiều biến

Với \(X_1,\ldots,X_n\), phương sai của tổng là:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j).
}
\]

Nếu các biến độc lập từng đôi, mọi hiệp phương sai giữa các cặp bằng 0:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i).
}
\]

Nếu các biến có cùng phương sai \(\sigma^2\) và độc lập, phương sai tổng là \(n\sigma^2\), còn độ lệch chuẩn tổng là \(\sqrt{n}\sigma\).

Nếu các biến có tương quan dương mạnh, phương sai tổng có thể lớn hơn nhiều. Ví dụ, nếu \(X_1=\cdots=X_n=X\), thì:

\[
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\operatorname{Var}(nX)=n^2\operatorname{Var}(X).
\]

Đây là lý do không thể giả định phương sai cộng đơn giản khi các thành phần của thuật toán phụ thuộc nhau.

## 13. Biến chỉ báo

Biến chỉ báo (indicator variable) của một sự kiện \(A\) là:

\[
I_A=
\begin{cases}
1,&\text{nếu }A\text{ xảy ra},\\
0,&\text{nếu }A\text{ không xảy ra.}
\end{cases}
\]

Nếu \(P(A)=p\), biến chỉ báo có phân phối Bernoulli:

\[
\mathbb{E}[I_A]=p.
\]

Vì \(I_A^2=I_A\), ta có:

\[
\begin{aligned}
\operatorname{Var}(I_A)
&=\mathbb{E}[I_A^2]-(\mathbb{E}[I_A])^2\\
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

Biến chỉ báo đặc biệt hữu ích khi một đại lượng đếm được viết thành tổng các sự kiện:

\[
X=\sum_{i=1}^{n}I_i.
\]

Kỳ vọng của tổng luôn bằng tổng kỳ vọng:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i],
\]

không cần giả định độc lập. Nhưng phương sai của tổng còn chứa hiệp phương sai:

\[
\operatorname{Var}(X)
=\sum_i\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
\]

## 14. Ví dụ: số lần thành công trong các phép thử độc lập

Giả sử thực hiện \(n\) phép thử độc lập, mỗi phép thử thành công với xác suất \(p\). Gọi \(I_i\) là biến chỉ báo phép thử thứ \(i\) thành công. Tổng số lần thành công:

\[
X=I_1+\cdots+I_n.
\]

Mỗi biến có:

\[
\mathbb{E}[I_i]=p,\qquad
\operatorname{Var}(I_i)=p(1-p).
\]

Do các phép thử độc lập:

\[
\mathbb{E}[X]=np
\]

và:

\[
\boxed{\operatorname{Var}(X)=np(1-p).}
\]

Đây là phân phối nhị thức \(X\sim\operatorname{Binomial}(n,p)\).

### 14.1. Ví dụ số

Một thuật toán lấy mẫu độc lập 100 lần, mỗi lần một sự kiện được chọn với xác suất \(p=0.2\). Số lần sự kiện xuất hiện có:

\[
\mathbb{E}[X]=100\cdot0.2=20,
\]

\[
\operatorname{Var}(X)=100\cdot0.2\cdot0.8=16,
\]

và:

\[
\sigma_X=\sqrt{16}=4.
\]

Kỳ vọng 20 cho biết số lần xuất hiện trung bình; độ lệch chuẩn 4 mô tả quy mô biến động điển hình theo thước đo bình phương sai lệch. Nó không khẳng định kết quả luôn nằm trong khoảng 16 đến 24.

## 15. Phương sai của thời gian chạy

Gọi \(T\) là thời gian chạy của một thuật toán ngẫu nhiên trên đầu vào được chọn theo mô hình xác suất. Khi đó:

- \(\mathbb{E}[T]\) là thời gian chạy kỳ vọng.
- \(\operatorname{Var}(T)\) là phương sai thời gian chạy.
- \(\sigma_T\) là độ lệch chuẩn thời gian chạy.

Hai thuật toán có thể cùng \(\mathbb{E}[T]=100\) đơn vị thời gian nhưng:

- Thuật toán A có phương sai gần 0, thời gian hầu như luôn quanh 100.
- Thuật toán B có phương sai lớn, có thể chạy rất nhanh ở nhiều lần nhưng đôi khi rất chậm.

Nếu yêu cầu dịch vụ đặt giới hạn thời gian \(L\), kỳ vọng không trực tiếp cho biết xác suất vượt giới hạn. Phương sai giúp xây dựng một cận cho:

\[
P(|T-\mathbb{E}[T]|\ge t).
\]

Tuy vậy, cận Chebyshev có thể khá lỏng. Nếu biết phân phối cụ thể hoặc có các giả định độc lập thích hợp, ta có thể dùng bất đẳng thức tập trung mạnh hơn.

## 16. Bất đẳng thức Markov

Với biến ngẫu nhiên không âm \(X\) và \(a>0\), bất đẳng thức Markov cho:

\[
\boxed{
P(X\ge a)\le\frac{\mathbb{E}[X]}{a}.
}
\]

Đây là cận đuôi chỉ cần kỳ vọng, không cần phương sai.

Ví dụ, nếu số phép toán \(T\) không âm và \(\mathbb{E}[T]=1000\), thì:

\[
P(T\ge10000)\le\frac{1000}{10000}=0.1.
\]

Cận cho biết xác suất vượt 10.000 không lớn hơn 10% theo mô hình, nhưng xác suất thực tế có thể nhỏ hơn rất nhiều.

Markov không yêu cầu các phép thử độc lập. Điều kiện quan trọng là biến ngẫu nhiên không âm và kỳ vọng hữu hạn.

## 17. Bất đẳng thức Chebyshev

Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), với mọi \(t>0\):

\[
\boxed{
P(|X-\mu|\ge t)
\le\frac{\sigma^2}{t^2}.
}
\]

Đây là bất đẳng thức Chebyshev. Nó cho cận xác suất để \(X\) lệch khỏi kỳ vọng ít nhất \(t\) đơn vị.

Viết theo bội số độ lệch chuẩn, với \(k>0\):

\[
\boxed{
P(|X-\mu|\ge k\sigma)\le\frac{1}{k^2}.
}
\]

Ví dụ, xác suất một biến lệch khỏi kỳ vọng ít nhất 3 độ lệch chuẩn không vượt quá \(1/9\), nếu các giả định về phương sai hữu hạn được thỏa mãn.

Chebyshev áp dụng cho mọi phân phối có phương sai hữu hạn, kể cả phân phối lệch hoặc có đuôi nặng. Đổi lại, cận thường không sắc bằng các cận tập trung yêu cầu giả định mạnh hơn.

## 18. Suy ra Chebyshev từ Markov

Xét biến ngẫu nhiên không âm:

\[
Y=(X-\mu)^2.
\]

Ta có:

\[
P(|X-\mu|\ge t)
=P((X-\mu)^2\ge t^2).
\]

Áp dụng Markov cho \(Y\):

\[
\begin{aligned}
P((X-\mu)^2\ge t^2)
&\le\frac{\mathbb{E}[(X-\mu)^2]}{t^2}\\
&=\frac{\operatorname{Var}(X)}{t^2}.
\end{aligned}
\]

Suy ra:

\[
P(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2}.
\]

Lập luận cho thấy phương sai có thể được dùng để biến thông tin về độ phân tán thành cận đuôi xác suất.

## 19. Ví dụ dùng Chebyshev để đánh giá số phép toán

Giả sử thời gian chạy \(T\) của một thuật toán ngẫu nhiên thỏa:

\[
\mathbb{E}[T]=500,\qquad
\operatorname{Var}(T)=400.
\]

Độ lệch chuẩn:

\[
\sigma_T=\sqrt{400}=20.
\]

Ta muốn chặn xác suất thời gian chạy lệch khỏi kỳ vọng ít nhất 60:

\[
\begin{aligned}
P(|T-500|\ge60)
&\le\frac{400}{60^2}\\
&=\frac{1}{9}.
\end{aligned}
\]

Vì vậy xác suất thời gian chạy nằm trong khoảng mở \((440,560)\) ít nhất là \(8/9\), theo cận Chebyshev.

Đây là bảo đảm theo mô hình xác suất, không phải cam kết cho từng lần chạy. Nếu yêu cầu chỉ là \(T\ge560\), sự kiện này là một phần của sự kiện \(|T-500|\ge60\), nên cũng có cận trên \(1/9\), nhưng cận một phía có thể cải thiện nếu có thêm thông tin.

## 20. Bất đẳng thức một phía Cantelli

Khi chỉ quan tâm biến vượt kỳ vọng về một phía, bất đẳng thức Cantelli cho cận:

\[
\boxed{
P(X-\mu\ge t)
\le\frac{\sigma^2}{\sigma^2+t^2}
}
\]

với \(t>0\) và phương sai hữu hạn.

Tương tự:

\[
P(\mu-X\ge t)
\le\frac{\sigma^2}{\sigma^2+t^2}.
\]

Cantelli thường chặt hơn Chebyshev cho một phía vì chỉ xét một hướng lệch. Nó vẫn không cần giả định phân phối chuẩn hay độc lập giữa các thành phần của \(X\); chỉ cần phương sai hữu hạn.

Trong đánh giá thời gian chạy, nếu chỉ lo nguy cơ vượt ngưỡng thời gian \(L=\mu+t\), cận một phía có thể phù hợp hơn cận hai phía Chebyshev.

## 21. Bất đẳng thức tập trung cho tổng biến độc lập

Khi đại lượng là tổng của nhiều biến độc lập và bị chặn, ta thường có thể dùng các cận mạnh hơn Chebyshev. Một ví dụ là bất đẳng thức Chernoff.

Giả sử \(X_1,\ldots,X_n\) là các biến Bernoulli độc lập, \(X=\sum_iX_i\), và \(\mu=\mathbb{E}[X]\). Với \(0<\delta\le1\), một dạng cận Chernoff là:

\[
P(X\ge(1+\delta)\mu)
\le \exp\left(-\frac{\mu\delta^2}{3}\right).
\]

Với \(0<\delta<1\), cận phía dưới thường được viết:

\[
P(X\le(1-\delta)\mu)
\le \exp\left(-\frac{\mu\delta^2}{2}\right).
\]

Các hằng số cụ thể phụ thuộc dạng định lý và giả định. Điều quan trọng là Chernoff khai thác cấu trúc tổng các biến độc lập, nên có thể cho xác suất lệch lớn giảm theo hàm mũ.

Không thể áp dụng công thức này chỉ vì một đại lượng có kỳ vọng và phương sai đã biết. Cần xác định đúng các biến thành phần và kiểm tra điều kiện độc lập hoặc điều kiện phụ thuộc mà phiên bản định lý yêu cầu.

## 22. Phương sai và tổng biến chỉ báo trong thuật toán

Nhiều đại lượng thuật toán có thể biểu diễn thành tổng biến chỉ báo:

- Số phần tử được chọn trong một mẫu.
- Số cạnh được lấy mẫu.
- Số khóa rơi vào một vùng băm.
- Số phép so sánh thỏa một điều kiện.
- Số tác vụ hoàn thành trước một mốc.

Giả sử:

\[
X=\sum_{i=1}^{n}I_i.
\]

Ta luôn có:

\[
\mathbb{E}[X]=\sum_i p_i,
\]

với \(p_i=P(I_i=1)\). Phương sai:

\[
\operatorname{Var}(X)
=\sum_i p_i(1-p_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
\]

Nếu các sự kiện độc lập từng đôi, hạng hiệp phương sai bằng 0. Nếu các sự kiện loại trừ nhau hoặc có xu hướng xảy ra cùng nhau, hiệp phương sai có thể âm hoặc dương và làm thay đổi phương sai tổng.

Ví dụ, khi lấy mẫu không hoàn lại, các biến chỉ báo thường phụ thuộc nhau: chọn một phần tử làm giảm khả năng chọn phần tử khác. Không thể dùng công thức phương sai của tổng Bernoulli độc lập nếu chưa điều chỉnh cho sự phụ thuộc đó.

## 23. Ví dụ: số lần va chạm trong một nhóm phép băm

Giả sử có \(n\) khóa được ánh xạ độc lập, đồng đều vào \(M\) ô băm. Với mỗi cặp khóa \(i<j\), đặt:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu hai khóa băm vào cùng ô},\\
0,&\text{nếu khác ô}.
\end{cases}
\]

Số cặp va chạm:

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

Với một cặp khóa:

\[
P(I_{ij}=1)=\frac1M.
\]

Do tính tuyến tính của kỳ vọng:

\[
\boxed{
\mathbb{E}[X]=\binom{n}{2}\frac1M.
}
\]

Để tính phương sai, cần xét hiệp phương sai giữa các biến chỉ báo. Với hai cặp khóa rời nhau, sự kiện va chạm độc lập nếu vị trí băm của từng khóa độc lập. Với hai cặp có chung một khóa, chẳng hạn \((i,j)\) và \((i,k)\), xác suất cả hai va chạm là:

\[
P(h(i)=h(j)=h(k))=\frac1{M^2}.
\]

Trong mô hình này, tích xác suất riêng cũng là \(1/M^2\), nên hiệp phương sai của hai chỉ báo cặp có chung một khóa bằng 0. Do đó các chỉ báo va chạm này không tương quan từng đôi, dù chúng không phải tất cả đều độc lập theo nhóm lớn hơn.

Vì phương sai tổng chỉ cần hiệp phương sai từng đôi, ta có:

\[
\operatorname{Var}(X)
=\binom{n}{2}\frac1M\left(1-\frac1M\right).
\]

Ví dụ này minh họa hai điểm: kỳ vọng của tổng dễ tính nhờ biến chỉ báo; phương sai đòi hỏi kiểm tra quan hệ giữa từng cặp sự kiện, không được tự động giả định toàn bộ các biến độc lập.

## 24. Phương sai có thể lớn dù xác suất sự kiện hiếm

Một biến có thể thường nhận giá trị nhỏ nhưng thỉnh thoảng nhận giá trị rất lớn. Khi đó kỳ vọng có thể ở mức vừa phải nhưng phương sai lớn do bình phương độ lệch.

Ví dụ, với \(0<p<1\), đặt:

\[
X=
\begin{cases}
0,&\text{với xác suất }1-p,\\
L,&\text{với xác suất }p.
\end{cases}
\]

Ta có:

\[
\mathbb{E}[X]=pL.
\]

Phương sai:

\[
\begin{aligned}
\operatorname{Var}(X)
&=pL^2-(pL)^2\\
&=p(1-p)L^2.
\end{aligned}
\]

Khi \(L\) rất lớn, phương sai có thể lớn ngay cả khi \(p\) nhỏ. Đây là mô hình đơn giản cho một thuật toán thường chạy nhanh nhưng đôi khi gặp trường hợp tốn kém.

Trong hệ thống thực tế, các trường hợp đuôi có thể quan trọng hơn giá trị trung bình nếu chúng gây vượt thời hạn hoặc cạn tài nguyên. Vì vậy, khi đánh giá hiệu năng, nên báo cáo thêm phân vị hoặc xác suất vượt ngưỡng nếu có dữ liệu và mô hình phù hợp.

## 25. Phân biệt phương sai, moment bậc hai và độ phân tán

Moment bậc \(k\) quanh gốc thường được định nghĩa:

\[
\mathbb{E}[X^k].
\]

Moment bậc hai quanh kỳ vọng là:

\[
\mathbb{E}[(X-\mu)^2]=\operatorname{Var}(X).
\]

Các đại lượng liên quan:

| Đại lượng | Công thức | Ý nghĩa |
|---|---|---|
| Kỳ vọng | \(\mathbb{E}[X]\) | Vị trí trung tâm theo trung bình |
| Moment bậc hai | \(\mathbb{E}[X^2]\) | Độ lớn bình phương quanh 0 |
| Phương sai | \(\mathbb{E}[X^2]-\mathbb{E}[X]^2\) | Độ phân tán bình phương quanh kỳ vọng |
| Độ lệch chuẩn | \(\sqrt{\operatorname{Var}(X)}\) | Quy mô độ phân tán theo đơn vị gốc |
| Độ lệch tuyệt đối trung bình | \(\mathbb{E}[|X-\mu|]\) | Độ lệch trung bình không bình phương |

Phương sai nhấn mạnh các độ lệch lớn vì chúng bị bình phương. Một ngoại lệ rất lớn có thể ảnh hưởng mạnh đến phương sai. Độ lệch tuyệt đối trung bình ít nhấn mạnh ngoại lệ lớn hơn, nhưng có các tính chất đại số khác.

## 26. Hệ số biến thiên

Khi muốn so sánh độ phân tán tương đối giữa hai đại lượng có thang đo khác nhau, có thể dùng hệ số biến thiên:

\[
\boxed{\operatorname{CV}(X)=\frac{\sigma_X}{|\mathbb{E}[X]|}}
\]

khi kỳ vọng khác 0.

Hệ số biến thiên không có đơn vị. Ví dụ, hai thuật toán có thời gian chạy trung bình lần lượt là 10 ms và 100 ms; độ lệch chuẩn tương ứng là 2 ms và 10 ms. Hệ số biến thiên:

\[
\operatorname{CV}_A=0.2,\qquad
\operatorname{CV}_B=0.1.
\]

Thuật toán B chậm hơn về trung bình nhưng có độ biến động tương đối thấp hơn. Chỉ số này hữu ích trong một số phép so sánh, nhưng không ổn định khi kỳ vọng gần 0 và không thay thế phân tích đuôi.

## 27. Phương sai của dữ liệu đo thực nghiệm

Khi chạy một thuật toán nhiều lần, ta thường quan sát \(n\) giá trị:

\[
x_1,x_2,\ldots,x_n.
\]

Trung bình mẫu:

\[
\bar{x}=\frac1n\sum_{i=1}^{n}x_i.
\]

Nếu \(x_1,\ldots,x_n\) là mẫu độc lập cùng phân phối từ một tổng thể có phương sai hữu hạn, phương sai mẫu không chệch thường dùng là:

\[
\boxed{
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
}
\]

với \(n\ge2\). Mẫu số \(n-1\) hiệu chỉnh việc dùng chính dữ liệu để ước lượng trung bình tổng thể dưới giả định lấy mẫu độc lập cùng phân phối. Nếu các lần đo phụ thuộc hoặc có phân phối khác nhau, công thức này không mặc nhiên còn là ước lượng không chệch. Nếu chỉ mô tả độ phân tán của chính tập dữ liệu quan sát và xem nó như toàn bộ tổng thể, có thể dùng mẫu số \(n\); cần nêu rõ quy ước.

Độ lệch chuẩn mẫu là:

\[
s=\sqrt{s^2}.
\]

Trong đo hiệu năng:

- Lặp lại cùng một workload để quan sát biến động do hệ thống hoặc ngẫu nhiên của thuật toán.
- Giữ cố định điều kiện đo khi mục tiêu là so sánh hai phiên bản.
- Ghi rõ số lần chạy, cách loại bỏ lần khởi động nóng và cách xử lý ngoại lệ.
- Không xem các lần chạy là độc lập nếu chúng dùng chung trạng thái, cache hoặc tài nguyên có ảnh hưởng nối tiếp.

Phương sai mẫu mô tả các lần đo đã thu thập; nó không tự động chứng minh cận xác suất cho mọi lần chạy tương lai. Muốn suy luận thống kê cần thêm giả định về cách lấy mẫu và phân phối.

## 28. Sai số số học khi tính phương sai

Công thức:

\[
\operatorname{Var}(X)=\mathbb{E}[X^2]-\mathbb{E}[X]^2
\]

thuận tiện về đại số nhưng có thể gây mất chính xác khi tính bằng số dấu phẩy động nếu hai số hạng rất lớn và gần nhau. Đây là hiện tượng triệt tiêu số học.

Với dữ liệu đo thực nghiệm, cách tính trực tiếp tổng bình phương độ lệch quanh trung bình mẫu thường dễ kiểm soát hơn:

\[
s^2=\frac{1}{n-1}\sum_i(x_i-\bar{x})^2.
\]

Trong luồng dữ liệu lớn, có thể dùng thuật toán cập nhật trung bình và tổng bình phương độ lệch theo từng mẫu để tránh lưu toàn bộ dữ liệu. Cần dùng công thức ổn định số phù hợp; không nên chỉ tính tổng \(x_i^2\) rồi trừ bình phương tổng nếu các giá trị có độ lớn lớn và độ phân tán nhỏ.

## 29. Khi nào phương sai hữu hạn?

Định nghĩa phương sai yêu cầu moment bậc hai hữu hạn:

\[
\mathbb{E}[X^2]<\infty.
\]

Một biến có thể có kỳ vọng hữu hạn nhưng phương sai vô hạn. Khi đó:

- Kỳ vọng vẫn có thể dùng để mô tả trung bình.
- Không thể áp dụng Chebyshev với một phương sai hữu hạn.
- Các kết luận dựa trên độ lệch chuẩn không có ý nghĩa theo định nghĩa thông thường.

Trong mô hình thời gian chạy, cần xem xét phân phối đuôi. Nếu thời gian có đuôi rất nặng, phương sai có thể không hữu hạn hoặc bị chi phối bởi những sự kiện cực hiếm. Khi đó, trung vị, phân vị hoặc các cận khác có thể mô tả hành vi điển hình phù hợp hơn.

## 30. Các giả định độc lập cần kiểm tra

Trước khi cộng phương sai của các thành phần, hãy xác định:

1. Các biến có độc lập hay chỉ không tương quan?
2. Chúng có cùng phân phối hay chỉ có cùng kỳ vọng?
3. Có điều kiện nào khiến kết quả của biến trước ảnh hưởng biến sau?
4. Việc lấy mẫu có hoàn lại hay không hoàn lại?
5. Thuật toán có dùng một nguồn ngẫu nhiên chung cho nhiều quyết định?

Ví dụ, các lần truy cập trong một workload có thể phụ thuộc vì trạng thái cache thay đổi sau mỗi lần truy cập. Việc các lần truy cập được gửi theo cùng một phân phối biên không đủ để kết luận các biến chỉ báo tương ứng độc lập.

Nếu không chứng minh được độc lập, hãy giữ các hạng hiệp phương sai hoặc dùng một bất đẳng thức phù hợp với cấu trúc phụ thuộc đã biết.

## 31. Cách chọn công cụ phân tích

| Thông tin có sẵn | Công cụ nên xem xét | Kết quả có thể rút ra |
|---|---|---|
| Chỉ biết biến không âm và kỳ vọng | Markov | Cận cho xác suất vượt ngưỡng |
| Biết kỳ vọng và phương sai hữu hạn | Chebyshev | Cận hai phía quanh kỳ vọng |
| Chỉ quan tâm một phía lệch | Cantelli | Cận xác suất một phía |
| Là tổng các biến Bernoulli độc lập | Chernoff | Cận tập trung thường mạnh hơn |
| Có nhiều thành phần phụ thuộc | Công thức hiệp phương sai | Phương sai tổng chính xác hoặc cận |
| Có dữ liệu chạy lặp | Phương sai mẫu và phân vị | Mô tả độ biến động quan sát |

Không có một bất đẳng thức duy nhất phù hợp cho mọi tình huống. Hãy chọn công cụ theo thông tin thực sự đã chứng minh hoặc đo được.

## 32. Những lỗi thường gặp

- **Nhầm phương sai với độ lệch chuẩn.** Phương sai có đơn vị bình phương; độ lệch chuẩn là căn bậc hai và có đơn vị gốc.
- **Dùng \(\mathbb{E}[X^2]\) thay cho phương sai.** Phải trừ \((\mathbb{E}[X])^2\).
- **Cho rằng phương sai luôn cộng được.** Với tổng hai biến, phải có thêm hai lần hiệp phương sai.
- **Suy ra độc lập từ hiệp phương sai bằng 0.** Không tương quan không đồng nghĩa độc lập trong trường hợp tổng quát.
- **Dùng công thức nhị thức khi các phép thử phụ thuộc.** Cần kiểm tra điều kiện độc lập.
- **Diễn giải độ lệch chuẩn như giới hạn tuyệt đối.** Độ lệch chuẩn không bảo đảm mọi giá trị nằm trong một khoảng cố định.
- **Dùng Chebyshev mà không có phương sai hữu hạn.** Điều kiện moment bậc hai phải được thỏa mãn.
- **Áp dụng Chernoff cho mọi biến có kỳ vọng.** Cần các giả định về tổng biến độc lập hoặc dạng phụ thuộc mà định lý cho phép.
- **Bỏ qua biến động khi chỉ báo cáo thời gian trung bình.** Hai hệ thống có cùng trung bình có thể có rủi ro vượt ngưỡng rất khác.
- **Coi phương sai mẫu là bảo đảm cho mọi lần chạy.** Dữ liệu thực nghiệm cần mô hình lấy mẫu và giả định thống kê để suy luận.
- **Tính phương sai bằng phép trừ hai số lớn gần nhau mà không xét sai số số học.** Có thể gây mất chính xác đáng kể.
- **Quên đơn vị.** Nếu đổi thang đo bằng hệ số \(a\), phương sai đổi theo \(a^2\), độ lệch chuẩn đổi theo \(|a|\).

## 33. Quy trình phân tích độ phân tán của một đại lượng thuật toán

Khi một đại lượng chi phí \(X\) là ngẫu nhiên, hãy làm theo thứ tự:

1. Xác định chính xác \(X\): thời gian, số phép so sánh, số va chạm hay lượng bộ nhớ.
2. Nêu nguồn ngẫu nhiên và mô hình xác suất.
3. Tính kỳ vọng \(\mu=\mathbb{E}[X]\).
4. Tính moment bậc hai hoặc biểu diễn \(X\) thành tổng biến chỉ báo.
5. Nếu \(X\) là tổng, tính phương sai từng thành phần và mọi hiệp phương sai cần thiết.
6. Chỉ bỏ hạng hiệp phương sai khi đã chứng minh chúng bằng 0.
7. Tính \(\sigma=\sqrt{\operatorname{Var}(X)}\) để diễn giải theo đơn vị gốc.
8. Chọn Markov, Chebyshev, Cantelli hoặc Chernoff theo giả định sẵn có.
9. Phân biệt kết quả kỳ vọng, độ phân tán, cận đuôi và worst-case.
10. Nếu dùng dữ liệu thực nghiệm, nêu số lần chạy, cách lấy mẫu và quy ước tính phương sai.

## 34. Tự kiểm tra

**Câu 1.** Phương sai của \(X\) được định nghĩa như thế nào?

**Đáp án:** \(\operatorname{Var}(X)=\mathbb{E}[(X-\mathbb{E}[X])^2]\), tức kỳ vọng của bình phương độ lệch khỏi kỳ vọng.

**Câu 2.** Công thức \(\mathbb{E}[X^2]-(\mathbb{E}[X])^2\) dùng để tính đại lượng nào?

**Đáp án:** Phương sai. Nó bằng moment bậc hai quanh gốc trừ bình phương kỳ vọng.

**Câu 3.** Phương sai của \(a+bX\) bằng bao nhiêu?

**Đáp án:** \(b^2\operatorname{Var}(X)\). Cộng hằng số không đổi phương sai; nhân biến với \(b\) làm phương sai nhân \(b^2\).

**Câu 4.** Khi nào phương sai của tổng hai biến bằng tổng phương sai?

**Đáp án:** Khi hiệp phương sai bằng 0; độc lập là điều kiện đủ để điều đó xảy ra.

**Câu 5.** Bất đẳng thức Chebyshev cho biết điều gì?

**Đáp án:** Với phương sai hữu hạn, \(P(|X-\mu|\ge t)\le\operatorname{Var}(X)/t^2\), tức cận xác suất để biến lệch khỏi kỳ vọng ít nhất \(t\).

**Câu 6.** Vì sao không thể dùng Chernoff chỉ từ thông tin kỳ vọng và phương sai?

**Đáp án:** Các dạng Chernoff nêu trong bài cần cấu trúc tổng các biến độc lập và điều kiện phân phối thích hợp; chỉ biết hai moment không đủ để áp dụng.

**Câu 7.** Nếu đổi đơn vị thời gian từ giây sang mili giây, phương sai thay đổi thế nào?

**Đáp án:** Giá trị thời gian nhân 1.000, nên phương sai nhân \(1.000^2\), còn độ lệch chuẩn nhân 1.000.

---

Kỳ vọng mô tả vị trí trung tâm của một đại lượng ngẫu nhiên, còn phương sai đo mức phân tán bình phương quanh kỳ vọng và độ lệch chuẩn đưa mức phân tán về đơn vị gốc. Khi phân tích tổng nhiều thành phần, phải tính cả hiệp phương sai; chỉ khi các biến độc lập hoặc có hiệp phương sai bằng 0 mới được cộng riêng các phương sai. Markov dùng kỳ vọng để chặn xác suất vượt ngưỡng, Chebyshev dùng phương sai để chặn độ lệch hai phía, còn các cận như Cantelli và Chernoff cần được chọn theo hướng lệch và giả định xác suất cụ thể. Trong phân tích thuật toán, các đại lượng này giúp phân biệt hiệu năng trung bình với độ ổn định và rủi ro đuôi, đồng thời nhắc ta ghi rõ mô hình ngẫu nhiên trước khi đưa ra kết luận.
