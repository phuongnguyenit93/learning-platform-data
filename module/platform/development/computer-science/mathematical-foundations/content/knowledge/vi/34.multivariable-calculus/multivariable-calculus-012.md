# Khai triển Taylor nhiều biến và ước lượng cục bộ

Trong khoa học máy tính và tính toán khoa học, ta thường cần xấp xỉ một hàm phụ thuộc vào nhiều đầu vào quanh một trạng thái đã biết. Ví dụ, có thể ước lượng thay đổi của hàm mất mát khi các tham số mô hình thay đổi một lượng nhỏ, phân tích sai số của phép tính số, hoặc mô tả chi phí khi nhiều kích thước đầu vào cùng biến thiên.

**Khai triển Taylor nhiều biến** biểu diễn một hàm gần một điểm bằng một đa thức gồm các đạo hàm riêng tại điểm đó. Khai triển bậc một cho xấp xỉ tuyến tính; khai triển bậc hai bổ sung độ cong thông qua ma trận Hessian. Phần dư cho biết mức sai khác giữa hàm thật và đa thức xấp xỉ, còn các chặn đạo hàm giúp biến phần dư thành một ước lượng định lượng.

## 1. Hàm nhiều biến và vectơ độ lệch

Xét hàm vô hướng:

\[
f:\mathbb R^d\to\mathbb R.
\]

Chọn điểm khai triển:

\[
a=(a_1,a_2,\ldots,a_d)
\]

và điểm lân cận:

\[
x=(x_1,x_2,\ldots,x_d).
\]

Vectơ độ lệch từ \(a\) đến \(x\) là:

\[
h=x-a.
\]

Ta có:

\[
x=a+h.
\]

Độ lớn của độ lệch thường được đo bằng chuẩn Euclid:

\[
\|h\|=\sqrt{h_1^2+\cdots+h_d^2}.
\]

Mục tiêu của khai triển Taylor là mô tả \(f(a+h)\) bằng thông tin đạo hàm của \(f\) tại \(a\), khi \(\|h\|\) nhỏ.

## 2. Đạo hàm riêng, gradient và Hessian

### 2.1. Gradient

Nếu \(f\) có các đạo hàm riêng bậc một, gradient tại \(a\) là vectơ:

\[
\boxed{
\nabla f(a)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}(a)\\
\frac{\partial f}{\partial x_2}(a)\\
\vdots\\
\frac{\partial f}{\partial x_d}(a)
\end{bmatrix}.
}
\]

Gradient cho biết hướng tăng nhanh nhất tại điểm khả vi và độ lớn của tốc độ tăng theo hướng đó. Đạo hàm theo hướng của \(f\) theo vectơ đơn vị \(u\) là:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

Với độ lệch bất kỳ \(h\), phần tuyến tính trong khai triển Taylor là:

\[
\nabla f(a)^Th.
\]

### 2.2. Ma trận Hessian

Nếu các đạo hàm riêng bậc hai tồn tại, ma trận Hessian là:

\[
\boxed{
H_f(a)=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&\frac{\partial^2 f}{\partial x_1\partial x_2}
&\cdots\\
\frac{\partial^2 f}{\partial x_2\partial x_1}
&\frac{\partial^2 f}{\partial x_2^2}
&\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}_{x=a}.
}
\]

Hessian mô tả độ cong cục bộ của hàm. Nếu các đạo hàm riêng bậc hai liên tục trong một lân cận, các đạo hàm hỗn hợp bằng nhau và Hessian đối xứng:

\[
H_f(a)^T=H_f(a).
\]

Với độ lệch \(h\), dạng toàn phương:

\[
h^TH_f(a)h
\]

đóng góp vào số hạng bậc hai của khai triển.

## 3. Khai triển Taylor bậc một

Nếu \(f\) khả vi tại \(a\), ta có:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|).
}
\]

