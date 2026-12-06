# Phương sai, độ lệch chuẩn và phép biến đổi tuyến tính

## 1. Đo mức độ biến động quanh kỳ vọng

Kỳ vọng \(E[X]\) mô tả giá trị trung tâm theo nghĩa trung bình của một biến ngẫu nhiên. Tuy nhiên, hai biến có cùng kỳ vọng vẫn có thể biến động rất khác nhau. Ví dụ, hai dịch vụ có thời gian phản hồi trung bình đều là 100 ms, nhưng dịch vụ thứ nhất thường nằm gần 100 ms, còn dịch vụ thứ hai có lúc rất nhanh và có lúc rất chậm.

Để mô tả độ phân tán, ta dùng **phương sai** và **độ lệch chuẩn**. Phương sai đo mức bình phương sai lệch quanh kỳ vọng; độ lệch chuẩn là căn bậc hai của phương sai, nên có cùng đơn vị với biến ban đầu.

Các đại lượng này được dùng để so sánh độ ổn định, phân tích rủi ro, đánh giá sai số đo, nghiên cứu dữ liệu và tính độ biến động của tổng hoặc trung bình trong các hệ thống ngẫu nhiên.

## 2. Phương sai

### 2.1. Định nghĩa

Cho biến ngẫu nhiên \(X\) có kỳ vọng hữu hạn \(\mu=E[X]\) và moment bậc hai hữu hạn \(E[X^2]<\infty\). **Phương sai** của \(X\) được định nghĩa là

\[
\boxed{\operatorname{Var}(X)=E[(X-\mu)^2].}
\]

Ta cũng thường ký hiệu phương sai là \(\sigma_X^2\) hoặc \(\sigma^2\), nếu biến đang xét đã rõ.

Biểu thức \((X-\mu)^2\) đo bình phương khoảng cách giữa giá trị ngẫu nhiên và kỳ vọng. Bình phương loại bỏ dấu âm, vì vậy sai lệch về phía thấp và phía cao đều đóng góp dương vào độ phân tán.

### 2.2. Công thức tính thuận tiện

Khai triển bình phương:

\[
\begin{aligned}
\operatorname{Var}(X)
&=E[(X-\mu)^2]\\
&=E[X^2-2\mu X+\mu^2]\\
&=E[X^2]-2\mu E[X]+\mu^2\\
&=E[X^2]-\mu^2.
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Công thức này thường dễ tính hơn khi đã biết phân phối của \(X\). Cần phân biệt \(E[X^2]\) với \((E[X])^2\): một đại lượng là kỳ vọng của bình phương, đại lượng kia là bình phương của kỳ vọng.

### 2.3. Tính theo phân phối

Nếu \(X\) là biến rời rạc nhận các giá trị \(x_i\) với xác suất \(p_i\), thì

\[
\operatorname{Var}(X)
=\sum_i (x_i-\mu)^2p_i
=\sum_i x_i^2p_i-\mu^2.
\]

Nếu \(X\) là biến liên tục có mật độ \(f_X(x)\), thì

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

Các công thức này yêu cầu moment bậc hai hữu hạn. Nếu \(E[X^2]\) vô hạn, phương sai không hữu hạn và các phép biến đổi đại số thông thường của phương sai không thể áp dụng như trong trường hợp hữu hạn.

### 2.4. Ví dụ tính phương sai

Giả sử \(X\) nhận ba giá trị:

| Giá trị \(x\) | 1 | 2 | 3 |
|---|---:|---:|---:|
| Xác suất \(P(X=x)\) | 0,2 | 0,5 | 0,3 |

Trước hết, tính kỳ vọng:

\[
E[X]=1(0,2)+2(0,5)+3(0,3)=2,1.
\]

Tiếp theo:

\[
E[X^2]=1^2(0,2)+2^2(0,5)+3^2(0,3)=4,9.
\]

Vậy:

\[
\operatorname{Var}(X)=4,9-(2,1)^2
=4,9-4,41=\boxed{0,49}.
\]

Phương sai bằng \(0,49\) đơn vị bình phương. Độ lệch chuẩn sẽ bằng \(0,7\) đơn vị.

## 3. Độ lệch chuẩn

**Độ lệch chuẩn** (*standard deviation*) là căn bậc hai không âm của phương sai:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

Với ví dụ trên:

\[
\sigma_X=\sqrt{0,49}=0,7.
\]

Phương sai có đơn vị bình phương. Nếu \(X\) đo thời gian bằng mili giây, phương sai có đơn vị mili giây bình phương; độ lệch chuẩn vẫn có đơn vị mili giây. Vì vậy độ lệch chuẩn thường thuận tiện hơn khi diễn giải trong ngữ cảnh thực tế.

Một số tính chất:

- Phương sai và độ lệch chuẩn luôn không âm.
- Phương sai bằng 0 khi và chỉ khi \(X=E[X]\) với xác suất 1, tức \(X\) không biến động ngoài một tập có xác suất 0.
- Phương sai lớn hơn biểu thị mức phân tán bình phương lớn hơn quanh kỳ vọng, nhưng không cho biết hình dạng phân phối.
- Độ lệch chuẩn không phải là khoảng cách tối đa của một giá trị đến kỳ vọng; một số phân phối có thể có giá trị cách kỳ vọng rất xa.

Không nên diễn giải độ lệch chuẩn như một giới hạn mà mọi quan sát đều phải nằm trong đó. Muốn biết xác suất nằm trong một khoảng quanh kỳ vọng, ta cần thêm thông tin về phân phối hoặc dùng các bất đẳng thức xác suất phù hợp.

## 4. Các tính chất cơ bản của phương sai

### 4.1. Cộng một hằng số không làm thay đổi phương sai

Với hằng số \(b\):

\[
\begin{aligned}
\operatorname{Var}(X+b)
&=E[((X+b)-E[X+b])^2]\\
&=E[(X+b-(E[X]+b))^2]\\
&=E[(X-E[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Vì thế, dịch toàn bộ giá trị lên hoặc xuống cùng một lượng chỉ thay đổi vị trí trung tâm, không thay đổi mức biến động.

### 4.2. Nhân với hằng số

Với hằng số \(a\):

\[
\begin{aligned}
\operatorname{Var}(aX)
&=E[(aX-aE[X])^2]\\
&=E[a^2(X-E[X])^2]\\
&=a^2\operatorname{Var}(X).
\end{aligned}
\]

Do đó:

\[
\boxed{\operatorname{Var}(aX)=a^2\operatorname{Var}(X).}
\]

Độ lệch chuẩn biến đổi theo trị tuyệt đối:

\[
\boxed{\sigma_{aX}=|a|\sigma_X.}
\]

Nếu đổi đơn vị từ giây sang mili giây, ta nhân giá trị với 1000; phương sai được nhân với \(1000^2\), còn độ lệch chuẩn được nhân với 1000.

### 4.3. Phép biến đổi tuyến tính một biến

Kết hợp hai tính chất trên, với các hằng số \(a,b\):

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X)}
\]

và

\[
\boxed{\operatorname{SD}(aX+b)=|a|\operatorname{SD}(X).}
\]

Hằng số \(b\) không ảnh hưởng đến phương sai; hệ số \(a\) làm độ lệch chuẩn thay đổi theo \(|a|\), còn phương sai thay đổi theo \(a^2\).

### 4.4. Ví dụ đổi thang đo

Với biến \(X\) ở ví dụ phần 2, ta có \(E[X]=2,1\), \(\operatorname{Var}(X)=0,49\), \(\sigma_X=0,7\). Đặt \(Y=3X-4\). Khi đó:

\[
E[Y]=3E[X]-4=3(2,1)-4=2,3,
\]

\[
\operatorname{Var}(Y)=3^2(0,49)=4,41,
\]

\[
\sigma_Y=|3|(0,7)=2,1.
\]

Phép biến đổi làm tâm thay đổi từ 2,1 thành 2,3 và độ lệch chuẩn tăng gấp ba. Số hạng \(-4\) chỉ dịch vị trí, không làm thay đổi độ phân tán.

## 5. Hiệp phương sai: mức độ biến động cùng nhau

Phương sai mô tả một biến riêng lẻ. Khi có hai biến \(X,Y\), ta cần biết chúng có xu hướng biến động cùng nhau hay theo chiều ngược nhau. Đại lượng dùng để đo quan hệ tuyến tính này là **hiệp phương sai** (*covariance*).

Với hai biến có moment bậc hai hữu hạn, hiệp phương sai được định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])].
}
\]

