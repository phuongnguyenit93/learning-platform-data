# Nguyên hàm và tích phân xác định

## 1. Từ tốc độ thay đổi đến lượng tích lũy

Đạo hàm mô tả tốc độ thay đổi tức thời của một đại lượng. Bài toán ngược lại thường xuất hiện trong khoa học và kỹ thuật: biết tốc độ thay đổi theo thời gian, ta muốn khôi phục mức thay đổi tổng cộng hoặc giá trị ban đầu của đại lượng.

Ví dụ, nếu biết vận tốc \(v(t)\) của một vật, tích phân vận tốc theo thời gian cho độ dời; nếu biết tốc độ xử lý yêu cầu, tích phân theo thời gian cho tổng số công việc đã hoàn thành trong một mô hình liên tục; nếu biết mật độ tải theo thời gian, tích phân cho lượng tải tích lũy.

Hai khái niệm trung tâm giải quyết các bài toán này là:

- **Nguyên hàm**: một hàm có đạo hàm bằng hàm đã cho.
- **Tích phân xác định**: giới hạn của tổng các đóng góp nhỏ trên một khoảng, đo lượng tích lũy có dấu.

Định lý cơ bản của giải tích liên kết hai khái niệm: có thể tính tích phân xác định bằng cách tìm nguyên hàm tại hai đầu mút rồi lấy hiệu.

## 2. Nguyên hàm

### 2.1. Định nghĩa

Cho hàm \(f\) xác định trên một khoảng \(I\). Hàm \(F\) được gọi là **nguyên hàm** của \(f\) trên \(I\) nếu