Ký hiệu \(o(\|h\|)\) là một đại lượng mà tỷ số của nó với \(\|h\|\) tiến về 0 khi \(h\to0\). Cụ thể, phần dư \(r_1(h)\) thỏa:

\[
\lim_{h\to0}\frac{r_1(h)}{\|h\|}=0.
\]

Đa thức:

\[
\boxed{
T_1(a+h)=f(a)+\nabla f(a)^Th
}
\]

được gọi là xấp xỉ tuyến tính hoặc đa thức Taylor bậc một tại \(a\).

### 3.1. Ý nghĩa hình học

Với hàm hai biến \(z=f(x,y)\), đồ thị là một mặt trong không gian ba chiều. Nếu gradient tồn tại và hàm khả vi tại \((a,b)\), xấp xỉ bậc một là mặt phẳng tiếp tuyến:

\[
z\approx f(a,b)
+f_x(a,b)(x-a)
+f_y(a,b)(y-b).
\]

Mặt phẳng này mô tả tốt hàm khi điểm \((x,y)\) ở đủ gần \((a,b)\).

### 3.2. Ví dụ bậc một

Xét:

\[
f(x,y)=x^2+xy+2y^2
\]

tại \(a=(1,1)\).

Giá trị hàm:

\[
f(1,1)=1+1+2=4.
\]

Các đạo hàm riêng:

\[
f_x=2x+y,\qquad f_y=x+4y.
\]

Tại \((1,1)\):

\[
\nabla f(1,1)=
\begin{bmatrix}3\\5\end{bmatrix}.
\]

Vậy xấp xỉ tuyến tính:

\[
\boxed{
f(x,y)\approx4+3(x-1)+5(y-1).
}
\]

Ví dụ, tại \((1.02,0.99)\), xấp xỉ cho:

\[
f(1.02,0.99)\approx4+3(0.02)+5(-0.01)=4.01.
\]

Giá trị này là ước lượng cục bộ; sai số phụ thuộc độ cong và khoảng cách đến điểm khai triển.

## 4. Khai triển Taylor bậc hai

Nếu \(f\) có các đạo hàm riêng bậc hai liên tục trong một lân cận của \(a\), khai triển bậc hai là:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h
+o(\|h\|^2).
}
\]

Đa thức Taylor bậc hai:

\[
\boxed{
T_2(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h.
}
\]

So với bậc một, số hạng Hessian mô tả độ cong của hàm theo mọi hướng. Khi gradient bằng 0, số hạng bậc hai thường là thành phần quyết định đầu tiên để phân tích hành vi quanh điểm dừng.

### 4.1. Viết rõ công thức cho hai biến

Với \(f(x,y)\), khai triển quanh \((a,b)\), đặt:

\[
h=x-a,\qquad k=y-b.
\]

Ta có:

\[
\begin{aligned}
f(x,y)\approx{}&
f(a,b)+f_x(a,b)h+f_y(a,b)k\\
&+\frac12\left(
f_{xx}(a,b)h^2
+2f_{xy}(a,b)hk
+f_{yy}(a,b)k^2
\right).
\end{aligned}
\]

Hệ số 2 trước số hạng hỗn hợp xuất hiện vì khi nhân \(h^THh\), hai phần tử đối xứng \(f_{xy}\) và \(f_{yx}\) cùng đóng góp.

### 4.2. Ví dụ bậc hai

Tiếp tục với:

\[
f(x,y)=x^2+xy+2y^2
\]

tại \((1,1)\).

Hessian:

\[
H_f(x,y)=
\begin{bmatrix}
2&1\\
1&4
\end{bmatrix}.
\]

Ma trận không phụ thuộc \(x,y\). Đa thức Taylor bậc hai:

\[
\begin{aligned}
T_2={}&4+3(x-1)+5(y-1)\\
&+\frac12\left[
2(x-1)^2
+2(x-1)(y-1)
+4(y-1)^2
\right].
\end{aligned}
\]

Vì hàm ban đầu là đa thức bậc hai, khai triển này chính xác tại mọi \((x,y)\), không chỉ gần \((1,1)\).

## 5. Công thức Taylor tổng quát bằng đa chỉ số

Để viết gọn khai triển bậc cao trong \(d\) biến, dùng **đa chỉ số** (multi-index):

\[
\alpha=(\alpha_1,\ldots,\alpha_d),
\qquad \alpha_i\in\mathbb Z_{\ge0}.
\]

Định nghĩa:

\[
|\alpha|=\alpha_1+\cdots+\alpha_d,
\]

\[
\alpha!=\alpha_1!\cdots\alpha_d!,
\qquad
h^\alpha=h_1^{\alpha_1}\cdots h_d^{\alpha_d}.
\]

Đạo hàm riêng bậc cao tương ứng:

\[
D^\alpha f
=\frac{\partial^{|\alpha|}f}
{\partial x_1^{\alpha_1}\cdots\partial x_d^{\alpha_d}}.
\]

Nếu \(f\) đủ trơn đến bậc \(m\), đa thức Taylor bậc \(m\) tại \(a\) là:

\[
\boxed{
T_m(a+h)=
\sum_{|\alpha|\le m}
\frac{D^\alpha f(a)}{\alpha!}h^\alpha.
}
\]

Đây là dạng tổng quát của công thức bậc một và bậc hai. Mỗi số hạng có tổng bậc của các biến không vượt quá \(m\).

## 6. Dạng theo đạo hàm hướng

Có thể suy ra Taylor nhiều biến bằng cách xét hàm một biến:

\[
g(t)=f(a+th),\qquad 0\le t\le1.
\]

Khi đó:

\[
g(0)=f(a),\qquad g(1)=f(a+h).
\]

Theo quy tắc dây chuyền:

\[
g'(t)=\nabla f(a+th)^Th.
\]

Đạo hàm bậc hai:

\[
g''(t)=h^TH_f(a+th)h.
\]

Do đó khai triển Taylor một biến của \(g\) tại \(t=0\) chính là khai triển Taylor nhiều biến của \(f\) theo hướng \(h\).

Ở bậc hai:

\[
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a+\theta h)h
\]

với một \(\theta\in(0,1)\), nếu các điều kiện của định lý giá trị trung bình Taylor được thỏa mãn trên đoạn nối \(a\) và \(a+h\). Đây là dạng phần dư Lagrange theo một điểm trung gian.

## 7. Phần dư Taylor và điều kiện trơn

Phần dư bậc \(m\) được định nghĩa:

\[
R_m(a,h)=f(a+h)-T_m(a+h).
\]

Nếu \(f\) có các đạo hàm đủ liên tục đến bậc \(m\), dạng Peano cho:

\[
R_m(a,h)=o(\|h\|^m)
\]

khi \(h\to0\), với điều kiện khả vi bậc \(m\) thích hợp. Nếu \(f\in C^{m+1}\) trên một lân cận và đoạn từ \(a\) đến \(a+h\) nằm trong miền đó, ta có dạng phần dư tích phân:

\[
\boxed{
R_m(a,h)=\frac1{m!}\int_0^1
(1-t)^m
D^{m+1}f(a+th)[h,\ldots,h]\,dt.
}
\]

Ở đây \(D^{m+1}f(z)[h,\ldots,h]\) là đạo hàm bậc \(m+1\) dưới dạng đa tuyến tính, áp dụng \(m+1\) lần vectơ \(h\).

### 7.1. Phần dư bậc một

Với \(f\in C^2\):

\[
R_1(a,h)=
\int_0^1(1-t)\,
h^TH_f(a+th)h\,dt.
\]

Nếu chuẩn toán tử của Hessian thỏa:

\[
\|H_f(z)\|_2\le M
\]

trên đoạn đang xét, thì:

\[
\begin{aligned}
|R_1(a,h)|
&\le\int_0^1(1-t)M\|h\|^2dt\\
&=\frac M2\|h\|^2.
\end{aligned}
\]

Vậy ta có ước lượng:

\[
\boxed{
|f(a+h)-f(a)-\nabla f(a)^Th|
\le\frac M2\|h\|^2.
}
\]

### 7.2. Phần dư bậc hai

Nếu đạo hàm bậc ba bị chặn theo chuẩn đa tuyến tính:

\[
\|D^3f(z)\|\le M_3
\]

trên đoạn nối \(a\) với \(a+h\), thì:

\[
\boxed{
|R_2(a,h)|\le\frac{M_3}{6}\|h\|^3.
}
\]

Hệ số \(1/6\) đến từ:

\[
\frac1{2!}\int_0^1(1-t)^2dt
=\frac12\cdot\frac13=\frac16.
\]

Ước lượng này cho biết sai số của xấp xỉ bậc hai giảm theo lập phương khoảng cách đến tâm nếu đạo hàm bậc ba được chặn.

## 8. Ví dụ khai triển quanh gốc tọa độ

Xét:

\[
f(x,y)=e^x\cos y
\]

quanh \((0,0)\).

Giá trị tại tâm:

\[
f(0,0)=1.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
e^x\cos y\\
-e^x\sin y
\end{bmatrix},
\qquad
\nabla f(0,0)=
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Hessian:

\[
H_f(x,y)=
\begin{bmatrix}
e^x\cos y&-e^x\sin y\\
-e^x\sin y&-e^x\cos y
\end{bmatrix}.
\]

Tại gốc:

\[
H_f(0,0)=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix}.
\]

Vì vậy:

\[
\boxed{
e^x\cos y
=1+x+\frac12(x^2-y^2)
+O\left((x^2+y^2)^{3/2}\right).
}
\]

Ký hiệu \(O(\|h\|^3)\) có nghĩa tồn tại hằng số \(C\) và bán kính \(\delta>0\) sao cho độ lớn phần dư không vượt \(C\|h\|^3\) khi \(\|h\|<\delta\).

Ví dụ này cũng có thể thu được bằng cách nhân hai chuỗi:

\[
e^x=1+x+\frac{x^2}{2}+O(x^3),
\]

\[
\cos y=1-\frac{y^2}{2}+O(y^4),
\]

rồi giữ các số hạng có tổng bậc không vượt quá 2.

## 9. Ước lượng cục bộ quanh điểm dừng

Điểm \(a\) là điểm dừng nếu:

\[
\nabla f(a)=0.
\]

Khai triển bậc hai khi đó có dạng:

\[
f(a+h)=f(a)+\frac12h^TH_f(a)h+o(\|h\|^2).
\]

Dấu của dạng toàn phương \(h^TH_f(a)h\) giúp phân loại cực trị cục bộ khi Hessian xác định:

- Nếu Hessian xác định dương, \(f\) có cực tiểu địa phương nghiêm ngặt tại \(a\).
- Nếu Hessian xác định âm, \(f\) có cực đại địa phương nghiêm ngặt tại \(a\).
- Nếu Hessian không xác định, \(a\) là điểm yên ngựa.
- Nếu Hessian bán xác định hoặc suy biến, kiểm tra bậc hai có thể chưa đủ kết luận.

### 9.1. Ví dụ cực tiểu

Xét:

\[
f(x,y)=x^2+2y^2.
\]

Tại \((0,0)\):

\[
\nabla f(0,0)=0,\qquad
H_f(0,0)=
\begin{bmatrix}2&0\\0&4\end{bmatrix}.
\]

Với mọi \(h=(h_1,h_2)\ne0\):

\[
h^TH_f(0,0)h=2h_1^2+4h_2^2>0.
\]

Hessian xác định dương, nên gốc là cực tiểu địa phương nghiêm ngặt; ở đây cũng là cực tiểu toàn cục.

