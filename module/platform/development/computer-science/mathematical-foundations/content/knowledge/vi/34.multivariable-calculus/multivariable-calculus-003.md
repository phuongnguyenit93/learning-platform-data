# Đạo hàm riêng và sự phụ thuộc theo từng biến

Trong nhiều bài toán khoa học máy tính, một đại lượng phụ thuộc đồng thời vào nhiều đầu vào. Thời gian chạy có thể phụ thuộc kích thước dữ liệu và số luồng; chi phí mô hình có thể phụ thuộc nhiều tham số; nhiệt độ của một điểm có thể phụ thuộc tọa độ không gian. Khi muốn biết một đầu vào thay đổi ảnh hưởng thế nào đến đầu ra, ta dùng **đạo hàm riêng**.

Đạo hàm riêng đo tốc độ thay đổi của hàm theo một biến, trong khi giữ cố định các biến còn lại. Nhờ đó, ta có thể phân tích ảnh hưởng riêng của từng yếu tố, xây dựng xấp xỉ tuyến tính, tính gradient và hiểu các mô hình nhiều biến.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Đạo hàm riêng là công cụ nền tảng trong tối ưu hóa, học máy, mô hình hóa dữ liệu, đồ họa và các hệ thống phụ thuộc nhiều tham số.

## 1. Hàm số nhiều biến

Một hàm một biến nhận một đầu vào \(x\) và trả về một giá trị \(f(x)\). Hàm nhiều biến nhận một bộ đầu vào:

\[
f:\mathbb R^n\to\mathbb R.
\]

Với hai biến, ta thường viết:

\[
z=f(x,y).
\]

Ở đây \(x,y\) là các biến đầu vào, còn \(z\) là giá trị đầu ra. Miền xác định là tập các cặp \((x,y)\) mà biểu thức của hàm có nghĩa.

Ví dụ:

\[
f(x,y)=x^2+3xy+2y^2.
\]

Khi \(x=1,y=2\):

\[
f(1,2)=1+6+8=15.
\]

Ta có thể thay đổi \(x\) trong khi giữ \(y=2\), hoặc thay đổi \(y\) trong khi giữ \(x=1\). Hai cách thay đổi này thường làm đầu ra biến thiên với tốc độ khác nhau.

### Ví dụ gắn với dữ liệu

Giả sử thời gian xử lý \(T\) của một chương trình được mô hình hóa theo số bản ghi \(n\) và số luồng xử lý \(p\):

\[
T=f(n,p).
\]

Đạo hàm riêng theo \(n\) mô tả mức thay đổi gần đúng của thời gian khi tăng số bản ghi, giữ số luồng cố định. Đạo hàm riêng theo \(p\) mô tả ảnh hưởng của số luồng khi giữ số bản ghi cố định.

Đây là phân tích cục bộ theo mô hình toán học. Trong hệ thống thật, thời gian chạy có thể chịu ảnh hưởng của cache, tranh chấp tài nguyên và các yếu tố khác chưa có trong mô hình.

## 2. Định nghĩa đạo hàm riêng bằng giới hạn

Cho hàm hai biến \(f(x,y)\) và điểm \((a,b)\) nằm trong miền xác định, với miền đó chứa một lân cận thích hợp của điểm. **Đạo hàm riêng theo \(x\)** tại \((a,b)\) được định nghĩa:

\[
\boxed{
f_x(a,b)=
\frac{\partial f}{\partial x}(a,b)
=\lim_{h\to0}
\frac{f(a+h,b)-f(a,b)}{h},
}
\]

nếu giới hạn tồn tại.

Trong phép tính này, \(y=b\) được giữ cố định; chỉ \(x\) thay đổi.

Tương tự, **đạo hàm riêng theo \(y\)** tại \((a,b)\) là:

\[
\boxed{
f_y(a,b)=
\frac{\partial f}{\partial y}(a,b)
=\lim_{h\to0}
\frac{f(a,b+h)-f(a,b)}{h}.
}
\]

Lần này \(x=a\) được giữ cố định và chỉ \(y\) thay đổi.

