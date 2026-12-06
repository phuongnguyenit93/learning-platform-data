# Ý nghĩa của tính lồi đối với nghiệm tối ưu

## 1. Vì sao tính lồi quan trọng trong tối ưu hóa?

Một bài toán tối ưu thường yêu cầu tìm đầu vào làm cho một đại lượng nhỏ nhất hoặc lớn nhất. Ví dụ, ta có thể muốn giảm thời gian xử lý, giảm chi phí tài nguyên, giảm sai số dự đoán hoặc chọn tham số để tối đa hóa hiệu quả. Với nhiều biến đầu vào, hàm mục tiêu có thể có hình dạng phức tạp và nhiều điểm cực trị.

Khó khăn lớn là phân biệt một **cực tiểu địa phương** với **cực tiểu toàn cục**. Một thuật toán có thể tìm thấy điểm tốt hơn các điểm lân cận nhưng vẫn bỏ lỡ một điểm có giá trị mục tiêu thấp hơn ở nơi khác.

Tính lồi cung cấp cấu trúc hình học giúp giải quyết khó khăn này. Khi hàm mục tiêu lồi trên một miền khả thi lồi, mọi cực tiểu địa phương đều là cực tiểu toàn cục. Nếu hàm còn lồi nghiêm ngặt, nghiệm tối ưu toàn cục nếu tồn tại sẽ là duy nhất. Đây là lý do các bài toán lồi thường dễ phân tích và có bảo đảm toán học rõ ràng hơn.

## 2. Tập lồi và miền khả thi

### 2.1. Định nghĩa tập lồi

Một tập \(C\subseteq\mathbb R^n\) được gọi là **tập lồi** (*convex set*) nếu với mọi hai điểm \(\mathbf x,\mathbf y\in C\), toàn bộ đoạn thẳng nối hai điểm đó cũng nằm trong \(C\):

\[
\boxed{
(1-t)\mathbf x+t\mathbf y\in C
\quad\text{với mọi }t\in[0,1].
}
\]

Khi \(t=0\), ta thu được \(\mathbf x\); khi \(t=1\), ta thu được \(\mathbf y\); các giá trị ở giữa tạo ra các điểm nằm trên đoạn nối hai điểm.

Diễn giải hình học: nếu chọn bất kỳ hai điểm trong tập, ta có thể đi thẳng từ điểm này đến điểm kia mà không rời khỏi tập.

### 2.2. Ví dụ về tập lồi

Các tập sau là lồi:

- Một đường thẳng hoặc một mặt phẳng.
- Một khoảng trên trục số, kể cả khoảng mở, khoảng đóng hoặc nửa khoảng.
- Một hình tròn đặc, hình cầu đặc hoặc ellipsoid đặc.
- Một nửa không gian được xác định bởi bất đẳng thức tuyến tính.
- Giao của một số tập lồi.

Ví dụ, tập

\[
C=\{(x,y)\in\mathbb R^2:x\ge0,\ y\ge0,\ x+y\le1\}
\]

là một tam giác đặc. Nó lồi vì là giao của ba nửa mặt phẳng lồi.

### 2.3. Ví dụ về tập không lồi

Một vành khăn trong mặt phẳng không lồi: có thể chọn hai điểm ở hai phía đối diện của vành khăn sao cho đoạn nối chúng đi qua vùng rỗng ở giữa, nằm ngoài tập.

Tương tự, hợp của hai vùng tách rời thường không lồi. Chỉ cần tìm được một cặp điểm thuộc tập nhưng có ít nhất một điểm trên đoạn nối không thuộc tập là đủ kết luận tập không lồi.

### 2.4. Miền khả thi

Trong bài toán tối ưu có ràng buộc, **miền khả thi** (*feasible set*) là tập tất cả các đầu vào thỏa mãn mọi ràng buộc:

\[
C=\{\mathbf x:g_i(\mathbf x)\le0,\ i=1,\ldots,m;
\ h_j(\mathbf x)=0,\ j=1,\ldots,p\}.
\]

Miền khả thi lồi khi các ràng buộc tạo ra một tập lồi. Một số quy tắc thường dùng:

