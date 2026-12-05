# Phương trình đặc trưng và nghiệm phân biệt

Nhiều bài toán đệ quy trong khoa học máy tính dẫn đến một dãy số được xác định từ các giá trị trước đó. Ví dụ, số cách tạo một cấu trúc ở kích thước \(n\) có thể phụ thuộc vào số cách tạo cấu trúc ở các kích thước nhỏ hơn. Một **hệ thức truy hồi** mô tả sự phụ thuộc đó. Để tìm công thức tường minh và phân tích tốc độ tăng trưởng, ta thường chuyển hệ thức truy hồi tuyến tính thuần nhất có hệ số hằng thành một phương trình đại số gọi là **phương trình đặc trưng**.

Khi phương trình đặc trưng có các nghiệm phân biệt, nghiệm của hệ thức truy hồi là tổ hợp tuyến tính của các lũy thừa những nghiệm đó. Với truy hồi bậc hai có hai nghiệm phân biệt \(r_1,r_2\), dạng tổng quát là:

\[
a_n=A r_1^n+B r_2^n
\]

Các hằng số \(A,B\) được xác định từ điều kiện đầu. Nếu có nghiệm lặp, công thức phải được bổ sung nhân tử theo \(n\); vì vậy cần kiểm tra bội của từng nghiệm trước khi viết nghiệm tổng quát.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, trong chương Đệ quy và truy hồi. Ta sẽ xây dựng phương trình đặc trưng, chứng minh công thức nghiệm khi các nghiệm phân biệt, giải hệ để tìm hằng số, xử lý nghiệm phức và dùng nghiệm trội để hiểu tốc độ tăng trưởng của dãy.

## 1. Hệ thức truy hồi tuyến tính thuần nhất

Một hệ thức truy hồi tuyến tính bậc \(k\) với hệ số hằng có dạng:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}
\qquad(n\ge k)
\]

Trong đó:

- \(a_n\) là số hạng cần xác định.
- \(c_1,\ldots,c_k\) là các hệ số cố định.
- \(a_0,a_1,\ldots,a_{k-1}\) là \(k\) điều kiện đầu.

Hệ thức được gọi là **tuyến tính** vì các số hạng trước chỉ xuất hiện ở bậc nhất và không nhân với nhau. Nó là **thuần nhất** vì không có thành phần cộng thêm chỉ phụ thuộc vào \(n\), chẳng hạn \(+3^n\) hoặc \(+n\).

Ví dụ:

\[
a_n=5a_{n-1}-6a_{n-2}
\]

là truy hồi tuyến tính thuần nhất bậc hai với hệ số hằng.

Trong khi đó:

\[
a_n=5a_{n-1}-6a_{n-2}+n
\]

là truy hồi tuyến tính không thuần nhất, còn:

\[
a_n=a_{n-1}^2+1
\]

không phải truy hồi tuyến tính.

Ta giả sử hệ số cuối \(c_k\ne0\), để bậc truy hồi thực sự là \(k\). Nếu \(c_k=0\), có thể rút gọn về truy hồi có bậc thấp hơn. Các hệ số và dãy có thể là số thực hoặc số phức; phương trình đặc trưng được xét trên trường số phức để luôn có đủ nghiệm tính cả bội.

## 2. Ý tưởng thử nghiệm dạng lũy thừa

Để giải truy hồi tuyến tính thuần nhất, ta thử tìm một nghiệm có dạng:

\[
a_n=r^n
\]

với \(r\) là một hằng số cần xác định.

Thay vào truy hồi bậc \(k\):

\[
r^n=c_1r^{n-1}+c_2r^{n-2}
+\cdots+c_kr^{n-k}
\]

Vì \(c_k\ne0\) nên nghiệm \(r=0\) không xảy ra. Ta chia hai vế cho \(r^{n-k}\):

\[
r^k=c_1r^{k-1}+c_2r^{k-2}
+\cdots+c_{k-1}r+c_k
\]

Chuyển tất cả về một vế:

\[
\boxed{
p(r)=r^k-c_1r^{k-1}-c_2r^{k-2}
-\cdots-c_{k-1}r-c_k=0
}
\]