Nếu các giới hạn tồn tại tại những điểm trong một miền, ta có thể xem \(f_x\) và \(f_y\) là các hàm mới:

\[
f_x(x,y)=\frac{\partial f}{\partial x}(x,y),
\qquad
f_y(x,y)=\frac{\partial f}{\partial y}(x,y).
\]

### Ký hiệu thường dùng

Đạo hàm riêng theo \(x\) có thể được viết:

\[
f_x,\qquad
\frac{\partial f}{\partial x},\qquad
\partial_x f.
\]

Đạo hàm riêng theo \(y\) có thể được viết:

\[
f_y,\qquad
\frac{\partial f}{\partial y},\qquad
\partial_y f.
\]

Ký hiệu \(\partial\) nhấn mạnh rằng ta đang lấy đạo hàm theo một biến của hàm nhiều biến.

## 3. Cách tính: giữ các biến còn lại cố định

Khi tính đạo hàm riêng, ta áp dụng các quy tắc đạo hàm quen thuộc như đạo hàm của lũy thừa, hàm mũ, lượng giác và quy tắc dây chuyền. Điểm khác biệt chính là xem các biến không được lấy đạo hàm như hằng số.

### Ví dụ 1: đa thức hai biến

Cho:

\[
f(x,y)=x^2y+3xy^2.
\]

**Lấy đạo hàm theo \(x\):** xem \(y\) là hằng số:

\[
\begin{aligned}
f_x(x,y)
&=\frac{\partial}{\partial x}(x^2y+3xy^2)\\
&=2xy+3y^2.
\end{aligned}
\]

**Lấy đạo hàm theo \(y\):** xem \(x\) là hằng số:

\[
\begin{aligned}
f_y(x,y)
&=\frac{\partial}{\partial y}(x^2y+3xy^2)\\
&=x^2+6xy.
\end{aligned}
\]

Tại điểm \((1,2)\):

\[
f_x(1,2)=2\cdot1\cdot2+3\cdot2^2=16,
\]

\[
f_y(1,2)=1^2+6\cdot1\cdot2=13.
\]

Vậy gần \((1,2)\), nếu chỉ tăng \(x\) một lượng nhỏ và giữ \(y=2\), đầu ra thay đổi xấp xỉ 16 lần lượng tăng của \(x\). Nếu chỉ tăng \(y\) và giữ \(x=1\), hệ số thay đổi cục bộ là 13.

### Ví dụ 2: hàm mũ kết hợp lượng giác

Cho:

\[
g(x,y)=e^{xy}+\sin(x+2y).
\]

Theo \(x\):

\[
\boxed{
g_x(x,y)=ye^{xy}+\cos(x+2y).
}
\]

Theo \(y\):

\[
\boxed{
g_y(x,y)=xe^{xy}+2\cos(x+2y).
}
\]

Hệ số \(y\) trong đạo hàm của \(e^{xy}\) xuất hiện do đạo hàm của biểu thức bên trong \(xy\) theo \(x\) bằng \(y\). Tương tự, đạo hàm của \(x+2y\) theo \(y\) bằng 2.

### Ví dụ 3: tích của hàm một biến

Cho:

\[
h(x,y)=\ln x+y^3,\qquad x>0.
\]

Ta có:

\[
h_x(x,y)=\frac1x,\qquad h_y(x,y)=3y^2.
\]

Khi lấy đạo hàm theo \(x\), số hạng \(y^3\) là hằng số nên đạo hàm bằng 0. Khi lấy theo \(y\), số hạng \(\ln x\) là hằng số nên đạo hàm bằng 0.

## 4. Định nghĩa thông qua các lát cắt của bề mặt

Một hàm hai biến \(z=f(x,y)\) có thể được hình dung như một bề mặt trong không gian ba chiều.

Để hiểu đạo hàm riêng tại \((a,b)\), ta cắt bề mặt bằng các mặt phẳng tọa độ:

- Giữ \(y=b\), ta nhận được đường cong một biến \(z=f(x,b)\). Đạo hàm của đường cong này tại \(x=a\) chính là \(f_x(a,b)\).
- Giữ \(x=a\), ta nhận được đường cong \(z=f(a,y)\). Đạo hàm của đường cong này tại \(y=b\) chính là \(f_y(a,b)\).

