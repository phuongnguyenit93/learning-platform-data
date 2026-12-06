# Độc lập của các biến ngẫu nhiên

Hai biến ngẫu nhiên được gọi là **độc lập** khi việc biết giá trị của biến này không làm thay đổi phân phối xác suất của biến kia. Về mặt toán học, điều đó có nghĩa xác suất hai biến đồng thời rơi vào hai tập giá trị bất kỳ bằng tích các xác suất riêng lẻ. Với biến rời rạc, điều kiện này tương đương với việc hàm khối xác suất chung phân tích thành tích hai hàm khối biên; với biến liên tục có mật độ, mật độ chung cũng phân tích thành tích hai mật độ biên.

Độc lập là giả thiết quan trọng khi tính xác suất của nhiều phép thử, phân tích tổng các đại lượng ngẫu nhiên và đánh giá thuật toán ngẫu nhiên. Tuy nhiên, độc lập đôi một chưa chắc là độc lập toàn phần, và hiệp phương sai bằng 0 chưa đủ để kết luận hai biến độc lập.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nội dung này giúp người học mô hình hóa các hiện tượng ngẫu nhiên bằng ngôn ngữ xác suất, lập luận về kỳ vọng và phương sai, đồng thời hiểu rõ điều kiện cần trước khi áp dụng các công thức xác suất. Bài học trình bày định nghĩa, các cách nhận biết, hệ quả và những phản ví dụ quan trọng.

## 1. Định nghĩa độc lập

Giả sử \((\Omega,\mathcal F,\mathbb P)\) là một không gian xác suất. Hai biến ngẫu nhiên \(X,Y\) được gọi là **độc lập** nếu với mọi tập Borel \(A,B\subseteq\mathbb R\):

\[
\boxed{
\mathbb P(X\in A,\ Y\in B)
=
\mathbb P(X\in A)\mathbb P(Y\in B)
}
\]

Ý nghĩa của định nghĩa:

- \(\mathbb P(X\in A)\) là xác suất biến \(X\) nhận giá trị thuộc \(A\).
- \(\mathbb P(Y\in B)\) là xác suất biến \(Y\) nhận giá trị thuộc \(B\).
- \(\mathbb P(X\in A,Y\in B)\) là xác suất cả hai điều kiện cùng xảy ra.

Nếu đẳng thức đúng với mọi cặp tập \(A,B\), hai biến độc lập. Chỉ kiểm tra một vài giá trị hoặc một vài sự kiện riêng lẻ chưa đủ để chứng minh độc lập.

### 1.1. Độc lập của các sự kiện do biến ngẫu nhiên xác định

Với một tập giá trị \(A\), sự kiện:

\[
E_A=\{\omega\in\Omega\mid X(\omega)\in A\}
\]

là sự kiện \(X\) nhận giá trị trong \(A\). Tương tự, \(F_B=\{Y\in B\}\).

Định nghĩa độc lập có thể viết:

\[
\mathbb P(E_A\cap F_B)
=
\mathbb P(E_A)\mathbb P(F_B)
\]

Do đó, hai biến ngẫu nhiên độc lập khi mọi sự kiện được xác định riêng từ từng biến đều độc lập với nhau.

### 1.2. Cách diễn giải bằng thông tin

Nếu \(X,Y\) độc lập và \(\mathbb P(Y\in B)>0\), thì:

\[
\mathbb P(X\in A\mid Y\in B)
=
\frac{\mathbb P(X\in A,Y\in B)}
{\mathbb P(Y\in B)}
\]

Thay định nghĩa độc lập:

\[
\mathbb P(X\in A\mid Y\in B)
=
\frac{\mathbb P(X\in A)\mathbb P(Y\in B)}
{\mathbb P(Y\in B)}
\]

Suy ra:

\[
\boxed{
\mathbb P(X\in A\mid Y\in B)
=
\mathbb P(X\in A)
}
\]