Khai triển cho công thức:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y].
}
\]

Diễn giải dấu:

- Hiệp phương sai dương: hai biến có xu hướng cùng lệch về một phía so với kỳ vọng.
- Hiệp phương sai âm: khi một biến lệch lên, biến kia có xu hướng lệch xuống.
- Hiệp phương sai bằng 0: không có quan hệ tuyến tính được đo bằng hiệp phương sai.

Hiệp phương sai phụ thuộc đơn vị đo của cả hai biến. Vì vậy, độ lớn của nó không thuận tiện để so sánh giữa những cặp đại lượng có thang đo khác nhau. Hệ số tương quan chuẩn hóa hiệp phương sai và nằm trong đoạn \([-1,1]\), nhưng trọng tâm của bài học này là dùng hiệp phương sai để tính phương sai của tổ hợp biến.

### 5.1. Một số tính chất của hiệp phương sai

Với các hằng số \(a,b,c,d\):

\[
\operatorname{Cov}(X,Y)=\operatorname{Cov}(Y,X),
\]

\[
\operatorname{Cov}(X,X)=\operatorname{Var}(X),
\]

\[
\operatorname{Cov}(aX+b,cY+d)
=ac\operatorname{Cov}(X,Y).
\]

Đặc biệt, nếu \(X,Y\) độc lập thì \(\operatorname{Cov}(X,Y)=0\), miễn các moment cần thiết hữu hạn. Chiều ngược lại nói chung không đúng: hiệp phương sai bằng 0 không đủ để kết luận hai biến độc lập.

## 6. Phương sai của tổng và hiệu hai biến

### 6.1. Công thức tổng

Xét tổng \(X+Y\). Ta có:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=E[((X-E[X])+(Y-E[Y]))^2]\\
&=E[(X-E[X])^2]\\
&\quad+E[(Y-E[Y])^2]\\
&\quad+2E[(X-E[X])(Y-E[Y])].
\end{aligned}
\]

Suy ra:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Phương sai của tổng phụ thuộc cả độ biến động riêng của mỗi biến và mức độ chúng biến động cùng nhau.

### 6.2. Công thức hiệu

Thay \(Y\) bằng \(-Y\), ta được:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

Nếu hai biến có hiệp phương sai dương, tổng của chúng có thể biến động mạnh hơn do cùng tăng hoặc cùng giảm; hiệu của chúng có thể ổn định hơn. Nếu hiệp phương sai âm, vai trò của hai biểu thức đảo lại.

### 6.3. Trường hợp độc lập

Nếu \(X,Y\) độc lập và có phương sai hữu hạn, hiệp phương sai bằng 0. Khi đó:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

và

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y).
}
\]

Không cần độc lập để áp dụng công thức tổng quát; chỉ cần dùng công thức có hiệp phương sai. Độc lập là điều kiện đủ thuận tiện để bỏ số hạng hiệp phương sai.

### 6.4. Ví dụ có phụ thuộc

Giả sử hai biến có:

\[
\operatorname{Var}(X)=4,\qquad
\operatorname{Var}(Y)=9,\qquad
\operatorname{Cov}(X,Y)=2.
\]

Khi đó:

\[
\operatorname{Var}(X+Y)=4+9+2(2)=17,
\]

\[
\operatorname{Var}(X-Y)=4+9-2(2)=9.
\]

Nếu nhầm rằng hai biến độc lập và bỏ qua hiệp phương sai, ta sẽ tính cả hai phương sai bằng 13, dẫn đến kết quả sai.

## 7. Phương sai của tổ hợp tuyến tính nhiều biến

