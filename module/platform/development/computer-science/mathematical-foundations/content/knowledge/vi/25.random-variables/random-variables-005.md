# Phân phối chung của nhiều biến ngẫu nhiên

Trong **Computer Science Mathematical Foundations**, một hệ thống thường có nhiều đại lượng ngẫu nhiên cùng xuất hiện: thời gian xử lý và số lỗi của một tác vụ, số yêu cầu đến và thời gian chờ trong hàng đợi, kết quả của hai phép thử, hoặc mức sử dụng CPU và bộ nhớ. Biết riêng phân phối của từng đại lượng chưa đủ để mô tả toàn bộ hệ thống, vì các đại lượng có thể phụ thuộc lẫn nhau.

**Phân phối chung** (joint distribution) mô tả xác suất các biến ngẫu nhiên đồng thời nhận những giá trị hoặc miền giá trị nhất định. Từ phân phối chung, ta có thể suy ra phân phối biên, phân phối có điều kiện, kiểm tra tính độc lập, tính hiệp phương sai và phân tích các hàm của nhiều biến như tổng hoặc hiệu.

Bài học xây dựng phân phối chung cho biến rời rạc và liên tục, giải thích quan hệ giữa phân phối chung với phân phối biên và có điều kiện, phân biệt độc lập từng đôi với độc lập tương hỗ, rồi áp dụng vào phân tích đồng thời nhiều đại lượng trong khoa học máy tính.

## 1. Vector ngẫu nhiên và phân phối chung

Cho một không gian xác suất \((\Omega,\mathcal{F},P)\). Một biến ngẫu nhiên \(X\) gán một giá trị cho mỗi kết quả \(\omega\in\Omega\). Khi xét đồng thời \(n\) biến:

\[
X_1,X_2,\ldots,X_n,
\]

ta gom chúng thành **vector ngẫu nhiên**:

\[
\mathbf{X}=(X_1,X_2,\ldots,X_n).
\]

Mỗi kết quả \(\omega\) tạo ra một vector giá trị:

\[
\mathbf{X}(\omega)=
(X_1(\omega),X_2(\omega),\ldots,X_n(\omega)).
\]

**Phân phối chung** của vector ngẫu nhiên cho biết xác suất vector này rơi vào từng tập miền giá trị. Với hai biến \(X,Y\), ta quan tâm đến:

\[
P(X\in A,\;Y\in B)
\]

cho các tập giá trị \(A,B\). Trường hợp đặc biệt:

\[
P(X=x,\;Y=y)
\]

là xác suất hai biến đồng thời nhận đúng cặp giá trị \((x,y)\).

Điểm quan trọng là phân phối chung giữ lại thông tin về mối liên hệ giữa các biến. Hai biến có thể có cùng phân phối riêng nhưng có phân phối chung khác nhau, vì cách chúng biến thiên cùng nhau khác nhau.

## 2. Hàm khối xác suất chung cho biến rời rạc

Với hai biến ngẫu nhiên rời rạc \(X,Y\), **hàm khối xác suất chung** (joint probability mass function, joint PMF) được định nghĩa:

\[
\boxed{p_{X,Y}(x,y)=P(X=x,Y=y)}.
\]

PMF chung phải thỏa:

1. Không âm:
   \[
   p_{X,Y}(x,y)\geq0.
   \]
2. Tổng trên mọi cặp giá trị bằng 1:
   \[
   \sum_x\sum_y p_{X,Y}(x,y)=1.
   \]

Với \(n\) biến rời rạc:

\[
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
P(X_1=x_1,\ldots,X_n=x_n),
\]

và tổng trên mọi bộ giá trị có thể bằng 1.

Xác suất của một miền các cặp giá trị được tính bằng cách cộng PMF trên miền đó:

\[
P((X,Y)\in A)
=
\sum_{(x,y)\in A}p_{X,Y}(x,y).
\]

### Ví dụ: rút hai số khác nhau không hoàn lại

Một hộp có ba thẻ ghi số 1, 2, 3. Rút ngẫu nhiên một thẻ, ghi lại số \(X\), rồi rút tiếp một thẻ khác và ghi số \(Y\). Không hoàn lại nên \(X\ne Y\).

Sáu kết quả có thứ tự là:

\[
(1,2),(1,3),(2,1),(2,3),(3,1),(3,2).
\]

Mỗi kết quả có xác suất \(1/6\). Bảng PMF chung:

| \(X\backslash Y\) | 1 | 2 | 3 |
|---|---:|---:|---:|
| 1 | 0 | \(1/6\) | \(1/6\) |
| 2 | \(1/6\) | 0 | \(1/6\) |
| 3 | \(1/6\) | \(1/6\) | 0 |

Tổng tất cả chín ô bằng 1. Các ô trên đường chéo bằng 0 vì không thể rút cùng một thẻ hai lần.

Từ bảng, ta có thể tính xác suất các sự kiện kết hợp. Chẳng hạn:

\[
P(X<Y)=P((1,2))+P((1,3))+P((2,3))
=\frac36=\frac12.
\]

## 3. Phân phối biên

Từ phân phối chung, ta có thể lấy riêng phân phối của từng biến bằng cách cộng qua các giá trị của biến còn lại. Kết quả gọi là **phân phối biên** (marginal distribution).

Với hai biến rời rạc:

\[
\boxed{p_X(x)=\sum_y p_{X,Y}(x,y)}
\]

và:

\[
\boxed{p_Y(y)=\sum_x p_{X,Y}(x,y)}.
\]

Ta đang cộng xác suất của mọi trường hợp có cùng giá trị \(X=x\), bất kể \(Y\) nhận giá trị nào. Tương tự với \(Y\).

### Ví dụ tiếp tục

Trong bài rút thẻ:

\[
p_X(1)=p_{X,Y}(1,2)+p_{X,Y}(1,3)=\frac13.
\]

Tương tự:

\[
P(X=1)=P(X=2)=P(X=3)=\frac13.
\]

Do tính đối xứng của phép rút, \(Y\) cũng phân phối đều trên \(\{1,2,3\}\):

\[
p_Y(1)=p_Y(2)=p_Y(3)=\frac13.
\]

Phân phối biên chỉ cho biết từng biến riêng lẻ. Nó không giữ toàn bộ thông tin về sự phụ thuộc giữa \(X\) và \(Y\).

Với nhiều biến, phân phối biên của \(X_1\) được tìm bằng cách cộng PMF chung theo tất cả biến còn lại:

\[
p_{X_1}(x_1)
=
\sum_{x_2}\cdots\sum_{x_n}
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n).
\]

## 4. Phân phối có điều kiện

**Phân phối có điều kiện** (conditional distribution) mô tả một biến khi đã biết thông tin về biến khác.

Với hai biến rời rạc, nếu \(p_X(x)>0\), ta định nghĩa:

\[
\boxed{
p_{Y\mid X}(y\mid x)
=
P(Y=y\mid X=x)
=
\frac{p_{X,Y}(x,y)}{p_X(x)}
}.
\]

Tương tự, nếu \(p_Y(y)>0\):

\[
p_{X\mid Y}(x\mid y)
=
\frac{p_{X,Y}(x,y)}{p_Y(y)}.
\]

Với mỗi \(x\) có xác suất dương, tổng phân phối có điều kiện theo \(y\) bằng 1:

\[
\sum_y p_{Y\mid X}(y\mid x)=1.
\]

### Ví dụ tiếp tục

Nếu biết lần rút đầu cho \(X=1\), thẻ thứ hai chỉ có thể là 2 hoặc 3. Ta có:

\[
P(Y=2\mid X=1)
=\frac{1/6}{1/3}=\frac12,
\]

\[
P(Y=3\mid X=1)=\frac12,
\qquad
P(Y=1\mid X=1)=0.
\]

Thông tin \(X=1\) làm thay đổi phân phối của \(Y\): giá trị 1 bị loại khỏi khả năng của lần rút thứ hai.

## 5. Quy tắc nhân và quy tắc xác suất toàn phần

Từ định nghĩa xác suất có điều kiện, ta có **quy tắc nhân**:

\[
\boxed{
p_{X,Y}(x,y)
=
p_X(x)\,p_{Y\mid X}(y\mid x)
}
\]

khi \(p_X(x)>0\). Đây là cách phân rã xác suất chung thành xác suất biên và xác suất có điều kiện.