Khi biết \(Y\) thuộc \(B\), xác suất \(X\) thuộc \(A\) không đổi. Đây là cách hiểu trực quan của độc lập.

Cần lưu ý điều kiện \(\mathbb P(Y\in B)>0\) để xác suất có điều kiện theo công thức trên được xác định.

## 2. Nhận biết qua phân phối chung

Phân phối chung mô tả xác suất của các giá trị mà hai biến nhận đồng thời. Từ phân phối chung, ta có thể kiểm tra độc lập bằng cách so sánh với tích các phân phối biên.

### 2.1. Hai biến ngẫu nhiên rời rạc

Với hai biến rời rạc \(X,Y\), hàm khối xác suất chung là:

\[
p_{X,Y}(x,y)=\mathbb P(X=x,Y=y)
\]

Các hàm khối xác suất biên:

\[
p_X(x)=\mathbb P(X=x),\qquad
p_Y(y)=\mathbb P(Y=y)
\]

Hai biến độc lập khi và chỉ khi:

\[
\boxed{
p_{X,Y}(x,y)=p_X(x)p_Y(y)
}
\]

với mọi cặp giá trị \(x,y\).

Điều kiện này là phiên bản rời rạc của định nghĩa tổng quát. Nếu chỉ có một vài ô trong bảng xác suất thỏa đẳng thức, ta vẫn chưa thể kết luận hai biến độc lập.

### 2.2. Ví dụ: hai lần tung đồng xu độc lập

Tung một đồng xu cân bằng hai lần. Gọi:

- \(X=1\) nếu lần tung thứ nhất ra ngửa, \(X=0\) nếu ra sấp.
- \(Y=1\) nếu lần tung thứ hai ra ngửa, \(Y=0\) nếu ra sấp.

Không gian kết quả gồm bốn trường hợp có xác suất bằng nhau:

\[
\Omega=\{(0,0),(0,1),(1,0),(1,1)\}
\]

Mỗi trường hợp có xác suất \(1/4\). Phân phối chung:

| \(X\) | \(Y\) | \(p_{X,Y}(x,y)\) |
|---:|---:|---:|
| 0 | 0 | \(1/4\) |
| 0 | 1 | \(1/4\) |
| 1 | 0 | \(1/4\) |
| 1 | 1 | \(1/4\) |

Hai phân phối biên đều là:

\[
p_X(0)=p_X(1)=\frac12,\qquad
p_Y(0)=p_Y(1)=\frac12
\]

Với mọi \(x,y\in\{0,1\}\):

\[
p_{X,Y}(x,y)
=\frac14
=\frac12\cdot\frac12
=p_X(x)p_Y(y)
\]

Vì vậy \(X,Y\) độc lập.

### 2.3. Ví dụ không độc lập

Chọn ngẫu nhiên một trong bốn cặp:

\[
(0,0),\ (0,1),\ (1,0),\ (1,1)
\]

nhưng chỉ giữ lại ba kết quả:

\[
\Omega'=\{(0,0),(0,1),(1,0)\}
\]

với xác suất bằng nhau \(1/3\). Gọi \(X,Y\) là hai tọa độ.

Ta có:

\[
\mathbb P(X=0)=\frac23,\qquad
\mathbb P(Y=0)=\frac23
\]

Trong khi:

\[
\mathbb P(X=0,Y=0)=\frac13
\]

Nếu độc lập, xác suất đồng thời phải bằng:

\[
\mathbb P(X=0)\mathbb P(Y=0)
=\frac23\cdot\frac23=\frac49
\]

Nhưng \(1/3\ne4/9\), nên hai biến không độc lập.

## 3. Nhận biết qua hàm phân phối tích lũy

Hàm phân phối tích lũy chung của \(X,Y\) được định nghĩa:

\[
F_{X,Y}(x,y)
=
\mathbb P(X\le x,\ Y\le y)
\]

Các hàm phân phối biên là:

\[
F_X(x)=\mathbb P(X\le x),\qquad
F_Y(y)=\mathbb P(Y\le y)
\]

