# Giải quan hệ truy hồi bằng hàm sinh

Một quan hệ truy hồi mô tả số hạng hiện tại của một dãy thông qua những số hạng trước đó. Ta có thể tính lần lượt từng số hạng, nhưng cách làm này thường không cho thấy công thức tổng quát hoặc tốc độ tăng trưởng của dãy. **Hàm sinh** chuyển toàn bộ dãy thành một chuỗi lũy thừa, trong đó số hạng \(a_n\) trở thành hệ số của \(x^n\). Khi biến đổi quan hệ truy hồi, ta thường thu được một phương trình đại số theo hàm sinh; giải phương trình đó rồi trích hệ số sẽ cho công thức của dãy.

Với dãy \(a_0,a_1,a_2,\ldots\), hàm sinh thường được định nghĩa:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots
\]

Ví dụ, dãy hình học \(a_n=r^n\) có hàm sinh:

\[
A(x)=\sum_{n=0}^{\infty}r^nx^n
=\frac{1}{1-rx}
\]

Trong bài học này, ta xây dựng cách chuyển truy hồi tuyến tính sang phương trình của hàm sinh, xử lý điều kiện đầu và phần không thuần nhất, rồi giải bằng phân thức riêng. Các ví dụ gồm dãy Fibonacci, số chuỗi nhị phân không có hai bit 1 liên tiếp và số Catalan. Đây là công cụ quan trọng của module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS để giải truy hồi, đếm cấu trúc rời rạc và phân tích thuật toán.

## 1. Hàm sinh thường của một dãy

Cho dãy số:

\[
a_0,a_1,a_2,\ldots
\]

**Hàm sinh thường** (ordinary generating function, OGF) của dãy là:

\[
\boxed{A(x)=\sum_{n\ge0}a_nx^n}
\]

Trong đó \(x\) là biến hình thức, còn \(a_n\) là hệ số đứng trước \(x^n\).

Ta viết:

\[
[x^n]A(x)=a_n
\]

Ký hiệu \([x^n]\) có nghĩa là lấy hệ số của \(x^n\) trong chuỗi lũy thừa. Vì vậy, giải bài toán bằng hàm sinh thường gồm hai việc: tìm biểu thức \(A(x)\), rồi trích hệ số để thu lại \(a_n\).

### 1.1. Ví dụ đơn giản

Nếu:

\[
a_n=1\qquad(n\ge0)
\]

thì:

\[
A(x)=1+x+x^2+x^3+\cdots
\]

Theo công thức cấp số nhân hình thức:

\[
\boxed{A(x)=\frac{1}{1-x}}
\]

Nếu:

\[
a_n=2^n
\]

thì:

\[
A(x)=1+2x+4x^2+8x^3+\cdots
=\boxed{\frac{1}{1-2x}}
\]

Nếu:

\[
a_0=0,\quad a_n=1\ (n\ge1)
\]

thì:

\[
A(x)=x+x^2+x^3+\cdots
=\frac{x}{1-x}
\]

Các công thức này có thể được hiểu theo hai cách:

- **Hình thức:** hai chuỗi bằng nhau nếu hệ số của mọi lũy thừa \(x^n\) bằng nhau.
- **Giải tích:** chuỗi hội tụ đến một hàm số khi \(x\) nằm trong miền hội tụ.

Khi giải truy hồi, cách hiểu hình thức thường đủ. Ta không cần giả sử chuỗi hội tụ tại một giá trị số cụ thể của \(x\).

## 2. Các phép biến đổi cơ bản của hàm sinh

Để biến một quan hệ truy hồi thành phương trình đại số, ta cần biết cách dịch chỉ số, nhân với \(x\), cộng hoặc nhân các chuỗi.

### 2.1. Dịch chỉ số

Nếu:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

thì:

\[
xA(x)=\sum_{n\ge0}a_nx^{n+1}
=\sum_{n\ge1}a_{n-1}x^n
\]

Tương tự:

\[
x^2A(x)=\sum_{n\ge2}a_{n-2}x^n
\]

Tổng quát:

\[
\boxed{x^kA(x)=\sum_{n\ge k}a_{n-k}x^n}
\]

Đây là phép biến đổi quan trọng nhất khi xử lý truy hồi: một số hạng có chỉ số lùi \(a_{n-k}\) được biểu diễn bằng cách nhân hàm sinh với \(x^k\).

### 2.2. Trừ các số hạng đầu khi đổi cận tổng

Nếu chỉ muốn lấy tổng từ \(n=k\), ta bỏ các số hạng đầu:

