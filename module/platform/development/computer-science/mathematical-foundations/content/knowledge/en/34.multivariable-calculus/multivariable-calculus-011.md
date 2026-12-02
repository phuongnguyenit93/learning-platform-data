# Tích phân nhiều chiều và đổi biến

Tích phân một biến cộng dồn đóng góp trên một khoảng. Tích phân nhiều chiều làm điều tương tự trên một miền phẳng, một khối trong không gian hoặc một miền trong không gian nhiều chiều.

Khi miền có hình dạng phức tạp, chọn một hệ tọa độ phù hợp có thể biến nó thành một miền đơn giản. Nhưng phép đổi tọa độ thường làm thay đổi diện tích hoặc thể tích của từng phần tử nhỏ. **Định thức Jacobian** là hệ số điều chỉnh cần thiết để tổng tích lũy vẫn đúng.

Bài học chủ yếu dùng các hàm liên tục trên miền bị chặn có biên đủ đơn giản, như hữu hạn đoạn thẳng, cung hoặc mặt trơn. Khi chuyển sang miền vô hạn, điểm kỳ dị hoặc tích phân suy rộng, cần kiểm tra thêm các điều kiện hội tụ tương ứng.

## 1. Tích phân hai lớp là một tổng tích lũy theo diện tích

Cho miền \(D\subseteq\mathbb R^2\) và hàm \(f(x,y)\). Chia miền thành những phần nhỏ có diện tích \(\Delta A_i\), chọn một điểm \((x_i,y_i)\) trong mỗi phần, rồi xét tổng:

\[
\sum_i f(x_i,y_i)\Delta A_i.
\]

Khi phép chia đủ mịn và giới hạn phù hợp tồn tại, ta có tích phân hai lớp:

\[
\boxed{\iint_D f(x,y)\,dA.}
\]

Ý nghĩa tùy mô hình:

| Hàm được tích phân | Ý nghĩa của tích phân |
|---|---|
| \(f=1\) | Diện tích miền \(D\) |
| \(f\ge0\) là độ cao | Thể tích dưới mặt đồ thị và trên miền \(D\) |
| \(f\ge0\) là mật độ khối lượng trên diện tích | Khối lượng của một tấm |
| Mật độ xác suất | Xác suất trên miền thích hợp |
| \(f\) đổi dấu | Tổng tích lũy có dấu |

Ký hiệu \(dA\) nhấn mạnh việc cộng theo diện tích. Trong tọa độ Descartes, nó được viết \(dx\,dy\) hoặc \(dy\,dx\) khi biểu diễn bằng tích phân lặp.

Một tích phân có dấu không tự động là thể tích hình học không âm. Nếu muốn tổng theo độ lớn của một hàm đổi dấu, cần xét \(|f|\) khi thích hợp.

## 2. Tích phân lặp trên hình chữ nhật

Cho:

\[
D=[a,b]\times[c,d].
\]

Nếu \(f\) liên tục trên hình chữ nhật, định lý Fubini cho:

\[
\boxed{\iint_D f(x,y)\,dA
=\int_a^b\left(\int_c^d f(x,y)\,dy\right)dx,}
\]

và cũng bằng:

\[
\boxed{\int_c^d\left(\int_a^b f(x,y)\,dx\right)dy.}
\]

Tích phân trong được tính trước. Khi tích phân theo \(y\), coi \(x\) như tham số cố định; sau đó tích phân kết quả theo \(x\).

### Ví dụ

\[
\begin{aligned}
\int_0^2\int_0^1(x+y)\,dy\,dx
&=\int_0^2\left[xy+\frac{y^2}{2}\right]_{y=0}^{y=1}dx\\
&=\int_0^2\left(x+\frac12\right)dx\\
&=3.
\end{aligned}
\]

Đổi thứ tự trên cùng hình chữ nhật cũng cho 3. Điều được đổi là cách cộng dồn các lát, không phải miền hay hàm.

### 2.1. Điều kiện để đổi thứ tự

Liên tục trên miền bị chặn với biên đơn giản là một điều kiện đủ thuận tiện trong các ví dụ cơ bản.