- Ràng buộc tuyến tính hoặc affine tạo ra nửa không gian hoặc siêu phẳng, đều là tập lồi.
- Tập con mức dưới \(\{\mathbf x:g(\mathbf x)\le c\}\) của một hàm lồi \(g\) là tập lồi.
- Giao của các tập lồi vẫn là tập lồi.
- Ràng buộc đẳng thức affine \(A\mathbf x=\mathbf b\) xác định một tập lồi.

Không phải mọi ràng buộc phi tuyến đều tạo miền lồi. Chẳng hạn, điều kiện \(x^2+y^2\ge1\) mô tả phần bên ngoài hình tròn đặc, không phải một tập lồi.

## 3. Hàm lồi

### 3.1. Định nghĩa bằng đoạn thẳng

Cho \(C\subseteq\mathbb R^n\) là tập lồi. Hàm \(f:C\rightarrow\mathbb R\) được gọi là **hàm lồi** (*convex function*) nếu với mọi \(\mathbf x,\mathbf y\in C\) và \(t\in[0,1]\):

\[
\boxed{
f((1-t)\mathbf x+t\mathbf y)
\le(1-t)f(\mathbf x)+tf(\mathbf y).
}
\]

Giá trị hàm tại điểm nằm giữa hai đầu vào không vượt quá giá trị nội suy tuyến tính giữa hai giá trị ở hai đầu.

Về hình học, đoạn thẳng nối hai điểm trên đồ thị nằm phía trên hoặc trùng với đồ thị của hàm. Với một biến, đồ thị có dạng cong lên như chiếc bát, dù không nhất thiết phải cong lên nghiêm ngặt ở mọi nơi.

### 3.2. Hàm lồi nghiêm ngặt

Hàm \(f\) được gọi là **lồi nghiêm ngặt** (*strictly convex*) nếu với mọi \(\mathbf x\ne\mathbf y\) và \(t\in(0,1)\):

\[
\boxed{
f((1-t)\mathbf x+t\mathbf y)
<(1-t)f(\mathbf x)+tf(\mathbf y).
}
\]

Bất đẳng thức nghiêm ngặt có nghĩa đồ thị nằm hẳn dưới dây cung nối hai điểm khác nhau. Tính lồi nghiêm ngặt loại trừ các đoạn phẳng trên đồ thị, nhưng không yêu cầu độ cong phải có một cận dương đồng đều.

### 3.3. Ví dụ hàm lồi

Hàm

\[
f(x)=x^2
\]

lồi trên \(\mathbb R\), vì \(f''(x)=2\ge0\). Nó còn lồi nghiêm ngặt vì \(f''(x)>0\).

Hàm

\[
g(x,y)=x^2+y^2
\]

lồi nghiêm ngặt trên \(\mathbb R^2\). Hàm này có một điểm thấp nhất tại \((0,0)\).

Hàm affine

\[
h(\mathbf x)=\mathbf a^T\mathbf x+b
\]

vừa lồi vừa lõm, vì bất đẳng thức định nghĩa luôn đạt dấu bằng.

### 3.4. Ví dụ hàm không lồi

Hàm

\[
f(x)=-x^2
\]

là hàm lõm nghiêm ngặt, không phải hàm lồi trên \(\mathbb R\). Chẳng hạn, lấy hai điểm \(-1\) và \(1\), giá trị tại trung điểm là \(f(0)=0\), trong khi trung bình hai giá trị đầu mút bằng \(-1\). Bất đẳng thức của hàm lồi không được thỏa mãn.

Một hàm có thể lồi trên miền này nhưng không lồi trên miền khác. Vì vậy, khi nói một hàm lồi, cần nêu rõ miền đang xét.

## 4. Nhận biết tính lồi bằng đạo hàm

Định nghĩa bằng đoạn thẳng áp dụng được cả khi hàm không khả vi. Nếu hàm đủ trơn, đạo hàm cung cấp các tiêu chuẩn thuận tiện hơn.

### 4.1. Hàm một biến

