# Gradient và hướng tăng nhanh nhất

Một hàm nhiều biến mô tả đại lượng phụ thuộc đồng thời vào nhiều đầu vào: thời gian chạy phụ thuộc kích thước dữ liệu và số luồng, nhiệt độ phụ thuộc vị trí trong không gian, còn hàm mất mát của mô hình học máy phụ thuộc hàng nghìn tham số. Khi muốn biết thay đổi đầu vào theo hướng nào làm đại lượng tăng nhanh nhất, ta cần một công cụ gom các đạo hàm riêng thành một vector.

Công cụ đó là **gradient**. Gradient chỉ hướng tăng nhanh nhất tại một điểm đối với chuẩn Euclid; độ dài của nó cho biết tốc độ tăng lớn nhất theo một đơn vị dịch chuyển. Tích vô hướng giữa gradient và một vector hướng cho ta **đạo hàm theo hướng**, nhờ đó có thể đánh giá mức thay đổi khi di chuyển theo một hướng bất kỳ.

Bài học thuộc chương **Giải tích nhiều biến** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Tính gradient của hàm nhiều biến từ các đạo hàm riêng.
- Giải thích gradient như hướng tăng nhanh nhất và độ lớn của gradient như tốc độ tăng lớn nhất.
- Tính đạo hàm theo một hướng đã cho và phân biệt vector hướng với vector đơn vị.
- Chứng minh kết quả hướng tăng nhanh nhất bằng bất đẳng thức Cauchy–Schwarz.
- Nhận biết quan hệ vuông góc giữa gradient và đường mức.
- Dùng gradient để xác định vector pháp tuyến của đường mức hoặc mặt mức.
- Áp dụng quy tắc dây chuyền để tính tốc độ thay đổi dọc theo một quỹ đạo.
- Thực hiện một bước cập nhật gradient ascent hoặc gradient descent.
- Nhận biết điểm gradient bằng 0 và giới hạn của kết luận từ đạo hàm bậc nhất.
- Liên hệ gradient với tối ưu hóa, học máy, xử lý tín hiệu và mô hình hóa vật lý.

## 1. Hàm nhiều biến và tốc độ thay đổi

Một hàm hai biến có dạng:

\[
f:\mathbb R^2\to\mathbb R,\qquad f(x,y).
\]

Đầu vào là một điểm \((x,y)\), đầu ra là một số thực. Tương tự, hàm ba biến có dạng \(f(x,y,z)\), còn hàm \(n\) biến có dạng:

\[
f:\mathbb R^n\to\mathbb R.
\]

Trong ứng dụng, các biến đầu vào có thể là tọa độ, tham số của mô hình, kích thước dữ liệu hoặc các đại lượng điều khiển.

Ví dụ:

- \(f(x,y)\) là nhiệt độ tại vị trí \((x,y)\).
- \(f(x,y)\) là độ trễ dự đoán khi tải và số luồng có giá trị \(x,y\).
- \(L(\theta_1,\ldots,\theta_n)\) là hàm mất mát phụ thuộc các tham số của mô hình.

Ta thường muốn biết: nếu thay đổi đầu vào một lượng nhỏ, đầu ra biến đổi như thế nào?