\[
\boxed{F'(x)=f(x)\quad\text{với mọi }x\in I.}
\]

Nói cách khác, tìm nguyên hàm là tìm một hàm mà khi lấy đạo hàm sẽ thu được hàm ban đầu.

Ví dụ, vì

\[
\frac{d}{dx}(x^3)=3x^2,
\]

nên \(x^3\) là một nguyên hàm của \(3x^2\). Tương tự, \(x^3+5\), \(x^3-2\) và mọi hàm \(x^3+C\) đều là nguyên hàm của \(3x^2\), với \(C\) là hằng số.

### 2.2. Vì sao có hằng số tích phân?

Đạo hàm của một hằng số bằng 0. Vì vậy nếu \(F'(x)=f(x)\), thì

\[
(F(x)+C)'=F'(x)+0=f(x).
\]

Trên một khoảng liên thông, nếu hai hàm \(F,G\) đều là nguyên hàm của cùng một hàm \(f\), thì

\[
(F-G)'=F'-G'=f-f=0.
\]

Một hàm có đạo hàm bằng 0 trên một khoảng thì là hằng số trên khoảng đó. Do vậy \(F-G=C\), hay \(G=F-C\).

Kết luận: mọi nguyên hàm của cùng một hàm liên tục trên một khoảng chỉ khác nhau một hằng số.

### 2.3. Ký hiệu tích phân bất định

Họ tất cả các nguyên hàm của \(f\) được viết bằng ký hiệu:

\[
\boxed{\int f(x)\,dx=F(x)+C,}
\]

trong đó \(F'(x)=f(x)\), còn \(C\) là hằng số tùy ý. Biểu thức này gọi là **tích phân bất định**.

- \(f(x)\): hàm dưới dấu tích phân, hay hàm cần tìm nguyên hàm.
- \(dx\): cho biết biến tích phân là \(x\).
- \(F(x)\): một nguyên hàm bất kỳ được chọn.
- \(C\): hằng số tích phân.

Tích phân bất định là một họ hàm, không phải một số. Cần ghi \(+C\) khi viết kết quả tổng quát.

## 3. Các công thức nguyên hàm cơ bản

Các công thức dưới đây được suy ra bằng cách kiểm tra đạo hàm của vế phải. Trong mỗi công thức, \(C\) là hằng số tùy ý.

### 3.1. Lũy thừa

Với \(n\ne-1\):

\[
\boxed{\int x^n\,dx=\frac{x^{n+1}}{n+1}+C.}
\]

Riêng trường hợp \(n=-1\):

\[
\boxed{\int\frac1x\,dx=\ln|x|+C,}
\]

trên mỗi khoảng không chứa \(0\). Không thể thay công thức này bằng công thức lũy thừa khi \(n=-1\), vì khi đó mẫu \(n+1\) bằng 0.

Ví dụ:

\[
\int x^4\,dx=\frac{x^5}{5}+C,
\qquad
\int\frac1{x^3}\,dx=-\frac1{2x^2}+C.
\]

### 3.2. Hàm mũ và logarithm

\[
\int e^x\,dx=e^x+C,
\]

\[
\int a^x\,dx=\frac{a^x}{\ln a}+C
\quad(a>0,\ a\ne1),
\]

\[
\int\ln x\,dx=x\ln x-x+C
\quad(x>0).
\]

### 3.3. Hàm lượng giác

\[
\int\sin x\,dx=-\cos x+C,
\]

\[
\int\cos x\,dx=\sin x+C,
\]

\[
\int\sec^2x\,dx=\tan x+C,
\]

\[
\int\csc^2x\,dx=-\cot x+C,
\]

\[
\int\sec x\tan x\,dx=\sec x+C,
\]

\[
\int\csc x\cot x\,dx=-\csc x+C.
\]

Các công thức chỉ áp dụng trên những khoảng mà hàm dưới dấu tích phân xác định và liên tục.

### 3.4. Một số công thức thường dùng khác

\[
\int\frac{1}{1+x^2}\,dx=\arctan x+C,
\]

\[
\int\frac{1}{\sqrt{1-x^2}}\,dx=\arcsin x+C
\quad(-1<x<1).
\]

Các công thức cơ bản nên được ghi nhớ cùng điều kiện xác định. Khi không nhận ra ngay một nguyên hàm, có thể thử biến đổi đại số hoặc dùng phép đổi biến.

## 4. Tính chất tuyến tính của tích phân bất định

Với các hằng số \(a,b\) và các hàm có nguyên hàm:

\[
\boxed{\int(af(x)+bg(x))\,dx
=a\int f(x)\,dx+b\int g(x)\,dx.}
\]

Tính chất này cho phép tách tổng thành từng tích phân và đưa hằng số ra ngoài.

Ví dụ:

\[
\begin{aligned}
\int(3x^2-4x+5)\,dx
&=3\int x^2\,dx-4\int x\,dx+5\int1\,dx\\
&=x^3-2x^2+5x+C.
\end{aligned}
\]

Lưu ý: khi gộp các hằng số tích phân của nhiều phần, chỉ cần một hằng số tổng quát \(C\).

## 5. Phương pháp đổi biến

### 5.1. Ý tưởng

Đổi biến (*substitution*) dùng quy tắc dây chuyền theo chiều ngược lại. Nếu biểu thức chứa một hàm hợp \(g(x)\) cùng với đạo hàm \(g'(x)\), đặt

\[
u=g(x),\qquad du=g'(x)\,dx.
\]

Khi đó:

\[
\boxed{\int f(g(x))g'(x)\,dx
=\int f(u)\,du.}
\]

Sau khi tích phân theo \(u\), thay \(u=g(x)\) trở lại.

### 5.2. Ví dụ đổi biến

Tính

\[
\int 2x\cos(x^2)\,dx.
\]

Đặt \(u=x^2\), khi đó \(du=2x\,dx\). Ta được:

\[
\begin{aligned}
\int 2x\cos(x^2)\,dx
&=\int\cos u\,du\\
&=\sin u+C\\
&=\boxed{\sin(x^2)+C}.
\end{aligned}
\]

Kiểm tra bằng đạo hàm:

\[
\frac{d}{dx}\sin(x^2)=2x\cos(x^2),
\]

đúng với hàm ban đầu.

### 5.3. Đổi biến với biểu thức tuyến tính

Nếu \(a\ne0\), ta có:

\[
\int f(ax+b)\,dx
=\frac1aF(ax+b)+C,
\]

trong đó \(F'=f\). Hệ số \(1/a\) xuất hiện vì đạo hàm của \(ax+b\) bằng \(a\).

Ví dụ:

\[
\int e^{3x+1}\,dx=\frac13e^{3x+1}+C.
\]

## 6. Phương pháp tích phân từng phần

### 6.1. Công thức

Từ quy tắc đạo hàm tích:

\[
(u(x)v(x))'=u'(x)v(x)+u(x)v'(x),
\]

chuyển vế và lấy nguyên hàm, ta được công thức **tích phân từng phần**:

\[
\boxed{\int u\,dv=uv-\int v\,du.}
\]

Trong đó \(du=u'(x)\,dx\), còn \(v\) là một nguyên hàm của \(dv\).

Phương pháp này hữu ích khi tích phân là tích của hai biểu thức, trong đó một biểu thức đơn giản hơn sau khi lấy đạo hàm và biểu thức còn lại dễ tìm nguyên hàm.

### 6.2. Ví dụ

Tính

\[
\int xe^x\,dx.
\]

Chọn \(u=x\), \(dv=e^x\,dx\). Khi đó \(du=dx\), \(v=e^x\). Áp dụng công thức:

\[
\begin{aligned}
\int xe^x\,dx
&=xe^x-\int e^x\,dx\\
&=xe^x-e^x+C\\
&=\boxed{e^x(x-1)+C}.
\end{aligned}
\]

Kiểm tra:

\[
\frac{d}{dx}[e^x(x-1)]
=e^x(x-1)+e^x=xe^x.
\]

### 6.3. Chọn \(u\) và \(dv\)

Việc chọn thành phần ảnh hưởng đến độ khó của tích phân còn lại. Một nguyên tắc thực hành là chọn \(u\) sao cho đạo hàm của nó đơn giản hơn, còn \(dv\) sao cho dễ tìm nguyên hàm.

Ví dụ, với tích phân \(\int x\ln x\,dx\), chọn \(u=\ln x\) và \(dv=x\,dx\) thường thuận tiện vì \(du=dx/x\) và \(v=x^2/2\).

Khi đó:

\[
\begin{aligned}
\int x\ln x\,dx
&=\frac{x^2}{2}\ln x-\frac12\int x\,dx\\
&=\boxed{\frac{x^2}{2}\ln x-\frac{x^2}{4}+C}
\end{aligned}
\]

trên miền \(x>0\).

## 7. Tích phân xác định và tổng Riemann

### 7.1. Chia khoảng thành các đoạn nhỏ

Cho hàm \(f\) xác định trên đoạn đóng \([a,b]\). Chia đoạn thành \(n\) khoảng con:

\[
a=x_0<x_1<\cdots<x_n=b.
\]

Độ rộng khoảng con thứ \(i\) là

\[
\Delta x_i=x_i-x_{i-1}.
\]

Chọn một điểm mẫu \(\xi_i\in[x_{i-1},x_i]\). Tổng

\[
S_n=\sum_{i=1}^{n}f(\xi_i)\Delta x_i
\]

được gọi là một tổng Riemann. Mỗi số hạng xấp xỉ đóng góp của hàm trên một khoảng nhỏ bằng chiều cao \(f(\xi_i)\) nhân với chiều rộng \(\Delta x_i\).

### 7.2. Định nghĩa tích phân xác định

Nếu giới hạn của các tổng Riemann tồn tại và không phụ thuộc vào cách chọn điểm mẫu khi độ rộng lớn nhất của các khoảng con tiến về 0, ta gọi giới hạn đó là **tích phân xác định**:

\[
\boxed{
\int_a^b f(x)\,dx
=\lim_{\max_i\Delta x_i\to0}
\sum_{i=1}^{n}f(\xi_i)\Delta x_i.
}
\]

Với hàm liên tục trên đoạn \([a,b]\), tích phân Riemann này luôn tồn tại.

Ký hiệu:

- \(a\): cận dưới.
- \(b\): cận trên.
- \(f(x)\): hàm dưới dấu tích phân.
- \(dx\): biến tích phân.

Khác với tích phân bất định, tích phân xác định cho một số thực khi các điều kiện tích phân được thỏa mãn.

### 7.3. Ý nghĩa hình học

Nếu \(f(x)\ge0\) trên \([a,b]\), tích phân

\[
\int_a^b f(x)\,dx
\]

bằng diện tích miền nằm dưới đồ thị \(y=f(x)\), phía trên trục hoành và giữa hai đường thẳng \(x=a\), \(x=b\).

Nếu \(f\) nhận cả giá trị dương và âm, tích phân là **diện tích có dấu**: phần nằm trên trục hoành đóng góp dương, phần nằm dưới trục hoành đóng góp âm. Vì vậy tích phân không nhất thiết bằng tổng diện tích hình học.

Tổng diện tích hình học giữa đồ thị và trục hoành được tính bởi

\[
\boxed{\int_a^b|f(x)|\,dx.}
\]

### 7.4. Ví dụ tổng Riemann đơn giản

Xét \(f(x)=x\) trên \([0,1]\), chia đoạn thành \(n\) phần bằng nhau và chọn điểm phải \(\xi_i=i/n\). Khi đó:

\[
\begin{aligned}
S_n
&=\sum_{i=1}^{n}\frac{i}{n}\frac1n\\
&=\frac1{n^2}\sum_{i=1}^{n}i\\
&=\frac1{n^2}\cdot\frac{n(n+1)}2\\
&=\frac12+\frac1{2n}.
\end{aligned}
\]

Cho \(n\to\infty\), ta được:

\[
\int_0^1x\,dx
=\lim_{n\to\infty}S_n
=\boxed{\frac12}.
\]

Kết quả cũng chính là diện tích tam giác có đáy 1 và chiều cao 1.

## 8. Các tính chất của tích phân xác định

Với các hàm khả tích \(f,g\), các hằng số \(c\) và các cận thích hợp:

### 8.1. Tuyến tính

\[
\boxed{\int_a^b(cf(x)+g(x))\,dx
=c\int_a^bf(x)\,dx+\int_a^bg(x)\,dx.}
\]

### 8.2. Đổi thứ tự cận

\[
\boxed{\int_a^bf(x)\,dx=-\int_b^af(x)\,dx.}
\]

Nếu hai cận bằng nhau:

\[
\int_a^af(x)\,dx=0.
\]

### 8.3. Tính cộng trên các khoảng

Với \(a\le c\le b\):

\[
\boxed{\int_a^bf(x)\,dx
=\int_a^cf(x)\,dx+\int_c^bf(x)\,dx.}
\]

Tính chất này cho phép chia một khoảng phức tạp thành nhiều khoảng đơn giản hơn.

### 8.4. Tính đơn điệu

Nếu \(f(x)\le g(x)\) trên \([a,b]\), với \(a\le b\), thì

\[
\int_a^bf(x)\,dx\le\int_a^bg(x)\,dx.
\]

Đặc biệt, nếu \(f(x)\ge0\), thì \(\int_a^bf(x)\,dx\ge0\).

### 8.5. Bất đẳng thức trị tuyệt đối

\[
\boxed{
\left|\int_a^bf(x)\,dx\right|
\le\int_a^b|f(x)|\,dx.
}
\]

Giá trị tuyệt đối của tích phân có dấu không vượt quá tổng diện tích hình học.

### 8.6. Đối xứng

Trên đoạn đối xứng \([-a,a]\):

- Nếu \(f\) là hàm lẻ, \(f(-x)=-f(x)\), thì

\[
\int_{-a}^{a}f(x)\,dx=0.
\]

- Nếu \(f\) là hàm chẵn, \(f(-x)=f(x)\), thì

\[
\int_{-a}^{a}f(x)\,dx=2\int_0^af(x)\,dx.
\]

Ví dụ:

\[
\int_{-2}^{2}x^3\,dx=0,\qquad
\int_{-2}^{2}x^2\,dx=2\int_0^2x^2\,dx=\frac{16}{3}.
\]

## 9. Định lý cơ bản của giải tích

Định lý cơ bản của giải tích (*Fundamental Theorem of Calculus*, FTC) cho biết mối liên hệ giữa đạo hàm và tích phân. Có hai phần thường được sử dụng.

### 9.1. Phần thứ nhất: đạo hàm của hàm tích lũy

Nếu \(f\) liên tục trên \([a,b]\), định nghĩa

\[
F(x)=\int_a^xf(t)\,dt.
\]

Khi đó \(F\) khả vi trên \((a,b)\) và

\[
\boxed{F'(x)=f(x).}
\]

Nghĩa là tốc độ thay đổi của lượng tích lũy từ \(a\) đến \(x\) chính bằng giá trị tức thời của hàm được tích lũy.

Ví dụ, nếu

\[
G(x)=\int_1^x(t^2+1)\,dt,
\]

thì theo định lý:

\[
G'(x)=x^2+1.
\]

Không cần tính tích phân trước rồi mới lấy đạo hàm.

### 9.2. Phần thứ hai: tính tích phân bằng nguyên hàm

Nếu \(f\) liên tục trên \([a,b]\) và \(F\) là một nguyên hàm của \(f\), tức \(F'=f\), thì

\[
\boxed{\int_a^bf(x)\,dx=F(b)-F(a).}
\]

Ký hiệu:

\[
\int_a^bf(x)\,dx=\left[F(x)\right]_a^b.
\]

Đây là công cụ tính tích phân xác định quan trọng nhất trong giải tích một biến.

### 9.3. Ví dụ áp dụng

Tính

\[
\int_0^2(3x^2+2x)\,dx.
\]

Một nguyên hàm là \(F(x)=x^3+x^2\). Theo phần thứ hai của định lý:

\[
\begin{aligned}
\int_0^2(3x^2+2x)\,dx
&=[x^3+x^2]_0^2\\
&=(8+4)-0\\
&=\boxed{12}.
\end{aligned}
\]

Không cộng hằng số \(C\) vào kết quả cuối của tích phân xác định, vì hiệu \(F(b)-F(a)\) tự triệt tiêu mọi hằng số.

## 10. Đổi biến trong tích phân xác định

Với phép đặt \(u=g(x)\), nếu \(g\) khả vi và các hàm liên quan liên tục, cần đổi cả cận tích phân:

\[
\boxed{
\int_a^bf(g(x))g'(x)\,dx
=\int_{g(a)}^{g(b)}f(u)\,du.
}
\]

Khác với tích phân bất định, ở đây không cần đổi biến trở lại \(x\) nếu đã đổi cận đúng.

### Ví dụ

Tính

\[
\int_0^1 2x\cos(x^2)\,dx.
\]

Đặt \(u=x^2\), \(du=2x\,dx\). Khi \(x=0\), \(u=0\); khi \(x=1\), \(u=1\). Do đó:

\[
\begin{aligned}
\int_0^1 2x\cos(x^2)\,dx
&=\int_0^1\cos u\,du\\
&=[\sin u]_0^1\\
&=\boxed{\sin1}.
\end{aligned}
\]

Một lỗi thường gặp là đổi biểu thức vi phân nhưng quên đổi cận, dẫn đến kết quả không nhất quán về biến tích phân.

## 11. Tích phân từng phần xác định

Từ công thức tích phân từng phần, với các hàm đủ trơn trên \([a,b]\):

\[
\boxed{
\int_a^bu(x)v'(x)\,dx
=\left[u(x)v(x)\right]_a^b
-\int_a^bu'(x)v(x)\,dx.
}
\]

### Ví dụ

Tính

\[
\int_0^1xe^x\,dx.
\]

Chọn \(u=x\), \(dv=e^x\,dx\), suy ra \(du=dx\), \(v=e^x\). Khi đó:

\[
\begin{aligned}
\int_0^1xe^x\,dx
&=[xe^x]_0^1-\int_0^1e^x\,dx\\
&=e-(e-1)\\
&=\boxed{1}.
\end{aligned}
\]

Tích phân từng phần thường phù hợp khi một thừa số đơn giản đi sau khi lấy đạo hàm.

## 12. Giá trị trung bình của một hàm trên đoạn

Nếu \(f\) liên tục trên \([a,b]\) với \(a<b\), **giá trị trung bình** của hàm trên đoạn là

\[
\boxed{
f_{\mathrm{tb}}=\frac1{b-a}\int_a^bf(x)\,dx.
}
\]

Đại lượng này bằng chiều cao của hình chữ nhật có đáy \(b-a\) và diện tích bằng diện tích có dấu dưới đồ thị hàm.

Định lý giá trị trung bình cho tích phân khẳng định tồn tại \(c\in[a,b]\) sao cho

\[
\int_a^bf(x)\,dx=f(c)(b-a).
\]

### Ví dụ

Giá trị trung bình của \(f(x)=x^2\) trên \([0,3]\) là

\[
\begin{aligned}
f_{\mathrm{tb}}
&=\frac13\int_0^3x^2\,dx\\
&=\frac13\left[\frac{x^3}{3}\right]_0^3\\
&=\boxed{3}.
\end{aligned}
\]

Giá trị \(3\) bằng \(f(\sqrt3)\), phù hợp với định lý giá trị trung bình.

## 13. Ứng dụng của tích phân xác định

### 13.1. Độ dời từ vận tốc

Nếu \(v(t)\) là vận tốc của một vật trên khoảng thời gian \([t_0,t_1]\), độ dời là

\[
\Delta s=\int_{t_0}^{t_1}v(t)\,dt.
\]

Nếu vận tốc âm, vật chuyển động theo chiều âm và phần đó đóng góp âm vào độ dời. Quãng đường đi được, nếu vận tốc liên tục, là

\[
D=\int_{t_0}^{t_1}|v(t)|\,dt.
\]

Độ dời và quãng đường khác nhau khi vật đổi chiều.

### 13.2. Lượng tích lũy từ tốc độ

Nếu \(r(t)\) là tốc độ tích lũy của một đại lượng và \(r(t)\ge0\), lượng tích lũy từ \(t_0\) đến \(t_1\) là

\[
Q=\int_{t_0}^{t_1}r(t)\,dt.
\]

Ví dụ, nếu tốc độ xử lý trung bình được mô hình hóa là \(r(t)\) yêu cầu mỗi giây, tích phân theo giây cho số yêu cầu đã xử lý theo mô hình liên tục. Đơn vị của tích phân là đơn vị của \(r\) nhân với đơn vị của biến thời gian.

### 13.3. Diện tích giữa hai đồ thị

Nếu \(f(x)\ge g(x)\) trên \([a,b]\), diện tích miền nằm giữa hai đồ thị là

\[
\boxed{A=\int_a^b(f(x)-g(x))\,dx.}
\]

Nếu hai đồ thị đổi vị trí trên đoạn, cần chia đoạn tại các giao điểm hoặc dùng

\[
A=\int_a^b|f(x)-g(x)|\,dx.
\]

### 13.4. Hàm tích lũy trong hệ thống

Giả sử \(\lambda(t)\) là tốc độ yêu cầu đến một hệ thống theo thời gian. Tổng số yêu cầu đến trong khoảng \([a,b]\) theo mô hình liên tục là

\[
N=\int_a^b\lambda(t)\,dt.
\]

Nếu tốc độ đến không đổi \(\lambda(t)=\lambda_0\), thì

\[
N=\lambda_0(b-a).
\]

Ví dụ, tốc độ 120 yêu cầu mỗi phút trong 5 phút tương ứng lượng tích lũy 600 yêu cầu. Khi dữ liệu thực tế là số đếm rời rạc, tích phân là một mô hình xấp xỉ hoặc mô tả tốc độ trung bình; không thay thế việc xác định mô hình xác suất của quá trình đếm.

## 14. Tích phân suy rộng: lưu ý về khoảng vô hạn và điểm gián đoạn

Một số tích phân có cận vô hạn hoặc hàm không bị chặn tại một đầu mút. Chúng được định nghĩa bằng giới hạn và gọi là **tích phân suy rộng**. Ví dụ:

\[
\int_a^\infty f(x)\,dx
=\lim_{b\to\infty}\int_a^bf(x)\,dx
\]

nếu giới hạn tồn tại hữu hạn.

Với hàm có điểm gián đoạn vô hạn tại đầu mút \(a\):

\[
\int_a^bf(x)\,dx
=\lim_{c\to a^+}\int_c^bf(x)\,dx.
\]

Tích phân suy rộng hội tụ nếu giới hạn hữu hạn và phân kỳ nếu giới hạn không tồn tại hữu hạn. Chẳng hạn:

\[
\int_1^\infty\frac1{x^2}\,dx
=\lim_{b\to\infty}\left[-\frac1x\right]_1^b=1,
\]

nên tích phân hội tụ.

Trong khi đó:

\[
\int_1^\infty\frac1x\,dx
=\lim_{b\to\infty}[\ln x]_1^b=+\infty,
\]

nên tích phân phân kỳ. Không được áp dụng máy móc công thức Newton–Leibniz qua một điểm gián đoạn hoặc cận vô hạn mà không xét giới hạn.

## 15. Quy trình giải bài toán nguyên hàm và tích phân

Khi gặp một bài toán, hãy thực hiện theo trình tự:

1. Xác định biến tích phân, miền xác định và các điểm mà hàm không liên tục.
2. Nếu là tích phân bất định, tìm một nguyên hàm và ghi \(+C\).
3. Nếu là tích phân xác định, xác định rõ cận dưới và cận trên.
4. Nhận dạng công thức cơ bản, sau đó cân nhắc tuyến tính, đổi biến hoặc tích phân từng phần.
5. Với tích phân xác định, áp dụng định lý cơ bản của giải tích nếu tìm được nguyên hàm.
6. Khi đổi biến trong tích phân xác định, đổi cả hai cận theo biến mới.
7. Kiểm tra dấu và đơn vị: tích phân có dấu có thể âm; diện tích hình học không âm.
8. Nếu hàm có điểm gián đoạn hoặc cận vô hạn, viết giới hạn và kiểm tra hội tụ.
9. Kiểm tra nguyên hàm bằng cách lấy đạo hàm của kết quả.

## 16. Bài tập tự kiểm tra

**Bài 1.** Tìm nguyên hàm tổng quát:

\[
\int(6x^2-4x+3)\,dx.
\]

Áp dụng tính tuyến tính và công thức lũy thừa:

\[
2x^3-2x^2+3x+C.
\]

**Bài 2.** Tính:

\[
\int_1^2(2x+1)\,dx.
\]

Một nguyên hàm là \(F(x)=x^2+x\), nên

\[
[x^2+x]_1^2=(4+2)-(1+1)=4.
\]

**Bài 3.** Tính:

\[
\int 3x^2e^{x^3}\,dx.
\]

Đặt \(u=x^3\), \(du=3x^2dx\). Kết quả:

\[
\int e^u\,du=e^{x^3}+C.
\]

**Bài 4.** Tính:

\[
\int_0^1xe^x\,dx.
\]

Dùng tích phân từng phần với \(u=x\), \(dv=e^xdx\):

\[
[xe^x]_0^1-\int_0^1e^x\,dx
=e-(e-1)=1.
\]

**Bài 5.** Tính diện tích hình phẳng nằm giữa \(y=2x\) và trục hoành trên \([0,3]\).

Vì \(2x\ge0\) trên đoạn:

\[
A=\int_0^32x\,dx=[x^2]_0^3=9.
\]

**Bài 6.** Một tốc độ xử lý không đổi là 50 đơn vị mỗi giây. Tính lượng công việc hoàn thành trong 12 giây theo mô hình liên tục.

\[
Q=\int_0^{12}50\,dt=50(12)=600
\]

đơn vị công việc.

**Bài 7.** Tính:

\[
\int_{-2}^{2}(x^3+2x^2)\,dx.
\]

Hàm \(x^3\) lẻ nên tích phân trên đoạn đối xứng bằng 0. Hàm \(2x^2\) chẵn:

\[
\begin{aligned}
\int_{-2}^{2}(x^3+2x^2)\,dx
&=2\int_0^22x^2\,dx\\
&=4\left[\frac{x^3}{3}\right]_0^2\\
&=\frac{32}{3}.
\end{aligned}
\]

**Bài 8.** Xác định tích phân suy rộng sau hội tụ hay phân kỳ:

\[
\int_1^\infty\frac1{x^3}\,dx.
\]

Ta có:

\[
\begin{aligned}
\int_1^\infty x^{-3}\,dx
&=\lim_{b\to\infty}\left[-\frac1{2x^2}\right]_1^b\\
&=\lim_{b\to\infty}\left(\frac12-\frac1{2b^2}\right)\\
&=\frac12.
\end{aligned}
\]

Tích phân hội tụ và có giá trị \(1/2\).

Các bài tập kiểm tra nguyên hàm cơ bản, tích phân xác định, đổi biến, tích phân từng phần, diện tích, lượng tích lũy, đối xứng và tích phân suy rộng.
