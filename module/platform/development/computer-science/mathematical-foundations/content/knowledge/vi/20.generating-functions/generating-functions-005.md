# Tích chập và hệ số của tích

Hàm sinh biến một dãy số thành một biểu thức đại số. Khi nhân hai hàm sinh, hệ số của một lũy thừa không đơn giản là tích của hai hệ số cùng chỉ số. Thay vào đó, hệ số ở bậc n được tạo bằng cách cộng tất cả tích của hai hệ số có chỉ số cộng lại bằng n. Quy tắc này được gọi là **tích chập** (convolution).

Tích chập xuất hiện tự nhiên vì khi ghép hai đối tượng, kích thước tổng bằng tổng kích thước của từng thành phần. Nếu thành phần thứ nhất có kích thước k và thành phần thứ hai có kích thước n−k, cặp đó tạo ra một đối tượng có tổng kích thước n. Cộng trên mọi giá trị k sẽ đếm tất cả cách phân chia kích thước.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, tích chập kết nối dãy số, phép nhân chuỗi lũy thừa, nguyên lý đếm và mô hình hóa thuật toán. Nó giúp chuyển phép nhân hàm sinh thành một công thức hệ số cụ thể, giải bài toán đếm cấu trúc ghép và phân tích các truy hồi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Biểu diễn một dãy bằng hàm sinh thông thường.
- Nhân hai chuỗi lũy thừa và xác định hệ số của từng bậc.
- Phát biểu công thức tích chập \(c_n=\sum_{k=0}^{n}a_kb_{n-k}\).
- Giải thích công thức bằng cách gom các cặp số mũ có tổng bằng n.
- Diễn giải tích chập trong bài toán đếm hai thành phần có tổng kích thước cố định.
- Tính tích của hai đa thức hoặc hai hàm sinh đơn giản.
- Sử dụng hàm sinh hình học để suy ra công thức hệ số của tích.
- Nhận biết các tính chất giao hoán, kết hợp và phần tử đơn vị của tích chập.
- Áp dụng tích chập vào đếm cấu trúc, phân tích truy hồi và tính toán dãy.

## 1. Hàm sinh thông thường

Cho một dãy:

\[
a_0,a_1,a_2,\ldots
\]

**Hàm sinh thông thường** (ordinary generating function, OGF) của dãy là chuỗi lũy thừa:

\[
A(x)=\sum_{n=0}^{\infty}a_nx^n
=a_0+a_1x+a_2x^2+\cdots
\]

Hệ số \(a_n\) được gắn với lũy thừa \(x^n\). Biến x đánh dấu chỉ số hoặc kích thước đang được đếm.

Ví dụ, dãy toàn số 1:

\[
1,1,1,1,\ldots
\]

có hàm sinh:

\[
A(x)=1+x+x^2+x^3+\cdots
=\frac{1}{1-x}
\]

Đẳng thức này được hiểu như một đẳng thức chuỗi lũy thừa hình thức; nếu xét hội tụ giải tích, nó đúng khi \(|x|<1\).

### 1.1. Hàm sinh của một số dãy quen thuộc

| Dãy hệ số | Hàm sinh |
|---|---|
| \(1,0,0,\ldots\) | \(1\) |
| \(0,1,0,0,\ldots\) | \(x\) |
| \(1,1,1,\ldots\) | \(\dfrac{1}{1-x}\) |
| \(1,2,3,4,\ldots\) | \(\dfrac{1}{(1-x)^2}\) |
| \(1,0,1,0,1,\ldots\) | \(\dfrac{1}{1-x^2}\) |

Trong bảng, dãy \(1,2,3,\ldots\) bắt đầu từ \(a_0=1\), tức \(a_n=n+1\). Ta có:

\[
\sum_{n=0}^{\infty}(n+1)x^n=\frac{1}{(1-x)^2}
\]

### 1.2. Chuỗi lũy thừa hình thức

Khi làm việc với hàm sinh, ta thường xem \(A(x)\) là **chuỗi lũy thừa hình thức** (formal power series). Ta thao tác trên hệ số mà chưa cần gán một giá trị số cụ thể cho x hoặc chứng minh chuỗi hội tụ.

Điều này phù hợp với bài toán đếm: hệ số \(a_n\) là số lượng đối tượng hữu hạn có kích thước n, còn các phép toán trên hàm sinh là cách mã hóa các phép toán trên dãy.