Với một biến, đạo hàm \(f'(x)\) đo tốc độ thay đổi theo trục số. Với nhiều biến, có nhiều hướng dịch chuyển khác nhau, nên cần mô tả sự thay đổi theo từng tọa độ và theo từng hướng tổng quát.

## 2. Đạo hàm riêng

Với hàm hai biến \(f(x,y)\), đạo hàm riêng theo \(x\) tại điểm \((a,b)\) được định nghĩa bằng cách giữ \(y=b\) cố định:

\[
\boxed{
f_x(a,b)=
\lim_{h\to0}
\frac{f(a+h,b)-f(a,b)}h
}
\]

nếu giới hạn tồn tại.

Tương tự, đạo hàm riêng theo \(y\):

\[
\boxed{
f_y(a,b)=
\lim_{h\to0}
\frac{f(a,b+h)-f(a,b)}h.
}
\]

Khi tính đạo hàm riêng theo một biến, xem các biến còn lại như hằng số.

### 2.1. Ví dụ tính đạo hàm riêng

Cho:

\[
f(x,y)=x^2y+3xy^2.
\]

Đạo hàm theo \(x\):

\[
f_x(x,y)=2xy+3y^2.
\]

Đạo hàm theo \(y\):

\[
f_y(x,y)=x^2+6xy.
\]

Tại điểm \((1,2)\):

\[
f_x(1,2)=4+12=16,
\]

\[
f_y(1,2)=1+12=13.
\]

Diễn giải:

- Nếu chỉ tăng \(x\) một lượng nhỏ trong khi giữ \(y=2\), tốc độ thay đổi bậc nhất của \(f\) là 16 đơn vị đầu ra trên một đơn vị \(x\).
- Nếu chỉ tăng \(y\) một lượng nhỏ trong khi giữ \(x=1\), tốc độ thay đổi bậc nhất là 13 đơn vị đầu ra trên một đơn vị \(y\).

### 2.2. Đạo hàm riêng không mô tả mọi hướng

Hai đạo hàm riêng đo thay đổi dọc theo các trục tọa độ. Nhưng một hướng bất kỳ có thể thay đổi đồng thời nhiều tọa độ.

Ví dụ, khi di chuyển theo hướng \((1,1)\), cả \(x\) và \(y\) cùng tăng. Tốc độ thay đổi theo hướng này cần kết hợp cả hai đạo hàm riêng. Gradient cung cấp đúng cấu trúc để thực hiện phép kết hợp đó.

## 3. Gradient là gì?

Với hàm khả vi \(f:\mathbb R^n\to\mathbb R\), **gradient** tại điểm \(x\) là vector gồm tất cả đạo hàm riêng bậc nhất:

\[
\boxed{
\nabla f(x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
}
\]

Với hàm hai biến:

\[
\boxed{
\nabla f(x,y)=
\begin{bmatrix}
f_x(x,y)\\
f_y(x,y)
\end{bmatrix}.
}
\]

Với hàm ba biến:

\[
\nabla f(x,y,z)=
\begin{bmatrix}
f_x\\f_y\\f_z
\end{bmatrix}.
\]

Gradient là vector, không phải một số. Nó chứa thông tin về hướng và tốc độ thay đổi bậc nhất của hàm tại điểm đang xét.

### 3.1. Ví dụ

Cho:

\[
f(x,y)=x^2+2xy+3y^2.
\]

Ta có:

\[
f_x=2x+2y,\qquad f_y=2x+6y.
\]

Vậy:

\[
\boxed{
\nabla f(x,y)=
\begin{bmatrix}
2x+2y\\
2x+6y
\end{bmatrix}.
}
\]

Tại \((1,-1)\):

\[
\nabla f(1,-1)=
\begin{bmatrix}
0\\-4
\end{bmatrix}.
\]

Tại điểm này, thành phần theo \(x\) bằng 0 còn thành phần theo \(y\) âm. Vì vậy, thay đổi nhỏ theo trục \(y\) có ảnh hưởng bậc nhất, còn thay đổi chỉ theo trục \(x\) không làm thay đổi hàm ở bậc nhất tại điểm đó.

### 3.2. Gradient phụ thuộc điểm

Gradient thường thay đổi khi điểm đầu vào thay đổi. Với ví dụ trên:

\[
\nabla f(x,y)=(2x+2y,\ 2x+6y)^T.
\]

Ta phải tính gradient tại điểm cần xét trước khi kết luận về hướng tăng. Không có một hướng tăng nhanh nhất cố định cho toàn bộ hàm nói chung.

## 4. Vi phân toàn phần và xấp xỉ tuyến tính

Nếu \(f\) khả vi tại \(a\in\mathbb R^n\), với một dịch chuyển nhỏ \(h\), ta có xấp xỉ:

\[
f(a+h)\approx f(a)+\nabla f(a)^Th.
\]

Phần tuyến tính:

\[
df=\nabla f(a)^T h
\]

được gọi là vi phân toàn phần tại điểm \(a\).

Với hàm hai biến:

\[
\boxed{
df=f_x(a,b)\,dx+f_y(a,b)\,dy.
}
\]

Đây là công thức kết hợp các thay đổi nhỏ theo từng tọa độ.

### 4.1. Ví dụ xấp xỉ thay đổi

Với:

\[
f(x,y)=x^2+2xy+3y^2
\]

tại \((1,-1)\), ta có:

\[
f(1,-1)=2,\qquad \nabla f(1,-1)=(0,-4)^T.
\]

Nếu dịch chuyển:

\[
h=(0.01,0.02)^T,
\]

thay đổi tuyến tính dự đoán là:

\[
\Delta f\approx\nabla f^Th
=0(0.01)-4(0.02)=-0.08.
\]

Vì vậy:

\[
f(1.01,-0.98)\approx2-0.08=1.92.
\]

Xấp xỉ tuyến tính thường tốt khi dịch chuyển đủ nhỏ và hàm khả vi ổn định trong vùng đang xét. Nó không phải đẳng thức chính xác cho một thay đổi hữu hạn.

### 4.2. Ý nghĩa hình học

Gradient là vector hệ số của xấp xỉ tuyến tính. Mặt phẳng tiếp xúc của đồ thị \(z=f(x,y)\) tại \((a,b,f(a,b))\) có phương trình:

\[
z=f(a,b)+f_x(a,b)(x-a)+f_y(a,b)(y-b).
\]

Độ dốc của mặt phẳng tiếp xúc theo từng trục được cho bởi các đạo hàm riêng. Gradient kết hợp hai độ dốc đó thành một vector trong mặt phẳng đầu vào.

## 5. Đạo hàm theo hướng

Cho một vector hướng \(v\ne0\). Để đo tốc độ thay đổi trên mỗi đơn vị khoảng cách theo hướng đó, ta chuẩn hóa:

\[
u=\frac{v}{\|v\|_2}.
\]

Vector \(u\) là vector đơn vị.

**Đạo hàm theo hướng** của \(f\) tại \(a\) theo hướng đơn vị \(u\) được định nghĩa:

\[
\boxed{
D_uf(a)=
\lim_{t\to0}
\frac{f(a+tu)-f(a)}t
}
\]

nếu giới hạn tồn tại.

Nếu \(f\) khả vi tại \(a\), ta có:

\[
\boxed{
D_uf(a)=\nabla f(a)^Tu.
}
\]

Với hàm hai biến và \(u=(u_1,u_2)^T\):

\[
D_uf(a,b)=f_x(a,b)u_1+f_y(a,b)u_2.
\]

### 5.1. Chứng minh công thức đạo hàm theo hướng

Vì \(f\) khả vi tại \(a\), xấp xỉ tuyến tính cho biết:

\[
f(a+tu)=f(a)+t\nabla f(a)^Tu+o(t).
\]

Trừ \(f(a)\), chia cho \(t\):

\[
\frac{f(a+tu)-f(a)}t
=
\nabla f(a)^Tu+\frac{o(t)}t.
\]

Khi \(t\to0\), số hạng cuối tiến về 0. Do đó:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

### 5.2. Vector hướng chưa chuẩn hóa

Nếu đề bài cho vector \(v\) nhưng không nói đó là vector đơn vị, tốc độ thay đổi trên một đơn vị khoảng cách là:

\[
\boxed{
D_{\frac v{\|v\|}}f(a)
=
\frac{\nabla f(a)^Tv}{\|v\|}.
}
\]

Nếu xét đường tham số \(a+tv\), đạo hàm theo tham số \(t\) là:

\[
\frac{d}{dt}f(a+tv)\bigg|_{t=0}
=\nabla f(a)^Tv.
\]

Hai đại lượng khác nhau khi \(\|v\|\ne1\): một đại lượng tính theo đơn vị của tham số \(t\), đại lượng kia tính theo một đơn vị khoảng cách.

## 6. Ví dụ tính đạo hàm theo hướng

Cho:

\[
f(x,y)=x^2+2xy+3y^2
\]

và điểm:

\[
a=(1,-1).
\]

Ta đã tính:

\[
\nabla f(a)=
\begin{bmatrix}0\\-4\end{bmatrix}.
\]

Xét hướng:

\[
v=(3,4).
\]

Chuẩn:

\[
\|v\|_2=\sqrt{3^2+4^2}=5.
\]

Vector đơn vị:

\[
u=\left(\frac35,\frac45\right).
\]

Đạo hàm theo hướng:

\[
\begin{aligned}
D_uf(a)
&=\nabla f(a)^Tu\\
&=0\cdot\frac35-4\cdot\frac45\\
&=-\frac{16}{5}.
\end{aligned}
\]

Kết quả âm cho biết khi đi từ điểm \((1,-1)\) theo hướng \(v=(3,4)\), hàm giảm ở bậc nhất với tốc độ \(16/5\) đơn vị đầu ra trên một đơn vị khoảng cách.

Nếu dùng trực tiếp vector chưa chuẩn hóa \(v=(3,4)\), đạo hàm theo tham số là:

\[
\nabla f(a)^Tv=-16.
\]

Nó lớn gấp 5 lần vì mỗi đơn vị tham số \(t\) làm điểm dịch chuyển một khoảng cách 5.

## 7. Hướng tăng nhanh nhất

Từ công thức đạo hàm theo hướng:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

Với mọi vector đơn vị \(u\), bất đẳng thức Cauchy–Schwarz cho:

\[
\nabla f(a)^Tu
\leq
\|\nabla f(a)\|_2\|u\|_2
=\|\nabla f(a)\|_2.
\]

Do đó:

\[
\boxed{
D_uf(a)\leq\|\nabla f(a)\|_2.
}
\]

Nếu \(\nabla f(a)\ne0\), dấu bằng đạt được khi \(u\) cùng hướng với gradient:

\[
\boxed{
u_{\max}
=
\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
}
\]

Vậy:

- **Hướng tăng nhanh nhất** là hướng gradient.
- **Tốc độ tăng lớn nhất trên một đơn vị khoảng cách** bằng chuẩn của gradient.

\[
\boxed{
\max_{\|u\|_2=1}D_uf(a)=\|\nabla f(a)\|_2.
}
\]

### 7.1. Chứng minh bằng Cauchy–Schwarz và điều kiện dấu bằng

Bất đẳng thức Cauchy–Schwarz cho:

\[
|\nabla f(a)^Tu|
\leq\|\nabla f(a)\|_2\|u\|_2.
\]

Vì \(\|u\|_2=1\):

\[
D_uf(a)\leq\|\nabla f(a)\|_2.
\]

Dấu bằng ở phía trên xảy ra khi \(u\) là bội dương của \(\nabla f(a)\). Chuẩn hóa để \(\|u\|=1\), ta thu được:

\[
u=\frac{\nabla f(a)}{\|\nabla f(a)\|}.
\]

Đây là hướng làm đạo hàm theo hướng đạt cực đại.

### 7.2. Hướng giảm nhanh nhất

Để đạo hàm theo hướng nhỏ nhất, chọn vector đơn vị ngược hướng gradient:

\[
\boxed{
u_{\min}
=
-\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
}
\]

Khi đó:

\[
\boxed{
\min_{\|u\|_2=1}D_uf(a)
=-\|\nabla f(a)\|_2.
}
\]

Đây là hướng giảm nhanh nhất tại điểm đang xét.

### 7.3. Khi gradient bằng 0

Nếu:

\[
\nabla f(a)=0,
\]

thì với mọi hướng đơn vị \(u\):

\[
D_uf(a)=0.
\]

Mọi đạo hàm theo hướng bậc nhất đều bằng 0. Khi đó không có một hướng tăng nhanh nhất được xác định bởi gradient ở bậc nhất.

Điều này không có nghĩa điểm \(a\) chắc chắn là cực đại hoặc cực tiểu. Điểm đó có thể là:

- Cực tiểu địa phương.
- Cực đại địa phương.
- Điểm yên ngựa.
- Một điểm dừng không phải cực trị.

Cần xét đạo hàm bậc hai, cấu trúc lân cận hoặc các điều kiện khác để phân loại.

## 8. Góc giữa gradient và hướng dịch chuyển

Gọi \(\theta\) là góc giữa gradient và vector đơn vị \(u\). Khi gradient khác 0:

\[
\nabla f(a)^Tu
=
\|\nabla f(a)\|_2\cos\theta.
\]

Vì vậy:

\[
\boxed{
D_uf(a)=\|\nabla f(a)\|_2\cos\theta.
}
\]

Công thức cho phép đọc dấu của tốc độ thay đổi:

- Nếu \(0\leq\theta<\pi/2\), đạo hàm theo hướng dương: hàm tăng.
- Nếu \(\theta=\pi/2\), đạo hàm theo hướng bằng 0: không có thay đổi bậc nhất.
- Nếu \(\pi/2<\theta\leq\pi\), đạo hàm theo hướng âm: hàm giảm.
- Nếu \(\theta=0\), đạt tốc độ tăng lớn nhất.
- Nếu \(\theta=\pi\), đạt tốc độ giảm nhanh nhất.

### 8.1. Minh họa

Giả sử:

\[
\|\nabla f(a)\|=10.
\]

Nếu hướng dịch chuyển tạo góc \(60^\circ\) với gradient:

\[
D_uf(a)=10\cos60^\circ=5.
\]

Nếu hướng vuông góc với gradient:

\[
D_uf(a)=10\cos90^\circ=0.
\]

Nếu hướng ngược gradient:

\[
D_uf(a)=10\cos180^\circ=-10.
\]

Như vậy, không chỉ độ lớn gradient mà cả góc của hướng dịch chuyển cũng quyết định tốc độ thay đổi.

## 9. Gradient vuông góc với đường mức

Với hàm hai biến, **đường mức** tại giá trị \(c\) là tập điểm thỏa:

\[
f(x,y)=c.
\]

Với hàm ba biến, tập \(f(x,y,z)=c\) thường là một mặt mức.

Nếu một đường cong \(\gamma(t)\) nằm trên đường mức, thì:

\[
f(\gamma(t))=c.
\]

Lấy đạo hàm theo \(t\) bằng quy tắc dây chuyền:

\[
\nabla f(\gamma(t))^T\gamma'(t)=0.
\]

Vector \(\gamma'(t)\) là vector tiếp tuyến của đường mức. Vì tích vô hướng với gradient bằng 0, gradient vuông góc với tiếp tuyến.

Do đó, tại điểm mà gradient khác 0:

\[
\boxed{
\nabla f\text{ vuông góc với đường mức }f(x,y)=c.
}
\]

Trong không gian ba chiều, gradient vuông góc với mặt phẳng tiếp tuyến của mặt mức.

### 9.1. Ví dụ đường tròn

Xét:

\[
f(x,y)=x^2+y^2.
\]

Đường mức \(f(x,y)=r^2\) là đường tròn bán kính \(r\):

\[
x^2+y^2=r^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\2y\end{bmatrix}.
\]

Vector này hướng từ tâm ra ngoài, tức vuông góc với tiếp tuyến đường tròn tại mọi điểm khác gốc.

Điều này phù hợp với trực giác: đi theo bán kính làm thay đổi khoảng cách đến tâm nhanh nhất; đi dọc theo đường tròn không làm thay đổi giá trị \(x^2+y^2\) ở bậc nhất.

### 9.2. Gradient là vector pháp tuyến

Nếu đường mức được mô tả bởi:

\[
F(x,y)=0,
\]

thì tại điểm chính quy, \(\nabla F\) là một vector pháp tuyến của đường cong. Trong ba chiều, nó là vector pháp tuyến của mặt:

\[
F(x,y,z)=0.
\]

Điều kiện chính quy thường yêu cầu gradient khác 0 tại điểm đang xét. Nếu gradient bằng 0, phương trình mức có thể có điểm kỳ dị và không xác định được pháp tuyến bằng công thức đơn giản này.

## 10. Quy tắc dây chuyền và tốc độ dọc theo quỹ đạo

Đầu vào của hàm nhiều biến có thể thay đổi theo thời gian. Giả sử:

\[
x=x(t),\qquad y=y(t),
\]

và:

\[
z(t)=f(x(t),y(t)).
\]

Quy tắc dây chuyền cho:

\[
\boxed{
\frac{dz}{dt}
=
f_x\frac{dx}{dt}
+
f_y\frac{dy}{dt}.
}
\]

Viết bằng gradient:

\[
\boxed{
\frac{dz}{dt}
=
\nabla f(x(t),y(t))^T
\begin{bmatrix}x'(t)\\y'(t)\end{bmatrix}.
}
\]

Trong \(n\) chiều:

\[
\frac{d}{dt}f(x(t))
=
\nabla f(x(t))^Tx'(t).
\]

Nếu tốc độ vector \(x'(t)\ne0\), đạo hàm theo hướng chuyển động trên một đơn vị khoảng cách bằng:

\[
D_uf=\nabla f^T\frac{x'(t)}{\|x'(t)\|}.
\]

### 10.1. Ví dụ chuyển động trong trường nhiệt độ

Giả sử nhiệt độ:

\[
T(x,y)=x^2+xy.
\]

Một vật di chuyển theo quỹ đạo:

\[
x(t)=t,\qquad y(t)=2t.
\]

Ta có:

\[
T_x=2x+y,\qquad T_y=x.
\]

Tại thời điểm \(t=1\), vị trí là \((1,2)\), nên:

\[
\nabla T(1,2)=
\begin{bmatrix}4\\1\end{bmatrix}.
\]

Vận tốc:

\[
x'(1)=1,\qquad y'(1)=2.
\]

Tốc độ thay đổi nhiệt độ theo thời gian:

\[
\frac{dT}{dt}
=4(1)+1(2)=6.
\]

Nhiệt độ tăng 6 đơn vị trên một đơn vị thời gian tại thời điểm đó.

### 10.2. Phân biệt tốc độ theo thời gian và theo khoảng cách

Nếu vật chuyển động nhanh gấp đôi nhưng đi cùng hướng, đạo hàm theo thời gian cũng tăng gấp đôi. Đạo hàm theo hướng đơn vị không đổi vì nó đo tốc độ thay đổi trên một đơn vị khoảng cách.

Điều này quan trọng khi so sánh một hướng hình học với một quỹ đạo có tốc độ chuyển động khác nhau.

## 11. Gradient và tối ưu hóa không ràng buộc

Gradient là nền tảng của nhiều thuật toán tối ưu hóa.

Giả sử muốn tìm cực tiểu của hàm khả vi:

\[
\min_{x\in\mathbb R^n}f(x).
\]

Nếu \(x^\ast\) là cực tiểu địa phương nằm bên trong miền xác định và \(f\) khả vi tại đó, điều kiện cần bậc nhất là:

\[
\boxed{\nabla f(x^\ast)=0.}
\]

Các điểm thỏa điều kiện này gọi là điểm dừng (stationary points).

Điều kiện này là cần nhưng không đủ. Một điểm dừng có thể là cực đại hoặc điểm yên ngựa. Để phân loại, ta thường xét ma trận Hessian gồm các đạo hàm riêng bậc hai.

### 11.1. Gradient descent

Để giảm hàm mục tiêu, ta đi theo hướng giảm nhanh nhất:

\[
-\nabla f(x).
\]

Một bước cập nhật gradient descent:

\[
\boxed{
x_{k+1}=x_k-\eta_k\nabla f(x_k),
}
\]

trong đó \(\eta_k>0\) là learning rate hoặc bước học.

Nếu dùng bước đủ nhỏ và các điều kiện phù hợp, hàm mục tiêu thường giảm ở bước cục bộ. Nhưng bước quá lớn có thể vượt qua vùng tốt, dao động hoặc làm hàm tăng.

### 11.2. Gradient ascent

Nếu muốn tăng hàm mục tiêu, ta dùng:

\[
\boxed{
x_{k+1}=x_k+\eta_k\nabla f(x_k).
}
\]

Gradient ascent thường dùng để tối đa hóa một hàm điểm số hoặc mục tiêu.

### 11.3. Vì sao dấu cộng và dấu trừ?

Gradient chỉ hướng tăng nhanh nhất:

- Tối đa hóa: cộng một bước theo gradient.
- Tối thiểu hóa: trừ một bước theo gradient.

Không nên nhầm gradient của hàm với hướng cập nhật. Hướng cập nhật phụ thuộc mục tiêu tối ưu hóa.

## 12. Ví dụ gradient descent

Xét hàm:

\[
f(x,y)=x^2+2y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\4y\end{bmatrix}.
\]

Bắt đầu tại:

\[
x_0=(2,1)^T
\]

và chọn bước học \(\eta=0.1\).

Ta có:

\[
\nabla f(x_0)=
\begin{bmatrix}4\\4\end{bmatrix}.
\]

Cập nhật:

\[
\begin{aligned}
x_1
&=x_0-0.1\nabla f(x_0)\\
&=
\begin{bmatrix}2\\1\end{bmatrix}
-
\begin{bmatrix}0.4\\0.4\end{bmatrix}\\
&=
\begin{bmatrix}1.6\\0.6\end{bmatrix}.
\end{aligned}
\]

Giá trị hàm ban đầu:

\[
f(2,1)=4+2=6.
\]

Sau bước cập nhật:

\[
f(1.6,0.6)=1.6^2+2(0.6)^2
=2.56+0.72=3.28.
\]

Giá trị hàm giảm từ 6 xuống 3.28. Đây là một bước giảm có hiệu quả với điểm bắt đầu và learning rate đã chọn.

### 12.1. Ảnh hưởng của learning rate

Với cùng hàm, nếu chọn \(\eta\) quá lớn, bước cập nhật có thể vượt qua điểm cực tiểu và làm hàm tăng. Nếu \(\eta\) quá nhỏ, tiến độ giảm có thể chậm.

Trong thực tế, người ta có thể dùng:

- Learning rate cố định.
- Learning rate giảm theo thời gian.
- Line search để chọn bước phù hợp.
- Phương pháp thích nghi theo lịch sử gradient.

Gradient xác định hướng cục bộ, còn quy tắc chọn bước quyết định đi bao xa.

## 13. Gradient trong học máy

Một mô hình học máy thường có hàm mất mát:

\[
L(\theta_1,\ldots,\theta_n).
\]

Vector tham số:

\[
\theta=
\begin{bmatrix}
\theta_1\\\vdots\\\theta_n
\end{bmatrix}
\]

và gradient:

\[
\nabla_\theta L
=
\begin{bmatrix}
\frac{\partial L}{\partial\theta_1}\\
\vdots\\
\frac{\partial L}{\partial\theta_n}
\end{bmatrix}.
\]

Mỗi thành phần cho biết thay đổi bậc nhất của loss khi thay đổi một tham số trong khi giữ các tham số khác cố định.

Gradient descent cập nhật:

\[
\theta_{k+1}=\theta_k-\eta\nabla_\theta L(\theta_k).
\]

Trong mạng nơ-ron, lan truyền ngược (backpropagation) sử dụng quy tắc dây chuyền để tính gradient của hàm mất mát theo nhiều lớp tham số.

### 13.1. Gradient trên toàn bộ dữ liệu và mini-batch

Nếu hàm mất mát là trung bình trên \(N\) mẫu:

\[
L(\theta)=\frac1N\sum_{i=1}^N\ell_i(\theta),
\]

thì:

\[
\nabla L(\theta)=\frac1N\sum_{i=1}^N\nabla\ell_i(\theta).
\]

Tính gradient trên toàn bộ dữ liệu có thể tốn chi phí lớn. Mini-batch dùng một tập con để ước lượng gradient, giảm chi phí mỗi bước nhưng thêm nhiễu ngẫu nhiên.

Dù thuật toán khác nhau, ý tưởng cơ bản vẫn là dùng gradient để chọn hướng làm giảm hàm mất mát.

### 13.2. Gradient không bảo đảm tìm được cực tiểu toàn cục

Nếu hàm mất mát không lồi, có thể tồn tại nhiều cực tiểu địa phương, điểm yên ngựa và vùng phẳng. Gradient descent là phương pháp cục bộ; kết quả phụ thuộc điểm khởi tạo, learning rate và cấu trúc hàm.

Vì vậy, việc tính đúng gradient là điều kiện quan trọng nhưng không tự bảo đảm thuật toán tìm được nghiệm toàn cục.

## 14. Tối ưu hóa có ràng buộc và hướng khả thi

Nếu đầu vào phải nằm trên một đường cong hoặc mặt ràng buộc, không phải mọi hướng đều được phép.

Ví dụ, muốn tăng \(f(x,y)\) nhưng bắt buộc:

\[
g(x,y)=0.
\]

Một hướng dịch chuyển khả thi tại điểm chính quy phải nằm trong không gian tiếp tuyến của đường ràng buộc. Gradient của \(g\) vuông góc với không gian tiếp tuyến.

Tại nghiệm tối ưu có ràng buộc và dưới các điều kiện chính quy phù hợp, gradient của mục tiêu phải song song với gradient ràng buộc:

\[
\boxed{
\nabla f=\lambda\nabla g.
}
\]

Đây là điều kiện nhân tử Lagrange cho một ràng buộc đẳng thức.

### 14.1. Ví dụ đường tròn

Muốn cực đại hóa:

\[
f(x,y)=x
\]

trên đường tròn:

\[
g(x,y)=x^2+y^2-1=0.
\]

Ta có:

\[
\nabla f=(1,0)^T,\qquad
\nabla g=(2x,2y)^T.
\]

Điều kiện:

\[
(1,0)=\lambda(2x,2y).
\]

Từ thành phần thứ hai, \(y=0\). Kết hợp \(x^2+y^2=1\), ta có \(x=\pm1\). Điểm cực đại là \((1,0)\), nơi \(f=1\); điểm cực tiểu là \((-1,0)\), nơi \(f=-1\).

Gradient của mục tiêu không nhất thiết bằng 0 tại nghiệm có ràng buộc. Thay vào đó, nó vuông góc với hướng tiếp tuyến khả thi.

### 14.2. Chiếu gradient lên không gian tiếp tuyến

Với ràng buộc tuyến tính hoặc một không gian con tiếp tuyến đã biết, hướng tăng khả thi có thể được tạo bằng cách chiếu gradient lên không gian tiếp tuyến. Thành phần gradient vuông góc với tập khả thi không tạo ra dịch chuyển hợp lệ.

Đây là cơ sở của các phương pháp gradient chiếu (projected gradient) trong tối ưu hóa có ràng buộc.

## 15. Gradient trong hình học và vật lý

### 15.1. Trường vô hướng

Một hàm \(f(x,y,z)\) có thể biểu diễn trường vô hướng, chẳng hạn nhiệt độ, áp suất hoặc thế năng tại mỗi điểm.

Gradient:

\[
\nabla f=
\begin{bmatrix}
f_x\\f_y\\f_z
\end{bmatrix}
\]

chỉ hướng tăng nhanh nhất của đại lượng trường.

Ví dụ, gradient nhiệt độ chỉ hướng nhiệt độ tăng nhanh nhất tại vị trí đang xét.

### 15.2. Thế năng và lực

Nếu \(U(x,y,z)\) là thế năng, lực trong cơ học cổ điển được mô tả bởi:

\[
\boxed{\mathbf F=-\nabla U.}
\]

Lực hướng theo chiều giảm nhanh nhất của thế năng. Dấu âm thể hiện hệ có xu hướng đi xuống vùng thế năng thấp hơn trong mô hình bảo toàn tương ứng.

### 15.3. Đường mức và bản đồ địa hình

Nếu \(h(x,y)\) là độ cao địa hình, các đường đồng mức biểu diễn các điểm có cùng độ cao. Gradient vuông góc với đường đồng mức và chỉ hướng dốc lên nhanh nhất.

Độ lớn \(\|\nabla h\|\) đo độ dốc lớn nhất trên một đơn vị khoảng cách ngang theo mô hình tọa độ Euclid.

## 16. Gradient số và sai phân hữu hạn

Khi hàm chỉ có thể tính bằng chương trình hoặc không có công thức đạo hàm tường minh, ta có thể ước lượng gradient bằng sai phân hữu hạn.

Với hàm hai biến:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x-h,y)}{2h},
\]

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y-h)}{2h}.
\]