Với một sự kiện \(Y=y\), cộng theo mọi giá trị \(x\) cho ta **quy tắc xác suất toàn phần**:

\[
\boxed{
p_Y(y)=\sum_x p_X(x)p_{Y\mid X}(y\mid x)
}.
\]

Quy tắc này hữu ích khi ta biết phân phối của \(X\) và phân phối của \(Y\) trong từng trường hợp \(X=x\), rồi muốn khôi phục phân phối biên của \(Y\).

Với ba biến, quy tắc dây chuyền có dạng:

\[
\begin{aligned}
&p_{X,Y,Z}(x,y,z)\\
&=p_X(x)\,
p_{Y\mid X}(y\mid x)\,
p_{Z\mid X,Y}(z\mid x,y),
\end{aligned}
\]

khi các xác suất điều kiện liên quan được xác định. Với \(n\) biến, ta tiếp tục phân rã theo thứ tự đã chọn. Cách viết này là nền tảng xác suất của mô hình đồ thị và mô hình sinh dữ liệu.

## 6. Hàm phân phối tích lũy chung

Với hai biến ngẫu nhiên bất kỳ, **hàm phân phối tích lũy chung** (joint cumulative distribution function, joint CDF) được định nghĩa:

\[
\boxed{
F_{X,Y}(x,y)=P(X\leq x,\;Y\leq y)
}.
\]

Joint CDF có các tính chất:

- Không giảm theo từng biến.
- Nằm trong khoảng từ 0 đến 1.
- Tiến về 0 khi một trong các ngưỡng tiến về âm vô cùng.
- Tiến về 1 khi cả hai ngưỡng cùng tiến về dương vô cùng.

Xác suất trên hình chữ nhật \((a,b]\times(c,d]\) có thể tính bằng:

\[
\begin{aligned}
P(a<X\leq b,\ c<Y\leq d)
={}&F(b,d)-F(a,d)\\
&-F(b,c)+F(a,c).
\end{aligned}
\]

Công thức này dùng phép cộng trừ để loại bỏ phần miền bị tính lặp. Với biến rời rạc, cần chú ý dấu bất đẳng thức và xác suất tại biên; biểu thức trên tương ứng đúng với miền nửa kín đã ghi.

Với \(n\) biến:

\[
F(x_1,\ldots,x_n)
=
P(X_1\leq x_1,\ldots,X_n\leq x_n).
\]

Joint CDF là cách mô tả tổng quát phân phối chung, kể cả khi biến rời rạc, liên tục hoặc hỗn hợp.

## 7. Độc lập của hai biến ngẫu nhiên

Hai biến ngẫu nhiên \(X,Y\) **độc lập** (independent) nếu việc biết giá trị của biến này không làm thay đổi xác suất của biến kia. Với mọi tập đo được \(A,B\):

\[
P(X\in A,Y\in B)
=
P(X\in A)P(Y\in B).
\]

Với biến rời rạc, điều kiện tương đương là:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

cho mọi cặp giá trị \(x,y\).

Nếu hai biến độc lập, phân phối chung được khôi phục bằng tích hai phân phối biên. Nếu không độc lập, cần thêm thông tin về mối phụ thuộc.

### Kiểm tra bằng ví dụ rút thẻ

Trong ví dụ rút không hoàn lại:

\[
P(X=1)=P(Y=1)=\frac13.
\]

Nếu \(X,Y\) độc lập thì:

\[
P(X=1,Y=1)
=
P(X=1)P(Y=1)
=
\frac19.
\]

Nhưng thực tế:

\[
P(X=1,Y=1)=0.
\]

Vì \(0\ne1/9\), hai biến phụ thuộc. Việc rút thẻ đầu làm thay đổi khả năng của lần rút sau.

## 8. Độc lập tương hỗ của nhiều biến

Với \(n\) biến ngẫu nhiên, **độc lập tương hỗ** (mutual independence) đòi hỏi phân phối chung phân tích được thành tích các phân phối biên:

\[
\boxed{
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}p_{X_i}(x_i)
}.
\]

Đối với các biến tổng quát, cách phát biểu đầy đủ là với mọi tập đo được \(A_1,\ldots,A_n\):