Hai biến độc lập khi và chỉ khi:

\[
\boxed{
F_{X,Y}(x,y)=F_X(x)F_Y(y)
\quad\text{với mọi }x,y\in\mathbb R
}
\]

Đây là tiêu chuẩn tổng quát, áp dụng cho biến rời rạc, liên tục và cả biến có phân phối hỗn hợp.

Ta chỉ cần so sánh xác suất của các hình chữ nhật dạng \((-\infty,x]\times(-\infty,y]\) cho mọi \(x,y\). Các hình chữ nhật này xác định phân phối chung, nên điều kiện trên tương đương với định nghĩa độc lập.

## 4. Hai biến liên tục và mật độ xác suất

Nếu \((X,Y)\) có mật độ xác suất chung \(f_{X,Y}(x,y)\), các mật độ biên được tính bằng cách tích phân:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx
\]

Khi đó \(X,Y\) độc lập khi và chỉ khi:

\[
\boxed{
f_{X,Y}(x,y)=f_X(x)f_Y(y)
}
\]

gần như khắp nơi (almost everywhere), tức có thể bỏ qua một tập có diện tích bằng 0.

### 4.1. Ví dụ: phân phối đều trên hình chữ nhật

Giả sử mật độ chung là:

\[
f_{X,Y}(x,y)=
\begin{cases}
1,&0\le x\le1,\ 0\le y\le1\\
0,&\text{ngoài miền trên}
\end{cases}
\]

Mật độ biên:

\[
f_X(x)=
\begin{cases}
1,&0\le x\le1\\
0,&\text{ngoài miền}
\end{cases}
\]

và tương tự:

\[
f_Y(y)=
\begin{cases}
1,&0\le y\le1\\
0,&\text{ngoài miền}
\end{cases}
\]

Do đó:

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

gần như khắp nơi. Hai biến độc lập và đều trên đoạn \([0,1]\).

### 4.2. Ví dụ: mật độ chung không phân tích thành tích

Xét mật độ:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1\\
0,&\text{còn lại}
\end{cases}
\]

Đây là mật độ hợp lệ vì:

\[
\int_0^1\int_0^x2\,dy\,dx
=\int_0^1 2x\,dx=1
\]

Mật độ biên của \(X\):

\[
f_X(x)=\int_0^x2\,dy=2x
\qquad(0<x<1)
\]

Mật độ biên của \(Y\):

\[
f_Y(y)=\int_y^1 2\,dx=2(1-y)
\qquad(0<y<1)
\]

Nếu độc lập, mật độ chung phải bằng:

\[
f_X(x)f_Y(y)=4x(1-y)
\]

trong miền \(0<y<x<1\). Biểu thức này không bằng hằng số 2 trên miền đó. Vì vậy \(X,Y\) không độc lập.

## 5. Độc lập của nhiều biến ngẫu nhiên

Với \(n\) biến ngẫu nhiên \(X_1,\ldots,X_n\), **độc lập toàn phần** (mutual independence) nghĩa là với mọi tập Borel \(A_1,\ldots,A_n\):

\[
\boxed{
\mathbb P(X_1\in A_1,\ldots,X_n\in A_n)
=
\prod_{i=1}^{n}\mathbb P(X_i\in A_i)
}
\]

Điều kiện phải đúng cho mọi lựa chọn tập giá trị của tất cả biến.

Độc lập toàn phần bảo đảm phân phối chung của cả bộ biến phân tích thành tích các phân phối biên. Với biến rời rạc:

\[
p_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}p_{X_i}(x_i)
\]

Nếu các biến có mật độ chung, điều kiện tương ứng là:

\[
f_{X_1,\ldots,X_n}(x_1,\ldots,x_n)
=
\prod_{i=1}^{n}f_{X_i}(x_i)
\]

gần như khắp nơi.

### 5.1. Độc lập đôi một

Một họ biến là **độc lập đôi một** (pairwise independent) nếu từng cặp biến khác nhau đều độc lập:

\[
\mathbb P(X_i\in A,X_j\in B)
=
\mathbb P(X_i\in A)\mathbb P(X_j\in B)
\]

với mọi \(i\ne j\) và mọi tập Borel \(A,B\).

Độc lập toàn phần kéo theo độc lập đôi một. Chiều ngược lại nói chung không đúng.

### 5.2. Phản ví dụ: độc lập đôi một nhưng không độc lập toàn phần

Chọn độc lập hai bit công bằng \(X,Y\), mỗi biến nhận 0 hoặc 1 với xác suất \(1/2\). Đặt:

\[
Z=X\oplus Y
\]

trong đó \(\oplus\) là phép XOR:

- \(0\oplus0=0\)
- \(0\oplus1=1\)
- \(1\oplus0=1\)
- \(1\oplus1=0\)

Bảng kết quả:

| \(X\) | \(Y\) | \(Z=X\oplus Y\) | Xác suất |
|---:|---:|---:|---:|
| 0 | 0 | 0 | \(1/4\) |
| 0 | 1 | 1 | \(1/4\) |
| 1 | 0 | 1 | \(1/4\) |
| 1 | 1 | 0 | \(1/4\) |

Mỗi biến đều nhận 0 và 1 với xác suất \(1/2\). Với mỗi cặp trong \((X,Y)\), \((X,Z)\), \((Y,Z)\), bốn cặp giá trị có xác suất \(1/4\). Vì vậy từng cặp đều độc lập.

Tuy nhiên:

\[
\mathbb P(X=0,Y=0,Z=0)=\frac14
\]

Trong khi nếu cả ba độc lập toàn phần, xác suất này phải bằng:

\[
\mathbb P(X=0)\mathbb P(Y=0)\mathbb P(Z=0)
=\frac12\cdot\frac12\cdot\frac12
=\frac18
\]

Hai giá trị khác nhau, nên ba biến không độc lập toàn phần.

Ví dụ này chứng minh rằng kiểm tra mọi cặp vẫn chưa đủ để kết luận một bộ nhiều biến độc lập toàn phần.

### 5.3. Độc lập và phân phối đồng nhất

Hai khái niệm thường đi cùng nhau nhưng khác nhau:

- **Độc lập:** giá trị của biến này không cung cấp thông tin xác suất về biến kia.
- **Đồng phân phối:** các biến có cùng phân phối xác suất.

Một dãy biến được gọi là **độc lập và đồng phân phối** (i.i.d.) khi thỏa mãn cả hai điều kiện. Các biến độc lập không nhất thiết phải có cùng phân phối; các biến có cùng phân phối cũng không nhất thiết độc lập.

## 6. Hệ quả đối với hàm của biến ngẫu nhiên

Nếu \(X,Y\) độc lập và \(g,h\) là các hàm đo được, thì:

\[
\boxed{g(X)\text{ và }h(Y)\text{ độc lập}}
\]

Lý do là sự kiện \(g(X)\in A\) tương đương với \(X\in g^{-1}(A)\). Tập ngược \(g^{-1}(A)\) là một tập giá trị của \(X\). Tương tự với \(h(Y)\). Áp dụng định nghĩa độc lập cho hai tập ngược, ta có:

\[
\begin{aligned}
&\mathbb P(g(X)\in A,h(Y)\in B)\\
&=\mathbb P(X\in g^{-1}(A),Y\in h^{-1}(B))\\
&=\mathbb P(X\in g^{-1}(A))
  \mathbb P(Y\in h^{-1}(B))
\end{aligned}
\]

Do đó hai biến sau biến đổi vẫn độc lập.

Ví dụ, nếu thời gian xử lý của hai tác vụ \(X,Y\) độc lập, thì các đại lượng \(X^2\) và \(\log(1+Y)\) cũng độc lập, miễn các hàm được xác định trên miền giá trị tương ứng.