### 9.2. Ví dụ điểm yên ngựa

Xét:

\[
g(x,y)=x^2-y^2.
\]

Tại gốc:

\[
\nabla g(0,0)=0,\qquad
H_g(0,0)=
\begin{bmatrix}2&0\\0&-2\end{bmatrix}.
\]

Dạng toàn phương:

\[
h^TH_g(0,0)h=2h_1^2-2h_2^2
\]

có thể dương hoặc âm tùy hướng. Vì Hessian không xác định, gốc là điểm yên ngựa.

## 10. Ước lượng thay đổi của hàm bằng Hessian

Giả sử Hessian bị chặn:

\[
\|H_f(z)\|_2\le M
\]

trong một lân cận chứa đoạn từ \(a\) đến \(x\). Khi đó:

\[
\boxed{
|f(x)-f(a)-\nabla f(a)^T(x-a)|
\le\frac M2\|x-a\|^2.
}
\]

Nếu \(a\) là điểm dừng, \(\nabla f(a)=0\), nên:

\[
\boxed{
|f(x)-f(a)|\le\frac M2\|x-a\|^2.
}
\]

Đây là một chặn cục bộ bậc hai. Nó hữu ích khi biết giới hạn độ cong nhưng không cần tính chính xác giá trị hàm tại mọi điểm.

Nếu Hessian gần như không đổi quanh \(a\), khai triển bậc hai thường cho xấp xỉ tốt hơn xấp xỉ tuyến tính. Nếu Hessian biến đổi mạnh, cần dùng lân cận nhỏ hơn hoặc một chặn phần dư thận trọng hơn.

## 11. Ứng dụng trong tối ưu hóa và học máy

### 11.1. Xấp xỉ hàm mất mát

Gọi \(L(\theta)\) là hàm mất mát theo vectơ tham số \(\theta\). Với một cập nhật nhỏ \(\Delta\theta\):

\[
\begin{aligned}
L(\theta+\Delta\theta)\approx{}&
L(\theta)+\nabla L(\theta)^T\Delta\theta\\
&+\frac12\Delta\theta^T
H_L(\theta)\Delta\theta.
\end{aligned}
\]

Số hạng gradient mô tả thay đổi tuyến tính; Hessian mô tả độ cong. Khai triển này là cơ sở để hiểu các phương pháp tối ưu bậc hai như Newton.

### 11.2. Phương pháp Newton nhiều biến

Nếu Hessian khả nghịch và dùng mô hình bậc hai quanh \(\theta\), điểm cực tiểu của mô hình xấp xỉ thỏa:

\[
\nabla L(\theta)+H_L(\theta)\Delta\theta=0.
\]

Do đó bước Newton:

\[
\boxed{
\Delta\theta=-H_L(\theta)^{-1}\nabla L(\theta).
}
\]

Trong thực tế, thường giải hệ tuyến tính thay vì tính nghịch đảo tường minh. Hessian không xác định dương hoặc gần suy biến có thể khiến bước Newton không phải hướng giảm hoặc nhạy với sai số; các biến thể có regularization hoặc line search xử lý những vấn đề này.

### 11.3. Truyền sai số đầu vào

Nếu đầu vào \(x\) có sai lệch nhỏ \(h\), khai triển bậc một cho:

\[
\Delta f\approx\nabla f(a)^Th.
\]

Nếu biết \(\|h\|\le\varepsilon\), bất đẳng thức Cauchy–Schwarz cho:

\[
|\Delta f|
\approx|\nabla f(a)^Th|
\le\|\nabla f(a)\|\varepsilon.
\]

Kết hợp với chặn Hessian:

\[
|f(a+h)-f(a)|
\le\|\nabla f(a)\|\varepsilon
+\frac M2\varepsilon^2.
\]

Đây là ước lượng cục bộ của ảnh hưởng sai số đầu vào lên đầu ra.