\[
\sum_{n\ge k}a_nx^n
=A(x)-(a_0+a_1x+\cdots+a_{k-1}x^{k-1})
\]

Viết gọn:

\[
\boxed{
\sum_{n\ge k}a_nx^n
=A(x)-\sum_{j=0}^{k-1}a_jx^j
}
\]

Điều này giải thích vì sao điều kiện đầu xuất hiện trong tử số của hàm hữu tỉ sau khi giải truy hồi.

### 2.3. Đạo hàm hình thức

Đạo hàm của hàm sinh thường là:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}
\]

Nhân với \(x\):

\[
\boxed{xA'(x)=\sum_{n\ge0}na_nx^n}
\]

Do đó, nếu truy hồi chứa hệ số \(n\), \(n^2\) hoặc các biểu thức đa thức theo chỉ số, đạo hàm hình thức có thể giúp biểu diễn các tổng tương ứng.

Ví dụ:

\[
\sum_{n\ge0}(n+1)a_nx^n
=A(x)+xA'(x)
\]

vì hệ số của \(x^n\) ở vế phải là \(a_n+na_n=(n+1)a_n\).

### 2.4. Tích hai hàm sinh và tích chập

Cho:

\[
A(x)=\sum_{n\ge0}a_nx^n,\qquad
B(x)=\sum_{n\ge0}b_nx^n
\]

Khi nhân hai chuỗi:

\[
A(x)B(x)
=\sum_{n\ge0}\left(\sum_{i=0}^{n}a_i b_{n-i}\right)x^n
\]

Vì vậy:

\[
\boxed{
[x^n]A(x)B(x)=\sum_{i=0}^{n}a_i b_{n-i}
}
\]

Tổng ở vế phải gọi là tích chập. Nó xuất hiện tự nhiên khi một đối tượng được tạo bằng cách ghép hai phần có kích thước cộng lại bằng \(n\).

Ví dụ, nếu số cách tạo đối tượng kích thước \(n\) bằng tổng số cách chia nó thành phần trái kích thước \(i\) và phần phải kích thước \(n-i\), tích của hai hàm sinh có thể mô tả phép kết hợp đó.

## 3. Chuyển truy hồi tuyến tính sang phương trình hàm sinh

Xét truy hồi tuyến tính bậc \(k\):

\[
a_n=c_1a_{n-1}+c_2a_{n-2}
+\cdots+c_ka_{n-k}+f_n
\qquad(n\ge k)
\]

Trong đó \(c_1,\ldots,c_k\) là các hằng số, \(f_n\) là phần không thuần nhất và có đủ \(k\) điều kiện đầu:

\[
a_0,a_1,\ldots,a_{k-1}
\]

Đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

và định nghĩa tổng phần không thuần nhất từ ngưỡng truy hồi:

\[
F_k(x)=\sum_{n\ge k}f_nx^n
\]

Nhân truy hồi với \(x^n\), rồi cộng cho mọi \(n\ge k\):

\[
\sum_{n\ge k}a_nx^n
=
\sum_{j=1}^{k}c_j
\sum_{n\ge k}a_{n-j}x^n
+F_k(x)
\]

Vế trái là:

\[
A(x)-\sum_{j=0}^{k-1}a_jx^j
\]

Với mỗi \(j\), tổng ở vế phải được dịch chỉ số:

\[
\sum_{n\ge k}a_{n-j}x^n
=x^j\left(
A(x)-\sum_{i=0}^{k-j-1}a_ix^i
\right)
\]

Quy ước tổng rỗng bằng 0. Thay vào, ta được:

\[
\begin{aligned}
A(x)-\sum_{i=0}^{k-1}a_ix^i
={}&\sum_{j=1}^{k}c_jx^j
\left(A(x)-\sum_{i=0}^{k-j-1}a_ix^i\right)\\
&+F_k(x)
\end{aligned}
\]

Chuyển các thành phần chứa \(A(x)\) về một phía:

\[
\boxed{
\left(1-\sum_{j=1}^{k}c_jx^j\right)A(x)
=
\sum_{i=0}^{k-1}a_ix^i
-\sum_{j=1}^{k}c_jx^j
\sum_{i=0}^{k-j-1}a_ix^i
+F_k(x)
}
\]

Vế phải chỉ chứa điều kiện đầu, các hệ số truy hồi và hàm sinh của phần không thuần nhất. Vì vậy ta có thể giải đại số để tìm \(A(x)\).

### 3.1. Trường hợp truy hồi thuần nhất

Nếu \(f_n=0\), ta có:

\[
F_k(x)=0
\]

Do đó:

\[
A(x)=
\frac{
\displaystyle
\sum_{i=0}^{k-1}a_ix^i
-\sum_{j=1}^{k}c_jx^j
\sum_{i=0}^{k-j-1}a_ix^i
}{
1-c_1x-c_2x^2-\cdots-c_kx^k
}
\]

Đây là hàm hữu tỉ: tỷ số của hai đa thức. Đặc điểm này giải thích vì sao truy hồi tuyến tính với hệ số hằng có hàm sinh thường hữu tỉ.

### 3.2. Truy hồi bậc hai

Với:

\[
a_n=pa_{n-1}+qa_{n-2}+f_n
\qquad(n\ge2)
\]

ta có:

\[
A(x)-a_0-a_1x
=px(A(x)-a_0)+qx^2A(x)+F_2(x)
\]

Suy ra:

\[
\boxed{
A(x)=
\frac{a_0+(a_1-pa_0)x+F_2(x)}
{1-px-qx^2}
}
\]

Công thức này là dạng thuận tiện để giải nhiều truy hồi bậc hai. Cần giữ đúng điều kiện đầu và cận bắt đầu \(n=2\); bỏ sót chúng sẽ làm sai tử số.

## 4. Ví dụ 1: giải dãy Fibonacci bằng hàm sinh

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2)
\]

