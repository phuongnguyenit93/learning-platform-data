# Quy tắc dây chuyền với nhiều biến

Một đầu ra thường phụ thuộc vào nhiều đại lượng trung gian, và mỗi đại lượng trung gian lại phụ thuộc vào các đầu vào ban đầu. Khi một đầu vào thay đổi, ảnh hưởng của nó có thể truyền tới đầu ra qua nhiều đường khác nhau.

**Quy tắc dây chuyền nhiều biến** mô tả cách ghép các thay đổi đó. Ở dạng thành phần, ta nhân các đạo hàm dọc từng nhánh rồi cộng các đóng góp. Ở dạng ma trận, ta nhân các Jacobian theo đúng thứ tự của phép hợp.

Bài học dùng vectơ cột và Jacobian có hàng ứng với thành phần đầu ra, cột ứng với thành phần đầu vào. Quy ước này giúp kiểm tra kích thước và suy ra công thức truyền gradient một cách nhất quán.

## 1. Từ hàm một biến tới mạng phụ thuộc

Với hai hàm một biến, nếu \(z=f(u)\), \(u=g(t)\), quy tắc dây chuyền là:

\[
\frac{dz}{dt}=f'(g(t))g'(t).
\]

Nếu \(z\) phụ thuộc vào hai đại lượng \(x,y\), cả hai cùng thay đổi theo \(t\), thì mỗi đại lượng tạo một đóng góp:

\[
z(t)=f(x(t),y(t)).
\]

Dưới các giả thiết khả vi thích hợp:

\[
\boxed{\frac{dz}{dt}
=f_x(x(t),y(t))x'(t)
+f_y(x(t),y(t))y'(t).}
\]

Hai đạo hàm riêng của \(f\) được đánh giá tại **điểm trung gian** \((x(t),y(t))\), không tại một điểm tùy ý khác.

Ý nghĩa của từng tích:

- \(f_x\) đo tốc độ đầu ra theo biến trung gian \(x\), còn \(x'\) đo tốc độ của \(x\) theo \(t\).
- \(f_y y'\) là đóng góp tương tự qua nhánh \(y\).

Các ảnh hưởng bậc nhất được cộng lại vì vi phân của một hàm khả vi là ánh xạ tuyến tính.

## 2. Ví dụ một tham số làm hai biến cùng thay đổi

Cho:

\[
f(x,y)=x^2y+\sin y,
\qquad x(t)=t^2,
\qquad y(t)=e^t.
\]

Các đạo hàm riêng là:

\[
f_x=2xy,
\qquad f_y=x^2+\cos y.
\]

Các đạo hàm của biến trung gian:

\[
x'(t)=2t,
\qquad y'(t)=e^t.
\]

Thay đúng điểm \((t^2,e^t)\):

\[
\begin{aligned}
\frac{dz}{dt}
&=(2t^2e^t)(2t)
+(t^4+\cos(e^t))e^t\\
&=e^t\bigl(4t^3+t^4+\cos(e^t)\bigr).
\end{aligned}
\]

Có thể đối chiếu bằng cách thế trước:

\[
z(t)=t^4e^t+\sin(e^t),
\]

rồi dùng quy tắc tích và dây chuyền một biến.

Hai cách cho cùng kết quả. Cách qua biến trung gian thường thuận tiện hơn khi biểu thức sau khi thế rất lớn hoặc khi cần tái sử dụng các thành phần tính toán.

### 2.1. Đơn vị qua các nhánh

Nếu \(z\) có đơn vị đầu ra, \(x\) có đơn vị trung gian và \(t\) là thời gian, thì:

\[
\frac{\partial z}{\partial x}\frac{dx}{dt}
\]

có đơn vị đầu ra trên thời gian. Mỗi nhánh phải có cùng đơn vị cuối cùng để các đóng góp được cộng hợp lý.

## 3. Khi các biến trung gian phụ thuộc nhiều đầu vào

Đặt:

\[
x=x(u,v),\qquad y=y(u,v),
\qquad F(u,v)=f(x(u,v),y(u,v)).
\]

Khi lấy đạo hàm riêng theo \(u\), giữ \(v\) cố định nhưng vẫn phải tính ảnh hưởng của \(u\) lên cả \(x\) và \(y\):

\[
\boxed{F_u=f_xx_u+f_yy_u.}
\]

Tương tự:

\[
\boxed{F_v=f_xx_v+f_yy_v.}
\]

Trong các công thức này, \(f_x,f_y\) được đánh giá tại \((x(u,v),y(u,v))\).

### Ví dụ

Cho:

\[
f(x,y)=x^2+y^2,
\quad x=u^2+v,
\quad y=uv.
\]

Ta có:

\[
x_u=2u,\quad x_v=1,
\qquad y_u=v,\quad y_v=u.
\]

Do đó:

\[
F_u=2x(2u)+2yv
=4u(u^2+v)+2uv^2,
\]

\[
F_v=2x+2yu
=2(u^2+v)+2u^2v.
\]

Tại \((u,v)=(1,2)\), điểm trung gian là \((x,y)=(3,2)\), nên:

\[
F_u(1,2)=20,
\qquad F_v(1,2)=10.
\]

Lấy \(f_x\) tại \((1,2)\) thay vì \((3,2)\) sẽ dùng nhầm hệ tọa độ của hai tầng hàm.

## 4. Jacobian biểu diễn ánh xạ tuyến tính cục bộ

Với:

\[
g:U\subseteq\mathbb R^n\to\mathbb R^m,
\qquad g=(g_1,\ldots,g_m),
\]

Jacobian theo quy ước của bài là:

\[
\boxed{J_g(\mathbf x)
=\left[\frac{\partial g_i}{\partial x_j}(\mathbf x)\right]_{
1\le i\le m,\ 1\le j\le n}.}
\]

Kích thước là \(m\times n\): số hàng bằng số đầu ra, số cột bằng số đầu vào.

Nếu \(g\) khả vi tại \(\mathbf a\), thì với nhiễu nhỏ \(\mathbf h\):

\[
g(\mathbf a+\mathbf h)
=g(\mathbf a)+J_g(\mathbf a)\mathbf h
+o(\|\mathbf h\|).
\]

Một ma trận Jacobian nhân vectơ đầu vào \(n\) chiều để tạo xấp xỉ thay đổi đầu ra \(m\) chiều.

Với hàm vô hướng \(f:\mathbb R^m\to\mathbb R\), Jacobian là một hàng:

\[
J_f=\begin{pmatrix}f_{x_1}&\cdots&f_{x_m}\end{pmatrix}
=(\nabla f)^T,
\]

vì gradient trong bài được viết dưới dạng vectơ cột.

## 5. Quy tắc dây chuyền dạng ma trận

Cho:

\[
g:U\subseteq\mathbb R^n\to V\subseteq\mathbb R^m,
\]

\[
f:V\to\mathbb R^p.
\]

Giả sử \(g\) khả vi tại \(\mathbf a\), \(f\) khả vi tại \(g(\mathbf a)\), và các hàm được xác định trên các lân cận phù hợp. Khi đó \(F=f\circ g\) khả vi tại \(\mathbf a\), với:

\[
\boxed{J_F(\mathbf a)
=J_f(g(\mathbf a))J_g(\mathbf a).}
\]

Kích thước:

\[
\underbrace{J_f}_{p\times m}
\underbrace{J_g}_{m\times n}
=\underbrace{J_F}_{p\times n}.
\]

Ma trận bên phải tác động trước: nhiễu đầu vào đi qua \(J_g\), rồi thay đổi trung gian đi qua \(J_f\).

Không đảo thứ tự chỉ vì cả hai đều là đạo hàm. Phép nhân ma trận không nói chung giao hoán; đổi thứ tự còn có thể làm kích thước không phù hợp.

### 5.1. Công thức thành phần là tổng qua biến trung gian

Với thành phần \(F_i\) và đầu vào \(x_j\):

\[
\boxed{\frac{\partial F_i}{\partial x_j}(\mathbf a)
=\sum_{k=1}^m
\frac{\partial f_i}{\partial z_k}(g(\mathbf a))
\frac{\partial g_k}{\partial x_j}(\mathbf a).}
\]

Chỉ số \(k\) liệt kê các tọa độ trung gian. Đây chính là quy tắc nhân theo nhánh, cộng các nhánh được viết dưới dạng phép nhân ma trận.

## 6. Vì sao hai xấp xỉ tuyến tính ghép thành tích ma trận?

Đặt:

\[
\mathbf b=g(\mathbf a),
\qquad B=J_g(\mathbf a),
\qquad A=J_f(\mathbf b).
\]

Khả vi của \(g\) cho:

\[
g(\mathbf a+\mathbf h)-g(\mathbf a)
=B\mathbf h+\mathbf r(\mathbf h),
\qquad\mathbf r(\mathbf h)=o(\|\mathbf h\|).
\]

Gọi thay đổi trung gian là \(\mathbf k=B\mathbf h+\mathbf r(\mathbf h)\). Độ lớn \(\|\mathbf k\|\) được chặn bởi một hằng số nhân \(\|\mathbf h\|\) khi \(\mathbf h\) đủ nhỏ.

Khả vi của \(f\) cho:

\[
f(\mathbf b+\mathbf k)-f(\mathbf b)
=A\mathbf k+\mathbf s(\mathbf k),
\qquad\mathbf s(\mathbf k)=o(\|\mathbf k\|).
\]

Thay \(\mathbf k\) vào:

\[
F(\mathbf a+\mathbf h)-F(\mathbf a)
=AB\mathbf h+A\mathbf r(\mathbf h)+\mathbf s(\mathbf k).
\]

Hai hạng sau đều nhỏ hơn bậc nhất theo \(\|\mathbf h\|\). Vì vậy phần tuyến tính của hàm hợp là \(AB\), đúng với công thức Jacobian.

Lập luận này cũng giải thích vì sao chỉ có các đạo hàm riêng tại điểm chưa đủ: cần một phần dư được kiểm soát cho mọi nhiễu nhỏ, không chỉ trên từng trục tọa độ.

## 7. Ví dụ có Jacobian chữ nhật

Cho ánh xạ trong:

\[
g:\mathbb R^2\to\mathbb R^3,
\qquad g(u,v)=(u^2,uv,e^v),
\]

và ánh xạ ngoài:

\[
f:\mathbb R^3\to\mathbb R^2,
\qquad f(x,y,z)=(x+yz,xz).
\]

Ta muốn tính Jacobian của \(F=f\circ g\) tại \((u,v)=(1,1)\).

### Bước 1: Tính điểm trung gian

\[
g(1,1)=(1,1,e).
\]

### Bước 2: Tính hai Jacobian đúng điểm

\[
J_g(u,v)=\begin{pmatrix}
2u&0\\
v&u\\
0&e^v
\end{pmatrix},
\qquad
J_g(1,1)=\begin{pmatrix}2&0\\1&1\\0&e\end{pmatrix}.
\]

\[
J_f(x,y,z)=\begin{pmatrix}
1&z&y\\
z&0&x
\end{pmatrix},
\qquad
J_f(1,1,e)=\begin{pmatrix}1&e&1\\e&0&1\end{pmatrix}.
\]

### Bước 3: Nhân theo đúng thứ tự

\[
\boxed{J_F(1,1)
=\begin{pmatrix}1&e&1\\e&0&1\end{pmatrix}
\begin{pmatrix}2&0\\1&1\\0&e\end{pmatrix}
=\begin{pmatrix}2+e&2e\\2e&e\end{pmatrix}.}
\]

Tích có kích thước \((2\times3)(3\times2)=2\times2\), phù hợp với ánh xạ từ hai đầu vào tới hai đầu ra.

Nếu đảo thứ tự, ta được ma trận \(3\times3\), không thể là Jacobian của \(F:\mathbb R^2\to\mathbb R^2\).

Có thể đối chiếu từ:

\[
F(u,v)=(u^2+uve^v,\ u^2e^v).
\]

## 8. Công thức gradient của một hàm hợp vô hướng

Nếu \(g:\mathbb R^n\to\mathbb R^m\), \(f:\mathbb R^m\to\mathbb R\), thì:

\[
J_{f\circ g}=J_fJ_g.
\]

Lấy chuyển vị và dùng Jacobian của hàm vô hướng là hàng gradient:

\[
\boxed{\nabla(f\circ g)(\mathbf x)
=J_g(\mathbf x)^T\nabla f(g(\mathbf x)).}
\]

Kích thước là:

\[
(n\times m)(m\times1)=n\times1.
\]

Một gradient ở không gian trung gian được đưa về không gian đầu vào bằng **Jacobian chuyển vị**.

### Ví dụ

Cho:

\[
g(x,y)=(x+y,x-y),
\qquad f(z_1,z_2)=z_1^2+z_2^2.
\]

Ta có:

\[
J_g=\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad\nabla f(g(x,y))=
\begin{pmatrix}2(x+y)\\2(x-y)\end{pmatrix}.
\]

Do đó:

\[
\nabla(f\circ g)
=J_g^T\nabla f(g(x,y))
=\begin{pmatrix}4x\\4y\end{pmatrix}.
\]

Quả thực \((f\circ g)(x,y)=2x^2+2y^2\).

Không dùng \(J_g^{-1}\) thay cho \(J_g^T\). Quy tắc dây chuyền không đòi hỏi ánh xạ trong khả nghịch và còn áp dụng khi Jacobian chữ nhật hoặc thiếu hạng.

## 9. Khi có sự phụ thuộc trực tiếp vào tham số

Giả sử:

\[
z(t)=f(t,x(t),y(t)).
\]

Tham số \(t\) tác động trực tiếp lên đối số đầu tiên, đồng thời tác động qua \(x,y\). Vì vậy:

\[
\boxed{\frac{dz}{dt}
=f_t+f_xx'(t)+f_yy'(t),}
\]

với các đạo hàm riêng đều được đánh giá tại \((t,x(t),y(t))\).

### Ví dụ phân biệt đạo hàm riêng và đạo hàm toàn phần

Cho:

\[
f(t,x,y)=tx+y^2,
\qquad x(t)=t^2,
\qquad y(t)=\sin t.
\]

Đạo hàm riêng của biểu thức ngoài theo \(t\), khi giữ \(x,y\) cố định, là \(f_t=x\).

Nhưng đạo hàm của hàm hợp là:

\[
\frac{dz}{dt}
=x+t(2t)+2y\cos t
=3t^2+2\sin t\cos t.
\]

Nếu chỉ lấy \(f_t=t^2\), ta bỏ qua hai nhánh gián tiếp.

Có thể xem đây là một quy tắc ma trận bình thường bằng cách dùng ánh xạ trong \(g(t)=(t,x(t),y(t))\), có đạo hàm cột \((1,x',y')^T\).

## 10. Đồ thị tính toán và các nhánh dùng chung

Xét:

\[
u=x^2,
\qquad v=u+x,
\qquad L=uv.
\]

Một biến trung gian có thể tác động tới đầu ra theo nhiều đường:

```mermaid
graph LR
    X["x"] --> U["u = x²"]
    X --> V["v = u + x"]
    U --> V
    U --> L["L = u v"]
    V --> L
```

Các đạo hàm theo \(x\):

\[
u'=2x,
\qquad v'=2x+1,
\]

\[
\boxed{L'=u'v+uv'
=2xv+u(2x+1)=4x^3+3x^2.}
\]

Có ba đường đóng góp từ \(x\) tới \(L\):

| Đường phụ thuộc | Tích các đạo hàm cục bộ |
|---|---|
| \(x\to u\to L\) | \((2x)v\) |
| \(x\to v\to L\) | \(1\cdot u\) |
| \(x\to u\to v\to L\) | \((2x)\cdot1\cdot u\) |

Cộng ba tích được cùng kết quả. Bỏ một đường sẽ làm thiếu đóng góp; tính trùng cùng một đường cũng làm sai.

Cần phân biệt đạo hàm cục bộ của nút \(L=uv\), khi coi \(u,v\) độc lập, với ảnh hưởng tổng cộng của \(u\) qua cả nhánh trực tiếp tới \(L\) và nhánh qua \(v\).

## 11. Truyền thuận và truyền ngược là hai cách tổ chức cùng quy tắc

### 11.1. Truyền thuận một nhiễu đầu vào

Cho một vectơ nhiễu \(\dot{\mathbf x}\). Qua một tầng \(\mathbf z=g(\mathbf x)\), thay đổi bậc nhất là:

\[
\dot{\mathbf z}=J_g(\mathbf x)\dot{\mathbf x}.
\]

Qua nhiều tầng, ta lần lượt truyền vectơ nhiễu từ đầu vào tới đầu ra. Đây là cách tính tích Jacobian–vectơ mà không nhất thiết dựng toàn bộ tích ma trận.

Trong đồ thị ở trên, đặt \(\dot x=1\):

\[
\dot u=2x,
\quad\dot v=\dot u+\dot x,
\quad\dot L=v\dot u+u\dot v.
\]

### 11.2. Truyền ngược gradient của một đầu ra vô hướng

Ký hiệu \(\bar z\) là mức ảnh hưởng tổng cộng của biến trung gian \(z\) lên đầu ra vô hướng. Với tầng \(\mathbf z=g(\mathbf x)\):

\[
\boxed{\bar{\mathbf x}=J_g(\mathbf x)^T\bar{\mathbf z}.}
\]

Trong đồ thị dùng chung biến, các đóng góp từ các nhánh phải **cộng dồn**.

Với ví dụ \(u=x^2\), \(v=u+x\), \(L=uv\):

```text
khởi tạo các giá trị tích lũy bằng 0
bar_L = 1

qua nút L = u*v:
    bar_u += bar_L * v
    bar_v += bar_L * u

qua nút v = u + x:
    bar_u += bar_v
    bar_x += bar_v

qua nút u = x*x:
    bar_x += bar_u * 2*x
```

Kết quả:

\[
\bar x=u+2x(v+u)=4x^3+3x^2.
\]

Nếu ghi đè \(\bar u\) thay vì cộng dồn, ta đánh mất một nhánh. Dấu cộng trong quy tắc dây chuyền chính là lý do toán học cho thao tác tích lũy đó.

### 11.3. Liên hệ với vi phân tự động

Vi phân tự động áp dụng các quy tắc đạo hàm cục bộ trên đồ thị tính toán để truyền các tích Jacobian–vectơ hoặc Jacobian chuyển vị–vectơ. Nó khác với xấp xỉ đạo hàm bằng sai phân hữu hạn.

Truyền thuận phù hợp để tính ảnh hưởng của một số ít hướng đầu vào. Truyền ngược thường thuận lợi khi cần gradient của một đầu ra vô hướng theo nhiều đầu vào; các giá trị trung gian cần thiết phải được giữ hoặc tính lại theo cách tổ chức triển khai.

Dù không dùng bước sai phân, tính toán số vẫn có sai số làm tròn. Công cụ cũng không làm một hàm không khả vi trở thành khả vi; tại điểm gãy hoặc nhánh đặc biệt, giá trị trả về có thể phụ thuộc quy ước đạo hàm của phép toán.

## 12. Đổi tọa độ: một ứng dụng của quy tắc dây chuyền

Đặt tọa độ cực:

\[
x=r\cos\theta,
\qquad y=r\sin\theta,
\]

và \(F(r,\theta)=f(r\cos\theta,r\sin\theta)\). Khi \(f\) khả vi:

\[
\boxed{F_r=f_x\cos\theta+f_y\sin\theta,}
\]

\[
\boxed{F_\theta=-rf_x\sin\theta+rf_y\cos\theta.}
\]

Các đạo hàm của \(f\) được đánh giá tại điểm \((r\cos\theta,r\sin\theta)\).

Ví dụ \(f(x,y)=x^2+y^2\) cho \(F=r^2\). Hai công thức trả \(F_r=2r\), \(F_\theta=0\), đúng với việc giá trị chỉ phụ thuộc bán kính.

### 12.1. Đạo hàm theo góc không phải theo một đơn vị độ dài

Khi giữ \(r>0\) cố định và thay đổi góc, tốc độ chuyển động trong mặt phẳng theo tham số \(\theta\) có độ lớn \(r\). Vì vậy \(F_\theta\) là tốc độ theo một đơn vị góc, không phải theo một đơn vị độ dài cung.

Với các vectơ đơn vị cực \(\mathbf e_r=(\cos\theta,\sin\theta)\), \(\mathbf e_\theta=(-\sin\theta,\cos\theta)\), gradient Euclid có biểu diễn:

\[
\nabla f=F_r\mathbf e_r+\frac1rF_\theta\mathbf e_\theta,
\qquad r>0.
\]

Thừa số \(1/r\) phản ánh cách đo độ dài. Tại \(r=0\), góc không xác định duy nhất và công thức chia cho \(r\) không được áp dụng trực tiếp.

Quy tắc dây chuyền cho ánh xạ từ \((r,\theta)\) sang \((x,y)\) vẫn có thể được tính ở các điểm tham số phù hợp; sự suy biến tại gốc chủ yếu ngăn việc coi tọa độ cực như một hệ tọa độ ngược khả nghịch ở đó.

## 13. Đạo hàm cấp hai có thêm đóng góp từ độ cong của hàm trong

Giả sử \(f:\mathbb R^m\to\mathbb R\), \(g:\mathbb R^n\to\mathbb R^m\) có đạo hàm cấp hai liên tục. Với \(F=f\circ g\):

\[
\boxed{H_F
=J_g^TH_f(g)J_g
+\sum_{i=1}^m f_{z_i}(g)H_{g_i}.}
\]

Các ma trận được đánh giá tại điểm tương ứng. Hạng đầu truyền độ cong của hàm ngoài qua ánh xạ trong; hạng sau xuất phát từ độ cong của chính các thành phần \(g_i\).

Nếu \(g\) affine, mọi \(H_{g_i}=0\), nên chỉ còn \(J_g^TH_fJ_g\). Với hàm trong phi tuyến, không được mặc định bỏ tổng thứ hai.

### Ví dụ một biến để kiểm tra hạng bổ sung

Cho \(f(u)=u^2\), \(g(x)=x^2\), nên \(F(x)=x^4\). Công thức cho:

\[
F''(x)=f''(g(x))(g'(x))^2+f'(g(x))g''(x).
\]

Hai hạng lần lượt là:

\[
2(2x)^2=8x^2,
\qquad(2x^2)\cdot2=4x^2.
\]

Tổng bằng \(12x^2\), đúng với đạo hàm cấp hai của \(x^4\). Chỉ dùng hạng truyền Hessian sẽ cho sai kết quả.

Với một đường \(\gamma(t)\), công thức tương ứng là:

\[
\frac{d^2}{dt^2}f(\gamma(t))
=\gamma'(t)^TH_f(\gamma(t))\gamma'(t)
+\nabla f(\gamma(t))\cdot\gamma''(t).
\]

Sự thay đổi của hướng chuyển động cũng tạo đóng góp vào đạo hàm cấp hai.

## 14. Vì sao chỉ có đạo hàm riêng chưa đủ?

Xét:

\[
\phi(x,y)=
\begin{cases}
\dfrac{x^3}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Các đạo hàm riêng tại gốc tồn tại:

\[
\phi_x(0,0)=1,
\qquad\phi_y(0,0)=0.
\]

Nhưng với đường trong \(g(t)=(t,t)\):

\[
(\phi\circ g)(t)=\frac t2,
\]

nên đạo hàm của hàm hợp tại 0 bằng \(1/2\).

Nếu ghép các đạo hàm riêng tại gốc như thể \(\phi\) khả vi toàn phần, ta sẽ tính:

\[
\phi_x(0,0)\cdot1+\phi_y(0,0)\cdot1=1,
\]

sai với kết quả trực tiếp. Nguyên nhân là \(\phi\) không khả vi toàn phần tại gốc, nên không thỏa giả thiết của định lý dây chuyền dạng đó.

Đây không phải sự mâu thuẫn của quy tắc dây chuyền. Nó là ví dụ cho thấy phải phân biệt sự tồn tại của các đạo hàm riêng với một ánh xạ tuyến tính xấp xỉ hàm theo mọi nhiễu nhỏ.

Một điều kiện đủ thuận tiện trong các bài thông thường là các đạo hàm riêng liên tục trên những lân cận liên quan. Với đa thức, hàm mũ, lượng giác và các phép hợp có miền hợp lệ, điều kiện này thường được kiểm tra từ cấu trúc biểu thức.

## 15. Quy trình áp dụng và kiểm tra kích thước

Một lời giải có thể theo thứ tự:

1. Ghi rõ đầu vào ban đầu, các biến trung gian và đầu ra cuối cùng.
2. Kiểm tra miền: các đầu ra của hàm trong phải nằm trong miền của hàm ngoài.
3. Xác định điểm ở từng tầng trước khi thay số vào đạo hàm.
4. Kiểm tra điều kiện khả vi phù hợp.
5. Tính các đạo hàm riêng hoặc Jacobian cục bộ.
6. Nhân Jacobian theo chiều tác động lên nhiễu đầu vào; khi truyền gradient cột ngược, dùng chuyển vị.
7. Cộng mọi nhánh phụ thuộc, kể cả nhánh trực tiếp và nhánh qua biến dùng chung.
8. Kiểm tra kích thước và đối chiếu với biểu thức thế trực tiếp nếu biểu thức còn đơn giản.

Với nhiều tầng \(\mathbf x_1=g_1(\mathbf x_0),\ldots,\mathbf x_k=g_k(\mathbf x_{k-1})\), Jacobian toàn bộ là:

\[
J_{g_k}(\mathbf x_{k-1})\cdots
J_{g_2}(\mathbf x_1)J_{g_1}(\mathbf x_0).
\]

Mỗi ma trận dùng đúng đầu vào của tầng đó. Ký hiệu các điểm trung gian giúp tránh việc đánh giá mọi ma trận tại cùng một vectơ dù chúng sống trong các không gian khác nhau.

### 15.1. Đối chiếu số theo một hướng

Nếu đã có gradient của một đầu ra vô hướng, có thể đối chiếu tốc độ dự đoán \(\nabla F(\mathbf a)^T\mathbf v\) với sai phân trung tâm:

\[
\frac{F(\mathbf a+h\mathbf v)-F(\mathbf a-h\mathbf v)}{2h}.
\]

Hai vế phải dùng cùng vectơ \(\mathbf v\). Nếu chuẩn hóa một bên mà không chuẩn hóa bên kia, ta đang so hai tốc độ theo tham số khác nhau.

Phép đối chiếu này cần điểm lấy mẫu nằm trong miền và bước số học phù hợp. Nó hỗ trợ phát hiện lỗi triển khai nhưng không thay thế giả thiết khả vi hay chứng minh đúng với mọi đầu vào.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chỉ nhân một đạo hàm khi đầu ra phụ thuộc nhiều biến trung gian | Phải cộng đóng góp qua mọi biến trung gian. |
| Đánh giá đạo hàm hàm ngoài tại đầu vào ban đầu | Phải đánh giá tại đầu ra của hàm trong. |
| Tích Jacobian có thể đảo thứ tự | Ma trận tác động bên phải trước; thứ tự còn do kích thước quyết định. |
| Jacobian và gradient đều có cùng hướng hàng hoặc cột mặc định | Cần chọn quy ước; bài này dùng Jacobian theo đầu ra–đầu vào và gradient cột. |
| Truyền gradient ngược cần Jacobian nghịch đảo | Công thức dùng Jacobian chuyển vị, không yêu cầu khả nghịch. |
| Đạo hàm riêng theo tham số bằng đạo hàm của toàn hàm hợp | Phải tính thêm những nhánh phụ thuộc gián tiếp. |
| Biến trung gian dùng chung chỉ đóng góp một lần | Nó có thể tác động theo nhiều đường; cần cộng dồn các đóng góp. |
| Có các đạo hàm riêng tại điểm là đủ cho mọi quy tắc ma trận | Định lý cần khả vi toàn phần hoặc một điều kiện đủ phù hợp. |
| Hessian hàm hợp luôn chỉ là JᵀHJ | Hàm trong phi tuyến còn có các hạng Hessian của nó. |
| Đạo hàm theo góc bằng tốc độ theo độ dài cung | Cần tính tốc độ của đường tham số, chẳng hạn thừa số r trong tọa độ cực. |
| Vi phân tự động loại bỏ mọi vấn đề không trơn | Nó áp dụng quy tắc cục bộ và có thể dùng quy ước ở điểm không khả vi. |
| Một vài phép thử số chứng minh công thức đúng hoàn toàn | Chúng là đối chiếu; cấu trúc đạo hàm và giả thiết mới cho bảo đảm toán học. |

## 17. Bài tập tự kiểm tra

### Bài 1: Đường tham số

Cho \(f(x,y)=x^2+y^2\), \(x(t)=t\), \(y(t)=t^2\). Tính đạo hàm của hàm hợp tại \(t=1\).

**Đối chiếu:** \(2x x'+2y y'=2t+4t^3\), tại 1 bằng 6.

### Bài 2: Hai đầu vào

Cho \(f(x,y)=x^2y\), \(x=u+v\), \(y=u-v\). Tính \(F_u,F_v\) tại \((u,v)=(1,0)\).

**Đối chiếu:** Điểm trung gian là \((1,1)\). Có \(f_x=2\), \(f_y=1\), \(x_u=x_v=1\), \(y_u=1,y_v=-1\). Do đó \(F_u=3\), \(F_v=1\).

### Bài 3: Kích thước Jacobian

Nếu \(g:\mathbb R^4\to\mathbb R^3\), \(f:\mathbb R^3\to\mathbb R^2\), Jacobian của hàm hợp có kích thước nào và được nhân theo thứ tự nào?

**Đối chiếu:** \(J_f\) là \(2\times3\), \(J_g\) là \(3\times4\); tích \(J_f(g(\mathbf x))J_g(\mathbf x)\) là \(2\times4\).

### Bài 4: Gradient cột

Với \(g(x,y)=(x+y,x-y)\), \(f(z_1,z_2)=z_1^2+z_2^2\), tìm gradient của hàm hợp.

**Đối chiếu:** \(\nabla(f\circ g)=J_g^T\nabla f(g(x,y))=(4x,4y)^T\).

### Bài 5: Nhánh trực tiếp và gián tiếp

Cho \(f(t,x)=tx\), \(x(t)=t^2\). So sánh \(f_t\) với đạo hàm của \(f(t,x(t))\).

**Đối chiếu:** \(f_t=x\), nên sau khi thế bằng \(t^2\). Nhưng đạo hàm hàm hợp là \(f_t+f_xx'=t^2+t(2t)=3t^2\).

### Bài 6: Biến dùng chung

Với \(u=x^2\), \(v=u+x\), \(L=uv\), tìm \(dL/dx\).

**Đối chiếu:** \(L'=2xv+u(2x+1)=4x^3+3x^2\). Nhánh \(x\to u\to v\to L\) không được bỏ sót.

### Bài 7: Đổi tọa độ

Cho \(f(x,y)=x\), \(x=r\cos\theta\), \(y=r\sin\theta\). Tìm \(F_r,F_\theta\).

**Đối chiếu:** \(F=r\cos\theta\), nên \(F_r=\cos\theta\), \(F_\theta=-r\sin\theta\). Đạo hàm góc có thừa số \(r\).

### Bài 8: Hạng bổ sung ở cấp hai

Cho \(f(u)=u^2\), \(g(x)=x^2\). Vì sao \(f''(g(x))(g'(x))^2\) chưa là toàn bộ đạo hàm cấp hai của hàm hợp?

**Đối chiếu:** Hạng đó bằng \(8x^2\), nhưng còn \(f'(g(x))g''(x)=4x^2\). Tổng bằng \(12x^2\), phù hợp với \((x^4)''\).

## 18. Những điều cần nắm vững

Quy tắc dây chuyền ghép các xấp xỉ tuyến tính cục bộ. Với hàm hợp khả vi, Jacobian toàn bộ là tích Jacobian theo đúng thứ tự, với hàm ngoài được đánh giá tại đầu ra của hàm trong.

Dạng thành phần nhân đạo hàm theo từng nhánh và cộng qua mọi biến trung gian. Khi có nhánh dùng chung hoặc sự phụ thuộc trực tiếp vào tham số, phải giữ đầy đủ các đường tác động. Với gradient cột, truyền về đầu vào dùng Jacobian chuyển vị và cộng dồn các đóng góp.

Miền, điểm đánh giá, điều kiện khả vi và kích thước ma trận là những kiểm tra thiết yếu. Chúng giúp biến một công thức ký hiệu thành một phép tính đúng, đồng thời giải thích cấu trúc của đạo hàm theo đường, đổi tọa độ và vi phân tự động trong các hệ thống tính toán.