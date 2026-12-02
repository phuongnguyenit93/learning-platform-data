# Vectơ ngẫu nhiên và mối liên hệ giữa các thành phần

Một lần thực hiện thuật toán có thể tạo ra đồng thời thời gian chạy, số phép so sánh và lượng bộ nhớ sử dụng. Một yêu cầu mạng có thể được mô tả bằng kích thước dữ liệu, thời gian chờ và trạng thái thành công. Những đại lượng này thuộc cùng một kết quả quan sát, nên cần được nghiên cứu như một bộ có quan hệ giữa các thành phần.

**Vectơ ngẫu nhiên** biểu diễn bộ đại lượng đó. Phân phối chung mô tả toàn bộ quan hệ xác suất; các đại lượng như hiệp phương sai và tương quan tóm tắt một phần quan hệ, đặc biệt là quan hệ tuyến tính. Phân biệt hai mức thông tin này giúp tránh suy luận rằng “không tương quan” đồng nghĩa với “không phụ thuộc”.

## 1. Định nghĩa vectơ ngẫu nhiên

Cho các biến ngẫu nhiên thực \(X_1,\ldots,X_d\) cùng xác định trên không gian mẫu \(\Omega\). Một vectơ ngẫu nhiên d chiều là:

\[
\mathbf X=
\begin{pmatrix}
X_1\\X_2\\\vdots\\X_d
\end{pmatrix}
:\Omega\longrightarrow\mathbb R^d.
\]

Với một kết quả sơ cấp \(\omega\), vectơ nhận một giá trị cụ thể:

\[
\mathbf X(\omega)=
\begin{pmatrix}
X_1(\omega)\\X_2(\omega)\\\vdots\\X_d(\omega)
\end{pmatrix}.
\]

Mỗi \(X_i\) là một thành phần. Việc viết chúng thành vectơ không tạo thêm giả định độc lập hoặc giả định rằng chúng có cùng phân phối.

Ví dụ:

\[
\mathbf X=
\begin{pmatrix}
\text{thời gian xử lý}\\
\text{số phép so sánh}\\
\text{bộ nhớ sử dụng}
\end{pmatrix}.
\]

Các thành phần có thể khác đơn vị, khác tập giá trị và khác mức biến động. Một thành phần hằng cũng hợp lệ. Điều cốt yếu là mọi thành phần cùng mô tả một kết quả \(\omega\) của mô hình.

### 1.1. Phân biệt vectơ và một giá trị của vectơ

\(\mathbf X\) là một hàm ngẫu nhiên. Vectơ số \(\mathbf x=(x_1,\ldots,x_d)^{\mathsf T}\) là một giá trị mà nó có thể nhận.

Tương tự, một tập dữ liệu gồm N quan sát:

\[
\mathbf x^{(1)},\mathbf x^{(2)},\ldots,\mathbf x^{(N)}
\]

khác với một vectơ có N thành phần. Số chiều d là số đại lượng trong mỗi quan sát; N là số lần quan sát.

## 2. Phân phối chung giữ quan hệ giữa các thành phần

Với vectơ rời rạc, PMF chung là:

\[
p_{\mathbf X}(x_1,\ldots,x_d)
=P(X_1=x_1,\ldots,X_d=x_d).
\]

Nó mô tả xác suất của từng tổ hợp giá trị. Phân phối riêng của một thành phần được lấy bằng cách cộng qua các thành phần còn lại.

Biết tất cả phân phối riêng chưa đủ biết phân phối chung. Chẳng hạn, X và Y đều có thể nhận 0, 1 với xác suất \(1/2\), nhưng:

- Có mô hình trong đó \(Y=X\).
- Có mô hình trong đó \(Y=1-X\).
- Có mô hình trong đó X và Y độc lập.

Ba mô hình có cùng phân phối riêng nhưng quan hệ giữa các thành phần khác nhau.

Một ràng buộc cấu trúc cũng có thể hạn chế tập giá trị của vectơ. Nếu Y đếm số lỗi trong X tác vụ thì \(Y\le X\); không phải mọi cặp từ tích hai tập giá trị đều hợp lệ.

## 3. Ví dụ xuyên suốt: chi phí hai giai đoạn

