# Mômen (moment) và hàm sinh xác suất

Trong **Computer Science Mathematical Foundations**, nhiều đại lượng trong hệ thống máy tính là biến ngẫu nhiên nhận giá trị đếm được: số yêu cầu đến máy chủ, số gói tin bị mất, số lần thử lại, số lỗi trong một phiên chạy hoặc số nút được sinh ra trong một thuật toán. Kỳ vọng mô tả giá trị trung bình, nhưng đôi khi ta cần biết mức độ phân tán, độ lệch, xác suất xuất hiện giá trị lớn và cách kết hợp nhiều biến đếm độc lập.

**Mômen** (moment) là các đại lượng kỳ vọng của lũy thừa hoặc hàm của biến ngẫu nhiên. Chúng tóm tắt các đặc điểm quan trọng của phân phối như vị trí, độ phân tán và hình dạng. Với biến ngẫu nhiên nguyên không âm, **hàm sinh xác suất** (probability generating function, PGF) gom toàn bộ xác suất vào một hàm lũy thừa. Đạo hàm của PGF tại 1 cho các mômen giai thừa, từ đó suy ra kỳ vọng, phương sai và các mômen bậc cao.

Bài học trình bày mômen thô, mômen trung tâm và mômen giai thừa; xây dựng PGF, cách lấy xác suất và mômen từ đạo hàm; liên hệ PGF với tổng các biến độc lập; sau đó giới thiệu hàm sinh mômen (MGF), hàm sinh cumulant và cách dùng chúng trong phân tích hệ thống, thuật toán ngẫu nhiên.

## 1. Mômen của biến ngẫu nhiên

Cho biến ngẫu nhiên \(X\). Với số nguyên \(r\geq1\), **mômen bậc r quanh gốc** (raw moment) được định nghĩa:

\[
\boxed{\mu'_r=E[X^r]}.
\]

Một số mômen đầu tiên:

\[
\mu'_1=E[X],
\qquad
\mu'_2=E[X^2],
\qquad
\mu'_3=E[X^3].
\]

Mômen bậc nhất là kỳ vọng. Mômen bậc hai giúp tính phương sai, còn các mômen bậc cao chứa thông tin về hình dạng và phần đuôi của phân phối.

Mômen chỉ được xem là hữu hạn khi kỳ vọng tương ứng tồn tại. Một điều kiện thường dùng để mômen bậc \(r\) tồn tại hữu hạn là:

\[
E[|X|^r]<\infty.
\]

Với biến không âm, điều kiện này tương đương \(E[X^r]<\infty\). Với biến có thể âm, dùng giá trị tuyệt đối giúp tránh việc các phần dương và âm triệt tiêu giả tạo trong một tổng hoặc tích phân không hội tụ tuyệt đối.

## 2. Mômen trung tâm

**Mômen trung tâm** (central moment) đo độ lệch quanh kỳ vọng:

\[
\boxed{\mu_r=E[(X-E[X])^r]}.
\]

Đặt \(\mu=E[X]\). Khi đó:

- Mômen trung tâm bậc 1 luôn bằng 0:
  \[
  \mu_1=E[X-\mu]=0.
  \]
- Mômen trung tâm bậc 2 là phương sai:
  \[
  \boxed{\mu_2=\operatorname{Var}(X)=E[(X-\mu)^2]}.
  \]
- Mômen trung tâm bậc 3 phản ánh độ bất đối xứng.
- Mômen trung tâm bậc 4 liên quan đến độ nhọn và độ nặng của phần đuôi.

Phương sai cũng có thể tính từ hai mômen quanh gốc:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2}.
\]

Công thức này áp dụng khi \(E[X^2]\) hữu hạn. Nó thường thuận tiện hơn việc tính trực tiếp \(E[(X-\mu)^2]\).

## 3. Độ lệch và độ nhọn

Khi phương sai dương và các mômen cần thiết tồn tại, ta có thể chuẩn hóa mômen trung tâm để mô tả hình dạng phân phối.

**Độ lệch** (skewness) là:

\[
\boxed{
\gamma_1=
\frac{E[(X-\mu)^3]}{\sigma^3}
}
\]

với \(\sigma=\sqrt{\operatorname{Var}(X)}\).

- \(\gamma_1>0\): phân phối có xu hướng có đuôi kéo dài về bên phải.
- \(\gamma_1<0\): phân phối có xu hướng có đuôi kéo dài về bên trái.
- \(\gamma_1=0\): mômen bậc ba trung tâm bằng 0; điều đó tự nó không chứng minh phân phối đối xứng.