Trong các phiên bản tổng quát hơn, **khả tích tuyệt đối**, tức tích phân của \(|f|\) hữu hạn, là điều kiện quan trọng để đổi thứ tự bằng Fubini. Với hàm không âm và các giả thiết khả đo thích hợp, định lý Tonelli cho phép đổi thứ tự cả khi giá trị là \(+\infty\); kết quả vô hạn không trở thành một tích phân hữu hạn vì đã đổi thứ tự.

Không dùng khẩu hiệu “thích đổi thứ tự thế nào cũng được” cho hàm có điểm kỳ dị hoặc các tích phân chỉ hội tụ theo một cách riêng.

## 3. Miền có cận phụ thuộc biến

Nếu miền có dạng:

\[
D=\{(x,y):a\le x\le b,
\ \phi_1(x)\le y\le\phi_2(x)\},
\]

thì:

\[
\boxed{\iint_D f\,dA
=\int_a^b\int_{\phi_1(x)}^{\phi_2(x)}f(x,y)\,dy\,dx.}
\]

Cận trong theo \(y\) có thể phụ thuộc \(x\), vì \(x\) đang được giữ cố định khi lấy một lát đứng.

Nếu miền được mô tả bằng các lát ngang:

\[
D=\{(x,y):c\le y\le d,
\ \psi_1(y)\le x\le\psi_2(y)\},
\]

thì dùng:

\[
\iint_D f\,dA
=\int_c^d\int_{\psi_1(y)}^{\psi_2(y)}f(x,y)\,dx\,dy.
\]

Đổi thứ tự thường phải viết lại cận từ bất đẳng thức của miền. Không chỉ đổi \(dx\,dy\) mà giữ nguyên một hệ cận vốn dành cho thứ tự khác.

### Ví dụ miền tam giác

Với:

\[
D=\{x\ge0,\ y\ge0,\ x+y\le1\},
\]

một cách viết là:

\[
\int_0^1\int_0^{1-x}f(x,y)\,dy\,dx.
\]

Thứ tự ngược là:

\[
\int_0^1\int_0^{1-y}f(x,y)\,dx\,dy.
\]

Nếu biên phức tạp hơn, có thể cần chia miền thành nhiều phần để mỗi phần có cận đơn giản.

## 4. Đổi thứ tự để làm phép tính dễ hơn

Xét:

\[
I=\int_0^1\int_x^1 e^{y^2}\,dy\,dx.
\]

Miền là:

\[
D=\{(x,y):0\le x\le y\le1\}.
\]

Theo lát đứng, \(x\) chạy từ 0 đến 1 và \(y\) chạy từ \(x\) đến 1. Theo lát ngang, \(y\) chạy từ 0 đến 1 và \(x\) chạy từ 0 đến \(y\).

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 450 300" role="img" aria-labelledby="triangle-title triangle-desc">
  <title id="triangle-title">Miền tam giác không nhỏ hơn x và không lớn hơn một theo tọa độ y</title>
  <desc id="triangle-desc">Miền không nhỏ hơn không theo x, với x không lớn hơn y và y không lớn hơn một. Một lát đứng đi từ y bằng x tới y bằng một; một lát ngang đi từ x bằng không tới x bằng y.</desc>
  <rect width="450" height="300" fill="#ffffff"/>
  <path d="M80 240L80 60L260 60Z" fill="#dbeafe" stroke="#2563eb" stroke-width="2"/>
  <rect x="148" y="60" width="8" height="108" fill="#f59e0b" fill-opacity="0.65"/>
  <rect x="80" y="128" width="108" height="8" fill="#dc2626" fill-opacity="0.55"/>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M50 240H295M80 270V30M290 236L295 240L290 244M76 35L80 30L84 35"/>
  </g>
  <g font-family="sans-serif" font-size="13" fill="#334155">
    <text x="64" y="258">0</text><text x="255" y="258">1</text><text x="61" y="64">1</text><text x="305" y="245">x</text><text x="92" y="30">y</text>
    <text x="271" y="64">y = 1</text><text x="204" y="153" fill="#2563eb">y = x</text>
    <text x="305" y="105" fill="#b45309">Lát đứng</text><text x="305" y="135" fill="#dc2626">Lát ngang</text>
    <text x="130" y="285">D: 0 ≤ x ≤ y ≤ 1</text>
  </g>
</svg>

Hàm liên tục trên miền, nên đổi thứ tự được:

\[
\begin{aligned}
I
&=\int_0^1\int_0^y e^{y^2}\,dx\,dy\\
&=\int_0^1 ye^{y^2}\,dy\\
&=\frac12[e^{y^2}]_0^1
=\frac{e-1}{2}.
\end{aligned}
\]

Tích phân trong ban đầu theo \(y\) không có một nguyên hàm sơ cấp quen thuộc cần dùng ở đây. Sau khi đổi lát, tích phân trong theo \(x\) chỉ nhân với độ dài \(y\), rồi một phép đổi biến một chiều hoàn tất phép tính.

## 5. Đổi thứ tự khác với đổi tọa độ

Đổi thứ tự tích phân giữ nguyên các tọa độ \(x,y\), nhưng thay cách lấy lát trên cùng miền.

Đổi tọa độ giới thiệu biến mới:

\[
\boxed{(x,y)=T(u,v)
=(x(u,v),y(u,v)).}
\]

Ta chọn một miền tham số \(D\) sao cho ảnh của nó là miền ban đầu \(\Omega=T(D)\). Khi đó phải đổi:

1. Hàm: \(f(x,y)\) thành \(f(T(u,v))\).
2. Miền: \(\Omega\) thành miền \(D\) trong biến mới.
3. Phần tử diện tích: thêm hệ số biến dạng diện tích.

Chỉ thế công thức \(x,y\) vào hàm mà giữ \(du\,dv\) không có hệ số thường làm sai tổng tích lũy.

## 6. Jacobian và hệ số diện tích cục bộ

Jacobian của phép đổi tọa độ là:

\[
\boxed{J_T(u,v)=
\begin{pmatrix}
\partial x/\partial u&\partial x/\partial v\\
\partial y/\partial u&\partial y/\partial v
\end{pmatrix}.}
\]

Gần một điểm tham số, hai cạnh nhỏ theo \(u,v\) được biến gần đúng thành:

\[
T_u\,\Delta u,
\qquad T_v\,\Delta v.
\]

Chúng sinh một hình bình hành có diện tích gần bằng:

\[
\boxed{|\det J_T(u,v)|\,\Delta u\,\Delta v.}
\]

Vì vậy:

\[
\boxed{dA=\left|\frac{\partial(x,y)}{\partial(u,v)}\right|du\,dv.}
\]

Trị tuyệt đối là cần thiết. Định thức âm biểu thị đảo hướng của hệ tọa độ, không tạo diện tích âm.

Ví dụ \(T(u,v)=(v,u)\) có định thức -1. Nó đổi chỗ hai trục nhưng giữ diện tích; hệ số phải là 1.

Trong nhiều chiều, \(|\det J_T|\) đóng vai trò hệ số thể tích cục bộ tương tự.

## 7. Công thức đổi biến và các giả thiết

Trong một phiên bản đủ thuận tiện, \(T\) là ánh xạ khả vi liên tục giữa các miền mở cùng số chiều, một–một, có nghịch đảo khả vi liên tục. Với miền \(D\) và hàm đủ điều kiện khả tích, đặt \(\Omega=T(D)\). Khi đó:

\[
\boxed{\iint_\Omega f(x,y)\,dx\,dy
=\iint_D f(T(u,v))|\det J_T(u,v)|\,du\,dv.}
\]

Trong các ví dụ cơ bản, ta thường kiểm tra:

- Phép đổi biến mô tả đúng miền và không đếm lặp phần trong.
- Các đạo hàm liên tục và định thức khác 0 ở phần trong dùng để đổi biến.
- Hàm và miền thỏa các điều kiện khả tích đang xét.
- Những biên hoặc tập ngoại lệ được bỏ qua không ảnh hưởng tích phân, chẳng hạn hữu hạn cung có diện tích bằng 0 với hàm bị chặn.

Tọa độ cực có thể suy biến tại gốc và trùng ở đường nối góc 0 với \(2\pi\). Ta có thể bỏ những tập diện tích bằng 0 đó, áp dụng định lý trên phần trong một–một, rồi khôi phục miền tích phân nếu hàm và tích phân cho phép.

### 7.1. Dùng đúng chiều Jacobian

Nếu đang thay \((x,y)=T(u,v)\), hệ số trong tích phân theo \(u,v\) là:

\[
\left|\frac{\partial(x,y)}{\partial(u,v)}\right|.
\]

Nếu đã tính Jacobian của ánh xạ ngược, dùng quan hệ:

\[
\left|\frac{\partial(x,y)}{\partial(u,v)}\right|
=\frac1{\left|\dfrac{\partial(u,v)}{\partial(x,y)}\right|}
\]

tại các điểm tương ứng, khi ánh xạ khả nghịch và định thức khác 0.

Không lấy nhầm hệ số nghịch đảo chỉ vì tên “Jacobian” giống nhau.

## 8. Ví dụ biến đổi tuyến tính một hình vuông

Cho:

\[
x=2u+v,
\qquad y=u+3v,
\qquad0\le u,v\le1.
\]

Hình vuông đơn vị được biến thành hình bình hành \(\Omega\) có các đỉnh:

\[
(0,0),\ (2,1),\ (3,4),\ (1,3).
\]

Jacobian là:

\[
J_T=\begin{pmatrix}2&1\\1&3\end{pmatrix},
\qquad\det J_T=6-1=5.
\]

Vì vậy diện tích hình bình hành là:

\[
\iint_\Omega1\,dA
=\int_0^1\int_0^1 5\,du\,dv=5.
\]

Bây giờ tính tích phân của \(f(x,y)=x+y\). Trong biến mới:

\[
x+y=3u+4v.
\]

Do đó:

\[
\begin{aligned}
\iint_\Omega(x+y)\,dA
&=\int_0^1\int_0^1(3u+4v)5\,du\,dv\\
&=5\left(\frac32+2\right)=\frac{35}{2}.
\end{aligned}
\]

Nếu quên hệ số 5, ta sẽ tính một tổng theo diện tích của hình vuông tham số thay vì diện tích thật của hình bình hành.

## 9. Tọa độ cực và hệ số r

Phép đổi tọa độ cực:

\[
x=r\cos\theta,
\qquad y=r\sin\theta.
\]

Jacobian theo thứ tự \((r,\theta)\):

\[
J_T=
\begin{pmatrix}
\cos\theta&-r\sin\theta\\
\sin\theta&r\cos\theta
\end{pmatrix}.
\]

Định thức bằng:

\[
r\cos^2\theta+r\sin^2\theta=r.
\]

Với \(r\ge0\):

\[
\boxed{dA=r\,dr\,d\theta.}
\]

Về hình học, một mảnh nhỏ có chiều rộng bán kính \(\Delta r\), chiều dài cung gần bằng \(r\Delta\theta\), nên diện tích gần \(r\Delta r\Delta\theta\).

### 9.1. Diện tích hình tròn

Với hình tròn bán kính \(R>0\):

\[
0\le r\le R,
\qquad0\le\theta<2\pi.
\]

Do đó:

\[
\operatorname{Area}=\int_0^{2\pi}\int_0^Rr\,dr\,d\theta
=\pi R^2.
\]

Việc lấy hoặc bỏ riêng một đường nối góc và điểm gốc không đổi diện tích hay tích phân của một hàm liên tục trên hình tròn.

### 9.2. Một tích phân đối xứng tâm

Trên \(\Omega=\{x^2+y^2\le R^2\}\), tính:

\[
I=\iint_\Omega(x^2+y^2)\,dA.
\]

Vì \(x^2+y^2=r^2\):

\[
\begin{aligned}
I&=\int_0^{2\pi}\int_0^Rr^2\cdot r\,dr\,d\theta\\
&=2\pi\frac{R^4}{4}
=\frac{\pi R^4}{2}.
\end{aligned}
\]

Hệ số \(r\) của phần tử diện tích khác với \(r^2\) đến từ hàm. Cả hai đều phải được giữ.

Nếu các tọa độ có đơn vị độ dài, hàm \(x^2+y^2\) có đơn vị độ dài bình phương và diện tích cũng vậy. Kết quả theo \(R^4\) phù hợp với đơn vị tổng tích lũy.

### 9.3. Miền không phải toàn bộ hình tròn

Với một hình quạt, vành khăn hoặc miền có biên \(r=R(\theta)\), cận phải phản ánh đúng hình dạng:

\[
\theta_1\le\theta\le\theta_2,
\qquad r_1(\theta)\le r\le r_2(\theta).
\]

