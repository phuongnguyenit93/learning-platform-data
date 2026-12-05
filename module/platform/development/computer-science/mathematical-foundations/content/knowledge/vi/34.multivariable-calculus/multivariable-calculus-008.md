# Quy tắc dây chuyền với nhiều biến

Trong **Computer Science Mathematical Foundations**, nhiều đại lượng của một hệ thống phụ thuộc đồng thời vào nhiều đầu vào. Thời gian xử lý có thể phụ thuộc kích thước dữ liệu và số luồng; mức tiêu thụ bộ nhớ có thể phụ thuộc số phần tử và kích thước mỗi phần tử; hàm mất mát trong học máy phụ thuộc vào nhiều tham số mô hình. Khi các đầu vào lại phụ thuộc vào những biến khác, ta cần một quy tắc để tính tốc độ thay đổi của đầu ra qua toàn bộ chuỗi phụ thuộc.

**Quy tắc dây chuyền với nhiều biến** (multivariable chain rule) mô tả đạo hàm của một hàm hợp khi biến trung gian phụ thuộc vào một hoặc nhiều biến độc lập. Quy tắc này kết hợp các đạo hàm riêng của hàm bên ngoài với đạo hàm của các hàm bên trong. Nó là nền tảng của vi phân hàm hợp, đạo hàm theo đường đi, Jacobian và lan truyền gradient trong học máy.

Bài học bắt đầu từ trường hợp một tham số, mở rộng sang nhiều tham số và hàm vectơ, sau đó trình bày dạng ma trận Jacobian, gradient, ví dụ tính toán và ứng dụng trong đồ thị tính toán.

## 1. Ôn tập đạo hàm riêng

Cho hàm hai biến:

\[
z=f(x,y).
\]

Đạo hàm riêng theo \(x\), ký hiệu \(f_x\) hoặc \(\frac{\partial f}{\partial x}\), đo tốc độ thay đổi của \(f\) khi thay đổi \(x\) và giữ \(y\) cố định. Tương tự, \(f_y\) đo tốc độ thay đổi theo \(y\) khi giữ \(x\) cố định.

Ví dụ:

\[
f(x,y)=x^2y+3y.
\]

Khi đó:

\[
f_x(x,y)=2xy,\qquad
f_y(x,y)=x^2+3.
\]

Nếu thay đổi đồng thời cả \(x\) và \(y\), các đạo hàm riêng xét riêng lẻ chưa mô tả toàn bộ tốc độ thay đổi. Ta cần kết hợp chúng với tốc độ thay đổi của từng đầu vào.

## 2. Hàm hợp và chuỗi phụ thuộc

Giả sử:

\[
z=f(x,y),\qquad x=x(t),\quad y=y(t).
\]

Khi đó \(z\) phụ thuộc vào \(t\) thông qua hai biến trung gian \(x\) và \(y\):

\[
z(t)=f(x(t),y(t)).
\]

Ta có thể hình dung quan hệ phụ thuộc:

\[
t\longrightarrow
\begin{cases}
x(t)\\
y(t)
\end{cases}
\longrightarrow z=f(x,y).
\]

Khi \(t\) thay đổi, cả \(x\) và \(y\) đều có thể thay đổi; mỗi thay đổi tạo ra một phần đóng góp vào tốc độ thay đổi của \(z\).

## 3. Quy tắc dây chuyền với một tham số

Nếu \(f\), \(x(t)\) và \(y(t)\) khả vi phù hợp, thì:

\[
\boxed{
\frac{dz}{dt}
=
\frac{\partial f}{\partial x}\frac{dx}{dt}
+\frac{\partial f}{\partial y}\frac{dy}{dt}
}.
\]

Các đạo hàm riêng của \(f\) được tính tại \((x(t),y(t))\). Có thể viết gọn:

\[
\boxed{
z'(t)=f_x(x(t),y(t))x'(t)
+f_y(x(t),y(t))y'(t)
}.
\]

Mỗi số hạng là đóng góp của một đường phụ thuộc:

- \(f_x x'\): phần thay đổi của \(z\) do \(x\) thay đổi.
- \(f_y y'\): phần thay đổi của \(z\) do \(y\) thay đổi.

Với hàm \(f\) có \(n\) biến trung gian \(x_1(t),\ldots,x_n(t)\):

\[
\boxed{
\frac{dz}{dt}
=
\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}
\frac{dx_i}{dt}
}.
\]

Quy tắc tổng quát là cộng đóng góp của tất cả các biến trung gian.

## 4. Ví dụ: tính đạo hàm theo thời gian

Cho:

\[
z=x^2y+\sin y,\qquad
x=t^2,\quad y=e^t.
\]

Trước hết, tính đạo hàm riêng:

\[
f_x=2xy,\qquad f_y=x^2+\cos y.
\]

Đạo hàm của các biến trung gian:

\[
\frac{dx}{dt}=2t,\qquad
\frac{dy}{dt}=e^t.
\]

Áp dụng quy tắc dây chuyền:

\[
\frac{dz}{dt}
=(2xy)(2t)+(x^2+\cos y)e^t.
\]

Thay \(x=t^2\) và \(y=e^t\):

\[
\boxed{
\frac{dz}{dt}
=4t^3e^t+(t^4+\cos(e^t))e^t
}.
\]

Ta cũng có thể thay các hàm trung gian vào trước:

\[
z(t)=t^4e^t+\sin(e^t)
\]

rồi lấy đạo hàm trực tiếp. Hai cách phải cho cùng kết quả. Cách dùng quy tắc dây chuyền thể hiện rõ vai trò của từng biến trung gian và thuận tiện hơn khi có nhiều tầng phụ thuộc.

## 5. Dạng vi phân toàn phần

Nếu \(f(x,y)\) khả vi, vi phân toàn phần là:

\[
df=f_x\,dx+f_y\,dy.
\]

Khi \(x=x(t)\), \(y=y(t)\), tốc độ thay đổi dọc theo đường đi được cho bởi:

\[
\frac{df}{dt}
=f_x\frac{dx}{dt}+f_y\frac{dy}{dt}.
\]

Đây chính là quy tắc dây chuyền với một tham số.

Vi phân toàn phần còn cho xấp xỉ tuyến tính của thay đổi nhỏ:

\[
\Delta f\approx f_x\Delta x+f_y\Delta y.
\]

Xấp xỉ này hữu ích khi \(\Delta x,\Delta y\) đủ nhỏ và \(f\) khả vi tại điểm đang xét. Nó không phải đẳng thức chính xác cho mọi thay đổi hữu hạn.

## 6. Quy tắc dây chuyền khi có hai biến độc lập

Giả sử \(z=f(x,y)\), nhưng \(x\) và \(y\) phụ thuộc vào hai biến \(u,v\):

\[
x=x(u,v),\qquad y=y(u,v).
\]

Khi đó \(z\) cũng là hàm của \(u,v\):

\[
z(u,v)=f(x(u,v),y(u,v)).
\]

Đạo hàm riêng theo \(u\):

\[
\boxed{
\frac{\partial z}{\partial u}
=
\frac{\partial f}{\partial x}\frac{\partial x}{\partial u}
+\frac{\partial f}{\partial y}\frac{\partial y}{\partial u}
}.
\]

Đạo hàm riêng theo \(v\):

\[
\boxed{
\frac{\partial z}{\partial v}
=
\frac{\partial f}{\partial x}\frac{\partial x}{\partial v}
+\frac{\partial f}{\partial y}\frac{\partial y}{\partial v}
}.
\]

Các đạo hàm riêng của \(f\) được tính tại \(x(u,v),y(u,v)\). Khi lấy đạo hàm theo \(u\), ta thay đổi \(u\) và giữ \(v\) cố định; khi lấy theo \(v\), ta giữ \(u\) cố định.

Với \(x,y\) phụ thuộc vào \(m\) biến \(u_1,\ldots,u_m\), công thức tương tự áp dụng cho từng \(u_j\).

## 7. Ví dụ: biến đổi tọa độ

Cho:

\[
f(x,y)=x^2+y^2,
\]

và:

\[
x=u+v,\qquad y=uv.
\]

Ta cần tính các đạo hàm riêng của \(z=f(x(u,v),y(u,v))\).

Đạo hàm của hàm ngoài:

\[
f_x=2x,\qquad f_y=2y.
\]

Đạo hàm của hàm trong:

\[
x_u=1,\quad y_u=v,\qquad
x_v=1,\quad y_v=u.
\]

Do đó:

\[
\begin{aligned}
z_u&=2x\cdot1+2y\cdot v\\
&=2(u+v)+2uv^2,
\end{aligned}
\]

và:

\[
\begin{aligned}
z_v&=2x\cdot1+2y\cdot u\\
&=2(u+v)+2u^2v.
\end{aligned}
\]

Vậy:

\[
\boxed{
z_u=2(u+v)+2uv^2,\qquad
z_v=2(u+v)+2u^2v
}.
\]

Có thể kiểm tra bằng cách khai triển trực tiếp:

\[
z(u,v)=(u+v)^2+u^2v^2
\]

rồi lấy đạo hàm riêng theo \(u\) và \(v\).

## 8. Nhiều tầng phụ thuộc

Một biến đầu ra có thể phụ thuộc vào các biến trung gian qua nhiều tầng. Ví dụ:

\[
w=f(x,y),\qquad
x=g(u,v),\qquad
y=h(u,v).
\]

Khi đó:

\[
w_u=f_xx_u+f_yy_u,
\qquad
w_v=f_xx_v+f_yy_v.
\]

Nếu \(x,y\) lại phụ thuộc vào các biến khác, tiếp tục áp dụng quy tắc cho từng tầng. Mỗi đường đi từ biến đầu vào đến đầu ra tạo ra một tích các đạo hàm cục bộ; đạo hàm tổng thể là tổng đóng góp của các đường đi.

Đây là cách hiểu toán học của quy tắc dây chuyền trong đồ thị tính toán.

## 9. Quy tắc dây chuyền cho hàm vectơ

Giả sử hàm trong nhận một vectơ đầu vào và trả về một vectơ trung gian:

\[
g:\mathbb R^n\to\mathbb R^m,
\]

còn hàm ngoài là:

\[
f:\mathbb R^m\to\mathbb R^p.
\]

Hàm hợp là:

\[
h=f\circ g:\mathbb R^n\to\mathbb R^p.
\]

Quy tắc dây chuyền có dạng:

\[
\boxed{
J_h(x)=J_f(g(x))J_g(x)
}
\]

trong đó \(J_g\) và \(J_f\) là các ma trận Jacobian. Thứ tự nhân ma trận quan trọng: Jacobian của hàm ngoài đứng bên trái, Jacobian của hàm trong đứng bên phải.

Nếu \(n=m=p=1\), Jacobian chỉ là đạo hàm thông thường và công thức trở về quy tắc dây chuyền một biến.

## 10. Ma trận Jacobian

Với hàm vectơ:

\[
g(x_1,\ldots,x_n)
=
\begin{bmatrix}
g_1(x_1,\ldots,x_n)\\
\vdots\\
g_m(x_1,\ldots,x_n)
\end{bmatrix},
\]

ma trận Jacobian là:

\[
\boxed{
J_g=
\begin{bmatrix}
\frac{\partial g_1}{\partial x_1}&\cdots&
\frac{\partial g_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial g_m}{\partial x_1}&\cdots&
\frac{\partial g_m}{\partial x_n}
\end{bmatrix}
}.
\]

Ma trận có \(m\) hàng và \(n\) cột:

- Mỗi hàng tương ứng một thành phần đầu ra.
- Mỗi cột tương ứng một biến đầu vào.
- Phần tử ở hàng \(i\), cột \(j\) là đạo hàm riêng của \(g_i\) theo \(x_j\).

Jacobian mô tả phép biến đổi tuyến tính gần đúng của hàm vectơ tại một điểm. Với một thay đổi nhỏ \(\Delta x\):

\[
g(x+\Delta x)\approx g(x)+J_g(x)\Delta x.
\]

## 11. Ví dụ nhân Jacobian

Cho:

\[
g(u,v)=
\begin{bmatrix}
u^2+v\\
uv
\end{bmatrix},
\qquad
f(x,y)=
\begin{bmatrix}
x+y\\
xy
\end{bmatrix}.
\]

Jacobian của \(g\):

\[
J_g(u,v)=
\begin{bmatrix}
2u&1\\
v&u
\end{bmatrix}.
\]

Jacobian của \(f\):

\[
J_f(x,y)=
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix}.
\]