Ngược lại, hai hàm của cùng một biến thường không độc lập. Chẳng hạn \(X\) và \(X^2\) phụ thuộc vì biết \(X\) sẽ xác định chính xác \(X^2\).

## 7. Độc lập, kỳ vọng và hiệp phương sai

Độc lập tạo ra nhiều công thức hữu ích cho việc tính kỳ vọng và phương sai.

### 7.1. Kỳ vọng của tích

Nếu \(X,Y\) độc lập và các kỳ vọng cần thiết tồn tại (chẳng hạn \(X,Y\) khả tích), thì:

\[
\boxed{
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
}
\]

Với biến rời rạc, ta có thể thấy trực tiếp:

\[
\begin{aligned}
\mathbb E[XY]
&=\sum_x\sum_y xy\,p_{X,Y}(x,y)\\
&=\sum_x\sum_y xy\,p_X(x)p_Y(y)\\
&=\left(\sum_x xp_X(x)\right)
  \left(\sum_y yp_Y(y)\right)\\
&=\mathbb E[X]\mathbb E[Y]
\end{aligned}
\]

Công thức này thường giúp tách một tổng kép thành tích của hai tổng đơn.

### 7.2. Hiệp phương sai bằng 0

Hiệp phương sai của \(X,Y\) được định nghĩa:

\[
\operatorname{Cov}(X,Y)
=
\mathbb E[(X-\mathbb E[X])(Y-\mathbb E[Y])]
\]

Khi các biến có mômen bậc hai hữu hạn, ta có:

\[
\operatorname{Cov}(X,Y)
=
\mathbb E[XY]-\mathbb E[X]\mathbb E[Y]
\]

Nếu \(X,Y\) độc lập, kỳ vọng của tích phân tích được, nên:

\[
\boxed{\operatorname{Cov}(X,Y)=0}
\]

Như vậy độc lập kéo theo không tương quan (uncorrelated) khi các mômen cần thiết hữu hạn.

### 7.3. Hiệp phương sai bằng 0 không kéo theo độc lập

Xét:

\[
X\sim U(-1,1),\qquad Y=X^2
\]

Ta có:

\[
\mathbb E[X]=0
\]

và do tính đối xứng:

\[
\mathbb E[X^3]=0
\]

Suy ra:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[X^3]-\mathbb E[X]\mathbb E[X^2]
=0
\]

Nhưng \(Y\) được xác định hoàn toàn bởi \(X\), nên hai biến phụ thuộc.

Có thể kiểm tra bằng hai sự kiện:

\[
A=\{|X|\le1/2\},\qquad
B=\{Y\le1/4\}
\]

Vì \(Y=X^2\), hai sự kiện \(A,B\) thực chất là cùng một sự kiện. Do đó:

\[
\mathbb P(A)=\mathbb P(B)=\frac12
\]

và:

\[
\mathbb P(A\cap B)=\frac12
\ne\frac14
=\mathbb P(A)\mathbb P(B)
\]

Vậy \(X,Y\) không độc lập dù hiệp phương sai bằng 0.

**Kết luận cần nhớ:** độc lập là điều kiện mạnh hơn không tương quan. Hiệp phương sai chỉ đo quan hệ tuyến tính; nó có thể bằng 0 ngay cả khi còn phụ thuộc phi tuyến.

## 8. Phương sai của tổng các biến độc lập

Với hai biến có phương sai hữu hạn:

\[
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)
+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y)
\]

Nếu \(X,Y\) độc lập, hiệp phương sai bằng 0, nên:

\[
\boxed{
\operatorname{Var}(X+Y)
=
\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

Tổng quát, nếu \(X_1,\ldots,X_n\) độc lập đôi một và có phương sai hữu hạn:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=
\sum_{i=1}^{n}\operatorname{Var}(X_i)
}
\]

Ở đây, độc lập đôi một đã đủ cho công thức phương sai vì công thức chỉ chứa các hiệp phương sai theo từng cặp. Tuy nhiên, để kết luận phân phối của tổng là phép chập của toàn bộ các phân phối biên, ta cần độc lập toàn phần.