\[
P(X_1\in A_1,\ldots,X_n\in A_n)
=
\prod_{i=1}^{n}P(X_i\in A_i).
\]

Không được nhầm độc lập tương hỗ với **độc lập từng đôi** (pairwise independence). Độc lập từng đôi chỉ yêu cầu mọi cặp biến độc lập với nhau; điều này chưa đủ để bảo đảm toàn bộ nhóm độc lập.

### Ví dụ: độc lập từng đôi nhưng không độc lập tương hỗ

Cho \(X,Y\) là hai bit độc lập, mỗi bit nhận 0 hoặc 1 với xác suất \(1/2\). Đặt:

\[
Z=X\oplus Y,
\]

trong đó \(\oplus\) là phép XOR: kết quả bằng 1 khi hai bit khác nhau.

Mỗi biến \(X,Y,Z\) đều là bit công bằng. Có thể kiểm tra từng cặp \(X,Y\), \(X,Z\), \(Y,Z\) đều độc lập. Tuy nhiên, ba biến không độc lập tương hỗ vì luôn có:

\[
Z=X\oplus Y.
\]

Chẳng hạn:

\[
P(X=0,Y=0,Z=0)=\frac14,
\]

trong khi nếu ba biến độc lập tương hỗ thì xác suất này phải là:

\[
\frac12\cdot\frac12\cdot\frac12=\frac18.
\]

Vậy độc lập từng đôi không kéo theo độc lập tương hỗ.

## 9. Phân phối chung cho biến liên tục

Nếu \(X,Y\) là các biến ngẫu nhiên liên tục có **mật độ xác suất chung** (joint probability density function, joint PDF) \(f_{X,Y}(x,y)\), thì:

\[
f_{X,Y}(x,y)\geq0
\]

và:

\[
\boxed{
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
f_{X,Y}(x,y)\,dx\,dy=1
}.
\]

Xác suất hai biến rơi vào miền \(A\subseteq\mathbb{R}^2\) được tính bằng tích phân kép:

\[
P((X,Y)\in A)
=
\iint_A f_{X,Y}(x,y)\,dx\,dy.
\]

Với biến liên tục, xác suất tại một điểm riêng lẻ bằng 0 trong trường hợp có mật độ:

\[
P(X=x,Y=y)=0.
\]

Do đó, PDF không phải xác suất tại một điểm; nó là mật độ dùng để tích phân trên một miền.

### Ví dụ: phân phối đều trên hình vuông đơn vị

Giả sử mật độ chung là:

\[
f_{X,Y}(x,y)=
\begin{cases}
1,&0<x<1,\ 0<y<1\\
0,&\text{ngoài miền đó}.
\end{cases}
\]

Tích phân trên hình vuông có diện tích 1 bằng 1, nên đây là một mật độ hợp lệ. Xác suất:

\[
P\left(0<X<\frac12,\ 0<Y<\frac14\right)
=
\frac12\cdot\frac14=\frac18.
\]

Trong ví dụ này, hai biến độc lập và mỗi biến phân phối đều trên \((0,1)\).

## 10. Phân phối biên cho biến liên tục

Từ mật độ chung, ta lấy tích phân theo biến không quan tâm để thu được mật độ biên:

\[
\boxed{
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
}
\]

và:

\[
\boxed{
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
}.
\]

Với \(n\) biến, mật độ biên của một nhóm biến được tìm bằng cách tích phân theo tất cả biến còn lại.

Trong ví dụ phân phối đều trên hình vuông:

\[
f_X(x)=\int_0^1 1\,dy=1,\qquad 0<x<1.
\]

Tương tự \(f_Y(y)=1\) trên \((0,1)\). Hai phân phối biên đều là phân phối đều.

## 11. Mật độ có điều kiện

Với \(f_X(x)>0\), mật độ có điều kiện của \(Y\) khi biết \(X=x\) được định nghĩa theo nghĩa mật độ:

\[
\boxed{
f_{Y\mid X}(y\mid x)
=
\frac{f_{X,Y}(x,y)}{f_X(x)}
}.
\]

Tương tự:

\[
f_{X\mid Y}(x\mid y)
=
\frac{f_{X,Y}(x,y)}{f_Y(y)}
\]

khi mẫu số dương.