Vì thế, đạo hàm riêng là hệ số góc của tiếp tuyến với lát cắt tương ứng.

### Xấp xỉ tiếp tuyến theo từng hướng tọa độ

Trong lát cắt \(y=b\), tiếp tuyến tại \(x=a\) có phương trình:

\[
z=f(a,b)+f_x(a,b)(x-a).
\]

Trong lát cắt \(x=a\), tiếp tuyến tại \(y=b\) có phương trình:

\[
z=f(a,b)+f_y(a,b)(y-b).
\]

Hai đường tiếp tuyến này cho biết độ dốc của bề mặt theo hai hướng tọa độ tại điểm đang xét.

## 5. Diễn giải đạo hàm riêng như độ nhạy

Giá trị \(f_x(a,b)\) mô tả độ nhạy cục bộ của đầu ra đối với biến \(x\), khi các biến khác được giữ cố định. Tương tự, \(f_y(a,b)\) mô tả độ nhạy đối với \(y\).

Nếu:

- \(f_x(a,b)>0\): tăng nhẹ \(x\), giữ \(y\) cố định, làm \(f\) tăng gần điểm đó.
- \(f_x(a,b)<0\): tăng nhẹ \(x\), giữ \(y\) cố định, làm \(f\) giảm gần điểm đó.
- \(f_x(a,b)=0\): biến thiên bậc nhất theo riêng hướng \(x\) bằng 0 tại điểm đó; điều này không có nghĩa hàm không thay đổi khi \(x\) thay đổi.

Các nhận xét tương tự áp dụng cho \(f_y\).

### Đơn vị đo

Nếu \(f\) đo bằng giây và \(x\) đo bằng số bản ghi, thì:

\[
\frac{\partial f}{\partial x}
\]

có đơn vị giây trên bản ghi. Đạo hàm riêng không chỉ là một con số; đơn vị của nó cho biết đầu ra thay đổi bao nhiêu trên mỗi đơn vị thay đổi của đầu vào.

### Ví dụ về chi phí

Giả sử chi phí của một dịch vụ được mô hình hóa:

\[
C(n,p)=0,02n+5p+0,001np,
\]

trong đó \(n\) là số nghìn yêu cầu và \(p\) là số đơn vị tài nguyên.

Đạo hàm riêng:

\[
C_n(n,p)=0,02+0,001p,
\]

\[
C_p(n,p)=5+0,001n.
\]

Tại \((n,p)=(10,4)\):

\[
C_n(10,4)=0,024,\qquad C_p(10,4)=5,01.
\]

Theo mô hình, tại mức hoạt động này, tăng \(n\) một đơn vị trong khi giữ \(p\) cố định làm chi phí tăng xấp xỉ 0,024 đơn vị chi phí; tăng \(p\) một đơn vị trong khi giữ \(n\) cố định làm chi phí tăng xấp xỉ 5,01 đơn vị. Cách diễn giải cần giữ nguyên đơn vị đã quy ước cho \(n,p,C\).

## 6. Hàm có nhiều hơn hai biến

Với hàm:

\[
f(x_1,x_2,\ldots,x_n),
\]

đạo hàm riêng theo biến \(x_i\) được định nghĩa bằng cách thay đổi riêng tọa độ \(x_i\), giữ các tọa độ còn lại cố định:

\[
\boxed{
\frac{\partial f}{\partial x_i}(\mathbf a)
=\lim_{h\to0}
\frac{
f(a_1,\ldots,a_i+h,\ldots,a_n)-f(\mathbf a)
}{h}.
}
\]

Nếu tồn tại, ta có \(n\) đạo hàm riêng bậc nhất:

\[
\frac{\partial f}{\partial x_1},\ldots,
\frac{\partial f}{\partial x_n}.
\]

### Ví dụ ba biến

Cho:

\[
F(x,y,z)=x^2y+yz^2+3xz.
\]

Ta có:

\[
\boxed{F_x=2xy+3z,}
\]