Cho \(f\) khả vi trên một khoảng lồi. Nếu đạo hàm \(f'\) không giảm, thì \(f\) lồi. Nếu \(f\) khả vi hai lần, điều kiện tương đương là

\[
\boxed{f''(x)\ge0}
\]

trên khoảng đó.

Nếu \(f''(x)>0\) tại mọi điểm trong khoảng, thì \(f\) lồi nghiêm ngặt. Đây là điều kiện đủ thường dùng; không phải điều kiện cần trong mọi trường hợp.

Ví dụ:

\[
f(x)=x^4,\qquad f''(x)=12x^2\ge0.
\]

Hàm \(x^4\) lồi nghiêm ngặt trên \(\mathbb R\), mặc dù \(f''(0)=0\). Vì vậy, không thể kết luận rằng hàm không lồi nghiêm ngặt chỉ vì đạo hàm bậc hai bằng 0 tại một vài điểm.

### 4.2. Gradient và bất đẳng thức tiếp tuyến

Nếu \(f\) khả vi trên một tập lồi mở, thì với mọi \(\mathbf x,\mathbf y\) trong miền:

\[
\boxed{
f(\mathbf y)\ge
f(\mathbf x)+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x).
}
\]

Vế phải là xấp xỉ tuyến tính của hàm tại \(\mathbf x\). Với hàm lồi, đồ thị luôn nằm trên hoặc trùng với mặt phẳng tiếp tuyến tại điểm đang xét.

Đây là một tiêu chuẩn hữu ích để chứng minh tính lồi và để suy ra điều kiện tối ưu.

### 4.3. Ma trận Hessian

Với hàm hai lần khả vi \(f:\mathbb R^n\rightarrow\mathbb R\), ma trận Hessian là ma trận các đạo hàm riêng bậc hai:

\[
\nabla^2 f(\mathbf x)=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&\cdots&
\frac{\partial^2 f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2 f}{\partial x_n\partial x_1}
&\cdots&
\frac{\partial^2 f}{\partial x_n^2}
\end{bmatrix}.
\]

Nếu Hessian nửa xác định dương tại mọi điểm của một miền lồi mở, tức

\[
\boxed{
\mathbf v^T\nabla^2f(\mathbf x)\mathbf v\ge0
\quad\text{với mọi }\mathbf v,
}
\]

thì \(f\) lồi trên miền đó.

Nếu Hessian xác định dương tại mọi điểm, hàm lồi nghiêm ngặt. Một lần nữa, đây là điều kiện đủ; hàm lồi nghiêm ngặt có thể có Hessian suy biến tại một số điểm.

### 4.4. Ví dụ kiểm tra bằng Hessian

Xét

\[
f(x,y)=x^2+3xy+3y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+3y\\
3x+6y
\end{bmatrix}.
\]

Hessian:

\[
H=
\begin{bmatrix}
2&3\\
3&6
\end{bmatrix}.
\]

Các định thức con chính đầu là \(2>0\) và

\[
\det(H)=2\cdot6-3\cdot3=3>0.
\]

Do Hessian đối xứng xác định dương, \(f\) lồi nghiêm ngặt. Hàm có điểm dừng duy nhất khi:

\[
\begin{cases}
2x+3y=0,\\
3x+6y=0,
\end{cases}
\]

tức \((x,y)=(0,0)\). Điểm này là cực tiểu toàn cục duy nhất.

## 5. Cực tiểu địa phương và cực tiểu toàn cục

### 5.1. Cực tiểu địa phương

Một điểm khả thi \(\mathbf x^*\) là **cực tiểu địa phương** của \(f\) trên miền \(C\) nếu tồn tại một bán kính \(\varepsilon>0\) sao cho

\[
f(\mathbf x^*)\le f(\mathbf x)
\]

với mọi \(\mathbf x\in C\) thỏa \(\|\mathbf x-\mathbf x^*\|<\varepsilon\).

Ta chỉ so sánh \(\mathbf x^*\) với các điểm khả thi đủ gần nó.

### 5.2. Cực tiểu toàn cục

Một điểm khả thi \(\mathbf x^*\) là **cực tiểu toàn cục** nếu

\[
\boxed{
f(\mathbf x^*)\le f(\mathbf x)
\quad\text{với mọi }\mathbf x\in C.
}
\]

Điểm này có giá trị hàm nhỏ nhất trên toàn bộ miền khả thi.

Mọi cực tiểu toàn cục đều là cực tiểu địa phương, nhưng chiều ngược lại không đúng trong bài toán tổng quát.