Đây là **phương trình đặc trưng** của hệ thức truy hồi. Đa thức \(p(r)\) được gọi là đa thức đặc trưng.

Mỗi nghiệm \(r\) của phương trình đặc trưng tạo ra một dãy \(r^n\) thỏa mãn truy hồi. Nếu tìm được \(k\) nghiệm phân biệt, ta có \(k\) dãy nghiệm độc lập và có thể kết hợp chúng để biểu diễn mọi nghiệm của truy hồi bậc \(k\).

## 3. Phương trình đặc trưng của truy hồi bậc hai

Xét hệ thức:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}
\]

với \(\beta\ne0\). Thử \(a_n=r^n\):

\[
r^n=\alpha r^{n-1}+\beta r^{n-2}
\]

Chia cho \(r^{n-2}\):

\[
r^2-\alpha r-\beta=0
\]

Đây là phương trình đặc trưng bậc hai.

Nghiệm của nó là:

\[
r_{1,2}=
\frac{\alpha\pm\sqrt{\alpha^2+4\beta}}{2}
\]

Có ba khả năng:

1. Hai nghiệm thực phân biệt nếu \(\alpha^2+4\beta>0\).
2. Một nghiệm thực kép nếu \(\alpha^2+4\beta=0\).
3. Hai nghiệm phức liên hợp nếu \(\alpha^2+4\beta<0\).

Bài học tập trung vào trường hợp hai nghiệm phân biệt. Trường hợp nghiệm kép được nhắc đến để phân biệt dạng công thức.

## 4. Công thức nghiệm khi các nghiệm phân biệt

Giả sử phương trình đặc trưng bậc \(k\) có \(k\) nghiệm phân biệt:

\[
r_1,r_2,\ldots,r_k
\]

Khi đó nghiệm tổng quát của truy hồi là:

\[
\boxed{
a_n=A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n
}
\]

Trong đó \(A_1,\ldots,A_k\) là các hằng số được xác định từ điều kiện đầu.

### 4.1. Vì sao mỗi lũy thừa là một nghiệm?

Với mỗi nghiệm đặc trưng \(r_i\), ta có:

\[
r_i^k-c_1r_i^{k-1}-\cdots-c_k=0
\]

Nhân hai vế với \(r_i^{n-k}\):

\[
r_i^n=c_1r_i^{n-1}+\cdots+c_kr_i^{n-k}
\]

Vậy dãy \(r_i^n\) thỏa mãn truy hồi.

Do truy hồi là tuyến tính thuần nhất, mọi tổ hợp tuyến tính của các nghiệm cũng là nghiệm. Vì vậy:

\[
a_n=\sum_{i=1}^{k}A_ir_i^n
\]

thỏa mãn hệ thức với mọi lựa chọn hằng số \(A_i\).

### 4.2. Vì sao công thức bao phủ mọi nghiệm?

Một truy hồi bậc \(k\) được xác định duy nhất bởi \(k\) giá trị đầu \(a_0,\ldots,a_{k-1}\). Để xác định các hằng số, ta giải hệ:

\[
\begin{aligned}
a_0&=A_1+A_2+\cdots+A_k\\
a_1&=A_1r_1+A_2r_2+\cdots+A_kr_k\\
&\ \vdots\\
a_{k-1}&=A_1r_1^{k-1}+\cdots+A_kr_k^{k-1}
\end{aligned}
\]

Ma trận hệ số của hệ này là ma trận Vandermonde:

\[
V=
\begin{bmatrix}
1&1&\cdots&1\\
r_1&r_2&\cdots&r_k\\
r_1^2&r_2^2&\cdots&r_k^2\\
\vdots&\vdots&\ddots&\vdots\\
r_1^{k-1}&r_2^{k-1}&\cdots&r_k^{k-1}
\end{bmatrix}
\]

Định thức của nó là:

\[
\det(V)=\prod_{1\le i<j\le k}(r_j-r_i)
\]

Vì các nghiệm phân biệt, mọi thừa số \(r_j-r_i\) đều khác 0. Do đó \(\det(V)\ne0\), hệ có nghiệm duy nhất \(A_1,\ldots,A_k\) cho mọi bộ điều kiện đầu.