\[
\boxed{F_y=x^2+z^2,}
\]

\[
\boxed{F_z=2yz+3x.}
\]

Mỗi lần chỉ lấy đạo hàm theo một biến; hai biến còn lại được xem là hằng số.

## 7. Đạo hàm riêng bậc hai và bậc cao hơn

Nếu các đạo hàm riêng bậc nhất tiếp tục khả vi, ta có thể lấy đạo hàm riêng thêm lần nữa.

Với \(f(x,y)\), các đạo hàm riêng bậc hai gồm:

\[
f_{xx}=\frac{\partial}{\partial x}
\left(\frac{\partial f}{\partial x}\right),
\qquad
f_{yy}=\frac{\partial}{\partial y}
\left(\frac{\partial f}{\partial y}\right),
\]

và hai đạo hàm hỗn hợp:

\[
f_{xy}=\frac{\partial}{\partial y}
\left(\frac{\partial f}{\partial x}\right),
\qquad
f_{yx}=\frac{\partial}{\partial x}
\left(\frac{\partial f}{\partial y}\right).
\]

Theo quy ước chỉ số ở đây, \(f_{xy}\) nghĩa là lấy đạo hàm theo \(x\) trước, sau đó lấy đạo hàm của kết quả theo \(y\):

\[
f_{xy}=\frac{\partial}{\partial y}(f_x)
=\frac{\partial^2 f}{\partial y\,\partial x}.
\]

### Ví dụ

Với:

\[
f(x,y)=x^2y^3+4xy,
\]

đạo hàm bậc nhất:

\[
f_x=2xy^3+4y,\qquad
f_y=3x^2y^2+4x.
\]

Đạo hàm bậc hai:

\[
f_{xx}=2y^3,\qquad
f_{yy}=6x^2y,
\]

\[
f_{xy}=6xy^2+4,\qquad
f_{yx}=6xy^2+4.
\]

Trong ví dụ này, hai đạo hàm hỗn hợp bằng nhau tại mọi điểm.

## 8. Khi nào các đạo hàm hỗn hợp bằng nhau?

Định lý Clairaut (còn gọi là định lý Schwarz về đạo hàm hỗn hợp) cho một điều kiện đủ phổ biến:

Nếu \(f_{xy}\) và \(f_{yx}\) tồn tại và liên tục trong một lân cận của điểm \((a,b)\), thì:

\[
\boxed{f_{xy}(a,b)=f_{yx}(a,b).}
\]

Với hàm có các đạo hàm bậc hai liên tục trên miền đang xét, ta thường có thể đổi thứ tự lấy đạo hàm hỗn hợp.

Không nên khẳng định hai đạo hàm hỗn hợp luôn bằng nhau chỉ vì chúng được viết từ cùng một hàm. Nếu thiếu điều kiện chính quy phù hợp, chúng có thể không bằng nhau hoặc một trong hai có thể không tồn tại.

### Ý nghĩa

Đạo hàm hỗn hợp mô tả cách độ nhạy theo một biến thay đổi khi một biến khác thay đổi. Chẳng hạn \(f_{xy}\) đo sự thay đổi của \(f_x\) theo \(y\). Trong mô hình chi phí, nó thể hiện tương tác giữa hai yếu tố đầu vào.

## 9. Đạo hàm riêng và vi phân toàn phần

Các đạo hàm riêng cho biết thay đổi theo từng trục. Khi nhiều biến cùng thay đổi một lượng nhỏ, ta kết hợp chúng bằng **vi phân toàn phần**.

Nếu \(f(x,y)\) khả vi tại \((a,b)\), thì với \(\Delta x,\Delta y\) nhỏ:

\[
\boxed{
\Delta f
\approx f_x(a,b)\Delta x
+f_y(a,b)\Delta y.
}
\]

Vi phân toàn phần được viết:

\[
\boxed{df=f_x\,dx+f_y\,dy.}
\]

Đối với hàm \(n\) biến:

\[
df=\sum_{i=1}^{n}
\frac{\partial f}{\partial x_i}dx_i.
\]