**Độ nhọn** (kurtosis) là:

\[
\boxed{
\gamma_2=
\frac{E[(X-\mu)^4]}{\sigma^4}
}.
\]

Một số tài liệu dùng **độ nhọn dư** (excess kurtosis):

\[
\gamma_2-3.
\]

Với phân phối chuẩn, độ nhọn bằng 3 và độ nhọn dư bằng 0. Độ nhọn chịu ảnh hưởng đáng kể từ các giá trị xa trung bình, nên hữu ích khi quan tâm đến các sự kiện hiếm hoặc phần đuôi.

Không nên diễn giải riêng skewness hoặc kurtosis như một mô tả hoàn chỉnh của phân phối. Hai phân phối khác nhau vẫn có thể có cùng một số mômen đầu tiên.

## 4. Mômen giai thừa

Với biến đếm nguyên không âm, ngoài lũy thừa \(X^r\), ta thường dùng **mômen giai thừa** (factorial moment).

Định nghĩa giai thừa giảm bậc \(r\):

\[
(X)_r=X(X-1)(X-2)\cdots(X-r+1),
\]

và quy ước:

\[
(X)_0=1.
\]

Mômen giai thừa bậc \(r\) là:

\[
\boxed{E[(X)_r]}.
\]

Một vài trường hợp:

\[
E[(X)_1]=E[X],
\]

\[
E[(X)_2]=E[X(X-1)],
\]

\[
E[(X)_3]=E[X(X-1)(X-2)].
\]

Mômen giai thừa đặc biệt phù hợp với biến đếm vì nó xuất hiện tự nhiên khi lấy đạo hàm của hàm sinh xác suất. Chẳng hạn, với số sự kiện xảy ra trong một khoảng, \(E[X(X-1)]\) liên quan đến số cặp có thứ tự gồm hai sự kiện khác nhau.

Mômen giai thừa và mômen thường có thể chuyển đổi qua lại bằng các hệ số Stirling. Với bậc thấp:

\[
E[X^2]=E[(X)_2]+E[X],
\]

\[
E[X^3]=E[(X)_3]+3E[(X)_2]+E[X].
\]

## 5. Hàm sinh xác suất (PGF)

Cho \(X\) là biến ngẫu nhiên nhận giá trị nguyên không âm:

\[
X\in\{0,1,2,\ldots\}.
\]

**Hàm sinh xác suất** (PGF) của \(X\) được định nghĩa:

\[
\boxed{
G_X(z)=E[z^X]
=\sum_{k=0}^{\infty}P(X=k)z^k
}.
\]

Ký hiệu \(z\) là biến hình thức hoặc biến số phức. Nếu đặt \(p_k=P(X=k)\), ta có:

\[
G_X(z)=p_0+p_1z+p_2z^2+\cdots.
\]

Hệ số của \(z^k\) chính là xác suất \(P(X=k)\). Vì vậy PGF lưu giữ toàn bộ phân phối của biến đếm, không chỉ một vài mômen.

### Miền hội tụ và các tính chất cơ bản

Do \(\sum_{k=0}^{\infty}p_k=1\), chuỗi PGF hội tụ tuyệt đối khi \(|z|\leq1\). Bán kính hội tụ của chuỗi lũy thừa ít nhất bằng 1.

Các tính chất quan trọng:

\[
G_X(1)=\sum_{k=0}^{\infty}p_k=1,
\]

\[
G_X(0)=p_0=P(X=0).
\]

Giá trị tại \(z=1\) thể hiện tổng xác suất bằng 1; giá trị tại \(z=0\) cho xác suất biến đếm bằng 0.

Nếu PGF có đạo hàm tại 0, hệ số xác suất có thể khôi phục bằng:

\[
\boxed{
P(X=k)=\frac{G_X^{(k)}(0)}{k!}
}.
\]

Do đó, hai biến nguyên không âm có cùng PGF trên miền xác định thì có cùng phân phối.

## 6. Đạo hàm PGF và mômen giai thừa

Lấy đạo hàm chuỗi PGF:

\[
G_X'(z)
=
\sum_{k=1}^{\infty}kp_kz^{k-1}.
\]

Nếu mômen bậc nhất hữu hạn, cho \(z\) tiến đến 1 từ phía trong miền hội tụ:

\[
\boxed{G_X'(1)=E[X]}.
\]

Lấy đạo hàm lần thứ hai:

\[
G_X''(z)
=
\sum_{k=2}^{\infty}k(k-1)p_kz^{k-2}.
\]

Vì vậy, nếu mômen giai thừa bậc hai hữu hạn:

\[
\boxed{G_X''(1)=E[X(X-1)]}.
\]

Tổng quát, với \(r\geq1\):

\[
\boxed{
G_X^{(r)}(1)=E[(X)_r]
}
\]

khi mômen giai thừa tương ứng hữu hạn. Nếu mômen không hữu hạn, đạo hàm tại 1 có thể phân kỳ; không được mặc định mọi đạo hàm tại 1 đều tồn tại hữu hạn.

### Suy ra phương sai

Từ:

\[
X^2=X(X-1)+X,
\]

ta có:

\[
E[X^2]=G_X''(1)+G_X'(1).
\]

Do đó:

\[
\boxed{
\operatorname{Var}(X)
=
G_X''(1)+G_X'(1)-[G_X'(1)]^2
}.
\]

PGF cho phép tính trực tiếp kỳ vọng và phương sai của biến đếm mà không cần lập lại bảng xác suất cho từng giá trị.

## 7. Mômen thường từ mômen giai thừa

Mômen thường có thể được biểu diễn bằng mômen giai thừa thông qua **số Stirling loại hai** \(S(r,j)\):

\[
X^r=\sum_{j=0}^{r}S(r,j)(X)_j.
\]

Lấy kỳ vọng:

\[
\boxed{
E[X^r]
=
\sum_{j=0}^{r}S(r,j)G_X^{(j)}(1)
}.
\]

Với \(r\geq1\), số hạng \(j=0\) bằng 0 vì \(S(r,0)=0\).

Một vài công thức:

\[
E[X]=G'(1),
\]

\[
E[X^2]=G''(1)+G'(1),
\]