Cho các biến \(X_1,\ldots,X_n\) có phương sai và hiệp phương sai hữu hạn, và các hệ số \(a_1,\ldots,a_n,b\) là hằng số. Xét:

\[
S=\sum_{i=1}^{n}a_iX_i+b.
\]

Kỳ vọng của \(S\) là

\[
\boxed{E[S]=\sum_{i=1}^{n}a_iE[X_i]+b.}
\]

Phương sai của \(S\) là

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}
a_ia_j\operatorname{Cov}(X_i,X_j).
}
\]

Số hạng \(b\) không xuất hiện vì cộng một hằng số không làm thay đổi phương sai. Tổng thứ nhất mô tả biến động riêng của từng thành phần; tổng thứ hai mô tả đóng góp từ các cặp thành phần cùng biến động.

Nếu các biến độc lập từng đôi, mọi hiệp phương sai giữa các cặp khác nhau đều bằng 0. Khi đó:

\[
\boxed{
\operatorname{Var}(S)
=\sum_{i=1}^{n}a_i^2\operatorname{Var}(X_i).
}
\]

Đối với phương sai của tổng, độc lập từng đôi đã đủ để loại bỏ các số hạng hiệp phương sai; không cần giả thiết độc lập đồng thời của toàn bộ họ biến.

### 7.1. Ví dụ tổng tải của ba thành phần

Giả sử tổng tải \(S=2X_1+X_2-X_3\), với:

\[
\begin{aligned}
&\operatorname{Var}(X_1)=1,\quad
\operatorname{Var}(X_2)=4,\quad
\operatorname{Var}(X_3)=1,\\
&\operatorname{Cov}(X_1,X_2)=0,5,\quad
\operatorname{Cov}(X_1,X_3)=0,\\
&\operatorname{Cov}(X_2,X_3)=-0,25.
\end{aligned}
\]

Áp dụng công thức với hệ số \((2,1,-1)\):

\[
\begin{aligned}
\operatorname{Var}(S)
&=2^2(1)+1^2(4)+(-1)^2(1)\\
&\quad+2(2)(1)(0,5)\\
&\quad+2(2)(-1)(0)\\
&\quad+2(1)(-1)(-0,25)\\
&=4+4+1+2+0+0,5\\
&=\boxed{11,5}.
\end{aligned}
\]

Ví dụ này cho thấy cần giữ đúng dấu của hệ số khi tính các số hạng hiệp phương sai.

## 8. Biểu diễn bằng vectơ và ma trận

Với vectơ ngẫu nhiên

\[
\mathbf X=(X_1,\ldots,X_n)^T,
\]

gọi \(\boldsymbol\mu=E[\mathbf X]\) và \(\Sigma\) là ma trận hiệp phương sai, trong đó

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Cho ma trận hằng \(A\) và vectơ hằng \(b\), đặt

\[
\mathbf Y=A\mathbf X+b.
\]

Khi đó:

\[
\boxed{E[\mathbf Y]=A\boldsymbol\mu+b}
\]

và

\[
\boxed{\operatorname{Cov}(\mathbf Y)=A\Sigma A^T.}
\]

Nếu \(\mathbf Y\) chỉ có một thành phần \(S=a^T\mathbf X+b\), công thức ma trận rút gọn thành

\[
\boxed{\operatorname{Var}(S)=a^T\Sigma a.}
\]

Khai triển biểu thức này cho đúng công thức phương sai của tổ hợp tuyến tính ở phần trước. Cách viết ma trận hữu ích khi dữ liệu có nhiều đặc trưng hoặc khi một hệ thống tạo ra nhiều đầu ra từ cùng một vectơ đầu vào.

Ma trận hiệp phương sai đối xứng và nửa xác định dương. Tính nửa xác định dương có nghĩa là với mọi vectơ hệ số \(a\):

\[
a^T\Sigma a\ge0,
\]

vì biểu thức này chính là phương sai của \(a^T\mathbf X\), mà phương sai không âm.

## 9. Phương sai của trung bình mẫu