Đối với tích của hai chuỗi, hệ số ở mỗi bậc chỉ phụ thuộc vào hữu hạn cặp hệ số. Vì vậy, công thức tích chập vẫn được xác định ngay cả khi chuỗi có vô hạn số hạng.

### 1.3. Ký hiệu lấy hệ số

Ký hiệu:

\[
[x^n]A(x)
\]

được đọc là “hệ số của \(x^n\) trong A(x)”. Nếu:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

thì:

\[
[x^n]A(x)=a_n
\]

Ký hiệu này hữu ích khi muốn phát biểu trực tiếp một công thức hệ số mà không cần viết lại toàn bộ chuỗi.

## 2. Nhân hai hàm sinh

Cho hai dãy:

\[
a_0,a_1,a_2,\ldots
\qquad\text{và}\qquad
b_0,b_1,b_2,\ldots
\]

với hai hàm sinh:

\[
A(x)=\sum_{i=0}^{\infty}a_ix^i,\qquad
B(x)=\sum_{j=0}^{\infty}b_jx^j
\]

Tích của chúng là:

\[
A(x)B(x)
=\left(\sum_{i=0}^{\infty}a_ix^i\right)
\left(\sum_{j=0}^{\infty}b_jx^j\right)
\]

Khi khai triển, mỗi tích của một số hạng từ A với một số hạng từ B có dạng:

\[
(a_ix^i)(b_jx^j)=a_ib_jx^{i+j}
\]

Muốn lấy hệ số của \(x^n\), ta chỉ giữ các cặp chỉ số thỏa:

\[
i+j=n
\]

Với i, j là số nguyên không âm, các cặp đó là:

\[
(0,n),(1,n-1),\ldots,(n,0)
\]

Do đó hệ số của \(x^n\) trong tích bằng:

\[
a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

## 3. Công thức tích chập

Đặt:

\[
C(x)=A(x)B(x)=\sum_{n=0}^{\infty}c_nx^n
\]

Khi đó:

\[
\boxed{c_n=\sum_{k=0}^{n}a_kb_{n-k}}
\]

Đây là **công thức tích chập** của hai dãy a và b. Ta cũng viết:

\[
c_n=(a*b)_n
\]

trong đó dấu * biểu diễn phép tích chập.

Mỗi số hạng \(a_kb_{n-k}\) ứng với một cách chia tổng chỉ số n thành hai phần:

\[
n=k+(n-k)
\]

Hệ số \(a_k\) đóng góp cho phần thứ nhất có kích thước k; hệ số \(b_{n-k}\) đóng góp cho phần thứ hai có kích thước n−k. Cộng trên mọi k sẽ xét hết các cách chia.

### 3.1. Chứng minh công thức bằng khai triển

Ta khai triển tích:

\[
A(x)B(x)=
\sum_{i=0}^{\infty}\sum_{j=0}^{\infty}
a_ib_jx^{i+j}
\]

Gom các số hạng theo cùng số mũ n. Với một n cố định, những cặp (i,j) có đóng góp vào hệ số \(x^n\) phải thỏa \(i+j=n\). Thay \(j=n-i\), ta được:

\[
[x^n]A(x)B(x)
=\sum_{i=0}^{n}a_ib_{n-i}
\]

Vì \(C(x)=\sum_{n\geq0}c_nx^n\), hệ số của \(x^n\) chính là \(c_n\). Suy ra:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

Chứng minh chỉ dùng các phép nhân và cộng hệ số. Với mỗi bậc n, tổng có n+1 số hạng nên luôn hữu hạn.

### 3.2. Ví dụ các hệ số đầu tiên

Với:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots
\]

\[
B(x)=b_0+b_1x+b_2x^2+\cdots
\]

ta có:

\[
\begin{aligned}
c_0&=a_0b_0\\
c_1&=a_0b_1+a_1b_0\\
c_2&=a_0b_2+a_1b_1+a_2b_0\\
c_3&=a_0b_3+a_1b_2+a_2b_1+a_3b_0
\end{aligned}
\]

Mỗi dòng cho thấy chỉ số của hai hệ số trong từng tích luôn cộng lại thành chỉ số của hệ số kết quả.

### 3.3. Hệ số của tích là tổng, không phải tích cùng chỉ số

Không được nhầm:

\[
c_n\ne a_nb_n
\]

trong trường hợp tổng quát. Công thức đúng là tổng của tất cả tích \(a_kb_{n-k}\). Chẳng hạn:

\[
c_2=a_0b_2+a_1b_1+a_2b_0
\]