Đặt hàm sinh:

\[
F(x)=\sum_{n\ge0}F_nx^n
\]

Nhân truy hồi với \(x^n\), cộng từ \(n=2\) trở đi:

\[
\sum_{n\ge2}F_nx^n
=
\sum_{n\ge2}F_{n-1}x^n
+
\sum_{n\ge2}F_{n-2}x^n
\]

Xử lý từng tổng:

\[
\sum_{n\ge2}F_nx^n=F(x)-F_0-F_1x=F(x)-x
\]

\[
\sum_{n\ge2}F_{n-1}x^n=xF(x)
\]

và:

\[
\sum_{n\ge2}F_{n-2}x^n=x^2F(x)
\]

Do đó:

\[
F(x)-x=xF(x)+x^2F(x)
\]

Chuyển vế:

\[
F(x)(1-x-x^2)=x
\]

Suy ra hàm sinh:

\[
\boxed{
F(x)=\frac{x}{1-x-x^2}
}
\]

Ta đã biến một quan hệ truy hồi thành một phân thức hữu tỉ.

### 4.1. Trích hệ số để lấy công thức tường minh

Phân tích mẫu số:

\[
1-x-x^2=(1-\varphi x)(1-\psi x)
\]

với:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}
\]

Vì \(\varphi-\psi=\sqrt5\), ta phân tích phân thức:

\[
F(x)=\frac1{\sqrt5}
\left(
\frac1{1-\varphi x}
-\frac1{1-\psi x}
\right)
\]

Dùng khai triển hình học:

\[
\frac1{1-rx}=\sum_{n\ge0}r^nx^n
\]

ta thu được:

\[
F(x)=
\sum_{n\ge0}
\frac{\varphi^n-\psi^n}{\sqrt5}x^n
\]

So sánh hệ số của \(x^n\):

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

Đây là công thức Binet. Như vậy, hàm sinh không chỉ cho một biểu thức hữu tỉ mà còn giúp khôi phục công thức tường minh của dãy.

### 4.2. Suy ra tốc độ tăng trưởng

Ta có \(|\psi|<1\), trong khi \(\varphi>1\). Vì thế \(\psi^n\) tiến về 0 và thành phần \(\varphi^n\) chi phối:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

Do đó:

\[
F_n=\Theta(\varphi^n)
\]

Nghiệm mẫu số \(1-x-x^2\) có liên hệ trực tiếp với nghiệm đặc trưng của truy hồi. Các nghiệm đặc trưng là \(\varphi,\psi\), còn các nghiệm của mẫu số theo biến \(x\) là \(1/\varphi,1/\psi\).

## 5. Ví dụ 2: truy hồi không thuần nhất

Xét dãy:

\[
a_0=0,\qquad a_n=2a_{n-1}+1
\qquad(n\ge1)
\]

Đặt:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Nhân truy hồi với \(x^n\) và cộng từ \(n=1\):

\[
\sum_{n\ge1}a_nx^n
=
2\sum_{n\ge1}a_{n-1}x^n
+\sum_{n\ge1}x^n
\]

Ta có:

\[
\sum_{n\ge1}a_nx^n=A(x)-a_0=A(x)
\]

\[
\sum_{n\ge1}a_{n-1}x^n=xA(x)
\]

và:

\[
\sum_{n\ge1}x^n=\frac{x}{1-x}
\]

Vì vậy:

\[
A(x)=2xA(x)+\frac{x}{1-x}
\]

Giải theo \(A(x)\):

\[
A(x)(1-2x)=\frac{x}{1-x}
\]

\[
\boxed{
A(x)=\frac{x}{(1-x)(1-2x)}
}
\]

Phân tích thành phân thức riêng:

\[
A(x)=\frac1{1-2x}-\frac1{1-x}
\]

Khai triển hai chuỗi hình học:

\[
A(x)=\sum_{n\ge0}2^nx^n-\sum_{n\ge0}x^n
\]

So sánh hệ số:

\[
\boxed{a_n=2^n-1}
\]

Ta có thể kiểm tra \(a_0=0\), \(a_1=1\), \(a_2=3\), \(a_3=7\), đúng với truy hồi. Ví dụ này minh họa cách hàm sinh xử lý phần không thuần nhất \(+1\) bằng cách đưa tổng của nó vào phương trình.

## 6. Ví dụ 3: đếm chuỗi nhị phân không có hai bit 1 liên tiếp

Gọi \(b_n\) là số chuỗi nhị phân độ dài \(n\) không chứa hai bit 1 liên tiếp.

Ta có:

\[
b_0=1,\qquad b_1=2
\]

Với \(n\ge2\), chia các chuỗi hợp lệ thành hai nhóm:

- Chuỗi kết thúc bằng 0: bỏ bit cuối, phần còn lại là chuỗi hợp lệ độ dài \(n-1\). Có \(b_{n-1}\) chuỗi.
- Chuỗi kết thúc bằng 1: bit đứng trước nó phải là 0. Bỏ hai bit cuối 01, phần còn lại là chuỗi hợp lệ độ dài \(n-2\). Có \(b_{n-2}\) chuỗi.

Vì hai nhóm rời nhau và bao phủ mọi chuỗi hợp lệ:

\[
b_n=b_{n-1}+b_{n-2}
\]

Đây là truy hồi Fibonacci với điều kiện đầu khác. Đặt:

\[
B(x)=\sum_{n\ge0}b_nx^n
\]

Nhân truy hồi với \(x^n\), cộng từ \(n=2\):

\[
B(x)-1-2x=x(B(x)-1)+x^2B(x)
\]

Sắp xếp:

\[
B(x)(1-x-x^2)=1+x
\]

Vậy:

\[
\boxed{
B(x)=\frac{1+x}{1-x-x^2}
}
\]

Do \(b_0=1,b_1=2\) và cùng truy hồi Fibonacci, ta có:

\[
b_n=F_{n+2}
\]

Ví dụ:

| Độ dài \(n\) | Số chuỗi hợp lệ \(b_n\) |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 3 | 5 |
| 4 | 8 |
| 5 | 13 |

Bài toán đếm cho thấy hàm sinh kết nối một cấu trúc tổ hợp với truy hồi số học. Việc chia trường hợp theo bit cuối tạo truy hồi; hàm sinh giải truy hồi và cho biểu thức hữu tỉ.

## 7. Phân thức riêng và trích hệ số

Sau khi tìm được \(A(x)\), mục tiêu là xác định hệ số \([x^n]A(x)\). Nếu \(A(x)\) là phân thức hữu tỉ, ta thường phân tích mẫu thành các nhân tử tuyến tính hoặc bậc hai rồi dùng phân thức riêng.

### 7.1. Nhân tử tuyến tính phân biệt

Nếu:

\[
A(x)=\frac{P(x)}
{(1-r_1x)(1-r_2x)}
\]

và hai nhân tử phân biệt, ta có thể viết:

\[
A(x)=\frac{C_1}{1-r_1x}
+\frac{C_2}{1-r_2x}
\]

Vì:

\[
\frac1{1-r_ix}=\sum_{n\ge0}r_i^nx^n
\]

nên:

\[
\boxed{a_n=C_1r_1^n+C_2r_2^n}
\]

Đây chính là dạng nghiệm thu được từ phương trình đặc trưng.

Với \(k\) nhân tử tuyến tính phân biệt, công thức tương tự là:

\[
A(x)=\sum_{i=1}^{k}\frac{C_i}{1-r_ix}
\]

và:

\[
a_n=\sum_{i=1}^{k}C_ir_i^n
\]