\[
E[X^3]=G'''(1)+3G''(1)+G'(1).
\]

Công thức tổng quát giúp lấy các mômen bậc cao bằng đạo hàm PGF. Trong thực hành, ta thường chỉ cần một vài mômen đầu để tính phương sai, độ lệch hoặc chặn xác suất đuôi.

## 8. PGF của tổng các biến độc lập

Một tính chất rất hữu ích của PGF là khả năng biểu diễn tổng các biến đếm độc lập.

Nếu \(X,Y\) độc lập và đều nguyên không âm, đặt:

\[
S=X+Y.
\]

Khi đó:

\[
\begin{aligned}
G_S(z)
&=E[z^{X+Y}]\\
&=E[z^Xz^Y]\\
&=E[z^X]E[z^Y].
\end{aligned}
\]

Suy ra:

\[
\boxed{G_{X+Y}(z)=G_X(z)G_Y(z)}.
\]

Tổng quát, nếu \(X_1,\ldots,X_n\) độc lập:

\[
\boxed{
G_{\sum_{i=1}^{n}X_i}(z)
=
\prod_{i=1}^{n}G_{X_i}(z)
}.
\]

Tính chất này giúp tìm phân phối của tổng bằng phép nhân các hàm, sau đó lấy hệ số của \(z^k\). Nó thường đơn giản hơn việc liệt kê mọi tổ hợp giá trị có thể.

Nếu các biến phụ thuộc, không được tự động nhân PGF biên. Khi đó cần phân phối chung hoặc thông tin có điều kiện thích hợp.

## 9. Ví dụ PGF của phân phối Bernoulli

Cho \(X\sim\operatorname{Bernoulli}(p)\), tức là:

\[
P(X=0)=1-p,\qquad P(X=1)=p.
\]

PGF là:

\[
\boxed{G_X(z)=1-p+pz}.
\]

Đạo hàm:

\[
G_X'(z)=p,\qquad G_X''(z)=0.
\]

Suy ra:

\[
E[X]=G_X'(1)=p,
\]

\[
\operatorname{Var}(X)
=0+p-p^2=p(1-p).
\]

Ví dụ, nếu một yêu cầu độc lập có xác suất lỗi \(p=0.02\), biến chỉ báo lỗi có kỳ vọng 0.02 và phương sai \(0.02\cdot0.98\).

## 10. Ví dụ PGF của phân phối nhị thức

Cho \(X\sim\operatorname{Binomial}(n,p)\), biểu diễn số lần thành công trong \(n\) phép thử Bernoulli độc lập.

PGF của một phép thử là \(1-p+pz\). Vì tổng các biến chỉ báo độc lập có PGF bằng tích các PGF:

\[
\boxed{
G_X(z)=(1-p+pz)^n
}.
\]

Lấy đạo hàm:

\[
G_X'(z)=np(1-p+pz)^{n-1}.
\]

Do đó:

\[
E[X]=G_X'(1)=np.
\]

Đạo hàm bậc hai:

\[
G_X''(1)=n(n-1)p^2.
\]

Suy ra:

\[
\begin{aligned}
\operatorname{Var}(X)
&=n(n-1)p^2+np-(np)^2\\
&=np(1-p).
\end{aligned}
\]

Ví dụ, nếu gửi 100 gói tin độc lập và xác suất mỗi gói bị mất là \(p=0.01\), số gói mất có phân phối nhị thức với kỳ vọng 1 và phương sai 0.99.

## 11. Ví dụ PGF của phân phối Poisson

Cho \(X\sim\operatorname{Poisson}(\lambda)\), với:

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\qquad k=0,1,2,\ldots.
\]

PGF:

\[
\begin{aligned}
G_X(z)
&=\sum_{k=0}^{\infty}
e^{-\lambda}\frac{\lambda^k}{k!}z^k\\
&=e^{-\lambda}
\sum_{k=0}^{\infty}\frac{(\lambda z)^k}{k!}\\
&=\boxed{e^{\lambda(z-1)}}.
\end{aligned}
\]

Đạo hàm:

\[
G_X'(z)=\lambda e^{\lambda(z-1)},
\]

\[
G_X''(z)=\lambda^2e^{\lambda(z-1)}.
\]

Tại \(z=1\):

\[
E[X]=\lambda,\qquad G_X''(1)=\lambda^2.
\]

Phương sai:

\[
\operatorname{Var}(X)
=\lambda^2+\lambda-\lambda^2
=\boxed{\lambda}.
\]

Nếu số yêu cầu đến trong một khoảng thời gian tuân theo mô hình Poisson với tốc độ trung bình \(\lambda\), PGF cho ta cả xác suất không có yêu cầu lẫn các mômen của số yêu cầu.

## 12. Ví dụ PGF của phân phối hình học

Quy ước \(X\) là số lần thất bại trước lần thành công đầu tiên, với xác suất thành công \(p\), \(q=1-p\). Khi đó:

\[
P(X=k)=pq^k,\qquad k=0,1,2,\ldots.
\]

PGF là chuỗi hình học:

\[
\begin{aligned}
G_X(z)
&=\sum_{k=0}^{\infty}pq^kz^k\\
&=p\sum_{k=0}^{\infty}(qz)^k\\
&=\boxed{\frac{p}{1-qz}},
\end{aligned}
\]

với \(|qz|<1\).

Đạo hàm:

\[
G_X'(z)=\frac{pq}{(1-qz)^2},
\]

\[
G_X''(z)=\frac{2pq^2}{(1-qz)^3}.
\]

Tại \(z=1\), do \(1-q=p\):

\[
E[X]=\frac{q}{p},
\]

\[
E[X(X-1)]=\frac{2q^2}{p^2}.
\]

Suy ra:

\[
\boxed{\operatorname{Var}(X)=\frac{q}{p^2}}.
\]

Cần nêu rõ quy ước của phân phối hình học. Một số tài liệu định nghĩa biến là số phép thử cho đến thành công đầu tiên, nhận giá trị từ 1; khi đó PGF có thêm một thừa số \(z\), kỳ vọng tăng 1, còn phương sai giữ nguyên.

## 13. Hàm sinh mômen (MGF)

PGF phù hợp với biến nguyên không âm. Với biến ngẫu nhiên tổng quát, ta thường dùng **hàm sinh mômen** (moment generating function, MGF):

\[
\boxed{M_X(t)=E[e^{tX}]}.
\]

MGF được xem là tồn tại trong một lân cận của \(t=0\) nếu kỳ vọng này hữu hạn với mọi \(t\) đủ gần 0. Khi MGF hữu hạn trong một khoảng mở chứa 0, ta có thể lấy đạo hàm tại 0 để tìm mômen:

\[
\boxed{M_X^{(r)}(0)=E[X^r]}.
\]

Đặc biệt:

\[
M_X(0)=1,\qquad M_X'(0)=E[X],
\]

\[
M_X''(0)=E[X^2],
\]

và:

\[
\operatorname{Var}(X)=M_X''(0)-[M_X'(0)]^2.
\]

Điều kiện tồn tại quanh 0 rất quan trọng. Không phải mọi biến ngẫu nhiên đều có MGF hữu hạn trong một khoảng mở quanh 0. Nếu MGF không tồn tại, không được dùng đạo hàm MGF như thể các mômen tự động tồn tại.

### Quan hệ giữa MGF và PGF

Nếu \(X\) nguyên không âm và PGF hữu hạn tại \(e^t\), thì:

\[
\boxed{M_X(t)=G_X(e^t)}.
\]

Thật vậy:

\[
E[e^{tX}]=E[(e^t)^X].
\]

Vì vậy PGF là công cụ tự nhiên cho biến đếm, còn MGF áp dụng được cho cả biến liên tục và biến có giá trị âm khi điều kiện hội tụ được thỏa mãn.

## 14. MGF của phân phối Poisson

Với \(X\sim\operatorname{Poisson}(\lambda)\), thay \(z=e^t\) vào PGF:

\[
\begin{aligned}
M_X(t)
&=G_X(e^t)\\
&=e^{\lambda(e^t-1)}.
\end{aligned}
\]

Do đó:

\[
\boxed{M_X(t)=e^{\lambda(e^t-1)}}.
\]

Lấy đạo hàm:

\[
M_X'(t)=\lambda e^t e^{\lambda(e^t-1)}.
\]

Tại \(t=0\):

\[
E[X]=M_X'(0)=\lambda.
\]

Đạo hàm bậc hai tại 0 cho:

\[
E[X^2]=\lambda^2+\lambda.
\]

Vì vậy:

\[
\operatorname{Var}(X)=E[X^2]-E[X]^2=\lambda.
\]

Ví dụ cho thấy PGF và MGF đưa đến cùng kết quả; MGF cũng mở rộng cách làm sang các biến không phải số đếm.

## 15. Hàm sinh cumulant

Một hàm liên quan là **hàm sinh cumulant** (cumulant generating function, CGF):

\[
\boxed{K_X(t)=\ln M_X(t)}
\]

khi MGF tồn tại và dương trong một lân cận của 0.

Các đạo hàm tại 0 tạo ra cumulant:

\[
K_X'(0)=E[X],
\]

\[
K_X''(0)=\operatorname{Var}(X).
\]

Cumulant bậc cao mô tả thêm hình dạng phân phối. Cumulant có ưu điểm là cộng được khi cộng các biến độc lập.

Nếu \(X,Y\) độc lập:

\[
M_{X+Y}(t)=M_X(t)M_Y(t).
\]

Lấy log:

\[
\boxed{K_{X+Y}(t)=K_X(t)+K_Y(t)}.
\]

Vì vậy, khi phân tích tổng nhiều thành phần độc lập, CGF thường giúp biểu diễn các đại lượng cộng dồn gọn hơn.

## 16. PGF, MGF và CDF khác nhau thế nào?

| Hàm | Định nghĩa | Công dụng chính |
|---|---|---|
| PGF | \(G_X(z)=E[z^X]\) | Biến nguyên không âm; hệ số cho xác suất từng giá trị |
| MGF | \(M_X(t)=E[e^{tX}]\) | Sinh mômen quanh gốc khi tồn tại gần 0 |
| CGF | \(K_X(t)=\ln M_X(t)\) | Sinh cumulant; cộng được với biến độc lập |
| CDF | \(F_X(x)=P(X\leq x)\) | Mô tả phân phối tổng quát, luôn xác định với biến ngẫu nhiên thực |

PGF và MGF có liên hệ qua \(M_X(t)=G_X(e^t)\) khi \(X\) nguyên không âm và các biểu thức hữu hạn. CDF không cần giả định mômen tồn tại; do đó nó vẫn mô tả được các phân phối có đuôi nặng mà MGF không hữu hạn quanh 0.

Một lưu ý: MGF nếu tồn tại trong một khoảng mở quanh 0 sẽ xác định duy nhất phân phối. Chỉ biết một số hữu hạn mômen thì thường không đủ để xác định duy nhất phân phối.

## 17. Dùng mômen để đánh giá xác suất đuôi

Mômen không chỉ mô tả hình dạng phân phối; chúng còn tạo ra các chặn xác suất.

Với \(X\geq0\) và \(a>0\), bất đẳng thức Markov:

\[
\boxed{P(X\geq a)\leq\frac{E[X]}{a}}
\]

dùng mômen bậc nhất để chặn xác suất một biến đếm vượt ngưỡng.

Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn, bất đẳng thức Chebyshev:

\[
\boxed{
P(|X-\mu|\geq a)
\leq
\frac{\operatorname{Var}(X)}{a^2}
}.
\]

Chebyshev dùng mômen trung tâm bậc hai để kiểm soát xác suất lệch xa trung bình. Các mômen bậc cao có thể tạo ra chặn mạnh hơn trong một số tình huống, nhưng cần kiểm tra chúng có tồn tại hữu hạn hay không.

Ví dụ, nếu số yêu cầu trong một khoảng có kỳ vọng 100 và phương sai 100, Chebyshev cho:

\[
P(|X-100|\geq20)\leq\frac{100}{20^2}=\frac14.
\]

Đây là chặn bảo đảm từ hai mômen; xác suất thật có thể nhỏ hơn đáng kể.

## 18. Ứng dụng trong khoa học máy tính

### Số yêu cầu đến hệ thống

PGF của số yêu cầu cho biết xác suất không có yêu cầu \(G(0)\), kỳ vọng số yêu cầu \(G'(1)\), và phương sai qua đạo hàm bậc hai. Với các nguồn yêu cầu độc lập, PGF của tổng bằng tích các PGF thành phần.

### Số lần thử lại

Nếu mỗi lần thử lại độc lập với xác suất thành công cố định, biến đếm số lần thất bại có thể được mô hình hóa bằng phân phối hình học. PGF giúp tính xác suất phải thử lại đúng \(k\) lần và kỳ vọng số lần thất bại.

### Số lỗi trong nhiều tác vụ

Nếu mỗi tác vụ có chỉ báo lỗi Bernoulli độc lập, tổng số lỗi có phân phối nhị thức. Nếu xác suất lỗi nhỏ và số tác vụ lớn trong điều kiện xấp xỉ thích hợp, phân phối Poisson có thể là mô hình gần đúng.

### Phân tích thuật toán ngẫu nhiên

Số phép so sánh, số lần gọi đệ quy hoặc số nút được sinh ra là các biến đếm. Mômen của chúng cho biết chi phí trung bình và độ biến thiên; PGF có thể mô tả toàn bộ phân phối số bước khi có cấu trúc đệ quy phù hợp.

### Mạng hàng đợi và quá trình phân nhánh

PGF được dùng để mô tả số khách đến, số khách rời hàng đợi hoặc số con của một nút trong quá trình phân nhánh. Trong mô hình phân nhánh, PGF giúp nghiên cứu xác suất quá trình cuối cùng tuyệt chủng và kỳ vọng số thế hệ.

## 19. Quy trình chọn và sử dụng hàm sinh

1. **Xác định miền giá trị:** nếu biến nhận số nguyên không âm, PGF thường là lựa chọn tự nhiên.
2. **Kiểm tra mômen cần dùng:** xác định kỳ vọng, phương sai hay mômen bậc cao có hữu hạn không.
3. **Lập hàm:** dùng tổng xác suất \(G(z)=\sum_k p_kz^k\), hoặc \(M(t)=E[e^{tX}]\) khi MGF tồn tại.
4. **Kiểm tra chuẩn hóa:** PGF phải thỏa \(G(1)=1\); MGF phải thỏa \(M(0)=1\).
5. **Lấy đạo hàm đúng điểm:** PGF lấy tại \(z=1\) để có mômen giai thừa; MGF lấy tại \(t=0\) để có mômen thường.
6. **Chuyển mômen:** dùng công thức phương sai hoặc số Stirling để đổi mômen giai thừa thành mômen thường.
7. **Kết hợp biến độc lập:** nhân PGF hoặc MGF; với CGF thì cộng.
8. **Diễn giải kết quả:** gắn kỳ vọng, phương sai và chặn xác suất với đại lượng thực tế của hệ thống.

## 20. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Đồng nhất mômen bậc hai với phương sai | \(E[X^2]\) là mômen thô; phương sai là \(E[X^2]-(E[X])^2\). |
| Quên điều kiện mômen tồn tại | Đạo hàm tại điểm cần xét có thể vô hạn hoặc không tồn tại. |
| Dùng PGF cho biến nhận giá trị âm mà không kiểm tra | PGF chuẩn dành cho biến nguyên không âm; MGF phù hợp tổng quát hơn nếu hội tụ. |
| Lấy đạo hàm PGF tại 0 để tìm kỳ vọng | Đạo hàm tại 0 cho hệ số xác suất; đạo hàm tại 1 cho mômen giai thừa. |
| Nhầm \(G''(1)\) với \(E[X^2]\) | \(G''(1)=E[X(X-1)]\), nên \(E[X^2]=G''(1)+G'(1)\). |
| Quên bình phương kỳ vọng khi tính phương sai | \(\operatorname{Var}(X)=G''(1)+G'(1)-[G'(1)]^2\). |
| Nhân PGF của hai biến phụ thuộc | Tính chất tích chỉ áp dụng khi các biến độc lập. |
| Cho rằng MGF luôn tồn tại | Một số phân phối không có MGF hữu hạn trong lân cận 0. |
| Nghĩ một số hữu hạn mômen xác định duy nhất phân phối | Nói chung không đủ; MGF tồn tại quanh 0 mới bảo đảm xác định duy nhất. |
| Nhầm hai quy ước phân phối hình học | Phải nêu rõ biến đếm số thất bại hay số phép thử đến thành công. |
| Xem chặn Markov hoặc Chebyshev là xác suất chính xác | Đây là cận trên bảo đảm, không phải giá trị xác suất thực. |

## 21. Tự kiểm tra

**Câu 1.** Mômen thô bậc \(r\) của \(X\) được định nghĩa như thế nào?

**Gợi ý:** \(E[X^r]\), nếu kỳ vọng này tồn tại.

**Câu 2.** Mômen trung tâm bậc hai là đại lượng nào?

**Gợi ý:** Phương sai \(\operatorname{Var}(X)\).

**Câu 3.** PGF của biến nguyên không âm \(X\) là gì?

**Gợi ý:** \(G_X(z)=E[z^X]=\sum_{k\geq0}P(X=k)z^k\).

**Câu 4.** \(G_X(0)\) và \(G_X(1)\) có ý nghĩa gì?

**Gợi ý:** \(G_X(0)=P(X=0)\), còn \(G_X(1)=1\).

**Câu 5.** Đạo hàm bậc nhất của PGF tại 1 cho biết gì?

**Gợi ý:** \(G_X'(1)=E[X]\), nếu kỳ vọng hữu hạn.

**Câu 6.** Vì sao \(G_X''(1)\) không trực tiếp bằng mômen thô bậc hai?

**Gợi ý:** Nó bằng \(E[X(X-1)]\); phải cộng thêm \(E[X]\) để được \(E[X^2]\).

**Câu 7.** PGF của tổng hai biến độc lập liên hệ với PGF từng biến ra sao?

**Gợi ý:** Bằng tích hai PGF.

**Câu 8.** MGF sinh mômen tại điểm nào và cần điều kiện gì?

**Gợi ý:** Lấy đạo hàm tại \(t=0\); cần MGF hữu hạn trong một lân cận của 0 để dùng kết quả chuẩn.

**Câu 9.** Độc lập có kéo theo hiệp phương sai bằng 0 không?

**Gợi ý:** Có, nếu các mômen bậc hai liên quan hữu hạn; chiều ngược lại không đúng nói chung.

## 22. Kết nối với các chủ đề tiếp theo

Mômen tóm tắt các đặc điểm của phân phối: mômen bậc nhất cho kỳ vọng, mômen trung tâm bậc hai cho phương sai, còn các mômen bậc cao mô tả thêm hình dạng. Với biến đếm nguyên không âm, PGF mã hóa toàn bộ phân phối và biến các phép tính mômen giai thừa thành phép lấy đạo hàm. MGF mở rộng ý tưởng sinh mômen cho các biến tổng quát khi nó hội tụ quanh 0.

Trong khoa học máy tính, những công cụ này hỗ trợ phân tích số yêu cầu, số lỗi, số lần thử lại, số bước của thuật toán và các quá trình đếm. Khi sử dụng, hãy kiểm tra miền giá trị và điều kiện hội tụ trước, phân biệt mômen thô với mômen trung tâm, rồi chỉ nhân các hàm sinh khi giả thiết độc lập được thỏa mãn.