### 11.4. Xấp xỉ hình học và tính toán

Trong mô phỏng, đồ họa và xử lý tín hiệu, Taylor nhiều biến có thể xấp xỉ bề mặt hoặc hàm đáp ứng quanh một trạng thái. Các đạo hàm riêng mô tả độ nhạy theo từng biến, đạo hàm hỗn hợp mô tả tương tác giữa các biến, còn Hessian cho biết độ cong theo các hướng.

## 12. Lưu ý về điều kiện áp dụng

Khi dùng khai triển Taylor, cần kiểm tra:

1. Hàm được xác định trong một lân cận của điểm khai triển.
2. Các đạo hàm cần thiết tồn tại tại điểm và trên đoạn nối đến điểm đang xét.
3. Điều kiện liên tục của đạo hàm phù hợp với dạng phần dư muốn dùng.
4. Điểm cần xấp xỉ đủ gần tâm để phần dư được kiểm soát.
5. Nếu dùng chặn \(O(\|h\|^k)\), phải có hằng số chặn trên một lân cận cụ thể.

Khả vi riêng theo từng biến không tự động bảo đảm khả vi toàn phần. Để dùng xấp xỉ tuyến tính nhiều biến, cần tính khả vi của hàm tại điểm; để dùng các công thức Hessian và phần dư bậc cao, cần các giả thiết trơn tương ứng.

Ngoài ra, công thức Taylor nhiều biến ở đây áp dụng cho hàm vô hướng. Với hàm vectơ, có thể áp dụng cho từng thành phần hoặc dùng đạo hàm/Jacobian và đạo hàm bậc cao dạng tensor.

## 13. Quy trình lập khai triển Taylor

Với bài toán khai triển quanh \(a\):

1. Xác định số biến và điểm khai triển \(a\).
2. Tính \(f(a)\).
3. Tính gradient \(\nabla f(a)\).
4. Nếu cần bậc hai, tính Hessian \(H_f(a)\).
5. Thay \(h=x-a\) vào:
   \[
   T_1=f(a)+\nabla f(a)^Th,
   \]
   hoặc:
   \[
   T_2=T_1+\frac12h^TH_f(a)h.
   \]
6. Ghi rõ phần dư: \(o(\|h\|)\), \(o(\|h\|^2)\) hoặc một chặn \(O(\|h\|^3)\) theo giả thiết.
7. Nếu cần ước lượng sai số, tìm chặn cho Hessian hoặc đạo hàm bậc ba trên đoạn liên quan.
8. Kiểm tra độ gần của điểm và xem xấp xỉ có đủ chính xác cho mục đích hay không.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng công thức Taylor một biến cho nhiều biến mà không xét hướng | Độ lệch có nhiều thành phần và có số hạng hỗn hợp | Dùng gradient và Hessian |
| Bỏ số hạng \(f_{xy}hk\) | Bỏ qua tương tác giữa hai biến | Khai triển \(h^THh/2\) đầy đủ |
| Quên hệ số \(1/2\) ở bậc hai | Công thức Taylor có \(1/2!\) | Giữ đúng hệ số \(1/2\) |
| Dùng Hessian tại điểm khác điểm khai triển | Hệ số Taylor phải lấy tại tâm \(a\) | Tính mọi đạo hàm tại \(a\) |
| Nhầm \(o(\|h\|^2)\) với \(O(\|h\|^3)\) | Hai ký hiệu biểu thị mức kiểm soát khác nhau | Nêu đúng giả thiết trơn và chặn đạo hàm |
| Cho rằng đạo hàm riêng tồn tại là đủ | Có thể hàm không khả vi toàn phần | Kiểm tra khả vi và tính liên tục đạo hàm cần thiết |
| Dùng chặn Hessian ngoài lân cận đã kiểm soát | Hằng số \(M\) có thể không còn đúng | Xác định vùng chứa cả đoạn nối |
| Kết luận cực tiểu chỉ từ Hessian bán xác định dương | Kiểm tra bậc hai có thể không kết luận | Xét số hạng bậc cao hoặc phân tích trực tiếp |
| Coi xấp xỉ Taylor là đẳng thức chính xác | Phần dư thường khác 0 | Ghi rõ phần dư và miền xấp xỉ |
| Dùng bước Newton khi Hessian suy biến mà không xử lý | Không thể giải hệ Newton duy nhất hoặc bước không ổn định | Dùng regularization, line search hoặc phương pháp khác |