nếu phân thức là đúng dạng và tử số có bậc thích hợp. Nếu tử có bậc lớn hơn hoặc bằng mẫu, cần chia đa thức trước rồi phân tích phần phân thức thực sự.

### 7.2. Nhân tử lặp

Nếu mẫu chứa \((1-rx)^m\), phân thức riêng có các thành phần:

\[
\frac{C_1}{1-rx}
+\frac{C_2}{(1-rx)^2}
+\cdots+
\frac{C_m}{(1-rx)^m}
\]

Ta dùng khai triển nhị thức:

\[
\frac1{(1-rx)^m}
=
\sum_{n\ge0}
\binom{n+m-1}{m-1}r^nx^n
\]

Vì vậy hệ số có dạng tổ hợp của các biểu thức:

\[
\binom{n+m-1}{m-1}r^n
\]

Mà hệ số nhị thức theo \(n\) là đa thức bậc \(m-1\), nên nghiệm tương ứng có dạng:

\[
P_{m-1}(n)r^n
\]

trong đó \(P_{m-1}\) là đa thức bậc không quá \(m-1\). Điều này tương ứng với nghiệm lặp trong phương pháp phương trình đặc trưng.

### 7.3. Mẫu có nhân tử bậc hai không phân tích trên số thực

Nếu mẫu có cặp nghiệm phức liên hợp, ta có thể phân tích trên số phức hoặc giữ nhân tử bậc hai thực. Khi phân tích trên số phức, các thành phần liên hợp kết hợp thành dãy thực có dạng:

\[
\rho^n\left(C\cos(n\theta)+D\sin(n\theta)\right)
\]

Vì vậy hàm sinh hữu tỉ vẫn cho công thức tường minh, kể cả khi nghiệm đặc trưng không thực.

## 8. Hàm sinh và phương trình đặc trưng có liên hệ thế nào?

Với truy hồi thuần nhất:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}
\]

mẫu số của hàm sinh thường là:

\[
Q(x)=1-c_1x-c_2x^2-\cdots-c_kx^k
\]

Phương trình đặc trưng của truy hồi là:

\[
p(r)=r^k-c_1r^{k-1}-\cdots-c_k=0
\]

Hai biểu thức liên hệ bởi:

\[
\boxed{Q(x)=x^kp(1/x)}
\]

nếu \(x\ne0\), và đẳng thức này cũng đúng như một đồng nhất thức đa thức sau khi khai triển.

Do đó, nếu \(r\) là nghiệm đặc trưng khác 0, thì \(x=1/r\) là nghiệm của mẫu số \(Q(x)\). Nghiệm đặc trưng lớn về mô-đun tương ứng với cực gần gốc hơn trong mặt phẳng phức, và thường quyết định tốc độ tăng trưởng của hệ số.

Ví dụ Fibonacci có:

\[
p(r)=r^2-r-1
\]

và:

\[
Q(x)=1-x-x^2
\]

Nghiệm của \(p\) là \(\varphi,\psi\), trong khi nghiệm của \(Q\) là \(1/\varphi,1/\psi\).

Mối liên hệ này cho thấy hai cách giải truy hồi — phương trình đặc trưng và hàm sinh — là hai góc nhìn tương thích. Phương trình đặc trưng tập trung vào các lũy thừa \(r^n\); hàm sinh tập trung vào phân thức có mẫu chứa \(1-rx\).

## 9. Ví dụ 4: số Catalan và truy hồi phi tuyến

Không phải mọi truy hồi đều tuyến tính. Hàm sinh còn đặc biệt hữu ích với các truy hồi chứa tổng tích, vì phép nhân hai hàm sinh tạo ra tích chập.

Dãy Catalan được định nghĩa:

\[
C_0=1
\]

và với \(n\ge1\):

\[
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}
\]

Đặt:

\[
C(x)=\sum_{n\ge0}C_nx^n
\]

Ta nhân truy hồi với \(x^n\) rồi cộng từ \(n=1\):

\[
\sum_{n\ge1}C_nx^n
=
\sum_{n\ge1}\sum_{i=0}^{n-1}
C_iC_{n-1-i}x^n
\]

Vế trái là:

\[
C(x)-C_0=C(x)-1
\]

Vế phải là \(xC(x)^2\), bởi hệ số của \(x^{n-1}\) trong \(C(x)^2\) chính là:

\[
\sum_{i=0}^{n-1}C_iC_{n-1-i}
\]

Do đó:

\[
C(x)-1=xC(x)^2
\]

hay:

\[
\boxed{C(x)=1+xC(x)^2}
\]

Đây là phương trình đại số bậc hai theo \(C(x)\).

### 9.1. Giải phương trình hàm sinh

Chuyển vế:

\[
xC(x)^2-C(x)+1=0
\]

Dùng công thức nghiệm bậc hai:

\[
C(x)=\frac{1\pm\sqrt{1-4x}}{2x}
\]

Ta chọn dấu trừ vì hàm sinh cần có hệ số hằng \(C_0=1\) và không có cực tại \(x=0\):

\[
\boxed{
C(x)=\frac{1-\sqrt{1-4x}}{2x}
}
\]

Dùng khai triển nhị thức tổng quát của căn bậc hai, ta thu được:

\[
\boxed{
C_n=\frac1{n+1}\binom{2n}{n}
}
\]

Các số Catalan đầu tiên là:

\[
1,\ 1,\ 2,\ 5,\ 14,\ 42,\ 132,\ldots
\]

### 9.2. Catalan đếm những cấu trúc nào?

Số Catalan xuất hiện trong nhiều bài toán tổ hợp có cấu trúc đệ quy giống nhau, chẳng hạn:

- Số cách đặt ngoặc đúng cho tích của \(n+1\) thừa số.
- Số cây nhị phân đầy đủ có \(n\) nút trong phù hợp với quy ước đếm.
- Số đường đi Dyck có \(n\) bước lên và \(n\) bước xuống, không đi xuống dưới mức 0.
- Số cách chia đa giác lồi có \(n+2\) đỉnh thành các tam giác bằng đường chéo không cắt nhau.

Điểm chung là một cấu trúc có thể được tách thành hai phần con với kích thước cộng lại theo một quy tắc. Tích chập trong truy hồi chính là phép nhân hai hàm sinh.

### 9.3. Tốc độ tăng trưởng của số Catalan

Từ công thức tường minh và xấp xỉ Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

ta suy ra:

\[
\binom{2n}{n}\sim\frac{4^n}{\sqrt{\pi n}}
\]

Do đó:

\[
\boxed{
C_n\sim\frac{4^n}{\sqrt{\pi}\,n^{3/2}}
}
\]

Kết quả cho biết số Catalan tăng theo hàm mũ cơ số 4, kèm thừa số đa thức \(n^{-3/2}\). Hàm sinh cũng cho thấy điều này qua điểm kỳ dị gần gốc nhất tại \(x=1/4\).

## 10. Hàm sinh hữu tỉ và tốc độ tăng trưởng

Với truy hồi tuyến tính thuần nhất hệ số hằng, hàm sinh thường là hàm hữu tỉ. Các nhân tử của mẫu số quyết định dạng của hệ số.

Giả sử mẫu số phân tích được:

\[
Q(x)=\prod_{i=1}^{s}(1-r_ix)^{m_i}
\]

trong đó các \(r_i\) khác nhau và \(m_i\) là bội. Sau khi phân tích phân thức riêng, dãy có dạng tổng hữu hạn:

\[
a_n=\sum_{i=1}^{s}P_i(n)r_i^n
\]

với \(P_i(n)\) là đa thức bậc không quá \(m_i-1\).

Nếu chỉ có một nghiệm đặc trưng trội \(r\) với mô-đun lớn nhất và hệ số tương ứng khác 0, thành phần \(P(n)r^n\) thường quyết định cấp tăng trưởng. Nếu nhiều nghiệm có cùng mô-đun lớn nhất, các thành phần có thể dao động hoặc triệt tiêu, nên cần phân tích kỹ hơn.

### 10.1. Từ bán kính hội tụ đến tăng trưởng hệ số

Nếu xem hàm sinh như chuỗi giải tích, bán kính hội tụ \(R\) liên hệ với tốc độ tăng trưởng hệ số qua công thức Cauchy–Hadamard:

\[
\frac1R=\limsup_{n\to\infty}|a_n|^{1/n}
\]

Đối với hàm hữu tỉ, bán kính hội tụ bằng khoảng cách từ gốc tọa độ đến cực gần nhất, nếu cực đó không bị triệt tiêu bởi tử số.

Ví dụ Fibonacci có cực gần gốc nhất tại \(x=1/\varphi\), nên:

\[
\limsup_{n\to\infty}|F_n|^{1/n}=\varphi
\]

Điều này phù hợp với \(F_n=\Theta(\varphi^n)\).

Với số Catalan, điểm kỳ dị gần nhất là \(x=1/4\), nên tốc độ mũ cơ sở là 4. Phần căn bậc hai tại điểm kỳ dị tạo thêm thừa số đa thức \(n^{-3/2}\).