### 5.3. Định lý quan trọng: cực tiểu địa phương của hàm lồi là toàn cục

**Định lý.** Nếu \(C\) là tập lồi và \(f:C\rightarrow\mathbb R\) là hàm lồi, thì mọi cực tiểu địa phương của \(f\) trên \(C\) đều là cực tiểu toàn cục.

**Giải thích ý tưởng chứng minh.** Giả sử \(\mathbf x^*\) là cực tiểu địa phương nhưng không phải cực tiểu toàn cục. Khi đó tồn tại một điểm khả thi \(\mathbf y\in C\) sao cho

\[
f(\mathbf y)<f(\mathbf x^*).
\]

Vì \(C\) lồi, mọi điểm trên đoạn nối \(\mathbf x^*\) và \(\mathbf y\) đều khả thi:

\[
\mathbf x_t=(1-t)\mathbf x^*+t\mathbf y,\qquad 0\le t\le1.
\]

Theo tính lồi:

\[
\begin{aligned}
f(\mathbf x_t)
&\le(1-t)f(\mathbf x^*)+tf(\mathbf y)\\
&<f(\mathbf x^*)\qquad(0<t\le1).
\end{aligned}
\]

Khi \(t\) đủ nhỏ và dương, \(\mathbf x_t\) nằm gần \(\mathbf x^*\), nhưng lại có giá trị hàm nhỏ hơn. Điều này mâu thuẫn với giả thiết \(\mathbf x^*\) là cực tiểu địa phương. Vậy \(\mathbf x^*\) phải là cực tiểu toàn cục.

Định lý này là ý nghĩa cốt lõi của tính lồi trong tối ưu hóa: không cần so sánh điểm ứng viên với mọi điểm xa trong miền nếu đã chứng minh được cấu trúc lồi và tính tối ưu địa phương.

### 5.4. Vai trò của miền khả thi lồi

Định lý cần cả hai điều kiện: hàm mục tiêu lồi và miền khả thi lồi. Nếu miền khả thi không lồi, một điểm có thể là cực tiểu địa phương tương đối với miền nhưng không phải cực tiểu toàn cục, dù hàm mục tiêu lồi.

Ví dụ, \(f(x)=x^2\) lồi trên \(\mathbb R\), nhưng xét miền khả thi rời rạc \(C=\{-2,1\}\). Mỗi điểm đều là cực tiểu địa phương tương đối với \(C\), vì có thể chọn một lân cận không chứa điểm khả thi còn lại. Tuy nhiên \(f(-2)=4\), còn \(f(1)=1\), nên \(-2\) không phải cực tiểu toàn cục.

## 6. Điều kiện đạo hàm tại nghiệm tối ưu

### 6.1. Bài toán không ràng buộc

Xét bài toán

\[
\min_{\mathbf x\in\mathbb R^n}f(\mathbf x),
\]

với \(f\) khả vi và lồi. Nếu \(\mathbf x^*\) thỏa

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0,}
\]

thì \(\mathbf x^*\) là cực tiểu toàn cục.

Thật vậy, áp dụng bất đẳng thức tiếp tuyến của hàm lồi:

\[
f(\mathbf y)\ge f(\mathbf x^*)
+\nabla f(\mathbf x^*)^T(\mathbf y-\mathbf x^*)
=f(\mathbf x^*)
\]

cho mọi \(\mathbf y\) trong miền. Do đó không có điểm nào có giá trị hàm nhỏ hơn.

Nếu \(f\) lồi nghiêm ngặt, điểm dừng này là cực tiểu toàn cục duy nhất.

### 6.2. Bài toán có ràng buộc

Xét

\[
\min_{\mathbf x\in C}f(\mathbf x),
\]

trong đó \(C\) là tập lồi và \(f\) khả vi, lồi. Điều kiện tối ưu bậc nhất tại \(\mathbf x^*\in C\) là

\[
\boxed{
\nabla f(\mathbf x^*)^T(\mathbf y-\mathbf x^*)\ge0
\quad\text{với mọi }\mathbf y\in C.
}
\]

Điều kiện này nói rằng mọi hướng dịch chuyển khả thi từ \(\mathbf x^*\) đều không tạo ra độ giảm tức thời của hàm mục tiêu. Với hàm lồi, điều kiện này là đủ để \(\mathbf x^*\) là cực tiểu toàn cục.