Vì công thức đã tạo ra một nghiệm thỏa mãn đúng các điều kiện đầu, và truy hồi xác định duy nhất dãy từ các điều kiện đó, công thức chính là nghiệm tổng quát.

## 5. Công thức cụ thể cho hai nghiệm phân biệt

Với truy hồi bậc hai:

\[
a_n=\alpha a_{n-1}+\beta a_{n-2}
\]

nếu phương trình đặc trưng có hai nghiệm phân biệt \(r_1,r_2\), ta viết:

\[
\boxed{a_n=Ar_1^n+Br_2^n}
\]

Dùng hai điều kiện đầu \(a_0,a_1\):

\[
a_0=A+B
\]

\[
a_1=Ar_1+Br_2
\]

Giải hệ hai phương trình:

\[
\boxed{
A=\frac{a_1-a_0r_2}{r_1-r_2}
}
\]

\[
\boxed{
B=\frac{a_0r_1-a_1}{r_1-r_2}
}
\]

Mẫu số khác 0 chính là điều kiện hai nghiệm phân biệt.

Sau khi xác định \(A,B\), thay vào công thức để có biểu thức tường minh cho mọi \(a_n\), không cần tính lần lượt các số hạng trước đó.

## 6. Ví dụ 1: truy hồi có hai nghiệm nguyên phân biệt

Giải truy hồi:

\[
a_n=5a_{n-1}-6a_{n-2}
\]

với:

\[
a_0=1,\qquad a_1=4
\]

**Bước 1: Lập phương trình đặc trưng.**

Thử \(a_n=r^n\), ta được:

\[
r^2-5r+6=0
\]

Phân tích thành nhân tử:

\[
(r-2)(r-3)=0
\]

Hai nghiệm là:

\[
r_1=2,\qquad r_2=3
\]

Chúng phân biệt.

**Bước 2: Viết nghiệm tổng quát.**

\[
a_n=A2^n+B3^n
\]

**Bước 3: Dùng điều kiện đầu.**

Với \(n=0\):

\[
A+B=1
\]

Với \(n=1\):

\[
2A+3B=4
\]

Lấy phương trình thứ hai trừ hai lần phương trình thứ nhất:

\[
B=2
\]

Suy ra \(A=-1\).

**Kết quả:**

\[
\boxed{a_n=-2^n+2\cdot3^n}
\]

**Kiểm tra:**

- \(n=0\): \(-1+2=1=a_0\).
- \(n=1\): \(-2+6=4=a_1\).
- \(n=2\): \(-4+18=14\), và truy hồi cho \(5\cdot4-6\cdot1=14\).

Công thức tường minh khớp với điều kiện đầu và các bước truy hồi.

## 7. Ví dụ 2: dãy Fibonacci

Dãy Fibonacci được định nghĩa:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2}\qquad(n\ge2)
\]

**Bước 1: Phương trình đặc trưng.**

Thử \(F_n=r^n\):

\[
r^2-r-1=0
\]

Giải phương trình:

\[
r=\frac{1\pm\sqrt5}{2}
\]

Đặt:

\[
\varphi=\frac{1+\sqrt5}{2},
\qquad
\psi=\frac{1-\sqrt5}{2}
\]

Hai nghiệm phân biệt.

**Bước 2: Viết nghiệm tổng quát.**

\[
F_n=A\varphi^n+B\psi^n
\]

**Bước 3: Dùng điều kiện đầu.**

Với \(n=0\):

\[
A+B=0
\]

Với \(n=1\):

\[
A\varphi+B\psi=1
\]

Từ \(B=-A\):

\[
A(\varphi-\psi)=1
\]

Mà \(\varphi-\psi=\sqrt5\), nên:

\[
A=\frac1{\sqrt5},\qquad B=-\frac1{\sqrt5}
\]

Do đó:

\[
\boxed{
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}
}
\]

Đây là công thức Binet. Nó cho phép tính trực tiếp số Fibonacci thứ \(n\) trong mô hình toán học chính xác, dù trong triển khai máy tính cần chú ý sai số số thực và độ lớn của số nguyên.

### 7.1. Tốc độ tăng trưởng của Fibonacci

Ta có:

\[
|\psi|=\left|\frac{1-\sqrt5}{2}\right|<1
\]