Xét một yêu cầu được xử lý qua hai giai đoạn tuần tự. Gọi X và Y là thời gian của từng giai đoạn, đo bằng cùng một đơn vị. Mỗi giai đoạn có thể tốn 1 hoặc 3 đơn vị. Giả sử mô hình chung là:

| \(p_{X,Y}(x,y)\) | \(y=1\) | \(y=3\) | Tổng hàng |
|---|---:|---:|---:|
| \(x=1\) | 0.4 | 0.1 | 0.5 |
| \(x=3\) | 0.1 | 0.4 | 0.5 |
| Tổng cột | 0.5 | 0.5 | 1 |

Mỗi thành phần có cùng PMF:

\[
P(X=1)=P(X=3)=\frac12,
\]

\[
P(Y=1)=P(Y=3)=\frac12.
\]

Nhưng chúng không độc lập, vì:

\[
P(X=3,Y=3)=0.4\ne0.25=P(X=3)P(Y=3).
\]

Các trường hợp cả hai nhanh hoặc cả hai chậm có tổng xác suất 0.8; hai trường hợp một nhanh, một chậm chỉ có tổng xác suất 0.2. Đây có thể là một mô hình khi độ khó đầu vào tác động lên cả hai giai đoạn, nhưng bảng xác suất tự nó chưa chứng minh một cơ chế nhân quả cụ thể.

Xác suất Y chậm khi biết X chậm là:

\[
P(Y=3\mid X=3)=\frac{0.4}{0.5}=0.8,
\]

lớn hơn xác suất chậm vô điều kiện của Y là 0.5. Thông tin về một thành phần làm thay đổi phân bố thành phần kia.

## 4. Độc lập của các thành phần

Hai thành phần X, Y độc lập khi với mọi tập giá trị thích hợp A, B:

\[
P(X\in A,Y\in B)=P(X\in A)P(Y\in B).
\]

Trong trường hợp rời rạc, điều này tương đương với:

\[
p_{X,Y}(x,y)=p_X(x)p_Y(y)
\]

cho mọi cặp \((x,y)\).

Với d thành phần, độc lập đồng thời yêu cầu:

\[
\boxed{
P(X_1\in B_1,\ldots,X_d\in B_d)
=\prod_{i=1}^{d}P(X_i\in B_i)
}
\]

cho mọi lựa chọn các tập thích hợp \(B_1,\ldots,B_d\). Với vectơ rời rạc, PMF chung khi đó là tích các PMF riêng.

Độc lập từng đôi chỉ kiểm soát các cặp thành phần; nó không bảo đảm độc lập đồng thời của cả vectơ khi \(d\ge3\). Một quan hệ chỉ xuất hiện khi biết nhiều thành phần cùng lúc vẫn có thể tồn tại.

Độc lập là một tính chất của toàn bộ phân phối chung. Các đại lượng tóm tắt như trung bình và hiệp phương sai thường không đủ để xác nhận tính chất này.

## 5. Vectơ kỳ vọng: vị trí trung bình của các thành phần

Nếu các thành phần có kỳ vọng hữu hạn, vectơ kỳ vọng được định nghĩa theo từng thành phần:

\[
\boxed{
\boldsymbol\mu=\mathbb E[\mathbf X]
=
\begin{pmatrix}
\mathbb E[X_1]\\\vdots\\\mathbb E[X_d]
\end{pmatrix}.
}
\]

Với ví dụ hai giai đoạn:

\[
\mathbb E[X]=1\cdot0.5+3\cdot0.5=2,
\]

và tương tự \(\mathbb E[Y]=2\). Do đó:

\[
\boldsymbol\mu=
\begin{pmatrix}2\\2\end{pmatrix}.
\]

Vectơ trung bình không nhất thiết là một kết quả có thể quan sát. Trong ví dụ, cả X và Y chỉ nhận 1 hoặc 3, nên cặp \((2,2)\) không xuất hiện dù đó là vectơ kỳ vọng.

Biết \(\boldsymbol\mu\) cho biết trung tâm theo từng thành phần, nhưng chưa cho biết độ phân tán hoặc cách các thành phần cùng biến động.