Mật độ có điều kiện cho biết phân phối của một biến khi giá trị của biến kia đã được cố định. Với biến liên tục, sự kiện \(X=x\) thường có xác suất bằng 0; công thức trên được hiểu thông qua mật độ có điều kiện, không phải phép chia hai xác suất điểm.

### Ví dụ: mật độ trên tam giác

Xét mật độ:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1,\\
0,&\text{ngoài miền đó}.
\end{cases}
\]

Tích phân trên tam giác \(0<y<x<1\) bằng 1:

\[
\int_0^1\int_0^x 2\,dy\,dx
=
\int_0^1 2x\,dx=1.
\]

Mật độ biên của \(X\):

\[
f_X(x)=\int_0^x2\,dy=2x,\qquad 0<x<1.
\]

Do đó:

\[
f_{Y\mid X}(y\mid x)=
\begin{cases}
1/x,&0<y<x,\\
0,&\text{ngoài khoảng đó}.
\end{cases}
\]

Khi biết \(X=x\), biến \(Y\) phân phối đều trên khoảng \((0,x)\). Điều kiện \(Y<X\) thể hiện sự phụ thuộc rõ ràng giữa hai biến.

## 12. Độc lập cho biến liên tục

Nếu \(X,Y\) có mật độ chung và độc lập, mật độ chung phân tích thành:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

gần khắp nơi. Ngược lại, nếu mật độ chung bằng tích hai mật độ biên gần khắp nơi, hai biến độc lập.

Trong ví dụ phân phối đều trên hình vuông:

\[
f_X(x)f_Y(y)=1\cdot1=1
\]

trên miền \(0<x<1,0<y<1\), đúng bằng mật độ chung. Vì vậy \(X,Y\) độc lập.

Trong ví dụ tam giác, miền hỗ trợ chỉ là \(0<y<x<1\), nên mật độ chung không thể phân tích thành tích hai mật độ biên. Hai biến phụ thuộc.

Một cách kiểm tra khác là dùng CDF: hai biến độc lập khi:

\[
F_{X,Y}(x,y)=F_X(x)F_Y(y)
\]

với mọi \(x,y\). Cách kiểm tra bằng CDF áp dụng rộng hơn vì không yêu cầu phải có PDF.

## 13. Kỳ vọng của hàm nhiều biến

Phân phối chung cho phép tính kỳ vọng của một hàm \(g(X,Y)\).

Với biến rời rạc:

\[
\boxed{
E[g(X,Y)]
=
\sum_x\sum_y g(x,y)p_{X,Y}(x,y)
}.
\]

Với biến liên tục có mật độ chung:

\[
\boxed{
E[g(X,Y)]
=
\int_{-\infty}^{\infty}
\int_{-\infty}^{\infty}
g(x,y)f_{X,Y}(x,y)\,dx\,dy
}
\]

khi kỳ vọng tồn tại.

Đặc biệt:

\[
E[XY]=
\sum_x\sum_y xy\,p_{X,Y}(x,y)
\]

trong trường hợp rời rạc, hoặc thay tổng bằng tích phân kép trong trường hợp liên tục.

Một tính chất quan trọng là tính tuyến tính của kỳ vọng:

\[
E[aX+bY+c]
=
aE[X]+bE[Y]+c.
\]

Tính chất này đúng khi các kỳ vọng liên quan tồn tại và không yêu cầu \(X,Y\) độc lập.

## 14. Hiệp phương sai và tương quan

**Hiệp phương sai** (covariance) đo xu hướng hai biến cùng tăng hoặc biến thiên ngược chiều quanh giá trị trung bình:

\[
\boxed{
\operatorname{Cov}(X,Y)
=
E[(X-E[X])(Y-E[Y])]
}.
\]

Khi các kỳ vọng và tích liên quan tồn tại hữu hạn:

\[
\operatorname{Cov}(X,Y)
=
E[XY]-E[X]E[Y].
\]

Diễn giải thường gặp:

- Hiệp phương sai dương: các giá trị lớn của một biến thường đi cùng giá trị lớn của biến kia.
- Hiệp phương sai âm: giá trị lớn của biến này thường đi cùng giá trị nhỏ của biến kia.
- Hiệp phương sai bằng 0: không có quan hệ tuyến tính được đo bằng hiệp phương sai; điều này không đồng nghĩa độc lập.