Cần phân biệt hai mức kết luận: bán kính hội tụ thường xác định tốc độ mũ qua \(\limsup\), còn để có xấp xỉ đầy đủ như \(a_n\sim c\,r^n n^\alpha\), ta cần phân tích loại điểm kỳ dị và hệ số cục bộ.

## 11. Hàm sinh thường và hàm sinh mũ

Hàm sinh thường dùng hệ số \(a_n\) trực tiếp:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Hàm sinh mũ (exponential generating function, EGF) được định nghĩa:

\[
\boxed{
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}
}
\]

Hàm sinh thường thường phù hợp với các cấu trúc không gắn nhãn hoặc các truy hồi theo phép ghép kích thước. Hàm sinh mũ thường phù hợp với cấu trúc có nhãn, nơi hoán vị nhãn đóng vai trò quan trọng.

Ví dụ, số hoán vị của \(n\) phần tử là \(a_n=n!\). Hàm sinh thường là:

\[
\sum_{n\ge0}n!x^n
\]

chuỗi này có bán kính hội tụ bằng 0. Trong khi đó hàm sinh mũ là:

\[
\sum_{n\ge0}n!\frac{x^n}{n!}
=\sum_{n\ge0}x^n
=\frac1{1-x}
\]

Sự khác biệt này cho thấy việc chọn loại hàm sinh ảnh hưởng đến phép biến đổi và khả năng phân tích. Bài học này tập trung vào hàm sinh thường để giải quan hệ truy hồi; không nên thay \(n!\) vào mẫu của hàm sinh thường nếu công thức truy hồi đang được xử lý theo OGF.

## 12. Quy trình giải truy hồi bằng hàm sinh

Khi gặp một quan hệ truy hồi, hãy làm theo các bước:

1. **Ghi rõ dãy và điều kiện đầu:** xác định \(a_0,a_1,\ldots\) và chỉ số bắt đầu của truy hồi.
2. **Định nghĩa hàm sinh:** đặt \(A(x)=\sum_{n\ge0}a_nx^n\).
3. **Nhân truy hồi với \(x^n\):** bảo đảm mỗi số hạng được nhân cùng lũy thừa tương ứng.
4. **Cộng theo đúng miền chỉ số:** nếu truy hồi bắt đầu từ \(n=k\), tách các số hạng đầu khỏi \(A(x)\).
5. **Dịch chỉ số:** chuyển \(\sum a_{n-j}x^n\) thành \(x^jA(x)\) rồi trừ những số hạng bị thiếu.
6. **Đưa về phương trình đại số:** gom các thành phần chứa \(A(x)\) về một phía.
7. **Giải hàm sinh:** dùng phân thức riêng, phương trình đại số hoặc công cụ khai triển phù hợp.
8. **Trích hệ số:** lấy \([x^n]A(x)\) để tìm công thức \(a_n\).
9. **Kiểm tra:** thay các giá trị đầu vào công thức và đối chiếu truy hồi.
10. **Phân tích tăng trưởng:** xét nghiệm của mẫu số, cực gần gốc hoặc phương pháp tiệm cận hệ số.

Một bảng kiểm nhanh:

| Câu hỏi | Mục đích |
|---|---|
| Truy hồi bắt đầu tại \(n\) nào? | Tránh bỏ sót điều kiện đầu |
| Đã dịch chỉ số đúng chưa? | Bảo toàn hệ số của từng lũy thừa |
| Phần không thuần nhất có được cộng vào? | Không làm mất thành phần nguồn |
| Hàm sinh đã được giải đúng chưa? | Có biểu thức \(A(x)\) chính xác |
| Đã trích hệ số chưa? | Thu được công thức của dãy |
| Đã kiểm tra vài số hạng đầu chưa? | Phát hiện lỗi đại số và chỉ số |

## 13. Những lỗi thường gặp