Hệ số cùng chỉ số \(a_2b_2\) có bậc \(x^4\), không phải \(x^2\), vì số mũ được cộng khi nhân hai lũy thừa.

## 4. Ví dụ nhân hai đa thức

Xét:

\[
A(x)=1+2x+3x^2
\]

và:

\[
B(x)=2+x+4x^2
\]

Ta tính các hệ số của tích \(C(x)=A(x)B(x)\) bằng công thức tích chập.

Hệ số bậc 0:

\[
c_0=a_0b_0=1\cdot2=2
\]

Hệ số bậc 1:

\[
c_1=a_0b_1+a_1b_0
=1\cdot1+2\cdot2=5
\]

Hệ số bậc 2:

\[
c_2=a_0b_2+a_1b_1+a_2b_0
=1\cdot4+2\cdot1+3\cdot2=12
\]

Hệ số bậc 3:

\[
c_3=a_1b_2+a_2b_1
=2\cdot4+3\cdot1=11
\]

Hệ số bậc 4:

\[
c_4=a_2b_2=3\cdot4=12
\]

Vậy:

\[
\boxed{C(x)=2+5x+12x^2+11x^3+12x^4}
\]

Ta có thể kiểm tra bằng khai triển trực tiếp:

\[
\begin{aligned}
C(x)
&=(1+2x+3x^2)(2+x+4x^2)\\
&=2+x+4x^2+4x+2x^2+8x^3\\
&\quad+6x^2+3x^3+12x^4\\
&=2+5x+12x^2+11x^3+12x^4
\end{aligned}
\]

Hai cách cho cùng kết quả.

### 4.1. Tính một hệ số mà không cần toàn bộ tích

Nếu chỉ cần hệ số bậc 3, ta không cần khai triển mọi bậc. Chỉ cần tìm các cặp chỉ số:

\[
(i,j)\in\{(1,2),(2,1)\}
\]

vì hai đa thức không có hệ số khác 0 ở bậc lớn hơn 2. Khi đó:

\[
c_3=a_1b_2+a_2b_1=11
\]

Đây là ưu điểm của công thức tích chập: ta có thể tính riêng một hệ số mục tiêu.

## 5. Ví dụ tích chập của hai dãy vô hạn

Xét hai dãy đều bằng 1:

\[
a_n=1,\qquad b_n=1\quad(n\geq0)
\]

Hàm sinh của mỗi dãy là:

\[
A(x)=B(x)=1+x+x^2+\cdots=\frac{1}{1-x}
\]

Tích của chúng:

\[
C(x)=A(x)B(x)=\frac{1}{(1-x)^2}
\]

Theo công thức tích chập:

\[
c_n=\sum_{k=0}^{n}1\cdot1
=n+1
\]

Do đó:

\[
\frac{1}{(1-x)^2}
=1+2x+3x^2+4x^3+\cdots
\]

Hệ số bậc n là n+1.

### 5.1. Ví dụ với dãy số tự nhiên bắt đầu từ 0

Xét:

\[
a_n=n,\qquad b_n=1
\]

Hàm sinh của dãy a là:

\[
A(x)=x+2x^2+3x^3+\cdots
=\frac{x}{(1-x)^2}
\]

Hàm sinh của dãy b là:

\[
B(x)=\frac{1}{1-x}
\]

Tích:

\[
C(x)=\frac{x}{(1-x)^3}
\]

Hệ số bậc n theo tích chập:

\[
c_n=\sum_{k=0}^{n}k\cdot1
=\frac{n(n+1)}2
\]

Vì vậy:

\[
\frac{x}{(1-x)^3}
=\sum_{n=0}^{\infty}\frac{n(n+1)}2x^n
\]

Lưu ý \(c_0=0\), phù hợp với công thức tổng rỗng \(0+0+\cdots+0\) ở n = 0.

### 5.2. Tích của các hàm sinh hình học

Với số nguyên dương r, ta có:

\[
\left(\frac{1}{1-x}\right)^r
=\sum_{n=0}^{\infty}
\binom{n+r-1}{r-1}x^n
\]

Ý nghĩa: tích của r bản sao dãy toàn số 1 có hệ số bậc n bằng số bộ r số nguyên không âm có tổng bằng n. Theo phương pháp “chia n vật giống nhau vào r nhóm”, số bộ đó là:

\[
\binom{n+r-1}{r-1}
\]

Ví dụ với r = 3:

\[
\frac{1}{(1-x)^3}
=\sum_{n=0}^{\infty}\binom{n+2}{2}x^n
\]