**Hệ số tương quan** (correlation coefficient) chuẩn hóa hiệp phương sai:

\[
\boxed{
\rho_{X,Y}
=
\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

khi cả hai độ lệch chuẩn đều dương và hữu hạn. Ta có \(-1\leq\rho_{X,Y}\leq1\). Giá trị gần 1 biểu thị liên hệ tuyến tính dương mạnh; gần -1 biểu thị liên hệ tuyến tính âm mạnh; gần 0 biểu thị liên hệ tuyến tính yếu.

### Độc lập và hiệp phương sai

Nếu \(X,Y\) độc lập và có phương sai hữu hạn, thì:

\[
E[XY]=E[X]E[Y]
\]

và do đó:

\[
\operatorname{Cov}(X,Y)=0.
\]

Chiều ngược lại không đúng nói chung.

Ví dụ, cho \(X\) nhận các giá trị \(-1,0,1\) với xác suất bằng nhau và đặt \(Y=X^2\). Khi đó:

\[
E[X]=0,\qquad E[XY]=E[X^3]=0,
\]

nên \(\operatorname{Cov}(X,Y)=0\). Nhưng \(Y\) được xác định hoàn toàn bởi \(X\), vì vậy hai biến phụ thuộc.

## 15. Phân phối của tổng hai biến

Nếu cần phân phối của:

\[
S=X+Y,
\]

ta phải dùng phân phối chung, vì các giá trị của \(X,Y\) có thể phụ thuộc.

Với biến rời rạc:

\[
\boxed{
p_S(s)=\sum_x p_{X,Y}(x,s-x)
}.
\]

Mỗi cặp \((x,y)\) thỏa \(x+y=s\) đóng góp xác suất chung của nó.

Nếu \(X,Y\) độc lập, \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\), nên:

\[
p_S(s)=\sum_x p_X(x)p_Y(s-x),
\]

được gọi là phép **chập** (convolution) của hai PMF.

Với biến liên tục có mật độ chung:

\[
f_S(s)=\int_{-\infty}^{\infty}f_{X,Y}(x,s-x)\,dx.
\]

Nếu hai biến liên tục độc lập, công thức trở thành tích phân chập:

\[
f_S(s)=\int_{-\infty}^{\infty}f_X(x)f_Y(s-x)\,dx.
\]

Cần nhớ: chỉ dùng tích hai phân phối biên khi đã có điều kiện độc lập.

## 16. Phương sai của tổng và vai trò của phụ thuộc

Với hai biến có phương sai hữu hạn:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
}.
\]

Nếu \(X,Y\) độc lập, hiệp phương sai bằng 0, nên:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y).
\]

Nếu hiệp phương sai dương, các biến có xu hướng cùng lệch khỏi trung bình và phương sai của tổng tăng thêm. Nếu hiệp phương sai âm, biến thiên của biến này có thể bù một phần cho biến kia.

Với nhiều biến:

\[
\operatorname{Var}\left(\sum_{i=1}^n X_i\right)
=
\sum_{i=1}^n\operatorname{Var}(X_i)
+
2\sum_{1\leq i<j\leq n}\operatorname{Cov}(X_i,X_j).
\]

Công thức này giải thích vì sao không thể cộng các phương sai riêng một cách máy móc nếu các biến có phụ thuộc.

## 17. Ví dụ ứng dụng trong khoa học máy tính

### Thời gian xử lý và số lỗi

Gọi \(X\) là thời gian xử lý một yêu cầu và \(Y\) là số lỗi phát sinh. Phân phối biên cho biết riêng thời gian thường gặp và số lỗi thường gặp. Phân phối chung cho biết xác suất một yêu cầu vừa xử lý lâu vừa có nhiều lỗi.

Nếu \(X,Y\) phụ thuộc, chỉ biết hai phân phối biên sẽ không đủ để tính xác suất:

\[
P(X>t,\;Y\geq k).
\]

### Tải CPU và bộ nhớ