Giả sử \(X_1,\ldots,X_n\) độc lập, cùng phân phối, có kỳ vọng \(\mu\) và phương sai \(\sigma^2<\infty\). Trung bình mẫu là

\[
\overline X=\frac{X_1+\cdots+X_n}{n}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
E[\overline X]=\frac{n\mu}{n}=\mu.
\]

Do các biến độc lập, phương sai của tổng bằng tổng phương sai:

\[
\begin{aligned}
\operatorname{Var}(\overline X)
&=\frac{1}{n^2}
\operatorname{Var}(X_1+\cdots+X_n)\\
&=\frac{1}{n^2}(n\sigma^2)\\
&=\boxed{\frac{\sigma^2}{n}}.
\end{aligned}
\]

Độ lệch chuẩn của trung bình mẫu, còn gọi là sai số chuẩn trong trường hợp này, là

\[
\boxed{\operatorname{SD}(\overline X)=\frac{\sigma}{\sqrt n}.}
\]

Khi số quan sát tăng, độ biến động của trung bình mẫu giảm theo \(1/\sqrt n\). Chẳng hạn, tăng kích thước mẫu gấp bốn lần sẽ làm độ lệch chuẩn của trung bình mẫu giảm còn một nửa, nếu các giả định độc lập và cùng phương sai vẫn được giữ.

Nếu các quan sát phụ thuộc, công thức \(\sigma^2/n\) không còn tự động đúng; cần tính các hiệp phương sai giữa các quan sát.

## 10. Phương sai của tổng thể và phương sai mẫu

Trong mô hình xác suất, \(\operatorname{Var}(X)\) là phương sai của phân phối tổng thể. Khi chỉ có dữ liệu mẫu \(x_1,\ldots,x_n\), ta thường dùng phương sai mẫu để ước lượng phương sai tổng thể.

Trung bình mẫu dữ liệu là

\[
\overline x=\frac1n\sum_{i=1}^{n}x_i.
\]

Phương sai mô tả trực tiếp của bộ dữ liệu, dùng mẫu số \(n\), là

\[
s_n^2=\frac1n\sum_{i=1}^{n}(x_i-\overline x)^2.
\]

Nếu các quan sát là mẫu độc lập cùng phân phối từ một tổng thể có phương sai \(\sigma^2\), ước lượng không chệch phổ biến là

\[
\boxed{s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\overline x)^2.}
\]

Mẫu số \(n-1\) là hiệu chỉnh Bessel. Khi trung bình tổng thể chưa biết và được ước lượng bằng \(\overline x\), một bậc tự do đã được dùng để ước lượng trung bình. Dưới giả thiết lấy mẫu độc lập cùng phân phối và phương sai hữu hạn, \(E[s^2]=\sigma^2\).

Hai công thức trả lời hai mục đích khác nhau: chia cho \(n\) mô tả độ phân tán của chính bộ dữ liệu đã quan sát; chia cho \(n-1\) tạo ước lượng không chệch của phương sai tổng thể theo mô hình lấy mẫu nêu trên.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. Độ ổn định của thời gian phản hồi

Hai phiên bản dịch vụ có thời gian phản hồi trung bình giống nhau nhưng phương sai khác nhau. Phiên bản có độ lệch chuẩn nhỏ hơn thường cho thời gian phản hồi ổn định hơn quanh trung bình. Tuy nhiên, nếu phân phối lệch hoặc có đuôi dài, cần xem thêm phân vị cao như p95, p99 và biểu đồ phân phối; phương sai một mình có thể không phản ánh đầy đủ trải nghiệm ở đuôi.

### 11.2. Tổng thời gian của nhiều công đoạn

Nếu tổng thời gian của một yêu cầu là \(T=X_1+X_2+\cdots+X_n\), phương sai tổng phụ thuộc vào phương sai từng công đoạn và hiệp phương sai giữa chúng. Giả định các công đoạn độc lập có thể đơn giản hóa phép tính, nhưng nếu chúng cùng chịu ảnh hưởng của tải hệ thống, các thời gian có thể phụ thuộc và cần giữ các số hạng hiệp phương sai.