Các hệ số đầu là:

\[
1,3,6,10,15,\ldots
\]

Ta cũng có thể nhận được dãy này bằng cách tích chập \((1,1,1,\ldots)\) với dãy \((1,2,3,\ldots)\).

## 6. Diễn giải tổ hợp của tích chập

Giả sử \(a_k\) là số cấu trúc loại A có kích thước k, còn \(b_j\) là số cấu trúc loại B có kích thước j. Ta tạo một đối tượng mới bằng cách ghép một cấu trúc A với một cấu trúc B, và kích thước của đối tượng ghép bằng tổng kích thước hai thành phần.

Muốn đếm đối tượng ghép có kích thước n:

1. Chọn kích thước k cho thành phần A.
2. Thành phần B phải có kích thước n−k.
3. Có \(a_k\) cách chọn A và \(b_{n-k}\) cách chọn B.
4. Với cặp kích thước đó có \(a_kb_{n-k}\) cách ghép nếu hai lựa chọn độc lập.
5. Cộng trên mọi k từ 0 đến n.

Kết quả:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### 6.1. Ví dụ: ghép hai đoạn chuỗi

Giả sử có \(a_k\) cách tạo đoạn đầu dài k và \(b_j\) cách tạo đoạn sau dài j. Một chuỗi hoàn chỉnh dài n được tạo bằng cách nối hai đoạn theo đúng thứ tự.

Nếu mỗi chuỗi hoàn chỉnh có duy nhất một điểm chia giữa đoạn đầu và đoạn sau, số chuỗi dài n là:

\[
\sum_{k=0}^{n}a_kb_{n-k}
\]

Điều kiện duy nhất của điểm chia rất quan trọng. Nếu cùng một chuỗi có thể được biểu diễn bằng nhiều cách chia nhưng bài toán chỉ xem đó là một kết quả, tổng trên có thể đếm trùng. Trong các mô hình ghép chuỗi có ranh giới vị trí cố định hoặc có nhãn thành phần, điểm chia thường được xác định duy nhất.

### 6.2. Ví dụ: phân bổ tổng kích thước cho hai thành phần

Giả sử thành phần A có đúng một kiểu ở mọi kích thước k, và thành phần B cũng có đúng một kiểu ở mọi kích thước j. Khi đó \(a_k=b_j=1\).

Với tổng kích thước n, ta có n+1 cách phân chia:

\[
(0,n),(1,n-1),\ldots,(n,0)
\]

Do đó:

\[
c_n=\sum_{k=0}^{n}1=n+1
\]

Mỗi số hạng trong tổng tương ứng với một kích thước của thành phần A.

### 6.3. Khi ghép nhiều hơn hai thành phần

Nếu ghép ba thành phần có dãy đếm a, b và d, ta có thể nhân hai hàm sinh trước:

\[
D(x)=A(x)B(x)E(x)
\]

Hệ số bậc n là:

\[
d_n=\sum_{i=0}^{n}\sum_{j=0}^{n-i}
a_i b_j e_{n-i-j}
\]

Ta chọn kích thước i cho thành phần đầu, j cho thành phần thứ hai và phần còn lại \(n-i-j\) cho thành phần thứ ba.

Nhờ tính kết hợp của phép nhân, có thể tính \((A B)E\) hoặc \(A(B E)\); hai cách cho cùng dãy hệ số.

## 7. Các tính chất của tích chập

Với các dãy có chỉ số từ 0 và tích chập:

\[
(a*b)_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

ta có những tính chất đại số tương ứng với phép nhân hàm sinh.

### 7.1. Tính giao hoán

Ta có:

\[
(a*b)_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

Đổi biến \(j=n-k\):

\[
(a*b)_n=\sum_{j=0}^{n}a_{n-j}b_j
=\sum_{j=0}^{n}b_ja_{n-j}
=(b*a)_n
\]

Do đó:

\[
\boxed{a*b=b*a}
\]

Điều này cũng xuất phát từ \(A(x)B(x)=B(x)A(x)\).

### 7.2. Tính kết hợp

Với ba dãy a, b, d:

\[
((a*b)*d)_n
=\sum_{r=0}^{n}\left(
\sum_{k=0}^{r}a_kb_{r-k}
\right)d_{n-r}
\]

Đặt \(j=r-k\), ta có thể viết lại thành tổng trên mọi bộ chỉ số không âm thỏa \(k+j+\ell=n\):

\[
((a*b)*d)_n
=\sum_{\substack{k,j,\ell\geq0\\k+j+\ell=n}}
a_kb_jd_\ell
\]

Nếu nhóm b và d trước, ta cũng thu được đúng tổng trên:

\[
(a*(b*d))_n
=\sum_{\substack{k,j,\ell\geq0\\k+j+\ell=n}}
a_kb_jd_\ell
\]

Vậy:

\[
\boxed{(a*b)*d=a*(b*d)}
\]

Tính kết hợp cho phép ghép nhiều thành phần theo thứ tự tính toán thuận tiện.

### 7.3. Phần tử đơn vị

Xét dãy:

\[
\delta=(1,0,0,0,\ldots)
\]

Hàm sinh của nó là 1. Tích chập với a:

\[
(\delta*a)_n
=\sum_{k=0}^{n}\delta_k a_{n-k}
=a_n
\]

vì chỉ số k = 0 cho số hạng khác 0. Do đó:

\[
\boxed{\delta*a=a*\delta=a}
\]

Dãy \(\delta\) là phần tử đơn vị của tích chập.

### 7.4. Phần tử không

Dãy toàn số 0:

\[
0=(0,0,0,\ldots)
\]

có tích chập với bất kỳ dãy nào cũng bằng dãy không:

\[
0*a=a*0=0
\]

### 7.5. Tính phân phối

Tích chập phân phối đối với phép cộng dãy:

\[
a*(b+d)=a*b+a*d
\]

Điều này tương ứng với tính phân phối của phép nhân hàm sinh:

\[
A(x)(B(x)+D(x))=A(x)B(x)+A(x)D(x)
\]

Các tính chất trên cho phép thao tác với dãy hệ số bằng những quy tắc đại số quen thuộc.

## 8. Nhân với một số hàm sinh đặc biệt

Một số hàm sinh có dạng đơn giản tạo ra phép biến đổi dễ nhận biết trên dãy hệ số.

### 8.1. Nhân với \(1+x\)

Cho:

\[
B(x)=1+x
\]

Hệ số của B là \(b_0=b_1=1\), còn các hệ số khác bằng 0. Nếu:

\[
C(x)=A(x)(1+x)
\]

thì:

\[
c_n=a_n+a_{n-1}
\]

với quy ước \(a_{-1}=0\). Nhân với \(1+x\) tạo tổng của hai hệ số liên tiếp.

Ví dụ, nếu a là dãy toàn số 1:

\[
A(x)=1+x+x^2+\cdots
\]

thì:

\[
C(x)=1+2x+2x^2+2x^3+\cdots
\]

Hệ số bậc 0 là 1; từ bậc 1 trở đi mỗi hệ số bằng 2.

### 8.2. Nhân với \(x^m\): dịch chỉ số

Nếu:

\[
C(x)=x^mA(x)
\]

thì:

\[
C(x)=a_0x^m+a_1x^{m+1}+a_2x^{m+2}+\cdots
\]

Dãy kết quả có m hệ số đầu bằng 0, sau đó là dãy a:

\[
c_n=
\begin{cases}
0,&n<m,\\
a_{n-m},&n\geq m.
\end{cases}
\]

Nhân với \(x^m\) biểu diễn việc thêm một phần kích thước cố định m.

### 8.3. Nhân với \(\frac{1}{1-x}\): tổng tiền tố

Cho:

\[
B(x)=1+x+x^2+\cdots=\frac{1}{1-x}
\]

Khi \(C(x)=A(x)B(x)\), ta có:

\[
c_n=\sum_{k=0}^{n}a_k
\]

Mỗi hệ số mới là tổng tất cả hệ số a từ chỉ số 0 đến n. Đây là dãy tổng tiền tố.

Ví dụ, nếu \(a_n=n\), thì:

\[
c_n=0+1+2+\cdots+n=\frac{n(n+1)}2
\]

Do đó:

\[
\frac{x}{(1-x)^2}\cdot\frac{1}{1-x}
=\frac{x}{(1-x)^3}
\]

### 8.4. Nhân với đa thức hữu hạn

Nếu:

\[
P(x)=p_0+p_1x+\cdots+p_mx^m
\]

thì:

\[
[x^n]A(x)P(x)
=\sum_{k=0}^{\min(n,m)}p_k a_{n-k}
\]

Chỉ có tối đa m+1 hệ số của P tham gia vào mỗi hệ số kết quả. Vì vậy, nhân một chuỗi vô hạn với đa thức hữu hạn tương ứng với một tổ hợp tuyến tính hữu hạn của các hệ số lân cận.

## 9. Tích chập và truy hồi

Hàm sinh thường được dùng để chuyển một truy hồi thành phương trình đại số. Phép nhân với một đa thức làm xuất hiện các tổng có hệ số dịch chỉ số.

### 9.1. Nhân với \(1-x-x^2\)

Cho:

\[
F(x)=\sum_{n=0}^{\infty}f_nx^n
\]

Xét:

\[
G(x)=(1-x-x^2)F(x)
\]

Hệ số bậc n là:

\[
g_n=f_n-f_{n-1}-f_{n-2}
\]

với quy ước \(f_{-1}=f_{-2}=0\).

Nếu dãy f thỏa:

\[
f_n=f_{n-1}+f_{n-2}\quad(n\geq2)
\]

thì các hệ số \(g_n\) bằng 0 với \(n\geq2\). Các hệ số đầu được xác định từ \(f_0,f_1\). Vì vậy phép nhân với \(1-x-x^2\) biến phần lớn dãy hệ số thành 0 và tạo một biểu thức hữu hạn.

Đây là cơ chế đại số đứng sau việc suy ra hàm sinh hữu tỉ cho nhiều dãy thỏa truy hồi tuyến tính.

### 9.2. Ví dụ dãy Fibonacci

Quy ước:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\geq2)
\]