Nếu nghiệm nằm trong phần trong của một miền khả thi có nội điểm trong \(\mathbb R^n\), có thể dịch chuyển theo cả hai chiều của mọi hướng, nên điều kiện rút về gradient bằng 0. Ở biên, gradient không nhất thiết bằng 0.

### 6.3. Ví dụ nghiệm tối ưu nằm trên biên

Xét bài toán:

\[
\min_{x,y}\quad f(x,y)=x^2+y^2
\]

với ràng buộc:

\[
x+y\ge2.
\]

Hàm mục tiêu lồi nghiêm ngặt vì Hessian là \(2I\). Miền khả thi là nửa mặt phẳng lồi.

Từ bất đẳng thức:

\[
x^2+y^2\ge\frac{(x+y)^2}{2}\ge2,
\]

mọi điểm khả thi đều có giá trị mục tiêu ít nhất bằng 2. Dấu bằng xảy ra tại \((x,y)=(1,1)\), nên đây là nghiệm tối ưu toàn cục duy nhất.

Gradient tại nghiệm là

\[
\nabla f(1,1)=(2,2)\ne(0,0).
\]

Nghiệm vẫn tối ưu vì nó nằm trên biên ràng buộc; không thể dịch chuyển theo hướng làm giảm hàm mà vẫn giữ tính khả thi.

## 7. Tính lồi nghiêm ngặt và tính duy nhất của nghiệm

### 7.1. Hàm lồi nghiêm ngặt có nhiều nhất một cực tiểu

Giả sử \(C\) lồi và \(f\) lồi nghiêm ngặt trên \(C\). Nếu tồn tại hai điểm tối ưu toàn cục khác nhau \(\mathbf x^*\ne\mathbf y^*\) có cùng giá trị nhỏ nhất \(m\), thì trung điểm của chúng thuộc \(C\). Theo tính lồi nghiêm ngặt:

\[
\begin{aligned}
f\left(\frac{\mathbf x^*+\mathbf y^*}{2}\right)
&<\frac12f(\mathbf x^*)+\frac12f(\mathbf y^*)\\
&=\frac12m+\frac12m=m.
\end{aligned}
\]

Điều này mâu thuẫn với việc \(m\) là giá trị nhỏ nhất. Vì vậy, nếu nghiệm tối ưu tồn tại thì nó là duy nhất.

Tính lồi nghiêm ngặt bảo đảm **nhiều nhất một** nghiệm tối ưu; nó không tự bảo đảm nghiệm tồn tại.

### 7.2. Hàm lồi nhưng không lồi nghiêm ngặt

Xét

\[
f(x,y)=x^2.
\]

Hessian là

\[
\nabla^2f=
\begin{bmatrix}2&0\\0&0\end{bmatrix},
\]

nửa xác định dương nhưng không xác định dương. Hàm lồi, song mọi điểm có dạng \((0,y)\) đều là nghiệm cực tiểu toàn cục với giá trị 0. Nghiệm không duy nhất.

Ví dụ này cho thấy tính lồi đủ để biến cực tiểu địa phương thành toàn cục, nhưng cần điều kiện mạnh hơn để bảo đảm tính duy nhất.

### 7.3. Lồi mạnh

Một hàm được gọi là **lồi mạnh** với tham số \(\mu>0\) nếu

\[
\boxed{
f(\mathbf y)\ge f(\mathbf x)
+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x)
+\frac{\mu}{2}\|\mathbf y-\mathbf x\|_2^2
}
\]

với mọi \(\mathbf x,\mathbf y\) trong miền thích hợp.

Lồi mạnh mạnh hơn lồi nghiêm ngặt: nó yêu cầu độ cong có một cận dương đồng đều. Nếu hàm hai lần khả vi, điều kiện

\[
\nabla^2f(\mathbf x)\succeq\mu I
\]

trên miền là một tiêu chuẩn đủ để hàm lồi mạnh.

Lồi mạnh bảo đảm nghiệm tối ưu duy nhất nếu nghiệm tồn tại, đồng thời cho biết giá trị hàm tăng ít nhất theo bình phương khoảng cách khi rời khỏi nghiệm. Tính chất này hữu ích trong phân tích tốc độ hội tụ của thuật toán.