Đây là công thức sai phân trung tâm. Sai số cắt cụt thường có cấp \(O(h^2)\) nếu hàm đủ trơn, nhưng khi \(h\) quá nhỏ, sai số làm tròn có thể chi phối.

### 16.1. So sánh sai phân tiến và sai phân trung tâm

Sai phân tiến:

\[
f_x(x,y)\approx\frac{f(x+h,y)-f(x,y)}h
\]

có sai số cắt cụt bậc \(O(h)\) với hàm đủ trơn.

Sai phân trung tâm:

\[
f_x(x,y)\approx\frac{f(x+h,y)-f(x-h,y)}{2h}
\]

thường chính xác hơn với cùng kích thước bước vì sai số cắt cụt bậc \(O(h^2)\).

Tuy nhiên, sai phân trung tâm cần hai lần đánh giá hàm cho mỗi tọa độ, còn sai phân tiến cần một lần đánh giá mới ngoài giá trị tại điểm gốc.

### 16.2. Chọn bước h

- \(h\) quá lớn: sai số xấp xỉ do độ cong của hàm tăng.
- \(h\) quá nhỏ: phép trừ hai số gần nhau có thể làm mất chữ số có nghĩa; sai số làm tròn tăng.
- \(h\) phù hợp: cân bằng sai số cắt cụt và sai số số học.