Đây là xấp xỉ tuyến tính bậc nhất của thay đổi đầu ra. Nó đòi hỏi tính khả vi, một điều kiện mạnh hơn việc chỉ có các đạo hàm riêng tại một điểm.

### Ví dụ

Cho:

\[
f(x,y)=x^2+xy.
\]

Ta có:

\[
f_x=2x+y,\qquad f_y=x.
\]

Tại \((1,2)\):

\[
f_x(1,2)=4,\qquad f_y(1,2)=1.
\]

Nếu \(x\) tăng khoảng \(0,01\), \(y\) giảm khoảng \(0,02\), thì:

\[
\Delta f\approx4(0,01)+1(-0,02)=0,02.
\]

Giá trị này là xấp xỉ tuyến tính; thay đổi thực tế có thể khác do các số hạng bậc cao.

## 10. Phân biệt đạo hàm riêng và đạo hàm theo một đường đi

Đạo hàm riêng chỉ thay đổi một tọa độ và giữ cố định các tọa độ còn lại. Trong nhiều bài toán, các biến đầu vào cùng thay đổi theo thời gian hoặc theo một tham số \(t\).

Giả sử:

\[
z=f(x,y),\qquad x=x(t),\quad y=y(t).
\]

Khi đó \(z\) trở thành hàm của \(t\). Quy tắc dây chuyền cho:

\[
\boxed{
\frac{dz}{dt}
=\frac{\partial f}{\partial x}\frac{dx}{dt}
+\frac{\partial f}{\partial y}\frac{dy}{dt}.
}
\]

Các đạo hàm riêng được đánh giá tại \((x(t),y(t))\).

### Ví dụ

Cho:

\[
f(x,y)=x^2+y^2,\qquad
x(t)=t,\quad y(t)=2t.
\]

Đạo hàm riêng:

\[
f_x=2x,\qquad f_y=2y.
\]

Vì:

\[
\frac{dx}{dt}=1,\qquad
\frac{dy}{dt}=2,
\]

nên:

\[
\begin{aligned}
\frac{dz}{dt}
&=2x\cdot1+2y\cdot2\\
&=2t+8t\\
&=10t.
\end{aligned}
\]

Kiểm tra bằng cách thay trực tiếp:

\[
z(t)=t^2+(2t)^2=5t^2
\quad\Rightarrow\quad
z'(t)=10t.
\]

Hai cách cho cùng kết quả.

## 11. Gradient và đạo hàm theo hướng

Tập hợp các đạo hàm riêng bậc nhất của hàm vô hướng tạo thành **gradient**:

\[
\boxed{
\nabla f=
\left(
\frac{\partial f}{\partial x_1},
\ldots,
\frac{\partial f}{\partial x_n}
\right).
}
\]

Với hàm hai biến:

\[
\nabla f=(f_x,f_y).
\]

Gradient là vectơ chỉ hướng tăng nhanh nhất của hàm tại điểm khi hàm khả vi, và độ dài của nó cho tốc độ tăng lớn nhất theo hướng đơn vị.

Nếu \(\mathbf u\) là vectơ đơn vị, đạo hàm theo hướng \(\mathbf u\) là:

\[
\boxed{D_{\mathbf u}f=\nabla f\cdot\mathbf u.}
\]

Đạo hàm riêng theo \(x_i\) là trường hợp đặc biệt khi \(\mathbf u\) là vectơ đơn vị theo trục \(x_i\).

### Ví dụ

Cho:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=(2x,6y).
\]

Tại \((1,1)\):

\[
\nabla f(1,1)=(2,6).
\]

Độ dài gradient:

\[
\|\nabla f(1,1)\|=\sqrt{2^2+6^2}=\sqrt{40}.
\]

Hướng tăng nhanh nhất là hướng của vectơ \((2,6)\), còn đạo hàm theo một hướng đơn vị bất kỳ \(\mathbf u\) được tính bằng tích vô hướng với gradient.

## 12. Sự tồn tại của đạo hàm riêng không bảo đảm tính liên tục