## 8. Tính lồi không tự bảo đảm nghiệm tồn tại

Tính lồi cho biết cấu trúc của các nghiệm, nhưng không đủ để kết luận bài toán có nghiệm tối ưu.

Ví dụ:

\[
\min_{x\in\mathbb R}e^x.
\]

Hàm \(e^x\) lồi và luôn dương, nhưng khi \(x\to-\infty\), giá trị tiến về 0 mà không đạt 0 tại bất kỳ \(x\) hữu hạn nào. Bài toán có cận dưới bằng 0 nhưng không có nghiệm cực tiểu.

Một điều kiện đủ quen thuộc để bảo đảm tồn tại nghiệm là định lý Weierstrass:

> Nếu miền khả thi khác rỗng và compact, đồng thời hàm mục tiêu liên tục trên miền đó, thì hàm đạt giá trị nhỏ nhất và lớn nhất trên miền.

Trong không gian Euclid hữu hạn chiều, compact tương đương đóng và bị chặn.

Một điều kiện khác thường dùng là hàm liên tục, lồi mạnh trên một miền khả thi đóng, lồi và khác rỗng. Tính lồi mạnh làm hàm tăng vô hạn khi chuẩn của đầu vào tăng vô hạn, nên nghiệm cực tiểu tồn tại và duy nhất.

Khi phân tích một bài toán, cần trả lời riêng ba câu hỏi:

1. Có tồn tại nghiệm tối ưu không?
2. Nếu tồn tại, nghiệm có phải toàn cục không?
3. Nghiệm có duy nhất không?

Tính lồi, tính lồi nghiêm ngặt và điều kiện compact hoặc tăng vô hạn giải quyết những câu hỏi khác nhau.

## 9. Ví dụ bài toán tối ưu lồi

### 9.1. Tối thiểu hóa một hàm bậc hai

Xét

\[
f(x,y)=3x^2+2y^2-6x+8y+5.
\]

Hessian:

\[
\nabla^2f=
\begin{bmatrix}
6&0\\
0&4
\end{bmatrix}\succ0.
\]

Do đó \(f\) lồi nghiêm ngặt. Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
6x-6\\
4y+8
\end{bmatrix}.
\]

Giải hệ gradient bằng 0:

\[
6x-6=0,\qquad4y+8=0,
\]

thu được \((x^*,y^*)=(1,-2)\). Vì hàm lồi nghiêm ngặt, đây là nghiệm cực tiểu toàn cục duy nhất.

Giá trị tại nghiệm:

\[
f(1,-2)=3+8-6-16+5=-6.
\]

### 9.2. Tối ưu với ràng buộc tuyến tính

Xét

\[
\min_{x,y}\quad (x-2)^2+(y-1)^2
\]

với

\[
x+y\le2.
\]

Hàm mục tiêu lồi nghiêm ngặt; miền khả thi là nửa mặt phẳng lồi. Điểm không ràng buộc \((2,1)\) không khả thi vì \(2+1>2\). Điểm khả thi gần nó nhất theo khoảng cách Euclid nằm trên đường biên \(x+y=2\); ta xác định điểm đó bằng cách tối thiểu hóa hàm trên đường biên.

Ta có thể kiểm tra bằng cách đặt \(y=2-x\) trên biên:

\[
\begin{aligned}
f(x,2-x)
&=(x-2)^2+(1-x)^2\\
&=2x^2-6x+5.
\end{aligned}
\]

Đạo hàm theo \(x\) là \(4x-6\), bằng 0 tại \(x=3/2\). Vì vậy điểm hình chiếu là

\[
\boxed{(x^*,y^*)=(3/2,1/2).}
\]

Giá trị tối ưu:

\[
f(3/2,1/2)=\frac14+\frac14=\frac12.
\]

Đây là nghiệm toàn cục duy nhất do hàm mục tiêu lồi nghiêm ngặt và miền khả thi lồi.

## 10. Ý nghĩa đối với thuật toán tối ưu

### 10.1. Tránh mắc kẹt tại cực tiểu địa phương không toàn cục