Không dùng mặc định góc từ 0 đến \(2\pi\) nếu miền chỉ chiếm một phần mặt phẳng.

## 10. Đổi biến cho ellipse

Xét miền ellipse:

\[
\Omega=\left\{(x,y):\frac{x^2}{a^2}+\frac{y^2}{b^2}\le1\right\},
\qquad a,b>0.
\]

Dùng:

\[
x=au,\qquad y=bv.
\]

Miền mới là hình tròn đơn vị \(u^2+v^2\le1\), với hệ số diện tích \(ab\). Vì vậy:

\[
\operatorname{Area}(\Omega)=ab\pi.
\]

Có thể ghép thêm tọa độ cực:

\[
x=ar\cos\theta,
\qquad y=br\sin\theta,
\]

cho:

\[
\boxed{dA=ab\,r\,dr\,d\theta.}
\]

Hệ số \(ab\) đến từ co giãn theo hai trục, còn \(r\) đến từ tọa độ cực. Đây là một ví dụ các hệ số thể tích được nhân khi ghép các phép đổi biến.

## 11. Tích phân ba lớp và các hệ tọa độ thường dùng

Với khối \(\Omega\subseteq\mathbb R^3\):

\[
\iiint_\Omega f(x,y,z)\,dV
\]

cộng dồn theo thể tích. Hàm 1 cho thể tích khối; một mật độ khối lượng không âm cho tổng khối lượng.

Nếu \((x,y,z)=T(u,v,w)\) thỏa các điều kiện đổi biến tương ứng:

\[
\boxed{dV=|\det J_T(u,v,w)|\,du\,dv\,dw.}
\]

### 11.1. Tọa độ trụ

\[
x=r\cos\theta,
\quad y=r\sin\theta,
\quad z=z.
\]

Phần tử thể tích là:

\[
\boxed{dV=r\,dr\,d\theta\,dz.}
\]

Với khối trụ bán kính \(R\), chiều cao \(H\):

\[
\operatorname{Vol}
=\int_0^H\int_0^{2\pi}\int_0^Rr\,dr\,d\theta\,dz
=\pi R^2H.
\]

### 11.2. Tọa độ cầu

Bài này dùng \(\rho\) là khoảng cách tới gốc, \(\phi\) là góc tính từ trục \(z\) dương, \(\theta\) là góc quanh trục \(z\):

\[
x=\rho\sin\phi\cos\theta,
\]

\[
y=\rho\sin\phi\sin\theta,
\qquad z=\rho\cos\phi.
\]

Với \(\rho\ge0\), \(0\le\phi\le\pi\):

\[
\boxed{dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta.}
\]

Thể tích quả cầu bán kính \(R\):

\[
\begin{aligned}
\operatorname{Vol}
&=\int_0^{2\pi}\int_0^\pi\int_0^R
\rho^2\sin\phi\,d\rho\,d\phi\,d\theta\\
&=(2\pi)\cdot2\cdot\frac{R^3}{3}
=\frac{4\pi R^3}{3}.
\end{aligned}
\]

Tên các góc có thể đổi vai trò giữa các tài liệu. Công thức phải được đọc cùng định nghĩa tọa độ, thay vì nhớ riêng một ký hiệu \(\sin\phi\) không có ngữ cảnh.

## 12. Một–một và nguy cơ đếm trùng miền

Trị tuyệt đối của định thức chỉ sửa dấu diện tích; nó không tự sửa việc một điểm ảnh có nhiều tiền ảnh.

Ví dụ:

\[
T(u,v)=(u^2,v),
\qquad -1\le u\le1,\quad0\le v\le1.
\]

Ảnh là hình vuông \([0,1]\times[0,1]\), diện tích 1. Nhưng hầu hết các điểm với \(x>0\) có hai tiền ảnh \(u=\sqrt x\) và \(u=-\sqrt x\).

Nếu áp dụng máy móc công thức một–một trên toàn miền tham số:

\[
\int_0^1\int_{-1}^1|2u|\,du\,dv=2,
\]

ta đã đếm hai lần diện tích. Hạn chế \(0\le u\le1\) sẽ cho một lần phủ và kết quả 1.