nên \(\psi^n\to0\). Thành phần \(\varphi^n\) chi phối công thức:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}
\]

Ký hiệu \(\sim\) nghĩa là tỷ lệ hai vế tiến đến 1. Vì vậy:

\[
F_n=\Theta(\varphi^n)
\]

Dãy Fibonacci tăng theo hàm mũ với cơ số \(\varphi\), dù bản thân truy hồi chỉ cộng hai số hạng trước.

## 8. Ví dụ 3: truy hồi bậc ba có ba nghiệm phân biệt

Xét:

\[
a_n=6a_{n-1}-11a_{n-2}+6a_{n-3}
\]

với điều kiện đầu:

\[
a_0=6,\qquad a_1=14,\qquad a_2=36
\]

**Bước 1: Lập phương trình đặc trưng.**

\[
r^3-6r^2+11r-6=0
\]

Phân tích:

\[
(r-1)(r-2)(r-3)=0
\]

Ba nghiệm phân biệt là \(1,2,3\).

**Bước 2: Viết nghiệm tổng quát.**

\[
a_n=A+B2^n+C3^n
\]

**Bước 3: Dùng ba điều kiện đầu.**

\[
\begin{cases}
A+B+C=6\\
A+2B+3C=14\\
A+4B+9C=36
\end{cases}
\]

Lấy phương trình thứ hai trừ phương trình thứ nhất:

\[
B+2C=8
\]

Lấy phương trình thứ ba trừ phương trình thứ hai:

\[
2B+6C=22
\]

Hay:

\[
B+3C=11
\]

Trừ hai phương trình mới:

\[
C=3,\qquad B=2
\]

Suy ra:

\[
A=1
\]

**Kết quả:**

\[
\boxed{a_n=1+2^n+3\cdot3^n}
\]

Có thể viết \(a_n=1+2^n+3^{n+1}\). Kiểm tra \(n=0,1,2\) lần lượt thu được 6, 14, 36 như điều kiện đầu.

Ví dụ này cho thấy phương pháp mở rộng trực tiếp: truy hồi bậc \(k\) có \(k\) nghiệm phân biệt cần \(k\) điều kiện đầu để tìm \(k\) hằng số.

## 9. Nghiệm phức phân biệt và dãy thực

Một đa thức đặc trưng có hệ số thực có thể có nghiệm phức. Nếu \(r=a+bi\) là nghiệm không thực, nghiệm liên hợp \(\overline r=a-bi\) cũng là nghiệm.

Với hai nghiệm liên hợp:

\[
r=\rho e^{i\theta},\qquad
\overline r=\rho e^{-i\theta}
\]

hai thành phần tương ứng có dạng:

\[
Ar^n+\overline A\,\overline r^{\,n}
\]

Nếu điều kiện đầu và hệ số truy hồi đều thực, các hằng số đi kèm là liên hợp. Viết \(A=Re^{i\phi}\), ta được:

\[
Ar^n+\overline A\,\overline r^{\,n}
=2R\rho^n\cos(n\theta+\phi)
\]

Đây là một biểu thức thực. Vì vậy nghiệm phức không có nghĩa dãy ban đầu phải nhận giá trị phức; các cặp nghiệm liên hợp kết hợp thành thành phần dao động thực.

### 9.1. Ví dụ về nghiệm phức

Xét truy hồi:

\[
a_n=2a_{n-1}-2a_{n-2}
\]

Phương trình đặc trưng:

\[
r^2-2r+2=0
\]

có hai nghiệm:

\[
r_1=1+i,\qquad r_2=1-i
\]

Viết theo dạng cực:

\[
1\pm i=\sqrt2\,e^{\pm i\pi/4}
\]

Nghiệm thực tổng quát có dạng:

\[
a_n=(\sqrt2)^n
\left(C\cos\frac{n\pi}{4}
+D\sin\frac{n\pi}{4}\right)
\]

với \(C,D\) là hằng số thực được xác định từ hai điều kiện đầu.

Biên độ tăng theo \((\sqrt2)^n\), còn hệ số lượng giác tạo dao động theo \(n\). Ví dụ này minh họa rằng nghiệm đặc trưng phức mã hóa cả tăng trưởng và dao động của dãy.