Gọi \(X\) là mức sử dụng CPU, \(Y\) là mức sử dụng bộ nhớ. Phân phối chung giúp ước lượng xác suất cả hai tài nguyên đồng thời vượt ngưỡng, phục vụ quyết định cấp phát tài nguyên hoặc cảnh báo quá tải.

### Hai dịch vụ trong một hệ thống

Nếu thời gian phản hồi của hai dịch vụ độc lập, phân phối tổng thời gian có thể tính bằng phép chập. Nếu hai dịch vụ cùng chịu ảnh hưởng bởi một cơ sở dữ liệu hoặc một mạng dùng chung, thời gian có thể phụ thuộc; khi đó phải dùng phân phối chung.

### Phân tích thuật toán ngẫu nhiên

Một thuật toán có thể có biến ngẫu nhiên \(X\) là số lần so sánh và \(Y\) là số lần truy cập bộ nhớ. Phân phối chung cho phép đánh giá xác suất cả hai chi phí cùng cao, hoặc kỳ vọng của hàm chi phí kết hợp \(g(X,Y)\).

## 18. Ước lượng phân phối chung từ dữ liệu

Khi có dữ liệu quan sát theo cặp:

\[
(x_1,y_1),(x_2,y_2),\ldots,(x_N,y_N),
\]

ta có thể ước lượng PMF chung bằng tần suất tương đối:

\[
\widehat p_{X,Y}(x,y)
=
\frac{\#\{i:(x_i,y_i)=(x,y)\}}{N}.
\]

Mỗi cặp quan sát được tính một lần. Tổng các tần suất tương đối trên mọi cặp quan sát khác nhau bằng 1.

Ví dụ Python dùng `Counter`:

```python
from collections import Counter

observations = [
    (1, 2), (1, 3), (2, 1),
    (2, 3), (3, 1), (3, 2),
]

counts = Counter(observations)
n = len(observations)

joint_pmf = {
    pair: count / n
    for pair, count in counts.items()
}

print(joint_pmf[(1, 2)])  # 1/6
```

Với dữ liệu liên tục, thường không thể ước lượng mật độ bằng tần suất tại từng cặp điểm vì mỗi điểm có xác suất lý thuyết bằng 0. Ta có thể chia mặt phẳng thành các ô (bin) để ước lượng xác suất miền, hoặc dùng phương pháp ước lượng mật độ như kernel density estimation. Việc chọn kích thước ô và lượng dữ liệu ảnh hưởng đến độ mượt và sai số ước lượng.

Dữ liệu quan sát cũng cần được thu thập theo cặp đúng thời điểm. Nếu ghép nhầm giá trị \(X\) của một lần chạy với \(Y\) của lần chạy khác, phân phối phụ thuộc có thể bị phá vỡ.

## 19. Quy trình giải bài toán phân phối chung

1. **Xác định các biến:** nêu rõ mỗi biến biểu diễn đại lượng nào và miền giá trị của nó.
2. **Mô tả kết quả đồng thời:** liệt kê các cặp hoặc bộ giá trị có thể xảy ra.
3. **Lập phân phối chung:** dùng PMF cho biến rời rạc, PDF cho biến liên tục hoặc CDF trong trường hợp tổng quát.
4. **Kiểm tra chuẩn hóa:** tổng PMF hoặc tích phân PDF phải bằng 1.
5. **Tính phân phối biên:** cộng hoặc tích phân theo các biến không quan tâm.
6. **Tính phân phối có điều kiện:** chia phân phối chung cho phân phối biên phù hợp khi mẫu số dương.
7. **Kiểm tra độc lập:** so sánh phân phối chung với tích các phân phối biên; với nhiều biến, kiểm tra độc lập tương hỗ thay vì chỉ từng đôi.
8. **Tính đại lượng kết hợp:** dùng phân phối chung để tính kỳ vọng, hiệp phương sai, tương quan hoặc phân phối của tổng.
9. **Diễn giải phụ thuộc:** giải thích kết quả theo ngữ cảnh hệ thống, không chỉ dừng ở công thức.

## 20. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Chỉ biết hai phân phối biên rồi tự nhân chúng | Chỉ được nhân khi các biến độc lập. |
| Nhầm PMF chung với tích hai PMF biên | PMF chung chứa cả thông tin phụ thuộc. |
| Cộng PMF theo sai biến khi lấy biên | Lấy biên của \(X\) thì cộng qua mọi giá trị của \(Y\). |
| Quên điều kiện mẫu số dương trong phân phối có điều kiện | Chỉ dùng công thức chia khi xác suất điều kiện đã biết là dương. |
| Xem PDF tại một điểm là xác suất điểm | Với biến liên tục có mật độ, xác suất điểm bằng 0; phải tích phân trên miền. |
| Cho rằng độc lập từng đôi kéo theo độc lập tương hỗ | Với từ ba biến trở lên, hai khái niệm khác nhau. |
| Cho rằng hiệp phương sai bằng 0 nghĩa là độc lập | Hiệp phương sai chỉ đo liên hệ tuyến tính; phụ thuộc phi tuyến vẫn có thể tồn tại. |
| Bỏ qua hiệp phương sai khi tính phương sai tổng | Phải thêm các số hạng hiệp phương sai nếu biến phụ thuộc. |
| Dùng phép chập của hai phân phối biên khi biến phụ thuộc | Dùng phân phối chung; phép chập từ hai biên cần độc lập. |
| Tính xác suất miền liên tục bằng cách cộng mật độ tại điểm | Tích phân mật độ trên miền mới cho xác suất. |
| Ước lượng dữ liệu chung bằng cách ghép hai cột không cùng quan sát | Mỗi cặp phải thuộc cùng một lần thử hoặc cùng một đơn vị quan sát. |

## 21. Tự kiểm tra

**Câu 1.** Phân phối chung của \(X,Y\) cho biết điều gì?

**Gợi ý:** Xác suất hai biến đồng thời nhận các giá trị hoặc rơi vào các miền đã cho.

**Câu 2.** Với PMF chung, làm thế nào tìm \(p_X(x)\)?

**Gợi ý:** Cộng \(p_{X,Y}(x,y)\) qua mọi giá trị \(y\).

**Câu 3.** Khi nào công thức \(p_{Y\mid X}(y\mid x)=p_{X,Y}(x,y)/p_X(x)\) được xác định?

**Gợi ý:** Khi \(p_X(x)>0\).

**Câu 4.** Hai biến rời rạc độc lập khi nào?

**Gợi ý:** PMF chung bằng tích hai PMF biên với mọi cặp giá trị.

**Câu 5.** Độc lập từng đôi khác độc lập tương hỗ như thế nào?

**Gợi ý:** Độc lập từng đôi kiểm tra từng cặp; độc lập tương hỗ yêu cầu phân phối chung của toàn bộ nhóm phân tích thành tích tất cả phân phối biên.

**Câu 6.** Nếu \(X,Y\) độc lập và có phương sai hữu hạn, \(\operatorname{Cov}(X,Y)\) bằng bao nhiêu?

**Gợi ý:** Bằng 0.

**Câu 7.** Hiệp phương sai bằng 0 có đủ để kết luận độc lập không?

**Gợi ý:** Không. Ví dụ \(Y=X^2\) với \(X\) đối xứng quanh 0 có thể cho hiệp phương sai 0 nhưng vẫn phụ thuộc.

**Câu 8.** Khi nào được dùng phép chập hai PMF biên để tính phân phối tổng?

**Gợi ý:** Khi hai biến độc lập; nếu phụ thuộc, phải dùng PMF chung.

## 22. Kết nối với các chủ đề tiếp theo

Phân phối chung mô tả toàn bộ hành vi xác suất của nhiều biến cùng lúc. Phân phối biên loại bỏ các biến không quan tâm; phân phối có điều kiện mô tả cập nhật thông tin; độc lập cho phép phân tích thành tích các phân phối riêng; hiệp phương sai và phân phối của tổng cho biết các biến kết hợp ảnh hưởng thế nào đến một đại lượng mới.

Trong khoa học máy tính, phân phối chung giúp phân tích các chi phí cùng xuất hiện, xác suất quá tải đồng thời, thời gian phản hồi của các thành phần phụ thuộc và hiệu năng của thuật toán ngẫu nhiên. Khi mô hình hóa, hãy giữ đúng các cặp quan sát, kiểm tra điều kiện chuẩn hóa và xác định độc lập trước khi tách phân phối chung thành các phân phối biên.