Tương tự, dùng tọa độ cực với góc chạy từ 0 đến \(4\pi\) phủ hình tròn hai lần. Dù định thức dương khi \(r>0\), tính một–một toàn cục vẫn không thỏa.

Vì vậy định thức khác 0 là thông tin khả nghịch cục bộ, không đủ một mình để kết luận ánh xạ không phủ lặp trên toàn miền đang dùng.

## 13. Điểm kỳ dị và việc đổi thứ tự không hợp lệ

Với một hàm liên tục trên miền bị chặn có biên đơn giản, các bước Fubini ở trên an toàn theo giả thiết. Khi có kỳ dị, hai phép tích phân lặp có thể không mô tả cùng một tổng hữu hạn theo diện tích.

Xét ngoài gốc:

\[
f(x,y)=\frac{x^2-y^2}{(x^2+y^2)^2},
\qquad0\le x,y\le1.
\]

Với \(x>0\) cố định:

\[
\int_0^1 f(x,y)\,dy
=\left[\frac{y}{x^2+y^2}\right]_0^1
=\frac1{1+x^2}.
\]

Do đó cách lấy giới hạn lặp tương ứng cho:

\[
\lim_{\varepsilon\to0^+}
\int_\varepsilon^1\left(\int_0^1f(x,y)\,dy\right)dx
=\frac\pi4.
\]

Ngược lại, với \(y>0\):

\[
\int_0^1 f(x,y)\,dx
=-\left[\frac{x}{x^2+y^2}\right]_0^1
=-\frac1{1+y^2},
\]

nên thứ tự lặp còn lại cho \(-\pi/4\).

Hàm không khả tích tuyệt đối gần gốc. Trong tọa độ cực, trị tuyệt đối của hàm nhân diện tích chứa thừa số \(|\cos(2\theta)|\,dr/r\), tạo phân kỳ theo bán kính.

Ví dụ không phủ nhận Fubini; nó không thỏa giả thiết hội tụ cần thiết để dùng kết luận đổi thứ tự. Khi gặp kỳ dị, phải xác định rõ tích phân nào đang được định nghĩa và kiểm tra hội tụ trước khi biến đổi.

## 14. Mật độ và lấy mẫu đều trong hình tròn

Đổi tọa độ cũng đổi mật độ theo phần tử thể tích. Nếu \((X,Y)=T(U,V)\) với phép đổi biến một–một phù hợp, mật độ trong biến mới là:

\[
\boxed{p_{U,V}(u,v)
=p_{X,Y}(T(u,v))|\det J_T(u,v)|.}
\]

Điều này bảo đảm tổng xác suất trên hai miền tương ứng bằng nhau.

### Ví dụ phân bố đều theo diện tích

Trong hình tròn đơn vị, mật độ Descartes đều là \(1/\pi\). Theo tọa độ cực:

\[
p_{R,\Theta}(r,\theta)=\frac r\pi,
\qquad0\le r\le1,\quad0\le\theta<2\pi.
\]

Tích phân theo góc cho mật độ bán kính:

\[
p_R(r)=2r.
\]

Vì vậy bán kính không có phân bố đều trên \([0,1]\). Các vành ở xa tâm có diện tích lớn hơn nên cần nhận nhiều xác suất hơn.

Có thể thấy trực tiếp:

\[
P(R\le r)=\frac{\pi r^2}{\pi}=r^2.
\]

Nếu \(U,V\) độc lập và đều trên \([0,1]\), một cách lấy mẫu đều theo diện tích là:

\[
\boxed{R=\sqrt U,\qquad\Theta=2\pi V,}
\]

rồi đặt \(X=R\cos\Theta\), \(Y=R\sin\Theta\).

Lấy \(R=U\) và góc đều sẽ không cho phân bố đều theo diện tích. Đây là một hệ quả trực tiếp của hệ số Jacobian \(r\), có ý nghĩa trong mô phỏng và đồ họa máy tính.

## 15. Tính gần đúng và chi phí theo số chiều

Khi không có công thức nguyên hàm thuận tiện, có thể xấp xỉ tích phân bằng tổng trên lưới. Sau đổi biến, một tổng mẫu có dạng:

\[
\sum_{i,j}
f(T(u_i,v_j))|\det J_T(u_i,v_j)|
\Delta u\Delta v.
\]