## 9. Phân phối của tổng các biến độc lập

Khi \(X,Y\) độc lập, phân phối của \(S=X+Y\) được tính bằng cách kết hợp các phân phối biên.

### 9.1. Trường hợp rời rạc: tích chập

Với các biến rời rạc có giá trị nguyên:

\[
\begin{aligned}
\mathbb P(S=n)
&=\mathbb P(X+Y=n)\\
&=\sum_k\mathbb P(X=k,Y=n-k)
\end{aligned}
\]

Do độc lập:

\[
\boxed{
p_S(n)=\sum_k p_X(k)p_Y(n-k)
}
\]

Đây là phép **tích chập** của hai hàm khối xác suất.

### 9.2. Trường hợp liên tục

Nếu \(X,Y\) độc lập và có mật độ, mật độ của \(S=X+Y\) là:

\[
\boxed{
f_S(s)=
\int_{-\infty}^{\infty}
f_X(x)f_Y(s-x)\,dx
}
\]

Đây cũng là phép tích chập, nhưng dùng tích phân thay cho tổng.

### 9.3. Ví dụ: tổng các phép thử Bernoulli

Giả sử \(X_1,\ldots,X_n\) độc lập và:

\[
\mathbb P(X_i=1)=p,\qquad
\mathbb P(X_i=0)=1-p
\]

Mỗi \(X_i\) là biến Bernoulli với tham số \(p\). Đặt:

\[
S_n=X_1+\cdots+X_n
\]

Khi đó \(S_n\) đếm số lần thành công trong \(n\) phép thử độc lập và có phân phối nhị thức:

\[
\boxed{
\mathbb P(S_n=k)
=
\binom nk p^k(1-p)^{n-k}
}
\]

với \(k=0,1,\ldots,n\).

Kỳ vọng và phương sai:

\[
\mathbb E[S_n]=np
\]

\[
\operatorname{Var}(S_n)=np(1-p)
\]

Tính độc lập cho phép nhân xác suất của các chuỗi kết quả cụ thể và cộng các trường hợp có cùng số lần thành công.

## 10. Hàm sinh mômen và hàm đặc trưng

Độc lập còn giúp phân tích tổng thông qua các phép biến đổi xác suất.

### 10.1. Hàm sinh mômen

Hàm sinh mômen của \(X\), nếu tồn tại trong một lân cận của \(t=0\), là:

\[
M_X(t)=\mathbb E[e^{tX}]
\]

Nếu \(X,Y\) độc lập và các hàm sinh mômen tồn tại tại \(t\), thì:

\[
\begin{aligned}
M_{X+Y}(t)
&=\mathbb E[e^{t(X+Y)}]\\
&=\mathbb E[e^{tX}e^{tY}]\\
&=\mathbb E[e^{tX}]\mathbb E[e^{tY}]
\end{aligned}
\]

Do đó:

\[
\boxed{M_{X+Y}(t)=M_X(t)M_Y(t)}
\]

Với các biến độc lập toàn phần:

\[
M_{\sum_iX_i}(t)=\prod_iM_{X_i}(t)
\]

Đây là cách thuận tiện để tìm phân phối tổng hoặc suy ra mômen khi hàm sinh mômen xác định phân phối.

### 10.2. Hàm đặc trưng

Hàm đặc trưng luôn tồn tại với mọi biến ngẫu nhiên:

\[
\phi_X(t)=\mathbb E[e^{itX}]
\]

Nếu \(X,Y\) độc lập:

\[
\boxed{
\phi_{X+Y}(t)=\phi_X(t)\phi_Y(t)
}
\]

Khác với hàm sinh mômen, hàm đặc trưng luôn xác định được vì \(|e^{itX}|=1\). Nó là công cụ tổng quát trong nghiên cứu phân phối của tổng các biến độc lập.

## 11. Độc lập có điều kiện