## 10. Nghiệm phân biệt và nghiệm lặp

Cần phân biệt hai trường hợp vì dạng nghiệm tổng quát khác nhau.

### 10.1. Tất cả nghiệm đều phân biệt

Nếu phương trình đặc trưng bậc \(k\) có \(k\) nghiệm phân biệt \(r_1,\ldots,r_k\), thì:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

Mỗi nghiệm đóng góp một thành phần lũy thừa riêng.

### 10.2. Có nghiệm bội

Nếu một nghiệm \(r\) có bội \(m\), các thành phần tương ứng có dạng:

\[
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n
\]

Vì vậy nếu \(r\) là nghiệm kép của truy hồi bậc hai, nghiệm tổng quát là:

\[
a_n=(A+Bn)r^n
\]

Nếu có hai nghiệm phân biệt \(r_1,r_2\) và \(r_1\) có bội hai trong truy hồi bậc ba, dạng nghiệm là:

\[
a_n=(A+Bn)r_1^n+Cr_2^n
\]

Không được dùng công thức chỉ gồm \(A_ir_i^n\) khi một nghiệm bị lặp; khi đó các thành phần độc lập bổ sung chứa lũy thừa của \(n\).

### 10.3. Ví dụ ngắn về nghiệm kép

Xét:

\[
a_n=4a_{n-1}-4a_{n-2}
\]

Phương trình đặc trưng:

\[
r^2-4r+4=(r-2)^2=0
\]

Nghiệm \(r=2\) có bội hai, nên nghiệm tổng quát là:

\[
a_n=(A+Bn)2^n
\]

Dạng này khác với \(A2^n+B2^n\), vì biểu thức thứ hai chỉ có một bậc tự do sau khi gộp hai hệ số.

## 11. Nghiệm trội và tốc độ tăng trưởng

Sau khi tìm được nghiệm tổng quát, ta có thể dùng độ lớn của các nghiệm đặc trưng để phân tích tốc độ tăng trưởng.

Giả sử:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

và tồn tại một nghiệm \(r_j\) có mô-đun lớn nhất, duy nhất:

\[
|r_j|>|r_i|\qquad(i\ne j)
\]

Nếu \(A_j\ne0\), ta có thể đặt \(r_j^n\) ra ngoài:

\[
a_n=A_jr_j^n
\left(
1+\sum_{i\ne j}\frac{A_i}{A_j}
\left(\frac{r_i}{r_j}\right)^n
\right)
\]

Vì \(|r_i/r_j|<1\), các tỷ lệ bên trong tiến về 0. Do đó:

\[
\boxed{a_n\sim A_jr_j^n}
\]

Kết luận này cần điều kiện nghiệm trội là duy nhất và hệ số của nó khác 0. Nếu hai hoặc nhiều nghiệm có cùng mô-đun lớn nhất, các thành phần đó có thể tạo dao động hoặc triệt tiêu tại một số chỉ số; khi ấy phải phân tích kết hợp các thành phần thay vì chọn một nghiệm duy nhất.

### 11.1. Ví dụ nghiệm trội

Từ ví dụ:

\[
a_n=-2^n+2\cdot3^n
\]

hai nghiệm có mô-đun 2 và 3. Nghiệm 3 trội duy nhất, hệ số của nó bằng 2 khác 0. Ta có:

\[
a_n=2\cdot3^n
\left(1-\frac12\left(\frac23\right)^n\right)
\]

Thành phần trong ngoặc tiến về 1. Vì vậy:

\[
a_n\sim2\cdot3^n
\]

và:

\[
a_n=\Theta(3^n)
\]

Hạng \(-2^n\) không ảnh hưởng cấp tăng trưởng cuối cùng vì nó nhỏ hơn hẳn \(3^n\).

## 12. Liên hệ với phân tích thuật toán

Hệ thức truy hồi xuất hiện khi thuật toán gọi lại chính nó trên các đầu vào nhỏ hơn hoặc khi số lượng cấu trúc ở kích thước hiện tại phụ thuộc vào các kích thước trước.

### 12.1. Truy hồi mô tả số cách

Nếu số cách ở bước \(n\) là tổng số cách ở hai bước trước:

\[
C_n=C_{n-1}+C_{n-2}
\]

thì dãy có cùng dạng tăng trưởng với Fibonacci. Phương trình đặc trưng cho thấy:

\[
C_n=A\varphi^n+B\psi^n
\]

với các hằng số phụ thuộc điều kiện đầu. Nếu \(A\ne0\), thành phần \(\varphi^n\) chi phối.

### 12.2. Truy hồi mô tả thời gian chạy

Một thuật toán có thể có số phép toán thỏa mãn:

\[
T(n)=3T(n-1)-2T(n-2)+O(1)
\]

Phần truy hồi thuần nhất tương ứng có phương trình đặc trưng:

\[
r^2-3r+2=0
\]

với hai nghiệm phân biệt 1 và 2. Nghiệm thuần nhất có dạng:

\[
T_h(n)=A+B2^n
\]

Vì truy hồi ban đầu có thành phần không thuần nhất \(O(1)\), cần tìm thêm một nghiệm riêng hoặc dùng phương pháp phù hợp cho phần không thuần nhất trước khi kết luận công thức đầy đủ. Phương trình đặc trưng của phần thuần nhất vẫn cung cấp các nghiệm cơ sở và cho biết những thành phần tăng trưởng nào có thể xuất hiện.

### 12.3. Khi nào phương pháp đặc trưng phù hợp?

Phương pháp này áp dụng trực tiếp khi truy hồi:

- Tuyến tính theo các số hạng trước.
- Có hệ số không phụ thuộc \(n\).
- Thuần nhất.
- Có số điều kiện đầu phù hợp với bậc truy hồi.

Với truy hồi không thuần nhất, ta thường giải phần thuần nhất trước rồi cộng một nghiệm riêng. Với hệ số phụ thuộc \(n\), chẳng hạn \(a_n=n a_{n-1}+a_{n-2}\), phương trình đặc trưng hằng số không áp dụng trực tiếp.

## 13. Quy trình giải truy hồi bằng phương trình đặc trưng

Với truy hồi tuyến tính thuần nhất hệ số hằng, hãy thực hiện theo trình tự:

1. **Xác định bậc:** đếm số hạng trước cần dùng và ghi đủ các điều kiện đầu.
2. **Viết truy hồi đúng dạng:** \(a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}\).
3. **Lập đa thức đặc trưng:** \(p(r)=r^k-c_1r^{k-1}-\cdots-c_k\).
4. **Giải phương trình:** tìm tất cả nghiệm, kể cả nghiệm phức và bội.
5. **Phân loại nghiệm:** kiểm tra chúng phân biệt hay có nghiệm lặp.
6. **Viết dạng nghiệm tổng quát:** với nghiệm phân biệt dùng \(\sum A_ir_i^n\); với nghiệm bội \(m\), thêm các nhân tử \(1,n,\ldots,n^{m-1}\).
7. **Dùng điều kiện đầu:** lập hệ phương trình để xác định các hằng số.
8. **Kiểm tra:** thay một vài chỉ số đầu vào công thức và truy hồi để phát hiện lỗi đại số.
9. **Phân tích tăng trưởng:** xét mô-đun nghiệm lớn nhất và hệ số đi kèm; chú ý trường hợp nhiều nghiệm cùng mô-đun.

Bảng kiểm nhanh:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Bậc truy hồi | Cần bao nhiêu điều kiện đầu? |
| Đa thức đặc trưng | Dấu và hệ số đã đúng chưa? |
| Nghiệm | Có đủ \(k\) nghiệm tính cả bội không? |
| Phân biệt hay lặp | Công thức nghiệm có đúng dạng không? |
| Hằng số | Đã dùng tất cả điều kiện đầu chưa? |
| Kiểm tra | Công thức có tái tạo đúng các số hạng đầu không? |
| Tăng trưởng | Nghiệm nào trội và hệ số của nó có khác 0 không? |

## 14. Những lỗi thường gặp