Phải giữ cả hệ số Jacobian trong hàm đang được cộng. Nếu miền tham số không là hình chữ nhật, còn phải lấy đúng các ô hoặc điểm thuộc miền, hoặc chia miền thành các phần thích hợp.

```text
total = 0
for mỗi ô tham số thuộc phép chia của D:
    chọn điểm đại diện u trong ô
    x = T(u)
    weight = abs(det(J_T(u))) * thể tích ô
    total += f(x) * weight
return total
```

Đây là một mô tả tổng Riemann. Chất lượng xấp xỉ phụ thuộc độ mịn, độ trơn, miền và cách xử lý biên hoặc kỳ dị.

Nếu dùng \(k\) điểm theo mỗi tọa độ trong \(d\) chiều, lưới tích đầy đủ có khoảng \(k^d\) điểm. Chi phí tăng nhanh theo số chiều. Đổi tọa độ có thể làm miền hoặc hàm đơn giản hơn, nhưng không tự loại bỏ khó khăn đó.

Các phương pháp lấy mẫu còn cần phân bố mẫu đúng hoặc trọng số hiệu chỉnh đúng. Mẫu đều trong miền tham số không tự trở thành mẫu đều trong miền ảnh nếu Jacobian không hằng.

Có thể dùng các kiểm tra như tích phân hàm 1 để đối chiếu diện tích, thể tích đã biết, kiểm tra đơn vị và so sánh hai cách mô tả cùng miền. Những đối chiếu này giúp phát hiện thiếu Jacobian hoặc đếm trùng, nhưng không thay thế việc xác định đúng giả thiết toán học.

## 16. Quy trình chọn miền và đổi biến

1. Xác định chính xác miền gốc, biên và các điểm kỳ dị của hàm.
2. Chọn thứ tự lấy lát hoặc hệ tọa độ dựa vào hình dạng miền và biểu thức tích phân.
3. Nếu chỉ đổi thứ tự, viết lại toàn bộ cận từ bất đẳng thức miền.
4. Nếu đổi tọa độ, viết rõ ánh xạ từ biến mới sang biến cũ.
5. Tìm miền tham số và kiểm tra mức độ phủ, tránh đếm trùng phần trong.
6. Tính Jacobian đúng chiều, lấy trị tuyệt đối của định thức.
7. Thay đồng thời hàm, miền và phần tử diện tích hoặc thể tích.
8. Kiểm tra điều kiện khả tích, đặc biệt ở biên vô hạn hoặc điểm kỳ dị.
9. Thực hiện phép tính rồi đối chiếu dấu, đơn vị và trường hợp đơn giản khi có thể.

Công thức định thức trong bài dành cho phép đổi biến giữa các không gian cùng số chiều. Một mặt cong hai chiều trong \(\mathbb R^3\) có Jacobian chữ nhật và cần công thức phần tử diện tích mặt riêng; không lấy định thức của một ma trận chữ nhật.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Đổi thứ tự chỉ là đổi vị trí dx và dy | Cần viết lại cận sao cho mô tả cùng miền. |
| Cận trong không được phụ thuộc biến ngoài | Sự phụ thuộc đó mô tả độ dài lát theo vị trí. |
| Thế biến mới vào hàm là đã đổi biến đầy đủ | Còn phải đổi miền và hệ số diện tích hoặc thể tích. |
| Định thức âm tạo diện tích âm | Dùng trị tuyệt đối trong tích phân vô hướng theo thể tích. |
| Dùng Jacobian chiều nào cũng được | Cần đạo hàm biến cũ theo biến mới; Jacobian ngược phải lấy nghịch đảo định thức. |
| Tọa độ cực có dA = dr dθ | Phải có hệ số r. |
| Định thức khác 0 bảo đảm không đếm trùng toàn miền | Đó là tính chất cục bộ; còn phải kiểm tra mức phủ toàn cục. |
| Một kỳ dị tại một điểm luôn không đáng kể | Hàm có thể không khả tích tuyệt đối quanh điểm đó. |
| Mọi tích phân lặp đều đổi thứ tự tự do | Cần giả thiết như Fubini hoặc Tonelli phù hợp. |
| Góc cầu có một tên ký hiệu cố định trong mọi tài liệu | Phải đọc định nghĩa góc và công thức tọa độ. |
| Mẫu đều ở bán kính và góc cho điểm đều trong hình tròn | Bán kính đúng cho phân bố đều theo diện tích có mật độ 2r trên hình tròn đơn vị. |
| Ma trận Jacobian chữ nhật vẫn dùng định thức như đổi thể tích | Tích phân trên đường hoặc mặt cần hệ số hình học riêng. |