Hai biến có thể không độc lập khi xét toàn bộ không gian xác suất, nhưng trở nên độc lập khi đã biết một thông tin hoặc một trạng thái nào đó.

Với ba biến ngẫu nhiên \(X,Y,Z\), ta nói \(X,Y\) **độc lập có điều kiện theo \(Z\)** nếu phân phối có điều kiện của \(X,Y\) phân tích thành tích các phân phối có điều kiện riêng, với các giá trị điều kiện thích hợp.

Trong trường hợp điều kiện là một sự kiện \(C\) có xác suất dương, ta viết:

\[
\boxed{
\mathbb P(A\cap B\mid C)
=
\mathbb P(A\mid C)\mathbb P(B\mid C)
}
\]

với \(A\) là sự kiện xác định từ \(X\), \(B\) là sự kiện xác định từ \(Y\).

Độc lập có điều kiện khác độc lập thông thường. Việc hai biến độc lập khi đã biết \(Z\) không nhất thiết có nghĩa chúng độc lập khi bỏ qua \(Z\), và chiều ngược lại cũng không luôn đúng.

### 11.1. Ví dụ trực giác

Giả sử hai kết quả đo \(X,Y\) độc lập khi đã biết trạng thái môi trường \(Z\). Nhưng khi không biết \(Z\), cả hai cùng có xu hướng thay đổi theo trạng thái môi trường. Khi gộp nhiều trạng thái \(Z\) lại, \(X,Y\) có thể trở nên phụ thuộc.

Mô hình này xuất hiện trong mạng Bayes, mô hình xác suất phân cấp và phân tích dữ liệu. Khi tính xác suất, cần xác định rõ ta đang xét phân phối có điều kiện hay phân phối biên.

## 12. Cách kiểm tra độc lập trong một bài toán

Khi được cho các biến ngẫu nhiên, hãy thực hiện theo các bước:

1. **Xác định loại biến:** rời rạc, liên tục hay hỗn hợp.
2. **Tìm phân phối biên:** xác định \(p_X,p_Y\), hoặc \(f_X,f_Y\), hoặc các hàm phân phối tích lũy.
3. **Tìm phân phối chung:** xác định \(p_{X,Y}\), \(f_{X,Y}\), hoặc \(F_{X,Y}\).
4. **Kiểm tra phân tích thành tích:** so sánh phân phối chung với tích các phân phối biên.
5. **Nếu có nhiều biến:** phân biệt kiểm tra từng cặp với điều kiện độc lập toàn phần.
6. **Nếu dùng mômen:** kiểm tra điều kiện tồn tại mômen; nhớ rằng hiệp phương sai bằng 0 không chứng minh độc lập.
7. **Nếu có điều kiện:** xác định rõ thông tin đã biết và kiểm tra phân phối có điều kiện.
8. **Kết luận bằng định nghĩa:** nêu đẳng thức xác suất hoặc phân phối nào thỏa mãn hay vi phạm.

Một vài phép tính như \(\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]\) có thể xác nhận hệ quả của độc lập trong điều kiện phù hợp, nhưng không thay thế được định nghĩa khi cần chứng minh độc lập.

## 13. Những lỗi thường gặp