1. **Sai dấu trong đa thức đặc trưng:** với \(a_n=c_1a_{n-1}+c_2a_{n-2}\), phương trình là \(r^2-c_1r-c_2=0\).
2. **Quên điều kiện đầu:** nghiệm tổng quát có các hằng số chưa xác định; cần đủ \(k\) điều kiện đầu.
3. **Dùng công thức nghiệm phân biệt cho nghiệm lặp:** nghiệm bội cần thêm các nhân tử theo \(n\).
4. **Nhầm nghiệm đặc trưng với số hạng của dãy:** \(r_i\) là nghiệm của đa thức, còn \(A_ir_i^n\) là thành phần trong công thức dãy.
5. **Bỏ qua nghiệm phức:** nghiệm phức liên hợp có thể kết hợp thành biểu thức thực chứa sin và cos.
6. **Cho rằng nghiệm có mô-đun lớn nhất luôn chi phối:** nếu hệ số tương ứng bằng 0 thì thành phần đó không xuất hiện; nếu có nhiều nghiệm cùng mô-đun lớn nhất thì có thể có dao động.
7. **Áp dụng cho truy hồi không thuần nhất như thể là thuần nhất:** phương trình đặc trưng chỉ giải phần thuần nhất; cần cộng nghiệm riêng.
8. **Dùng phương trình đặc trưng cho hệ số phụ thuộc \(n\):** phương pháp này không áp dụng trực tiếp khi các hệ số thay đổi theo chỉ số.
9. **Chỉ kiểm tra một số giá trị:** kiểm tra vài số hạng giúp phát hiện lỗi, nhưng chứng minh công thức tổng quát dựa trên phép thế và tính duy nhất của truy hồi.

## 15. Bài tập tự kiểm tra

**Bài 1.** Giải truy hồi:

\[
a_n=3a_{n-1}-2a_{n-2},\qquad
a_0=2,\quad a_1=5
\]

**Đáp án:** Phương trình đặc trưng:

\[
r^2-3r+2=(r-1)(r-2)=0
\]

Nghiệm tổng quát \(a_n=A+B2^n\). Điều kiện đầu cho \(A+B=2\), \(A+2B=5\), nên \(A=-1,B=3\). Vậy:

\[
a_n=-1+3\cdot2^n
\]

**Bài 2.** Xác định phương trình đặc trưng của:

\[
a_n=4a_{n-1}+5a_{n-2}
\]

**Đáp án:**

\[
r^2-4r-5=0
\]

có nghiệm \(r=5\) và \(r=-1\), phân biệt.

**Bài 3.** Với truy hồi:

\[
a_n=2a_{n-1}-a_{n-2}
\]

phương trình đặc trưng có dạng nào và vì sao không dùng công thức hai nghiệm phân biệt?

**Đáp án:** \(r^2-2r+1=(r-1)^2=0\). Nghiệm 1 là nghiệm kép, nên dạng tổng quát là:

\[
a_n=A+Bn
\]

**Bài 4.** Nếu nghiệm đặc trưng phân biệt là \(r_1=4\), \(r_2=2\), và hệ số của \(4^n\) khác 0, thành phần nào quyết định tốc độ tăng trưởng?

**Đáp án:** Thành phần \(4^n\) trội duy nhất, nên dãy có cấp tăng trưởng \(\Theta(4^n)\), với giả thiết không có thành phần khác cùng mô-đun triệt tiêu nó.

## Kết luận

Với truy hồi tuyến tính thuần nhất hệ số hằng, phép thử \(a_n=r^n\) dẫn đến phương trình đặc trưng:

\[
r^k-c_1r^{k-1}-\cdots-c_k=0
\]

Nếu phương trình có \(k\) nghiệm phân biệt \(r_1,\ldots,r_k\), nghiệm tổng quát là:

\[
a_n=A_1r_1^n+\cdots+A_kr_k^n
\]

Các hằng số được xác định duy nhất từ \(k\) điều kiện đầu nhờ định thức Vandermonde khác 0. Nghiệm phức liên hợp có thể kết hợp thành biểu thức thực; nghiệm lặp cần thêm các nhân tử theo lũy thừa của \(n\). Sau khi tìm công thức, mô-đun của nghiệm trội và hệ số tương ứng giúp xác định tốc độ tăng trưởng của dãy. Đây là công cụ quan trọng để phân tích các truy hồi xuất hiện trong thuật toán đệ quy, đếm cấu trúc và mô hình hóa quá trình rời rạc.