## 6. Hiệp phương sai: trung bình của tích các độ lệch

Giả sử X và Y có mômen bậc hai hữu hạn. Hiệp phương sai được định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])].
}
\]

Khai triển và dùng tính tuyến tính:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y].
}
\]

Cách đọc dấu:

- Khi cả hai độ lệch cùng dấu, tích của chúng dương.
- Khi hai độ lệch trái dấu, tích của chúng âm.
- Hiệp phương sai là trung bình có trọng số của những tích đó.

Hiệp phương sai dương phản ánh xu hướng cùng chiều theo nghĩa này; hiệp phương sai âm phản ánh xu hướng ngược chiều. Nó không khẳng định mọi quan sát đều đi theo một đường thẳng hoặc luôn thay đổi cùng chiều.

### 6.1. Tính trong ví dụ hai giai đoạn

Ta có:

\[
\begin{aligned}
\mathbb E[XY]
&=1\cdot1\cdot0.4+1\cdot3\cdot0.1\\
&\quad+3\cdot1\cdot0.1+3\cdot3\cdot0.4\\
&=4.6.
\end{aligned}
\]

Vì \(\mathbb E[X]=\mathbb E[Y]=2\):

\[
\operatorname{Cov}(X,Y)=4.6-2\cdot2=0.6.
\]

Mỗi thành phần có phương sai:

\[
\operatorname{Var}(X)
=0.5(1-2)^2+0.5(3-2)^2=1,
\]

và \(\operatorname{Var}(Y)=1\).

### 6.2. Độc lập kéo theo hiệp phương sai bằng 0

Khi X và Y độc lập và có mômen bậc hai hữu hạn:

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y],
\]

nên:

\[
\operatorname{Cov}(X,Y)=0.
\]

Hai biến có hiệp phương sai bằng 0 được gọi là không tương quan. Chiều ngược lại, không tương quan kéo theo độc lập, không đúng nói chung.

## 7. Hệ số tương quan: chuẩn hóa hiệp phương sai

Nếu cả hai phương sai đều dương, đặt:

\[
\boxed{
\rho_{X,Y}=
\frac{\operatorname{Cov}(X,Y)}
{\sqrt{\operatorname{Var}(X)}\sqrt{\operatorname{Var}(Y)}}.
}
\]

Hệ số tương quan không có đơn vị, và bất đẳng thức Cauchy–Schwarz cho:

\[
-1\le\rho_{X,Y}\le1.
\]

Trong ví dụ:

\[
\rho_{X,Y}=\frac{0.6}{1\cdot1}=0.6.
\]

Hiệp phương sai phụ thuộc đơn vị đo: đổi từ giây sang mili giây làm thay đổi độ lớn của nó. Tương quan chuẩn hóa theo độ lệch chuẩn nên thuận tiện hơn khi so sánh những thang đo khác nhau.

Nếu một thành phần có phương sai 0, hệ số tương quan theo công thức này không xác định vì mẫu số bằng 0. Không được tự gán tương quan bằng 0 cho một thành phần hằng.

Với các phương sai dương, tương quan bằng 1 hoặc \(-1\) tương ứng một quan hệ affine chính xác gần như chắc chắn, với hệ số góc dương hoặc âm. Cụm “gần như chắc chắn” cho phép bỏ qua một tập kết quả có xác suất 0.

Giá trị tương quan 0 chỉ loại bỏ quan hệ tuyến tính theo hiệp phương sai; nó không loại bỏ mọi quan hệ phi tuyến.

## 8. Phản ví dụ: không tương quan nhưng phụ thuộc hoàn toàn về hàm

Cho X nhận các giá trị \(-1,0,1\), mỗi giá trị có xác suất \(1/3\). Đặt:

\[
Y=X^2.
\]

Bảng giá trị:

| X | Y | XY | Xác suất |
|---|---:|---:|---:|
| \(-1\) | 1 | \(-1\) | \(1/3\) |
| 0 | 0 | 0 | \(1/3\) |
| 1 | 1 | 1 | \(1/3\) |

Ta có:

\[
\mathbb E[X]=0,\qquad
\mathbb E[Y]=\frac23,\qquad
\mathbb E[XY]=0.
\]