Đặt:

\[
F(x)=\sum_{n=0}^{\infty}F_nx^n
\]

Nhân với \(1-x-x^2\). Theo truy hồi, các hệ số từ bậc 2 trở đi triệt tiêu. Hai hệ số đầu cho:

\[
(1-x-x^2)F(x)=x
\]

Do đó:

\[
\boxed{F(x)=\frac{x}{1-x-x^2}}
\]

Ở đây, phép nhân với đa thức \(1-x-x^2\) tương đương với việc lấy tổ hợp tuyến tính \(F_n-F_{n-1}-F_{n-2}\) của các hệ số. Đây là một ứng dụng trực tiếp của quy tắc hệ số trong tích.

## 10. Tính tích chập bằng thuật toán

Nếu chỉ cần các hệ số từ bậc 0 đến N, ta có thể tính trực tiếp theo công thức:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### 10.1. Mã giả

~~~text
convolution(a, b, N):
    c = array of zeros with N + 1 elements

    for n = 0 to N:
        for k = 0 to n:
            c[n] = c[n] + a[k] * b[n - k]

    return c
~~~

Mã giả giả định cả hai dãy có đủ hệ số cần truy cập; nếu dãy hữu hạn, các chỉ số ngoài phạm vi được xem là hệ số 0. Có thể giới hạn vòng trong bởi độ dài thực tế của hai dãy để tránh truy cập ngoài mảng.

### 10.2. Độ phức tạp

Để tính các hệ số \(c_0,\ldots,c_N\), số phép nhân ở các vòng là:

\[
1+2+\cdots+(N+1)
=\frac{(N+1)(N+2)}2
\]

Vì vậy, phép tích chập trực tiếp cần \(O(N^2)\) phép toán số học.

Nếu hai dãy hữu hạn có độ dài lần lượt L và M và cần toàn bộ tích, số cặp hệ số có thể tạo ra là \(LM\), nên thời gian là \(O(LM)\). Độ dài kết quả tối đa là \(L+M-1\).

### 10.3. Tính một hệ số riêng lẻ

Nếu chỉ cần \(c_n\), ta chỉ thực hiện n+1 phép nhân:

\[
c_n=a_0b_n+a_1b_{n-1}+\cdots+a_nb_0
\]

Do đó chi phí trực tiếp là \(O(n)\), không cần tính các hệ số từ 0 đến n−1.

### 10.4. Khi dãy rất dài

Với các dãy dài và dày đặc, có thể dùng biến đổi Fourier nhanh (FFT) hoặc biến đổi số học phù hợp để tính tích chập nhanh hơn phép nhân trực tiếp. Ý tưởng là chuyển phép nhân chuỗi thành phép nhân theo từng điểm trong miền biến đổi, rồi biến đổi ngược.

Trong triển khai số nguyên chính xác, cần chọn phương pháp và miền số học bảo đảm không làm sai hệ số do sai số làm tròn hoặc tràn số. Với bài toán nhỏ và trung bình, công thức tích chập trực tiếp thường dễ cài đặt, kiểm tra và đủ nhanh.