### 11.3. Kết hợp nhiều chỉ số

Một chỉ số tổng hợp có thể là \(S=a_1X_1+\cdots+a_nX_n\), trong đó các hệ số biểu thị mức quan trọng hoặc quy đổi đơn vị. Công thức phương sai tổ hợp tuyến tính cho biết cách lựa chọn trọng số và mối phụ thuộc giữa các chỉ số ảnh hưởng đến độ biến động của kết quả.

Không nên coi phương sai nhỏ luôn đồng nghĩa với hệ thống tốt hơn. Cần xem mục tiêu đo lường, mức trung bình, giới hạn chấp nhận và chi phí của những trường hợp cực đoan.

## 12. Quy trình giải bài toán phương sai và biến đổi tuyến tính

Khi gặp một bài toán, hãy làm theo trình tự:

1. Xác định biến ngẫu nhiên và kiểm tra kỳ vọng, moment bậc hai có hữu hạn hay không.
2. Tính \(E[X]\) và \(E[X^2]\), rồi dùng \(\operatorname{Var}(X)=E[X^2]-(E[X])^2\).
3. Lấy căn bậc hai để tìm độ lệch chuẩn; kiểm tra đơn vị của phương sai và độ lệch chuẩn.
4. Nếu biến được đổi thành \(aX+b\), dùng \(\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X)\).
5. Nếu cần phương sai của tổng hoặc hiệu, xác định hiệp phương sai trước khi rút gọn.
6. Chỉ bỏ các số hạng hiệp phương sai khi có căn cứ như độc lập hoặc không tương quan.
7. Với nhiều biến, dùng công thức tổng có trọng số hoặc dạng ma trận \(a^T\Sigma a\).
8. Phân biệt phương sai của phân phối với phương sai tính trên một mẫu dữ liệu.

## 13. Bài tập tự kiểm tra

**Bài 1.** Biến ngẫu nhiên \(X\) nhận giá trị 0 và 2, mỗi giá trị có xác suất \(1/2\). Tính kỳ vọng, phương sai và độ lệch chuẩn.

Ta có

\[
E[X]=0\left(\frac12\right)+2\left(\frac12\right)=1,
\]

\[
E[X^2]=0^2\left(\frac12\right)+2^2\left(\frac12\right)=2.
\]

Do đó

\[
\operatorname{Var}(X)=2-1^2=1,\qquad \sigma_X=1.
\]

**Bài 2.** Cho \(\operatorname{Var}(X)=5\). Tính phương sai và độ lệch chuẩn của \(Y=-2X+7\).

\[
\operatorname{Var}(Y)=(-2)^2(5)=20,
\qquad \sigma_Y=\sqrt{20}=2\sqrt5.
\]

**Bài 3.** Cho \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=-1\). Tính \(\operatorname{Var}(X+Y)\) và \(\operatorname{Var}(X-Y)\).

\[
\operatorname{Var}(X+Y)=4+9+2(-1)=11,
\]

\[
\operatorname{Var}(X-Y)=4+9-2(-1)=15.
\]

**Bài 4.** Ba biến độc lập từng đôi có phương sai lần lượt là 1, 4 và 9. Tính phương sai của \(S=2X_1-X_2+3X_3+5\).

Do các biến độc lập từng đôi, các hiệp phương sai bằng 0:

\[
\operatorname{Var}(S)
=2^2(1)+(-1)^2(4)+3^2(9)
=4+4+81=89.
\]

**Bài 5.** Một mẫu gồm \(n=25\) quan sát độc lập cùng phân phối, mỗi quan sát có phương sai tổng thể bằng 100. Tính phương sai và độ lệch chuẩn của trung bình mẫu.

\[
\operatorname{Var}(\overline X)=\frac{100}{25}=4,
\qquad
\operatorname{SD}(\overline X)=\sqrt4=2.
\]

Các bài tập kiểm tra công thức moment, phép biến đổi tuyến tính, vai trò của hiệp phương sai, phương sai tổ hợp nhiều biến và phương sai của trung bình mẫu.