Trong kiểm tra gradient của chương trình học máy, sai phân hữu hạn thường được dùng để so sánh với gradient tính bằng đạo hàm tự động trên một số tham số và dữ liệu nhỏ.

### 16.3. Mã giả ước lượng gradient

~~~text
finite_difference_gradient(f, x, h):
    g = zero_vector(length(x))

    for i = 1 to length(x):
        x_plus = copy(x)
        x_minus = copy(x)

        x_plus[i] = x_plus[i] + h
        x_minus[i] = x_minus[i] - h

        g[i] = (f(x_plus) - f(x_minus)) / (2 * h)

    return g
~~~

Với bài toán nhiều chiều lớn, việc đánh giá hàm nhiều lần có thể tốn kém. Khi có biểu thức khả vi hoặc đồ thị tính toán, đạo hàm tự động thường hiệu quả và chính xác hơn sai phân hữu hạn.

## 17. Một số giới hạn khi diễn giải gradient

### 17.1. Gradient phụ thuộc hệ tọa độ và thang đo

Gradient được định nghĩa theo tích vô hướng Euclid trong hệ tọa độ đã chọn. Nếu các trục đầu vào có đơn vị rất khác nhau, độ lớn các thành phần có thể phản ánh cả thang đo.

Ví dụ, một đầu vào đo bằng mili giây và đầu vào khác đo bằng byte. Thay đổi đơn vị có thể làm các thành phần gradient thay đổi theo hệ số tương ứng. Khi tối ưu hóa, cần cân nhắc chuẩn hóa đầu vào hoặc chọn thước đo phù hợp.