## 15. Bài tập tự kiểm tra

**Câu 1.** Viết công thức khai triển Taylor bậc một của \(f:\mathbb R^d\to\mathbb R\) tại \(a\).

**Câu 2.** Viết công thức khai triển Taylor bậc hai bằng gradient và Hessian.

**Câu 3.** Với \(f(x,y)=x^2+xy+y^2\), hãy tính gradient và Hessian tại \((1,1)\).

**Câu 4.** Viết khai triển Taylor bậc hai của \(f(x,y)=x^2+xy+2y^2\) quanh \((1,1)\).

**Câu 5.** Giải thích ý nghĩa của \(o(\|h\|^2)\).

**Câu 6.** Nếu \(\|H_f(z)\|_2\le M\) trên đoạn từ \(a\) đến \(a+h\), hãy nêu chặn sai số của xấp xỉ tuyến tính.

**Câu 7.** Nếu \(\|D^3f(z)\|\le M_3\), chặn phần dư bậc hai là bao nhiêu?

**Câu 8.** Tại điểm dừng, Hessian xác định dương cho biết điều gì?

**Câu 9.** Vì sao Hessian không xác định cho thấy điểm dừng là điểm yên ngựa?

**Câu 10.** Viết bước cập nhật Newton nhiều biến theo gradient và Hessian.

### Gợi ý đáp án

1. \(f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|)\).
2. \(f(a+h)=f(a)+\nabla f(a)^Th+\frac12h^TH_f(a)h+o(\|h\|^2)\).
3. \(\nabla f=(2x+y,x+2y)^T\), nên tại \((1,1)\) là \((3,3)^T\); Hessian \(\begin{bmatrix}2&1\\1&2\end{bmatrix}\).
4. \(T_2=4+3(x-1)+5(y-1)+\frac12[2(x-1)^2+2(x-1)(y-1)+4(y-1)^2]\).
5. Phần dư chia cho \(\|h\|^2\) tiến về 0 khi \(h\to0\).
6. \(|f(a+h)-f(a)-\nabla f(a)^Th|\le(M/2)\|h\|^2\).
7. \(|R_2(a,h)|\le(M_3/6)\|h\|^3\).
8. Điểm dừng là cực tiểu địa phương nghiêm ngặt.
9. Dạng toàn phương nhận cả giá trị dương và âm theo các hướng khác nhau, nên hàm tăng theo một số hướng và giảm theo hướng khác gần điểm đó.
10. \(\theta_{\text{new}}=\theta-H_L(\theta)^{-1}\nabla L(\theta)\), khi Hessian khả nghịch và bước Newton được áp dụng.

## Kết luận

Khai triển Taylor nhiều biến xấp xỉ một hàm quanh điểm \(a\) bằng giá trị hàm, gradient và các đạo hàm bậc cao tại điểm đó. Bậc một tạo xấp xỉ tuyến tính; bậc hai bổ sung dạng toàn phương của Hessian để mô tả độ cong. Phần dư Peano, Lagrange hoặc dạng tích phân cho biết điều kiện và mức sai số của xấp xỉ. Khi Hessian hoặc đạo hàm bậc ba bị chặn, ta có các ước lượng cục bộ định lượng, hữu ích cho tối ưu hóa, phân tích độ nhạy, truyền sai số và tính toán khoa học.