Do đó:

\[
\operatorname{Cov}(X,Y)=0.
\]

Cả hai phương sai đều dương:

\[
\operatorname{Var}(X)=\frac23,
\qquad
\operatorname{Var}(Y)=\frac29,
\]

nên hệ số tương quan cũng bằng 0.

Nhưng Y được xác định hoàn toàn khi biết X. Chẳng hạn:

\[
P(Y=0\mid X=0)=1,
\]

trong khi:

\[
P(Y=0)=\frac13.
\]

X và Y không độc lập. Độ lệch âm và dương của X triệt tiêu nhau trong trung bình tích, làm hiệp phương sai bằng 0 dù quan hệ \(Y=X^2\) vẫn hiện diện.

Đây là lý do không thể dùng một hệ số tương quan bằng 0 làm chứng minh tổng quát cho độc lập.

## 9. Ma trận hiệp phương sai

Giả sử mọi thành phần của \(\mathbf X\) có mômen bậc hai hữu hạn. Ma trận hiệp phương sai là:

\[
\boxed{
\Sigma=\mathbb E\big[(\mathbf X-\boldsymbol\mu)
(\mathbf X-\boldsymbol\mu)^{\mathsf T}\big].
}
\]

Phần tử ở hàng i, cột j là:

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Cấu trúc:

\[
\Sigma=
\begin{pmatrix}
\operatorname{Var}(X_1)&\operatorname{Cov}(X_1,X_2)&\cdots\\
\operatorname{Cov}(X_2,X_1)&\operatorname{Var}(X_2)&\cdots\\
\vdots&\vdots&\ddots
\end{pmatrix}.
\]

Đường chéo chứa các phương sai; các phần tử ngoài đường chéo chứa hiệp phương sai giữa những cặp thành phần.

Với hai giai đoạn:

\[
\Sigma=
\begin{pmatrix}
1&0.6\\
0.6&1
\end{pmatrix}.
\]

Ma trận đối xứng vì \(\operatorname{Cov}(X_i,X_j)=\operatorname{Cov}(X_j,X_i)\). Các phần tử ngoài đường chéo có thể âm; không có yêu cầu mọi ô của ma trận phải không âm.

### 9.1. Ma trận hiệp phương sai luôn nửa xác định dương

Với mọi vectơ hệ số thực \(\mathbf a\):

\[
\boxed{
\mathbf a^{\mathsf T}\Sigma\mathbf a
=\operatorname{Var}(\mathbf a^{\mathsf T}\mathbf X)\ge0.
}
\]

Đây là tính nửa xác định dương. Nó cho biết mọi tổ hợp tuyến tính của các thành phần đều phải có phương sai không âm.

Ví dụ, ma trận đối xứng:

\[
M=\begin{pmatrix}1&2\\2&1\end{pmatrix}
\]

không thể là ma trận hiệp phương sai. Chọn \(\mathbf a=(1,-1)^{\mathsf T}\), ta có:

\[
\mathbf a^{\mathsf T}M\mathbf a=1+1-4=-2.
\]

Nó sẽ gán phương sai âm cho hiệu hai thành phần, điều không thể xảy ra.

Trong hai chiều, một hệ quả là:

\[
\operatorname{Cov}(X,Y)^2
\le\operatorname{Var}(X)\operatorname{Var}(Y).
\]

Đây cũng là cơ sở của giới hạn \(|\rho_{X,Y}|\le1\).

### 9.2. Ma trận suy biến và quan hệ tuyến tính

Nếu tồn tại \(\mathbf a\ne\mathbf0\) sao cho:

\[
\mathbf a^{\mathsf T}\Sigma\mathbf a=0,
\]

thì tổ hợp tuyến tính \(\mathbf a^{\mathsf T}\mathbf X\) có phương sai 0, tức bằng một hằng số gần như chắc chắn. Khi đó \(\Sigma\) suy biến.

Ví dụ, nếu \(Y=2X+1\), thì \(2X-Y=-1\) là hằng số. Với \(\operatorname{Var}(X)=v\), ma trận hiệp phương sai là:

\[
\begin{pmatrix}v&2v\\2v&4v\end{pmatrix},
\]