### 17.2. Hướng tăng nhanh nhất phụ thuộc chuẩn

Kết luận hướng tăng nhanh nhất:

\[
u_{\max}=\frac{\nabla f}{\|\nabla f\|_2}
\]

được phát biểu với điều kiện \(\|u\|_2=1\), tức dùng chuẩn Euclid. Nếu đo độ dài dịch chuyển bằng một chuẩn hoặc metric khác, hướng tối ưu có thể thay đổi.

Trong bài học này, mọi kết luận về hướng tăng nhanh nhất dùng chuẩn Euclid.

### 17.3. Gradient có thể bằng 0 nhưng hàm vẫn thay đổi quanh điểm

Xét:

\[
f(x,y)=x^2-y^2.
\]

Tại gốc:

\[
\nabla f(0,0)=(0,0).
\]

Nhưng dọc trục \(x\), hàm dương khi \(x\ne0\); dọc trục \(y\), hàm âm khi \(y\ne0\). Gốc là điểm yên ngựa, không phải cực đại hay cực tiểu.

### 17.4. Gradient lớn không có nghĩa đầu ra luôn tăng nhanh ở khoảng cách hữu hạn

Gradient là thông tin cục bộ bậc nhất. Khi di chuyển một khoảng lớn, gradient có thể thay đổi đáng kể; đường đi có thể qua vùng hàm tăng chậm, giảm hoặc có cực trị.