Với hàm không lồi, thuật toán dựa trên thông tin cục bộ có thể dừng tại một cực tiểu địa phương có giá trị chưa tốt nhất. Với bài toán lồi, mọi cực tiểu địa phương đều là toàn cục, nên loại bỏ được loại bẫy này.

Điều đó không có nghĩa mọi thuật toán tự động tìm được nghiệm nhanh hoặc không gặp khó khăn số. Thuật toán vẫn có thể hội tụ chậm, gặp điều kiện số xấu, chọn bước đi không phù hợp hoặc phải xử lý ràng buộc phức tạp.

### 10.2. Bảo đảm hội tụ cần giả định bổ sung

Tính lồi là nền tảng để chứng minh thuật toán, nhưng tốc độ hội tụ còn phụ thuộc vào các điều kiện như:

- Hàm khả vi hay không khả vi.
- Gradient có Lipschitz hay không.
- Hàm có lồi mạnh hay chỉ lồi thông thường.
- Miền khả thi có ràng buộc hay không.
- Quy tắc chọn bước, điều kiện dừng và độ chính xác số.

Ví dụ, gradient descent với bước đủ nhỏ có các bảo đảm hội tụ cho nhiều lớp hàm lồi trơn. Với hàm lồi mạnh và gradient Lipschitz, có thể đạt tốc độ hội tụ tuyến tính theo sai số trong các thiết lập chuẩn. Không nên suy ra một tốc độ hội tụ cụ thể chỉ từ việc biết hàm là lồi.

### 10.3. Lồi trong học máy

Một số bài toán học máy có hàm mất mát lồi theo tham số, chẳng hạn hồi quy tuyến tính với sai số bình phương và hồi quy logistic với hàm mất mát chuẩn. Khi tập tham số khả thi cũng lồi, nghiệm tối ưu địa phương là tối ưu toàn cục.

Tuy nhiên, mô hình mạng nơ-ron sâu nói chung có hàm mục tiêu không lồi theo tham số. Vì vậy, các kết luận mạnh của tối ưu lồi không thể áp dụng nguyên trạng cho mọi mô hình học sâu.

## 11. Quy trình phân tích một bài toán tối ưu

Khi được giao một bài toán, hãy đi theo trình tự:

1. Xác định biến quyết định, hàm mục tiêu và miền khả thi.
2. Kiểm tra miền khả thi có lồi hay không bằng định nghĩa hoặc cấu trúc các ràng buộc.
3. Kiểm tra hàm mục tiêu có lồi trên miền đó không; nếu hàm khả vi hai lần, xét Hessian nửa xác định dương.
4. Phân biệt lồi với lồi nghiêm ngặt hoặc lồi mạnh để biết có thể kết luận gì về tính duy nhất.
5. Kiểm tra điều kiện tồn tại nghiệm, chẳng hạn miền khả thi compact và hàm liên tục, hoặc điều kiện tăng vô hạn phù hợp.
6. Tìm điểm ứng viên bằng gradient, điều kiện tối ưu có ràng buộc hoặc phương pháp thích hợp.
7. Dùng định lý về tính lồi để xác nhận ứng viên là nghiệm toàn cục.
8. Nếu nghiệm không duy nhất, mô tả toàn bộ tập nghiệm thay vì chỉ nêu một điểm.
9. Ghi rõ giả định của mô hình và giới hạn của kết luận.

## 12. Những nhầm lẫn thường gặp

1. **Cho rằng mọi cực tiểu địa phương đều là toàn cục.** Điều này chỉ được bảo đảm trong cấu trúc thích hợp, chẳng hạn hàm lồi trên miền khả thi lồi.
2. **Chỉ kiểm tra hàm mục tiêu mà quên miền khả thi.** Một hàm lồi trên miền không lồi không đủ để áp dụng định lý cực tiểu địa phương là toàn cục.
3. **Đồng nhất lồi với lồi nghiêm ngặt.** Hàm lồi có thể có nhiều nghiệm tối ưu; lồi nghiêm ngặt bảo đảm nhiều nhất một nghiệm.
4. **Cho rằng lồi nghiêm ngặt bảo đảm nghiệm tồn tại.** Nó chỉ bảo đảm tính duy nhất nếu nghiệm tồn tại; cần thêm điều kiện tồn tại.
5. **Cho rằng gradient phải bằng 0 ở mọi nghiệm có ràng buộc.** Nghiệm có thể nằm trên biên và gradient khác 0.
6. **Coi Hessian xác định dương là điều kiện cần để lồi nghiêm ngặt.** Đây là điều kiện đủ trong trường hợp khả vi hai lần, không phải điều kiện cần.
7. **Suy ra thuật toán chắc chắn hội tụ nhanh chỉ từ tính lồi.** Tốc độ còn phụ thuộc độ trơn, độ cong, bước đi và điều kiện số.