có định thức bằng 0.

Ngược lại, ma trận không suy biến chỉ loại bỏ quan hệ tuyến tính hằng như vậy; nó không bảo đảm không có phụ thuộc phi tuyến. Trong ví dụ \(Y=X^2\), ma trận là:

\[
\begin{pmatrix}2/3&0\\0&2/9\end{pmatrix},
\]

không suy biến, dù Y vẫn là một hàm xác định của X.

## 10. Quan hệ giữa thành phần ảnh hưởng đến tổng

Với hai biến có mômen bậc hai hữu hạn:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Tương tự:

\[
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
\]

Trong mô hình hai giai đoạn, tổng thời gian là \(T=X+Y\):

\[
\mathbb E[T]=2+2=4,
\]

\[
\operatorname{Var}(T)=1+1+2\cdot0.6=3.2.
\]

Có thể kiểm tra trực tiếp từ phân bố tổng:

| T | 2 | 4 | 6 |
|---|---:|---:|---:|
| Xác suất | 0.4 | 0.2 | 0.4 |

Các thành phần có xu hướng cùng nhanh hoặc cùng chậm, nên tổng biến động mạnh hơn trường hợp độc lập có cùng các phân phối riêng. Nếu giả sử độc lập sai, ta sẽ tính phương sai tổng bằng 2 và xác suất tổng bằng 6 là 0.25 thay vì 0.4.

Kỳ vọng tổng vẫn bằng 4 trong cả hai mô hình vì tính tuyến tính không cần độc lập. Chính độ phân tán và các xác suất của tổng thể hiện sự khác biệt.

### 10.1. Tổ hợp tuyến tính nhiều thành phần

Với:

\[
T=\mathbf a^{\mathsf T}\mathbf X
=\sum_{i=1}^{d}a_iX_i,
\]

có:

\[
\mathbb E[T]=\mathbf a^{\mathsf T}\boldsymbol\mu,
\]

\[
\operatorname{Var}(T)=\mathbf a^{\mathsf T}\Sigma\mathbf a
=\sum_i a_i^2\operatorname{Var}(X_i)
+2\sum_{i<j}a_ia_j\operatorname{Cov}(X_i,X_j).
\]

Khi các thành phần độc lập, những hiệp phương sai ngoài đường chéo bằng 0 và công thức đơn giản hơn. Tuy nhiên, để công thức phương sai rút gọn, chỉ cần các thành phần không tương quan từng đôi; không bắt buộc độc lập đồng thời.

## 11. Biến đổi tuyến tính của vectơ ngẫu nhiên

Cho ma trận cố định A kích thước \(k\times d\) và vectơ cố định \(\mathbf b\in\mathbb R^k\). Đặt:

\[
\mathbf Z=A\mathbf X+\mathbf b.
\]

Khi các mômen cần thiết hữu hạn:

\[
\boxed{\mathbb E[\mathbf Z]=A\boldsymbol\mu+\mathbf b,}
\]

\[
\boxed{\Sigma_{\mathbf Z}=A\Sigma A^{\mathsf T}.}
\]

Cộng một hằng số làm dịch trung bình nhưng không thay đổi hiệp phương sai. Đổi thang đo hoặc kết hợp các thành phần được phản ánh qua phép nhân ma trận.

Ví dụ, tổng thời gian hai giai đoạn tương ứng với \(A=(1\ \ 1)\). Nếu chuyển tổng sang một đơn vị nhỏ hơn bằng hệ số c, phương sai sẽ nhân với \(c^2\), không phải c.

Trước khi cộng các thành phần, cần bảo đảm phép cộng có ý nghĩa trong mô hình. Thời gian của các giai đoạn tuần tự có thể được cộng; thời gian và dung lượng bộ nhớ không thể cộng trực tiếp chỉ vì đều là số. Một tổng có trọng số giữa các đơn vị khác nhau cần định nghĩa các hệ số quy đổi hoặc hàm chi phí phù hợp.

## 12. Quan hệ thống kê và quan hệ nhân quả

Một thành phần dự báo được thành phần khác không tự chứng minh nó gây ra thành phần đó. Hai giai đoạn cùng chậm có thể do độ khó đầu vào chung; hai thành phần cũng có thể liên hệ vì cách lọc dữ liệu hoặc vì một quy tắc tính toán.