## 11. Hàm sinh thông thường và hàm sinh mũ

Trong bài học này, tích chập được định nghĩa cho **hàm sinh thông thường**:

\[
A(x)=\sum_{n\geq0}a_nx^n,\qquad
B(x)=\sum_{n\geq0}b_nx^n
\]

Khi nhân hai OGF, hệ số là:

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

Với **hàm sinh mũ** (exponential generating function, EGF), quy ước hệ số có giai thừa:

\[
\widehat A(x)=\sum_{n\geq0}a_n\frac{x^n}{n!},
\qquad
\widehat B(x)=\sum_{n\geq0}b_n\frac{x^n}{n!}
\]

Nếu:

\[
\widehat C(x)=\widehat A(x)\widehat B(x)
=\sum_{n\geq0}c_n\frac{x^n}{n!}
\]

thì công thức hệ số là:

\[
\boxed{c_n=\sum_{k=0}^{n}
\binom{n}{k}a_kb_{n-k}}
\]

Hệ số nhị thức xuất hiện vì:

\[
\frac{x^k}{k!}\frac{x^{n-k}}{(n-k)!}
=\binom nk\frac{x^n}{n!}
\]

Do đó không được dùng lẫn công thức OGF và EGF. OGF phù hợp với cấu trúc ghép có cách phân chia kích thước theo các lớp không gắn nhãn; EGF thường phù hợp với cấu trúc gắn nhãn, nơi cần chọn nhãn cho từng thành phần.

## 12. Những lỗi thường gặp

**Nhân hệ số cùng chỉ số.** Hệ số bậc n của tích là tổng \(a_kb_{n-k}\), không phải \(a_nb_n\). Khi nhân lũy thừa, số mũ được cộng.

**Bỏ sót một cách phân chia chỉ số.** Tổng phải chạy từ k = 0 đến k = n, gồm cả hai đầu mút.

**Dùng sai chỉ số.** Với hệ số \(c_n\), hệ số thứ hai trong mỗi tích là \(b_{n-k}\), không phải \(b_{n+k}\).

**Quên quy ước hệ số âm chỉ số.** Khi dùng công thức dịch chỉ số hoặc truy hồi, cần quy định các hệ số có chỉ số âm bằng 0 nếu muốn công thức thống nhất.

**Nhầm OGF với EGF.** OGF dùng \(a_nx^n\); EGF dùng \(a_nx^n/n!\). Tích EGF có hệ số nhị thức trong công thức tổ hợp.

**Coi chuỗi vô hạn như một đa thức hữu hạn.** Mỗi hệ số của tích vẫn là tổng hữu hạn, nhưng toàn bộ chuỗi có thể có vô hạn hệ số.

**Bỏ qua điều kiện ghép trong diễn giải tổ hợp.** Phép nhân \(a_kb_{n-k}\) giả định mọi cặp cấu trúc ở hai phía đều ghép được và tạo một kết quả hợp lệ; nếu có ràng buộc tương thích, phải đếm số cặp hợp lệ.

**Đếm trùng do điểm chia không duy nhất.** Nếu một đối tượng có nhiều cách phân tách thành hai thành phần nhưng chỉ được tính một lần, cần điều chỉnh mô hình hoặc quy định điểm chia duy nhất.

**Dùng phép tích chập trực tiếp cho dãy dài mà không xét chi phí.** Tính N hệ số theo cách trực tiếp tốn \(O(N^2)\) phép toán; với dữ liệu lớn, có thể cần thuật toán nhanh hơn.

**Quên kiểm tra hệ số đầu.** Hệ số bậc 0 luôn là \(c_0=a_0b_0\). Đây là phép kiểm tra nhanh để phát hiện lỗi chỉ số.

## 13. Quy trình tìm hệ số của tích

Khi cần tính hệ số hoặc diễn giải một tích hàm sinh, hãy làm theo các bước:

1. **Viết rõ hai hàm sinh.** Xác định dãy hệ số a và b, cùng quy ước bắt đầu từ chỉ số 0 hay 1.
2. **Xác định loại hàm sinh.** Kiểm tra đó là OGF hay EGF để chọn đúng công thức.
3. **Xác định bậc cần lấy.** Gọi n là số mũ của x trong hệ số cần tìm.
4. **Liệt kê các cặp chỉ số.** Với OGF, xét mọi cặp \(k,n-k\) từ k = 0 đến n.
5. **Nhân số cách cho từng phân chia.** Tính \(a_kb_{n-k}\) nếu các lựa chọn có thể ghép tự do.
6. **Cộng các trường hợp.** Tổng các tích là hệ số \(c_n\).
7. **Kiểm tra điều kiện tổ hợp.** Bảo đảm mỗi kết quả được đếm đúng một lần và không có cặp ghép bị cấm.
8. **Kiểm tra độc lập.** Với đa thức ngắn, khai triển trực tiếp; với hệ số đầu, kiểm tra \(c_0=a_0b_0\).