## 13. Bài tập tự kiểm tra

**Bài 1.** Tập \(C=\{(x,y):x\ge0,\ y\ge0,\ x+y\le1\}\) có lồi không?

Có. Đây là giao của ba nửa mặt phẳng lồi. Giao của các tập lồi là tập lồi.

**Bài 2.** Hàm \(f(x)=x^2+4x+7\) có lồi không? Tìm điểm cực tiểu.

Ta có \(f''(x)=2>0\), nên hàm lồi nghiêm ngặt. Giải \(f'(x)=2x+4=0\) thu được \(x^*=-2\). Đây là cực tiểu toàn cục duy nhất.

**Bài 3.** Hàm \(g(x,y)=x^2\) có lồi nghiêm ngặt trên \(\mathbb R^2\) không? Tập nghiệm cực tiểu của nó là gì?

Hessian là

\[
\begin{bmatrix}2&0\\0&0\end{bmatrix},
\]

nửa xác định dương nhưng không xác định dương. Hàm không lồi nghiêm ngặt trên \(\mathbb R^2\). Giá trị nhỏ nhất bằng 0 và đạt tại mọi điểm \((0,y)\).

**Bài 4.** Vì sao cực tiểu địa phương của hàm lồi trên miền lồi là cực tiểu toàn cục?

Nếu có một điểm khả thi khác có giá trị nhỏ hơn, tính lồi của miền cho phép đi theo đoạn thẳng đến điểm đó. Tính lồi của hàm buộc các điểm ngay gần cực tiểu địa phương trên đoạn này có giá trị nhỏ hơn, mâu thuẫn với định nghĩa cực tiểu địa phương.

**Bài 5.** Tìm cực tiểu của \(f(x,y)=x^2+y^2\) với ràng buộc \(x+y\ge2\).

Ta có

\[
x^2+y^2\ge\frac{(x+y)^2}{2}\ge2.
\]

Dấu bằng xảy ra tại \(x=y=1\). Vậy nghiệm tối ưu toàn cục duy nhất là \((1,1)\), với giá trị 2.

**Bài 6.** Tính lồi nghiêm ngặt có bảo đảm bài toán có nghiệm không?

Không. Ví dụ \(\min_{x\in\mathbb R}e^x\) có hàm lồi nghiêm ngặt nhưng không đạt giá trị nhỏ nhất tại bất kỳ điểm hữu hạn nào. Tính lồi nghiêm ngặt bảo đảm nhiều nhất một nghiệm nếu nghiệm tồn tại.

**Bài 7.** Với \(f(x)=x^4\), đạo hàm bậc hai bằng 0 tại \(x=0\). Có thể kết luận hàm không lồi nghiêm ngặt không?

Không. Ta có \(f''(x)=12x^2\ge0\), nên hàm lồi; hơn nữa \(x^4\) lồi nghiêm ngặt trên \(\mathbb R\). Hessian dương nghiêm ngặt tại mọi điểm là điều kiện đủ, không phải điều kiện cần.

**Bài 8.** Một hàm mục tiêu lồi nhưng miền khả thi không lồi. Có thể kết luận mọi cực tiểu địa phương đều toàn cục không?

Không. Ví dụ \(f(x)=x^2\) trên miền \(C=\{-2,1\}\). Điểm \(-2\) là cực tiểu địa phương tương đối với miền rời rạc nhưng không phải cực tiểu toàn cục vì \(f(1)<f(-2)\).

Các bài tập kiểm tra tính lồi của miền và hàm, vai trò của Hessian, phân biệt cực tiểu địa phương/toàn cục, điều kiện duy nhất và điều kiện tồn tại nghiệm.