Các khái niệm trong bài có mức mô tả khác nhau:

| Khái niệm | Thông tin được diễn tả |
|---|---|
| Quan hệ hàm, ví dụ \(Y=g(X)\) | Biết X xác định được Y theo quy tắc |
| Độc lập | Phân phối chung tách thành tích theo định nghĩa |
| Hiệp phương sai | Trung bình tích các độ lệch khỏi trung bình |
| Tương quan | Hiệp phương sai đã chuẩn hóa theo thang biến động |
| Quan hệ nhân quả | Sự thay đổi do tác động hoặc cơ chế tạo ra kết quả, cần mô hình bổ sung |

Không nên dùng một khái niệm thay thế tự động cho khái niệm khác. Đặc biệt, tương quan dương không phải chứng minh nhân quả, còn tương quan 0 không phải chứng minh độc lập.

Việc thêm điều kiện cũng có thể làm thay đổi quan hệ giữa các thành phần. Độc lập hoặc tương quan trong toàn bộ dữ liệu không bắt buộc giữ nguyên trong một nhóm được lọc theo điều kiện khác.

## 13. Quan sát dữ liệu vectơ cần giữ đúng sự ghép cặp

Một bảng dữ liệu thường có dạng:

| Lần quan sát | Thành phần 1 | Thành phần 2 | ... | Thành phần d |
|---|---|---|---|---|
| 1 | \(x_1^{(1)}\) | \(x_2^{(1)}\) | ... | \(x_d^{(1)}\) |
| 2 | \(x_1^{(2)}\) | \(x_2^{(2)}\) | ... | \(x_d^{(2)}\) |
| ... | ... | ... | ... | ... |

Mỗi hàng là một giá trị của cùng vectơ ngẫu nhiên. Khi nghiên cứu quan hệ giữa thời gian và bộ nhớ, hai số phải đến từ cùng một lượt chạy.

Trộn thứ tự một cột có thể giữ nguyên phân bố riêng của cột đó nhưng phá vỡ quan hệ giữa các thành phần. Những biểu đồ hoặc thống kê riêng lẻ vì vậy chưa đủ để thay thế dữ liệu đã ghép cặp.

Cũng cần phân biệt hai loại giả định:

- Độc lập giữa các lượt quan sát khác nhau.
- Độc lập giữa các thành phần trong một lượt quan sát.

Các lượt chạy có thể được mô hình hóa độc lập với nhau, trong khi thời gian và bộ nhớ trong mỗi lượt vẫn phụ thuộc. Chiều ngược lại cũng không tự động đúng.

Các trung bình và hiệp phương sai tính từ dữ liệu hữu hạn là các ước lượng, không phải những tham số mô hình đã biết chính xác. Một giá trị tương quan mẫu gần 0 chưa đủ để kết luận độc lập của quá trình sinh dữ liệu.

## 14. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi viết thành vectơ là đã có độc lập | Ký hiệu chỉ gom các thành phần | Xét phân phối chung hoặc giả định độc lập riêng |
| Dùng các phân phối riêng để suy ra mọi xác suất chung | Thiếu thông tin về tổ hợp | Giữ phân phối chung hoặc mô hình phụ thuộc |
| Coi không tương quan là độc lập | Hiệp phương sai không phát hiện mọi quan hệ phi tuyến | Kiểm tra định nghĩa độc lập |
| Bỏ các hiệp phương sai khi tính phương sai tổng | Làm sai mức biến động | Dùng công thức có các số hạng giao |
| Gán tương quan 0 cho thành phần hằng | Mẫu số của hệ số tương quan bằng 0 | Báo tương quan không xác định theo công thức này |
| Coi mọi ma trận đối xứng là ma trận hiệp phương sai | Có thể tạo phương sai âm cho một tổ hợp | Kiểm tra tính nửa xác định dương |
| Coi ma trận không suy biến là không có phụ thuộc | Nó chỉ loại quan hệ tuyến tính hằng | Xét thêm cấu trúc phi tuyến |
| Cộng các thành phần khác đơn vị mà không định nghĩa | Tổng không có ý nghĩa rõ ràng | Xác định phép quy đổi hoặc hàm chi phí |
| Nhầm độc lập giữa các hàng với độc lập giữa các cột | Hai cấp quan hệ khác nhau | Nêu rõ đơn vị phép thử và các thành phần |