Theo quy tắc dây chuyền:

\[
J_{f\circ g}(u,v)
=
\begin{bmatrix}
1&1\\
uv&u^2+v
\end{bmatrix}
\begin{bmatrix}
2u&1\\
v&u
\end{bmatrix}.
\]

Nhân ma trận:

\[
\boxed{
J_{f\circ g}(u,v)=
\begin{bmatrix}
2u+v&1+u\\
2u^2v+u^2v+v^2&uv+u(u^2+v)
\end{bmatrix}
}.
\]

Có thể rút gọn phần tử hàng hai, cột một thành \(3u^2v+v^2\), và phần tử hàng hai, cột hai thành \(u^3+2uv\). Do đó:

\[
\boxed{
J_{f\circ g}(u,v)=
\begin{bmatrix}
2u+v&1+u\\
3u^2v+v^2&u^3+2uv
\end{bmatrix}
}.
\]

Phép nhân Jacobian tự động kết hợp các đạo hàm cục bộ của hai tầng hàm.

## 12. Gradient và quy tắc dây chuyền

Với hàm vô hướng \(f:\mathbb R^n\to\mathbb R\), **gradient** là vectơ các đạo hàm riêng:

\[
\nabla f(x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

Nếu \(g:\mathbb R^m\to\mathbb R^n\) và \(h=f\circ g\), thì:

\[
\boxed{
\nabla h(u)=J_g(u)^T\nabla f(g(u))
}.
\]

Công thức này dùng quy ước gradient là vectơ cột. Chuyển vị Jacobian xuất hiện để đưa gradient từ không gian đầu ra của \(g\) về không gian đầu vào.

Khi gradient khác vectơ không, hướng của gradient là hướng tăng nhanh nhất của hàm vô hướng theo tích vô hướng Euclid; độ lớn của gradient là tốc độ tăng lớn nhất theo một hướng đơn vị. Khi gradient bằng vectơ không, kết luận về hướng tăng nhanh nhất không áp dụng trực tiếp. Khi kết hợp qua hàm hợp, Jacobian biến đổi gradient về đúng hệ tọa độ của biến cần tối ưu.

## 13. Đạo hàm theo hướng

Với hàm khả vi \(f:\mathbb R^n\to\mathbb R\), đạo hàm theo hướng của vectơ đơn vị \(u\) là:

\[
\boxed{
D_u f(x)=\nabla f(x)^T u
}.
\]

Nếu đường đi là \(x(t)\), tốc độ thay đổi của \(f\) dọc theo đường đi:

\[
\frac{d}{dt}f(x(t))
=
\nabla f(x(t))^T x'(t).
\]

Đây là dạng vectơ của quy tắc dây chuyền một tham số. Vectơ \(x'(t)\) mô tả hướng và tốc độ di chuyển trong không gian đầu vào; gradient cho biết đầu ra nhạy thế nào theo từng hướng.

## 14. Quy tắc dây chuyền bậc hai theo một tham số

Nếu các đạo hàm riêng bậc hai của \(f(x,y)\) liên tục trong lân cận đường đi và \(x(t),y(t)\) khả vi hai lần, ta có thể lấy đạo hàm lần thứ hai. Điều kiện liên tục bảo đảm \(f_{xy}=f_{yx}\):

\[
\begin{aligned}
\frac{d^2z}{dt^2}
={}&f_{xx}(x')^2+2f_{xy}x'y'\\
&+f_{yy}(y')^2+f_xx''+f_yy''.
\end{aligned}
\]

Các đạo hàm riêng của \(f\) được tính tại \((x(t),y(t))\). Hai số hạng hỗn hợp gộp thành \(2f_{xy}x'y'\) nhờ điều kiện liên tục của các đạo hàm riêng bậc hai.

Công thức có hai nhóm đóng góp:

- \(f_{xx}(x')^2+2f_{xy}x'y'+f_{yy}(y')^2\): độ cong của hàm ngoài theo hướng chuyển động.
- \(f_xx''+f_yy''\): gia tốc của đường đi trong không gian đầu vào.

Không được chỉ lấy đạo hàm bậc hai của hàm ngoài mà bỏ qua \(x''\) và \(y''\), trừ khi đường đi có gia tốc bằng 0.

## 15. Ví dụ đạo hàm bậc hai

Cho:

\[
z=f(x,y)=x^2+y^2,\qquad
x=t^2,\quad y=3t.
\]

Ta có:

\[
f_x=2x,\quad f_y=2y,\quad
f_{xx}=2,\quad f_{xy}=0,\quad f_{yy}=2.
\]

Các đạo hàm của đường đi:

\[
x'=2t,\quad x''=2,\qquad
y'=3,\quad y''=0.
\]

Áp dụng công thức:

\[
\begin{aligned}
z''
&=2(2t)^2+2(3)^2+(2x)(2)+(2y)(0)\\
&=8t^2+18+4t^2\\
&=\boxed{12t^2+18}.
\end{aligned}
\]

Kiểm tra trực tiếp: \(z(t)=t^4+9t^2\), nên \(z''(t)=12t^2+18\), đúng với kết quả từ quy tắc dây chuyền bậc hai.

## 16. Đồ thị tính toán và lan truyền ngược

Một mô hình tính toán có thể biểu diễn thành đồ thị có hướng không chu trình (DAG). Mỗi nút thực hiện một phép toán hoặc một hàm; cạnh biểu diễn sự phụ thuộc của đầu ra nút này vào đầu vào nút khác.

Ví dụ:

\[
a=x^2,\qquad b=\sin y,\qquad z=a+b.
\]

Các đạo hàm cục bộ:

\[
\frac{\partial a}{\partial x}=2x,\qquad
\frac{\partial b}{\partial y}=\cos y,\qquad
\frac{\partial z}{\partial a}=1,\quad
\frac{\partial z}{\partial b}=1.
\]

Vì thế:

\[
\frac{\partial z}{\partial x}=2x,\qquad
\frac{\partial z}{\partial y}=\cos y.
\]

Trong mạng nơ-ron, hàm mất mát phụ thuộc vào đầu ra của nhiều tầng, còn mỗi tầng phụ thuộc vào tham số và đầu ra của tầng trước. **Lan truyền ngược** (backpropagation) áp dụng quy tắc dây chuyền theo chiều ngược của đồ thị để tính gradient của hàm mất mát theo từng tham số.

Mỗi nút chỉ cần cung cấp đạo hàm cục bộ. Hệ thống kết hợp chúng theo quy tắc dây chuyền để tính gradient tổng thể, tránh phải khai triển toàn bộ biểu thức hợp thành một công thức khổng lồ.

## 17. Quy trình áp dụng quy tắc dây chuyền

Khi giải một bài toán, hãy thực hiện theo thứ tự:

1. **Xác định đầu ra:** viết rõ đại lượng cần đạo hàm.
2. **Vẽ chuỗi phụ thuộc:** xác định biến đầu vào, biến trung gian và hàm ngoài.
3. **Tính đạo hàm cục bộ:** lấy đạo hàm riêng của từng hàm theo đúng đầu vào của nó.
4. **Liệt kê các đường phụ thuộc:** mỗi đường từ đầu vào đến đầu ra tạo một tích các đạo hàm cục bộ.
5. **Cộng các đường đóng góp:** dùng tổng các tích trong trường hợp một đầu ra phụ thuộc nhiều biến.
6. **Chọn dạng biểu diễn:** dùng công thức vô hướng cho một đầu ra, Jacobian cho hàm vectơ, gradient khi đầu ra là vô hướng.
7. **Thế các hàm trung gian:** chỉ thay biểu thức sau khi đã xác định đúng đạo hàm cục bộ.
8. **Kiểm tra kích thước:** với Jacobian, xác minh số hàng và cột để phép nhân ma trận hợp lệ.
9. **Kiểm tra độc lập:** nếu biểu thức hợp có thể khai triển đơn giản, lấy đạo hàm trực tiếp để đối chiếu.

## 18. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Chỉ lấy \(f_x\) mà bỏ qua \(f_y\) | Phải cộng đóng góp của mọi biến trung gian phụ thuộc vào biến đang xét. |
| Quên nhân với đạo hàm của biến trong | Mỗi đạo hàm riêng của hàm ngoài phải nhân với tốc độ thay đổi của biến trung gian tương ứng. |
| Tính đạo hàm riêng sau khi thay biến nhưng không giữ đúng biến độc lập | Xác định rõ biến nào được giữ cố định khi lấy từng đạo hàm riêng. |
| Dùng sai thứ tự nhân Jacobian | \(J_{f\circ g}=J_f(g(x))J_g(x)\), hàm ngoài ở bên trái. |
| Nhầm kích thước Jacobian | Hàm \(\mathbb R^n\to\mathbb R^m\) có Jacobian kích thước \(m\times n\). |
| Dùng gradient như hàng khi công thức quy ước vectơ cột | Với gradient cột, công thức là \(J_g^T\nabla f\). |
| Bỏ qua một nhánh trong đồ thị tính toán | Tổng đạo hàm phải bao gồm tất cả đường phụ thuộc từ đầu vào đến đầu ra. |
| Bỏ các đạo hàm bậc hai của biến trung gian | Đạo hàm bậc hai theo đường đi có thêm các số hạng chứa \(x''\), \(y''\). |
| Nhầm đạo hàm riêng với đạo hàm toàn phần | Đạo hàm riêng giữ các biến khác cố định; đạo hàm toàn phần tính cả phụ thuộc gián tiếp. |
| Cho rằng xấp xỉ vi phân là đẳng thức chính xác | \(df\) mô tả phần tuyến tính bậc nhất của thay đổi nhỏ. |

## 19. Tự kiểm tra

**Câu 1.** Nếu \(z=f(x,y)\), \(x=x(t)\), \(y=y(t)\), công thức \(dz/dt\) là gì?

**Gợi ý:** \(z'=f_xx'+f_yy'\).

**Câu 2.** Vì sao phải cộng hai số hạng trong quy tắc dây chuyền?

**Gợi ý:** Vì đầu ra thay đổi qua cả hai biến trung gian \(x\) và \(y\).

**Câu 3.** Khi \(x,y\) phụ thuộc vào \(u,v\), công thức \(z_u\) là gì?

**Gợi ý:** \(z_u=f_xx_u+f_yy_u\).

**Câu 4.** Ma trận Jacobian của hàm từ \(\mathbb R^n\) đến \(\mathbb R^m\) có kích thước bao nhiêu?

**Gợi ý:** \(m\times n\).

**Câu 5.** Quy tắc dây chuyền cho hàm hợp \(f\circ g\) viết bằng Jacobian như thế nào?

**Gợi ý:** \(J_{f\circ g}(x)=J_f(g(x))J_g(x)\).

**Câu 6.** Với gradient là vectơ cột, gradient của \(f(g(u))\) được tính ra sao?

**Gợi ý:** \(J_g(u)^T\nabla f(g(u))\).

**Câu 7.** Đạo hàm bậc hai theo đường đi có những thành phần nào?

**Gợi ý:** Thành phần từ đạo hàm bậc hai của hàm ngoài và thành phần từ gia tốc của các biến trung gian.

**Câu 8.** Backpropagation dựa trên nguyên lý toán học nào?

**Gợi ý:** Quy tắc dây chuyền áp dụng lặp lại trên đồ thị tính toán.

**Câu 9.** Vì sao cần kiểm tra kích thước Jacobian trước khi nhân ma trận?

**Gợi ý:** Để bảo đảm phép nhân hợp lệ và kết quả có đúng số chiều của hàm hợp.

## 20. Kết nối với các chủ đề tiếp theo

Quy tắc dây chuyền nhiều biến nối đạo hàm riêng của từng thành phần với tốc độ thay đổi của toàn bộ hàm hợp. Ở dạng vô hướng, ta cộng các đóng góp theo từng biến trung gian; ở dạng vectơ, ta nhân các Jacobian theo đúng thứ tự; với hàm vô hướng nhiều chiều, gradient được truyền qua Jacobian chuyển vị.

Trong khoa học máy tính, nguyên lý này xuất hiện trong lan truyền ngược, tối ưu hóa tham số, phân tích độ nhạy, biến đổi tọa độ và mô hình hóa các hệ thống nhiều tầng. Khi áp dụng, hãy vẽ rõ chuỗi phụ thuộc, tính đạo hàm cục bộ, kết hợp mọi đường đi và kiểm tra kích thước của các vectơ, ma trận.