Vì vậy, hướng gradient tại điểm hiện tại chỉ bảo đảm tốc độ tăng lớn nhất tức thời theo xấp xỉ vi phân.

## 18. Quy trình giải bài toán gradient và hướng tăng nhanh nhất

Khi gặp bài toán, có thể thực hiện theo thứ tự:

1. **Xác định hàm và điểm.** Ghi rõ \(f\) phụ thuộc những biến nào và cần tính tại đâu.
2. **Tính các đạo hàm riêng.** Lấy đạo hàm theo từng biến, giữ các biến còn lại cố định.
3. **Lập gradient.** Gom các đạo hàm riêng thành vector cột.
4. **Thay tọa độ điểm.** Tính giá trị gradient tại đúng điểm yêu cầu.
5. **Chuẩn hóa vector hướng nếu cần.** Với vector \(v\ne0\), dùng \(u=v/\|v\|\) khi đề hỏi tốc độ trên một đơn vị khoảng cách.
6. **Tính đạo hàm theo hướng.** Dùng \(D_uf=\nabla f^Tu\).
7. **Tìm hướng tăng nhanh nhất.** Nếu gradient khác 0, chuẩn hóa gradient.
8. **Tìm hướng giảm nhanh nhất.** Lấy vector đơn vị ngược hướng gradient.
9. **Diễn giải dấu và độ lớn.** Dấu cho biết tăng/giảm; độ lớn cho biết tốc độ theo hướng đã chuẩn hóa.
10. **Kiểm tra trường hợp đặc biệt.** Nếu gradient bằng 0, không kết luận cực trị chỉ từ đạo hàm bậc nhất.
11. **Nếu có ràng buộc, xét hướng khả thi.** Dùng không gian tiếp tuyến hoặc điều kiện Lagrange thích hợp.