1. **Nhầm độc lập với không tương quan:** độc lập kéo theo hiệp phương sai bằng 0 nếu mômen hữu hạn, nhưng chiều ngược lại không đúng.
2. **Chỉ kiểm tra một cặp giá trị:** độc lập yêu cầu đẳng thức với mọi tập giá trị, không chỉ một ô trong bảng.
3. **Nhầm độc lập đôi một với độc lập toàn phần:** từng cặp độc lập chưa bảo đảm cả bộ biến độc lập.
4. **Cho rằng độc lập đồng nghĩa cùng phân phối:** các biến có thể độc lập nhưng phân phối khác nhau.
5. **Cho rằng cùng phân phối đồng nghĩa độc lập:** hai biến có thể có cùng phân phối nhưng phụ thuộc mạnh.
6. **Quên điều kiện xác suất dương khi dùng xác suất có điều kiện:** công thức chia cho \(\mathbb P(B)\) chỉ dùng khi \(\mathbb P(B)>0\).
7. **Dùng tích mật độ mà không có giả thiết mật độ:** tiêu chuẩn mật độ chỉ áp dụng khi phân phối chung và các phân phối biên có mật độ phù hợp.
8. **Bỏ qua điều kiện “gần như khắp nơi”:** hai mật độ được xem là bằng nhau nếu chỉ khác nhau trên tập có độ đo bằng 0.
9. **Dùng công thức phương sai tổng khi chưa kiểm tra hiệp phương sai:** phương sai chỉ tách thành tổng khi các hiệp phương sai chéo bằng 0; độc lập là một điều kiện đủ.
10. **Nhầm độc lập có điều kiện với độc lập thông thường:** phải giữ thông tin điều kiện trong xác suất đang xét.

## 14. Bài tập tự kiểm tra

**Bài 1.** Hai biến rời rạc \(X,Y\) độc lập khi nào?

**Đáp án:** Khi:

\[
p_{X,Y}(x,y)=p_X(x)p_Y(y)
\]

với mọi cặp giá trị \(x,y\).

**Bài 2.** Hai biến độc lập có thể có phân phối khác nhau không?

**Đáp án:** Có. Độc lập mô tả quan hệ xác suất giữa các biến, còn cùng phân phối là một thuộc tính riêng.

**Bài 3.** Nếu \(X,Y\) độc lập và có kỳ vọng hữu hạn, công thức kỳ vọng của tích là gì?

**Đáp án:**

\[
\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]
\]

**Bài 4.** Hiệp phương sai bằng 0 có đủ để kết luận độc lập không?

**Đáp án:** Không. Ví dụ \(X\sim U(-1,1)\), \(Y=X^2\) có hiệp phương sai bằng 0 nhưng \(Y\) được xác định bởi \(X\), nên hai biến phụ thuộc.

**Bài 5.** Ba biến độc lập đôi một có nhất thiết độc lập toàn phần không?

**Đáp án:** Không. Có thể chọn \(X,Y\) là hai bit độc lập công bằng và \(Z=X\oplus Y\). Mỗi cặp độc lập nhưng cả ba không độc lập toàn phần.

**Bài 6.** Tổng của \(n\) biến Bernoulli độc lập cùng tham số \(p\) có phân phối gì?

**Đáp án:** Phân phối nhị thức:

\[
S_n\sim\operatorname{Binomial}(n,p)
\]

với:

\[
\mathbb P(S_n=k)=\binom nkp^k(1-p)^{n-k}
\]

**Bài 7.** Nếu \(X,Y\) độc lập, \(g,h\) là các hàm đo được, hai biến \(g(X),h(Y)\) có độc lập không?

**Đáp án:** Có. Biến đổi riêng từng biến bằng hàm đo được bảo toàn tính độc lập.

## Kết luận

Hai biến ngẫu nhiên độc lập khi xác suất chúng đồng thời thuộc hai tập giá trị bất kỳ bằng tích các xác suất riêng. Với biến rời rạc, điều kiện này tương đương với phân tích hàm khối xác suất chung; với biến liên tục có mật độ, nó tương đương với phân tích mật độ chung. Với nhiều biến, cần phân biệt độc lập đôi một và độc lập toàn phần.

Độc lập cho phép phân tích kỳ vọng của tích, cộng phương sai và tính phân phối của tổng bằng tích chập hoặc các hàm biến đổi. Tuy nhiên, hiệp phương sai bằng 0 chỉ thể hiện không tương quan tuyến tính và không đủ để kết luận độc lập. Khi giải bài toán, hãy quay về định nghĩa phân phối chung, kiểm tra đúng loại độc lập đang được yêu cầu và nêu rõ các điều kiện về mômen, mật độ hoặc xác suất có điều kiện.