## 18. Bài tập tự kiểm tra

### Bài 1: Tích phân lặp trên hình chữ nhật

Tính \(\int_0^2\int_0^1(x+y)\,dy\,dx\).

**Đối chiếu:** Tích phân trong là \(x+1/2\), nên kết quả bằng 3.

### Bài 2: Viết lại cận

Cho \(D=\{x\ge0,y\ge0,x+y\le1\}\). Viết tích phân hai lớp theo cả hai thứ tự và tính \(\iint_D(x+y)\,dA\).

**Đối chiếu:** Hai cách viết là \(\int_0^1\int_0^{1-x}\cdots\,dy\,dx\) và \(\int_0^1\int_0^{1-y}\cdots\,dx\,dy\). Giá trị bằng \(1/3\).

### Bài 3: Hệ số tuyến tính

Với \(x=2u+v\), \(y=u+3v\), hệ số diện tích là bao nhiêu?

**Đối chiếu:** \(|\det\begin{pmatrix}2&1\\1&3\end{pmatrix}|=5\).

### Bài 4: Đảo hướng

Phép đổi \(x=v,y=u\) có định thức -1. Diện tích hình vuông đơn vị sau đổi biến là -1 hay 1?

**Đối chiếu:** Bằng 1, vì hệ số diện tích là trị tuyệt đối của định thức.

### Bài 5: Tích phân trên hình tròn

Tính \(\iint_{x^2+y^2\le1}(x^2+y^2)\,dA\).

**Đối chiếu:** Trong tọa độ cực, tích phân là \(\int_0^{2\pi}\int_0^1r^3\,dr\,d\theta=\pi/2\).

### Bài 6: Ellipse

Với \(a,b>0\), tìm diện tích miền \(x^2/a^2+y^2/b^2\le1\) bằng đổi biến.

**Đối chiếu:** Đặt \(x=au,y=bv\), Jacobian tuyệt đối là \(ab\), miền mới là hình tròn đơn vị. Diện tích bằng \(\pi ab\).

### Bài 7: Đếm trùng

Vì sao dùng \(x=u^2,y=v\) trên \([-1,1]\times[0,1]\) để tính diện tích hình vuông ảnh bằng công thức một–một sẽ cho sai hệ số 2?

**Đối chiếu:** Hầu hết điểm ảnh có hai tiền ảnh. Tích phân Jacobian đếm hai lần phần trong. Hạn chế \(u\in[0,1]\) cho một lần phủ.

### Bài 8: Lấy mẫu đều

Muốn tạo điểm đều theo diện tích trong hình tròn đơn vị từ hai số ngẫu nhiên độc lập đều trên \([0,1]\), nên dùng bán kính \(U\) hay \(\sqrt U\)?

**Đối chiếu:** Dùng \(R=\sqrt U\), \(\Theta=2\pi V\). Khi đó \(P(R\le r)=r^2\), phù hợp với tỷ lệ diện tích hình tròn bán kính r.

## 19. Những điều cần nắm vững

Tích phân nhiều chiều cộng theo diện tích hoặc thể tích của miền. Tích phân lặp là một cách tổ chức phép cộng đó; khi đổi thứ tự phải giữ đúng miền và thỏa các điều kiện hội tụ phù hợp.

Đổi tọa độ cần thay cả hàm, miền và phần tử thể tích. Hệ số \(|\det J_T|\) mô tả biến dạng cục bộ, còn điều kiện một–một ngăn đếm trùng toàn miền. Trong tọa độ cực, trụ và cầu, các hệ số r hoặc \(\rho^2\sin\phi\) là phần thiết yếu của phép tính.

Các nguyên tắc này cũng chi phối mật độ xác suất và thuật toán lấy mẫu. Một biểu diễn tham số thuận tiện chưa tự bảo toàn diện tích, thể tích hay phân bố đều; chính Jacobian và cách mô tả miền làm rõ những đại lượng được tích lũy.