## 19. Những lỗi thường gặp

**Nhầm gradient với một đạo hàm riêng.** Gradient là vector chứa tất cả đạo hàm riêng bậc nhất, không phải chỉ \(f_x\) hoặc \(f_y\).

**Quên thay điểm vào gradient.** Hướng tăng nhanh nhất là hướng của gradient tại điểm đang xét; gradient có thể đổi hướng ở điểm khác.

**Dùng vector hướng chưa chuẩn hóa.** Đạo hàm theo hướng trên một đơn vị khoảng cách cần vector đơn vị. Nếu dùng \(v\) bất kỳ, phải chia tích vô hướng cho \(\|v\|\).

**Nhầm đạo hàm theo tham số với đạo hàm theo khoảng cách.** Trên quỹ đạo \(a+tv\), đạo hàm theo \(t\) là \(\nabla f^Tv\); tốc độ theo đơn vị khoảng cách là \(\nabla f^Tv/\|v\|\).

**Chọn hướng tăng nhanh nhất là gradient chưa chuẩn hóa.** Gradient cho hướng; vector đơn vị cùng hướng là \(\nabla f/\|\nabla f\|\).

**Quên chuẩn của gradient trong tốc độ tăng lớn nhất.** Giá trị cực đại của đạo hàm theo hướng đơn vị là \(\|\nabla f\|\), không phải vector gradient.

**Cho rằng gradient bằng 0 nghĩa là cực tiểu.** Điểm dừng có thể là cực đại, cực tiểu hoặc điểm yên ngựa.

**Cho rằng gradient luôn vuông góc với mọi đường đi.** Gradient vuông góc với tiếp tuyến của đường mức, không phải với mọi đường cong.

**Nhầm đường mức với vector gradient.** Đường mức là tập điểm có cùng giá trị hàm; gradient là vector pháp tuyến tại điểm chính quy.

**Bỏ qua chuẩn đang dùng.** Kết luận hướng tăng nhanh nhất nêu trong bài dựa trên chuẩn Euclid. Thay đổi metric có thể thay đổi hướng tối ưu.

**Coi một bước gradient descent luôn làm loss giảm.** Bước quá lớn hoặc hàm có cấu trúc phức tạp có thể làm giá trị hàm tăng. Cần chọn learning rate phù hợp.

**Dùng gradient bậc nhất để phân loại mọi điểm dừng.** Cần thêm thông tin bậc hai hoặc phân tích lân cận khi gradient bằng 0.

**Bỏ qua thang đo của đầu vào.** Các đơn vị rất khác nhau có thể làm các thành phần gradient khó so sánh và ảnh hưởng quá trình tối ưu.

## 20. Bài tập tự kiểm tra

**Bài 1 — Tính gradient.** Cho:

\[
f(x,y)=3x^2y+y^3.
\]

Tính \(\nabla f(x,y)\).

**Bài 2 — Gradient tại điểm.** Với hàm ở bài 1, tính gradient tại \((1,2)\).

**Bài 3 — Đạo hàm theo hướng.** Cho:

\[
f(x,y)=x^2+y^2
\]

tại điểm \((1,2)\), theo hướng \(v=(3,4)\). Tính đạo hàm theo hướng trên một đơn vị khoảng cách.

**Bài 4 — Hướng tăng nhanh nhất.** Với hàm và điểm ở bài 3, tìm vector đơn vị chỉ hướng tăng nhanh nhất và tốc độ tăng lớn nhất.

**Bài 5 — Hướng giảm nhanh nhất.** Với hàm ở bài 3, tìm hướng giảm nhanh nhất tại \((1,2)\).

**Bài 6 — Góc giữa gradient và hướng.** Tại một điểm, \(\|\nabla f\|=8\). Hướng đơn vị tạo góc \(60^\circ\) với gradient. Tính đạo hàm theo hướng.

**Bài 7 — Vuông góc đường mức.** Cho \(f(x,y)=x^2+4y^2\). Tính gradient tại \((1,1)\) và nêu vector pháp tuyến của đường mức qua điểm đó.

**Bài 8 — Quy tắc dây chuyền.** Cho \(f(x,y)=xy\), \(x(t)=t^2\), \(y(t)=3t\). Tính \(df/dt\) tại \(t=1\).

**Bài 9 — Gradient descent.** Cho \(f(x,y)=x^2+2y^2\), điểm đầu \((2,1)\) và learning rate \(\eta=0.1\). Tính một bước cập nhật gradient descent và giá trị hàm mới.

**Bài 10 — Điểm dừng.** Cho \(f(x,y)=x^2-y^2\). Tính gradient tại gốc và giải thích vì sao gốc không phải cực trị địa phương.

**Bài 11 — Ràng buộc.** Muốn cực đại hóa \(f(x,y)=x\) trên đường tròn \(x^2+y^2=1\). Viết điều kiện Lagrange và xác định điểm cực đại.

**Bài 12 — Sai phân hữu hạn.** Viết công thức sai phân trung tâm để xấp xỉ \(f_x(x,y)\), và nêu một nguyên nhân khiến chọn \(h\) quá nhỏ làm kết quả kém chính xác.

**Đáp án gợi ý:**

1. \(f_x=6xy\), \(f_y=3x^2+3y^2\), nên \(\nabla f=(6xy,3x^2+3y^2)^T\).
2. \(\nabla f(1,2)=(12,15)^T\).
3. \(\nabla f=(2x,2y)^T\), tại \((1,2)\) là \((2,4)^T\). Vector đơn vị \(u=(3/5,4/5)\). Đạo hàm \(=2(3/5)+4(4/5)=22/5\).
4. Hướng tăng nhanh nhất \(u=(1/\sqrt5,2/\sqrt5)\); tốc độ tăng lớn nhất \(\sqrt{2^2+4^2}=2\sqrt5\).
5. Hướng giảm nhanh nhất \(u=(-1/\sqrt5,-2/\sqrt5)\).
6. \(D_uf=8\cos60^\circ=4\).
7. \(\nabla f=(2x,8y)^T\), tại \((1,1)\) là \((2,8)^T\); đây là vector pháp tuyến của đường mức tại điểm.
8. \(z(t)=x(t)y(t)=3t^3\), nên \(z'(1)=9\). Có thể kiểm tra bằng \(f_x=y=3\), \(f_y=x=1\), \(x'(1)=2\), \(y'(1)=3\): \(3(2)+1(3)=9\).
9. \(\nabla f(2,1)=(4,4)^T\). Điểm mới \((1.6,0.6)\); \(f=1.6^2+2(0.6)^2=3.28\).
10. \(\nabla f(0,0)=(0,0)\). Dọc trục \(x\), hàm dương; dọc trục \(y\), hàm âm, nên gốc là điểm yên ngựa.
11. \((1,0)=\lambda(2x,2y)\), kết hợp \(x^2+y^2=1\) cho các điểm dừng \((1,0)\) và \((-1,0)\); cực đại tại \((1,0)\).
12. \(f_x(x,y)\approx[f(x+h,y)-f(x-h,y)]/(2h)\). Nếu \(h\) quá nhỏ, sai số làm tròn và phép trừ hai số gần nhau có thể chi phối.

## 21. Kết luận học tập

Gradient của hàm khả vi nhiều biến là vector các đạo hàm riêng:

\[
\nabla f=
\begin{bmatrix}
f_{x_1}\\
\vdots\\
f_{x_n}
\end{bmatrix}.
\]

Với vector đơn vị \(u\), đạo hàm theo hướng là:

\[
D_uf=\nabla f^Tu.
\]

Bất đẳng thức Cauchy–Schwarz cho biết đạo hàm theo hướng đạt cực đại khi \(u\) cùng hướng gradient. Vì vậy:

\[
u_{\max}=\frac{\nabla f}{\|\nabla f\|},
\qquad
\max_{\|u\|=1}D_uf=\|\nabla f\|.
\]

Gradient cũng vuông góc với đường mức tại điểm chính quy, là thành phần trung tâm của quy tắc dây chuyền và tạo hướng cập nhật cho các thuật toán gradient ascent/descent. Khi gradient bằng 0, cần phân tích thêm để xác định bản chất điểm dừng.

Trong khoa học máy tính, gradient giúp tối ưu hàm mất mát, phân tích độ nhạy, mô hình hóa trường vô hướng và điều khiển các đại lượng phụ thuộc nhiều đầu vào. Khi áp dụng, hãy chuẩn hóa vector hướng nếu cần tốc độ theo đơn vị khoảng cách, xác định rõ chuẩn đang dùng, chọn bước cập nhật phù hợp và không suy ra cực trị chỉ từ điều kiện gradient bằng 0.