## 14. Bài tập tự kiểm tra

### Bài 1: Viết công thức hệ số

Cho \(A(x)=\sum_{n\geq0}a_nx^n\) và \(B(x)=\sum_{n\geq0}b_nx^n\). Viết hệ số bậc 4 của \(A(x)B(x)\).

**Đáp án:**

\[
c_4=a_0b_4+a_1b_3+a_2b_2+a_3b_1+a_4b_0
\]

### Bài 2: Tích hai đa thức

Tính:

\[
(1+2x)(3+4x+5x^2)
\]

**Đáp án:**

\[
3+(4+6)x+(5+8)x^2+10x^3
=3+10x+13x^2+10x^3
\]

### Bài 3: Hai dãy toàn số 1

Nếu \(a_n=b_n=1\) với mọi \(n\geq0\), hãy tìm \(c_n\) trong tích chập.

**Đáp án:**

\[
c_n=\sum_{k=0}^{n}1=n+1
\]

### Bài 4: Một dãy tuyến tính và một dãy hằng

Cho \(a_n=n\), \(b_n=1\). Tính hệ số \(c_n\) của tích chập.

**Đáp án:**

\[
c_n=\sum_{k=0}^{n}k=\frac{n(n+1)}2
\]

### Bài 5: Nhân với \(1+x\)

Nếu \(C(x)=A(x)(1+x)\), hãy biểu diễn \(c_n\) theo a.

**Đáp án:** Với quy ước \(a_{-1}=0\):

\[
c_n=a_n+a_{n-1}
\]

### Bài 6: Nhân với hàm sinh hình học

Nếu \(C(x)=A(x)/(1-x)\), biểu diễn \(c_n\) theo các hệ số a.

**Đáp án:**

\[
c_n=a_0+a_1+\cdots+a_n
=\sum_{k=0}^{n}a_k
\]

### Bài 7: Diễn giải tổ hợp

Có \(a_k\) cách tạo thành phần đầu kích thước k và \(b_{n-k}\) cách tạo thành phần sau kích thước n−k. Nếu ghép tự do và điểm chia là duy nhất, số đối tượng kích thước n là bao nhiêu?

**Đáp án:**

\[
c_n=\sum_{k=0}^{n}a_kb_{n-k}
\]

### Bài 8: Hàm sinh mũ

Nếu nhân hai EGF có hệ số lần lượt là a và b, công thức hệ số kết quả là gì?

**Đáp án:**

\[
c_n=\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\]

### Bài 9: Tính một hệ số cụ thể

Cho \(A(x)=1+2x+3x^2\), \(B(x)=2+x+4x^2\). Tìm hệ số bậc 3 của tích.

**Đáp án:**

\[
c_3=a_1b_2+a_2b_1
=2\cdot4+3\cdot1=11
\]

### Bài 10: Đếm số bộ ba

Có bao nhiêu bộ ba số nguyên không âm \((i,j,k)\) thỏa \(i+j+k=5\)?

**Đáp án:** Hệ số bậc 5 trong \((1-x)^{-3}\):

\[
\binom{5+3-1}{3-1}
=\binom72=21
\]

## Kết luận

Khi nhân hai hàm sinh thông thường, hệ số bậc n của tích là tích chập \(c_n=\sum_{k=0}^{n}a_kb_{n-k}\). Công thức xuất hiện bằng cách nhân từng cặp số hạng rồi gom những tích có tổng số mũ bằng n. Về tổ hợp, mỗi tích đếm cách chọn hai thành phần có kích thước k và n−k; tổng trên mọi k đếm tất cả cách phân chia kích thước. Tích chập có tính giao hoán, kết hợp, phân phối và phần tử đơn vị; nó cũng giúp mô tả dịch chỉ số, tổng tiền tố và biến đổi truy hồi. Khi làm việc, cần phân biệt OGF với EGF, giữ đúng chỉ số và kiểm tra các điều kiện ghép để hệ số được đếm chính xác.