1. **Bỏ qua điều kiện đầu:** khi cộng từ \(n=k\), phải trừ đúng \(k\) số hạng đầu khỏi hàm sinh.
2. **Dịch chỉ số sai:** \(\sum_{n\ge k}a_{n-j}x^n\) bằng \(x^j\) nhân tổng bắt đầu từ chỉ số \(k-j\), không phải lúc nào cũng bằng \(x^jA(x)\) nguyên vẹn.
3. **Quên phần không thuần nhất:** nếu truy hồi có \(f_n\), cần thêm \(F_k(x)=\sum_{n\ge k}f_nx^n\).
4. **Nhầm hàm sinh với dãy:** \(A(x)\) là chuỗi chứa toàn bộ hệ số; muốn lấy \(a_n\), phải trích \([x^n]A(x)\).
5. **Dùng công thức cấp số nhân mà không xét hình thức:** \(\frac1{1-rx}\) được hiểu như chuỗi hình thức \(\sum r^nx^n\); nếu xét hội tụ giải tích thì cần thêm điều kiện \(|rx|<1\).
6. **Phân tích phân thức riêng thiếu nhân tử lặp:** nếu mẫu có \((1-rx)^m\), cần đưa vào đủ các lũy thừa từ 1 đến \(m\).
7. **Chọn sai nhánh khi giải phương trình đại số:** với hàm sinh, nhánh phải phù hợp điều kiện đầu và khai triển tại \(x=0\).
8. **Dùng OGF cho bài toán có nhãn mà không cân nhắc EGF:** hai loại hàm sinh mã hóa hệ số theo cách khác nhau.
9. **Suy ra tốc độ tăng trưởng chỉ từ một cực mà không kiểm tra tử số:** cực có thể bị triệt tiêu nếu tử và mẫu có nhân tử chung.
10. **Đồng nhất tốc độ mũ với công thức đầy đủ:** bán kính hội tụ cho thông tin về tốc độ mũ, nhưng không tự xác định thừa số đa thức hoặc hằng số tiệm cận.

## 14. Bài tập tự kiểm tra

**Bài 1.** Tìm hàm sinh thường của dãy \(a_n=3^n\).

**Đáp án:**

\[
A(x)=\sum_{n\ge0}3^nx^n=\frac1{1-3x}
\]

**Bài 2.** Giải truy hồi:

\[
a_0=1,\qquad a_n=a_{n-1}+2
\quad(n\ge1)
\]

**Gợi ý:** Nhân truy hồi với \(x^n\), cộng từ \(n=1\), dùng \(\sum_{n\ge1}x^n=x/(1-x)\).

**Đáp án:** Ta có:

\[
A(x)-1=xA(x)+\frac{2x}{1-x}
\]

nên:

\[
A(x)=\frac{1+x}{(1-x)^2}
\]

Vì \((1-x)^{-2}=\sum_{n\ge0}(n+1)x^n\), suy ra:

\[
a_n=2n+1
\]

**Bài 3.** Một chuỗi nhị phân độ dài \(n\) không có hai bit 1 liên tiếp. Viết truy hồi và điều kiện đầu.

**Đáp án:** \(b_0=1,b_1=2\), và \(b_n=b_{n-1}+b_{n-2}\) với \(n\ge2\). Hàm sinh là:

\[
B(x)=\frac{1+x}{1-x-x^2}
\]

**Bài 4.** Vì sao tích hai hàm sinh tạo ra tổng tích chập?

**Đáp án:** Khi nhân hai chuỗi, hệ số của \(x^n\) nhận được từ mọi cặp số mũ \(i,j\) thỏa \(i+j=n\), nên bằng \(\sum_{i=0}^{n}a_i b_{n-i}\).

**Bài 5.** Hàm sinh của dãy Catalan thỏa phương trình nào?

**Đáp án:**

\[
C(x)=1+xC(x)^2
\]

và nghiệm có hệ số hằng bằng 1 là:

\[
C(x)=\frac{1-\sqrt{1-4x}}{2x}
\]

## Kết luận

Hàm sinh thường biến dãy \(a_0,a_1,\ldots\) thành chuỗi:

\[
A(x)=\sum_{n\ge0}a_nx^n
\]

Nhờ phép nhân với \(x^k\), trừ các số hạng đầu và dùng tích chập, ta có thể chuyển quan hệ truy hồi thành phương trình đại số theo \(A(x)\). Với truy hồi tuyến tính hệ số hằng, hàm sinh thường thường là hàm hữu tỉ; phân tích phân thức riêng rồi trích hệ số sẽ cho công thức tường minh. Với truy hồi chứa tổng tích như dãy Catalan, phép nhân hàm sinh tạo phương trình đại số phi tuyến.

Phương pháp này liên kết truy hồi, phương trình đặc trưng, đếm cấu trúc và tốc độ tăng trưởng. Khi thực hiện, điều quan trọng là giữ chính xác điều kiện đầu, cận tổng và phần không thuần nhất; sau khi tìm hàm sinh, phải trích hệ số và kiểm tra lại công thức với truy hồi ban đầu.