## 15. Bài tập tự kiểm tra

### Bài 1: Vectơ trung bình

Một vectơ hai chiều có \(\mathbb E[X]=3\), \(\mathbb E[Y]=5\). Tính kỳ vọng của \(T=2X-Y+4\). Có cần độc lập không?

**Lời giải:**

\[
\mathbb E[T]=2\cdot3-5+4=5.
\]

Không cần độc lập vì dùng tính tuyến tính của kỳ vọng.

### Bài 2: Phương sai tổng

Cho \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=-2\). Tính \(\operatorname{Var}(X+Y)\) và hệ số tương quan.

**Lời giải:**

\[
\operatorname{Var}(X+Y)=4+9+2(-2)=9,
\]

\[
\rho_{X,Y}=\frac{-2}{\sqrt4\sqrt9}=-\frac13.
\]

### Bài 3: Kiểm tra một ma trận ứng viên

Ma trận \(\begin{pmatrix}1&3\\3&4\end{pmatrix}\) có thể là ma trận hiệp phương sai không?

**Lời giải:** Không, vì hiệp phương sai bình phương là 9, lớn hơn tích hai phương sai là 4. Tương đương, hệ số tương quan sẽ có độ lớn \(3/2>1\).

### Bài 4: Quan hệ hàm và không tương quan

X nhận \(-1,0,1\) đều nhau, \(Y=X^2\). Hiệp phương sai bằng 0 có cho phép kết luận độc lập không?

**Lời giải:** Không. Biết \(X=0\) xác định \(Y=0\), trong khi xác suất Y bằng 0 vô điều kiện chỉ là \(1/3\). Quan hệ phi tuyến không bị loại bỏ bởi hiệp phương sai bằng 0.

### Bài 5: Ma trận suy biến

Nếu \(Y=2X+1\) và \(\operatorname{Var}(X)=3\), hãy viết ma trận hiệp phương sai của \((X,Y)^{\mathsf T}\) và chỉ ra một tổ hợp tuyến tính hằng.

**Lời giải:**

\[
\Sigma=\begin{pmatrix}3&6\\6&12\end{pmatrix}.
\]

Tổ hợp \(2X-Y=-1\) hằng nên có phương sai 0. Ma trận suy biến, với định thức bằng 0.

### Bài 6: Phân biệt hai cấp độc lập

Một thí nghiệm chạy thuật toán nhiều lần với đầu vào được tạo độc lập giữa các lần. Điều đó có chứng minh thời gian chạy và bộ nhớ sử dụng trong cùng một lần độc lập không?

**Lời giải:** Không. Giả định chỉ nói về các lượt quan sát khác nhau. Trong một lượt, cùng đầu vào vẫn có thể làm cả thời gian và bộ nhớ thay đổi theo nhau.

## 16. Các điểm cần ghi nhớ

Vectơ ngẫu nhiên gom nhiều đại lượng của cùng một phép thử. Phân phối chung mô tả quan hệ đầy đủ giữa các thành phần; các phân phối riêng và vectơ trung bình không đủ khôi phục quan hệ đó.

Hiệp phương sai và tương quan tóm tắt sự biến động tuyến tính. Độc lập kéo theo không tương quan khi có mômen bậc hai hữu hạn, nhưng chiều ngược lại không đúng. Ma trận hiệp phương sai luôn đối xứng và nửa xác định dương; nó cho phương sai của mọi tổ hợp tuyến tính qua \(\mathbf a^{\mathsf T}\Sigma\mathbf a\).

Khi phân tích chi phí, thời gian hoặc tài nguyên của thuật toán, quan hệ giữa các thành phần ảnh hưởng đến độ biến động và xác suất của tổng. Giữ đúng cấu trúc phụ thuộc, đơn vị đo và sự ghép cặp quan sát là điều kiện để những tính toán đó phản ánh đúng mô hình.