Với hàm một biến, khả vi tại một điểm kéo theo liên tục tại điểm đó. Với hàm nhiều biến, sự tồn tại của tất cả đạo hàm riêng tại một điểm không đủ để kết luận hàm liên tục tại điểm đó.

Xét:

\[
f(x,y)=
\begin{cases}
\dfrac{xy}{x^2+y^2},&(x,y)\neq(0,0),\\[4pt]
0,&(x,y)=(0,0).
\end{cases}
\]

Đạo hàm riêng theo \(x\) tại gốc:

\[
\begin{aligned}
f_x(0,0)
&=\lim_{h\to0}\frac{f(h,0)-f(0,0)}h\\
&=0.
\end{aligned}
\]

Tương tự:

\[
f_y(0,0)=0.
\]

Tuy nhiên, theo đường \(y=x\), với \(x\neq0\):

\[
f(x,x)=\frac{x^2}{2x^2}=\frac12.
\]

Giá trị này không tiến về \(f(0,0)=0\). Vì vậy hàm không liên tục tại gốc dù hai đạo hàm riêng tại đó đều tồn tại.

## 13. Tính liên tục và tính khả vi cũng là hai điều kiện khác nhau

Ngay cả khi hàm liên tục và có các đạo hàm riêng tại một điểm, hàm vẫn có thể không khả vi tại điểm đó.

Xét hàm:

\[
g(x,y)=\sqrt{|xy|}.
\]

Đặc biệt, \(g(0,0)=0\).

Trên hai trục tọa độ:

\[
g(h,0)=0,\qquad g(0,h)=0.
\]

Do đó:

\[
g_x(0,0)=g_y(0,0)=0.
\]

Hàm liên tục tại gốc vì:

\[
0\leq\sqrt{|xy|}
\leq\frac{\sqrt{x^2+y^2}}{\sqrt2}.
\]

Nhưng nếu hàm khả vi tại gốc với hai đạo hàm riêng bằng 0, xấp xỉ tuyến tính phải là 0 và cần có:

\[
\frac{|g(x,y)|}{\sqrt{x^2+y^2}}\to0.
\]

Trên đường \(y=x\), \(x\neq0\):

\[
\frac{g(x,x)}{\sqrt{x^2+x^2}}
=\frac{|x|}{\sqrt2|x|}
=\frac1{\sqrt2},
\]

không tiến về 0. Vậy \(g\) không khả vi tại gốc.

### Điều kiện đủ thường dùng

Nếu các đạo hàm riêng bậc nhất của \(f\) tồn tại trong một lân cận của điểm và liên tục tại điểm đó, thì \(f\) khả vi tại điểm đó.

Đây là một điều kiện đủ quan trọng. Nó không phải điều kiện cần trong mọi trường hợp: một hàm có thể khả vi dù các đạo hàm riêng không liên tục tại điểm đang xét.

## 14. Xấp xỉ đạo hàm riêng bằng sai phân hữu hạn

Khi không có công thức giải tích của hàm hoặc chỉ có dữ liệu tính toán, ta có thể ước lượng đạo hàm riêng bằng sai phân hữu hạn.

Với hàm hai biến:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x,y)}h
\]

là sai phân tiến theo \(x\), còn:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x-h,y)}{2h}
\]

là sai phân trung tâm.

Tương tự theo \(y\):

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y)}h
\]

và:

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y-h)}{2h}.
\]

Nếu hàm đủ trơn, sai số cắt cụt của sai phân tiến thường có cấp \(O(h)\), còn sai phân trung tâm có cấp \(O(h^2)\). Tuy nhiên, chọn \(h\) quá nhỏ có thể làm sai số làm tròn số thực trở nên đáng kể.

## 15. Ứng dụng trong khoa học máy tính

### Học máy và tối ưu hóa

Một hàm mất mát có thể phụ thuộc vào nhiều tham số:

\[
L(\theta_1,\ldots,\theta_n).
\]

Đạo hàm riêng:

\[
\frac{\partial L}{\partial\theta_i}
\]

đo mức thay đổi cục bộ của mất mát khi chỉ tham số \(\theta_i\) thay đổi. Gradient tập hợp các đạo hàm riêng và được dùng trong các phương pháp cập nhật tham số như gradient descent:

\[
\theta_i^{\text{mới}}
=\theta_i-\eta\frac{\partial L}{\partial\theta_i},
\]

trong đó \(\eta>0\) là tốc độ học. Công thức cập nhật này được áp dụng đồng thời cho các tham số theo gradient.

### Phân tích độ nhạy

Trong mô hình dự báo, đạo hàm riêng cho biết đầu ra nhạy với từng đầu vào đến mức nào quanh một điểm vận hành. Điều này giúp nhận diện yếu tố có ảnh hưởng cục bộ lớn và kiểm tra tác động của sai số đo đầu vào.

### Kinh tế và tối ưu nguồn lực

Nếu \(Q(K,L)\) là sản lượng phụ thuộc vốn \(K\) và lao động \(L\), thì:

\[
\frac{\partial Q}{\partial K}
\]

được diễn giải là sản phẩm cận biên của vốn khi giữ lao động cố định; tương tự với lao động. Cách diễn giải này giúp so sánh ảnh hưởng cục bộ của các nguồn lực.

### Đồ họa và trường vật lý

Một trường nhiệt độ \(T(x,y,z)\) phụ thuộc vị trí trong không gian. Các đạo hàm riêng cho biết nhiệt độ thay đổi theo từng trục tọa độ khi giữ các tọa độ khác cố định. Gradient nhiệt độ kết hợp các thành phần đó thành hướng tăng nhanh nhất.

### Cơ sở của lan truyền ngược

Trong mạng nơ-ron, đầu ra và hàm mất mát phụ thuộc vào nhiều trọng số. Quy tắc dây chuyền kết hợp các đạo hàm riêng qua từng phép toán để tính gradient của mất mát theo từng trọng số. Đây là nền tảng toán học của lan truyền ngược (backpropagation).

## 16. Quy trình tính đạo hàm riêng

Với hàm \(f(x_1,\ldots,x_n)\), có thể làm theo các bước:

1. Xác định biến cần lấy đạo hàm.
2. Giữ cố định tất cả biến còn lại.
3. Áp dụng quy tắc đạo hàm một biến cho biểu thức theo biến đang xét.
4. Nếu có hàm hợp, dùng quy tắc dây chuyền.
5. Rút gọn biểu thức và ghi rõ các điều kiện miền xác định.
6. Nếu cần giá trị tại một điểm, thay tọa độ sau khi đã tính đạo hàm.
7. Kiểm tra đơn vị và diễn giải dấu, độ lớn theo ý nghĩa của bài toán.

Khi phân tích nhiều biến cùng thay đổi, dùng vi phân toàn phần hoặc quy tắc dây chuyền thay vì chỉ dùng một đạo hàm riêng.

## 17. Những lỗi thường gặp

- **Cho tất cả biến cùng thay đổi khi lấy đạo hàm riêng:** chỉ một biến được thay đổi; các biến còn lại phải cố định.
- **Coi biến còn lại là 0:** giữ cố định không có nghĩa là đặt bằng 0; phải giữ nguyên giá trị ký hiệu của biến đó.
- **Quên quy tắc dây chuyền:** đạo hàm của \(e^{xy}\) theo \(x\) là \(ye^{xy}\), không phải chỉ \(e^{xy}\).
- **Nhầm đạo hàm riêng với đạo hàm theo thời gian:** khi nhiều biến phụ thuộc \(t\), cần dùng quy tắc dây chuyền.
- **Coi đạo hàm riêng bằng 0 là hàm không đổi:** nó chỉ cho biết tốc độ thay đổi bậc nhất theo một hướng tọa độ tại điểm đó.
- **Cho rằng các đạo hàm hỗn hợp luôn bằng nhau:** cần điều kiện chính quy, chẳng hạn tính liên tục của các đạo hàm hỗn hợp trong lân cận.
- **Suy ra liên tục từ sự tồn tại của các đạo hàm riêng tại một điểm:** kết luận này không đúng với hàm nhiều biến.
- **Suy ra khả vi chỉ từ tính liên tục và các đạo hàm riêng tồn tại tại điểm:** hai điều kiện đó chưa đủ; cần điều kiện mạnh hơn.
- **Quên đơn vị:** đạo hàm riêng có đơn vị đầu ra chia cho đơn vị đầu vào tương ứng.
- **Chọn bước sai phân quá nhỏ:** sai số làm tròn có thể làm kết quả kém chính xác.

## 18. Bài tập tự kiểm tra

**Bài 1.** Cho \(f(x,y)=x^2y+3xy^2\). Tính \(f_x\) và \(f_y\).

**Bài 2.** Với hàm ở Bài 1, tính hai đạo hàm riêng tại \((1,2)\).

**Bài 3.** Cho \(g(x,y)=e^{xy}+\sin(x+2y)\). Tính \(g_x\) và \(g_y\).

**Bài 4.** Cho \(F(x,y,z)=x^2y+yz^2+3xz\). Tính \(F_x,F_y,F_z\).

**Bài 5.** Giải thích bằng giới hạn ý nghĩa của \(f_x(a,b)\). Biến nào được giữ cố định?

**Bài 6.** Cho \(f(x,y)=x^2+y^2\), với \(x=t,y=2t\). Tính \(dz/dt\) bằng quy tắc dây chuyền.

**Bài 7.** Nếu \(f_{xy}\) và \(f_{yx}\) liên tục trong một lân cận của điểm, ta có thể kết luận gì tại điểm đó?

**Bài 8.** Nêu một lý do vì sao sự tồn tại của hai đạo hàm riêng tại gốc không bảo đảm hàm liên tục tại gốc.

**Bài 9.** Với \(f(x,y)=x^2+3y^2\), tính gradient tại \((1,2)\).

**Bài 10.** Viết công thức sai phân trung tâm để xấp xỉ \(f_y(x,y)\).

### Đáp án gợi ý

1. \(f_x=2xy+3y^2\), \(f_y=x^2+6xy\).
2. \(f_x(1,2)=16\), \(f_y(1,2)=13\).
3. \(g_x=ye^{xy}+\cos(x+2y)\), \(g_y=xe^{xy}+2\cos(x+2y)\).
4. \(F_x=2xy+3z\), \(F_y=x^2+z^2\), \(F_z=2yz+3x\).
5. \(f_x(a,b)=\lim_{h\to0}[f(a+h,b)-f(a,b)]/h\); biến \(y=b\) được giữ cố định.
6. \(f_x=2x\), \(f_y=2y\), nên \(dz/dt=2t+2(2t)\cdot2=10t\).
7. Theo định lý Clairaut, \(f_{xy}(a,b)=f_{yx}(a,b)\).
8. Ví dụ hàm \(f(x,y)=xy/(x^2+y^2)\) ngoài gốc và \(f(0,0)=0\) có hai đạo hàm riêng tại gốc bằng 0 nhưng theo đường \(y=x\), giá trị luôn bằng \(1/2\), nên không liên tục.
9. \(\nabla f=(2x,6y)\), do đó \(\nabla f(1,2)=(2,12)\).
10. \(f_y(x,y)\approx[f(x,y+h)-f(x,y-h)]/(2h)\).

## Kết luận

Đạo hàm riêng của hàm nhiều biến là đạo hàm theo một biến khi giữ cố định các biến còn lại. Nó đo độ dốc của lát cắt bề mặt và độ nhạy cục bộ của đầu ra theo từng đầu vào. Các đạo hàm riêng có thể kết hợp thành gradient, vi phân toàn phần và quy tắc dây chuyền để mô tả thay đổi khi nhiều biến cùng biến thiên. Đạo hàm hỗn hợp mô tả tương tác giữa các biến; sự bằng nhau của chúng cần điều kiện chính quy phù hợp. Cần phân biệt sự tồn tại của đạo hàm riêng, tính liên tục và tính khả vi vì đây là các tính chất khác nhau. Những khái niệm này cung cấp nền tảng cho tối ưu hóa, học máy, phân tích độ nhạy và mô hình hóa các hệ thống nhiều biến.
