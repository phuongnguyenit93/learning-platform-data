# Ma trận biểu diễn ánh xạ tuyến tính

## 1. Từ quy tắc biến đổi đến ma trận

Trong nhiều bài toán, ta cần biến đổi một vectơ đầu vào thành một vectơ đầu ra. Ví dụ, một điểm trong mặt phẳng có thể được quay, co giãn hoặc chiếu lên một trục; một bản ghi dữ liệu có thể được chuyển thành một bộ đặc trưng mới; một trạng thái hệ thống có thể được biến đổi sang hệ tọa độ khác.

Một cách mô tả thống nhất các phép biến đổi đó là **ánh xạ tuyến tính**. Khi đã chọn cơ sở cho không gian đầu vào và đầu ra, mọi ánh xạ tuyến tính giữa các không gian hữu hạn chiều đều có thể được biểu diễn bằng một ma trận. Ma trận cho phép thực hiện phép biến đổi bằng phép nhân ma trận với vectơ.

Mục tiêu của bài học là hiểu vì sao ma trận biểu diễn được ánh xạ tuyến tính, cách xây dựng ma trận từ ảnh của các vectơ cơ sở, cách dùng ma trận để tính đầu ra và cách ma trận thay đổi khi hợp thành các ánh xạ.

## 2. Ánh xạ tuyến tính

### 2.1. Định nghĩa

Cho hai không gian vectơ \(V,W\) trên cùng một trường số, thường là \(\mathbb R\). Một ánh xạ \(T:V\rightarrow W\) được gọi là **tuyến tính** nếu với mọi \(\mathbf u,\mathbf v\in V\) và mọi vô hướng \(a,b\):

\[
\boxed{T(a\mathbf u+b\mathbf v)=aT(\mathbf u)+bT(\mathbf v).}
\]

Điều kiện này tương đương với hai tính chất:

\[
T(\mathbf u+\mathbf v)=T(\mathbf u)+T(\mathbf v)
\]

và

\[
T(a\mathbf u)=aT(\mathbf u).
\]

Nói cách khác, ánh xạ tuyến tính bảo toàn phép cộng vectơ và phép nhân với vô hướng. Nó cũng luôn ánh xạ vectơ không về vectơ không:

\[
T(\mathbf 0_V)=\mathbf 0_W.
\]

Tính chất cuối là điều kiện cần để phát hiện nhanh một số ánh xạ không tuyến tính: nếu \(T(\mathbf 0_V)\ne\mathbf 0_W\), thì \(T\) chắc chắn không tuyến tính.

### 2.2. Ví dụ ánh xạ tuyến tính

Xét ánh xạ \(T:\mathbb R^2\rightarrow\mathbb R^2\):

\[
T(x,y)=(2x-y,\ x+3y).
\]

Mỗi thành phần đầu ra là tổ hợp tuyến tính của \(x,y\), không có hằng số cộng độc lập. Ta có:

\[
\begin{aligned}
T(a(x_1,y_1)+b(x_2,y_2))
&=T(ax_1+bx_2,\ ay_1+by_2)\\
&=(2(ax_1+bx_2)-(ay_1+by_2),\\
&\quad ax_1+bx_2+3(ay_1+by_2))\\
&=aT(x_1,y_1)+bT(x_2,y_2).
\end{aligned}
\]

Vậy \(T\) là ánh xạ tuyến tính.

### 2.3. Ví dụ không tuyến tính

Xét \(S:\mathbb R^2\rightarrow\mathbb R^2\):

\[
S(x,y)=(x+1,y).
\]

Ta có \(S(0,0)=(1,0)\ne(0,0)\), nên \(S\) không tuyến tính. Đây là phép tịnh tiến; nó là một phép biến đổi affine.

Một ví dụ khác là \(R(x,y)=(x^2,y)\). Ánh xạ này không bảo toàn phép nhân vô hướng nói chung, vì \(R(2x,2y)=(4x^2,2y)\) không bằng \(2R(x,y)=(2x^2,2y)\) với \(x\ne0\).

Ma trận nhân với vectơ luôn tạo ra một ánh xạ tuyến tính. Vì thế, một ánh xạ không tuyến tính không thể được biểu diễn chỉ bằng phép nhân với một ma trận cố định trong các tọa độ thông thường. Với ánh xạ affine \(x\mapsto Ax+b\), cần giữ thêm thành phần tịnh tiến \(b\).

## 3. Cơ sở và tọa độ của vectơ

### 3.1. Cơ sở chuẩn của \(\mathbb R^n\)

Cơ sở chuẩn của \(\mathbb R^n\) gồm \(n\) vectơ:

\[
\mathbf e_1=
\begin{bmatrix}1\\0\\\vdots\\0\end{bmatrix},\quad
\mathbf e_2=
\begin{bmatrix}0\\1\\\vdots\\0\end{bmatrix},\quad
\ldots,\quad
\mathbf e_n=
\begin{bmatrix}0\\0\\\vdots\\1\end{bmatrix}.
\]

Mọi vectơ \(\mathbf x=(x_1,\ldots,x_n)^T\) đều viết được duy nhất dưới dạng:

\[
\boxed{\mathbf x=x_1\mathbf e_1+x_2\mathbf e_2+\cdots+x_n\mathbf e_n.}
\]

Các hệ số \(x_1,\ldots,x_n\) chính là tọa độ của \(\mathbf x\) theo cơ sở chuẩn.

### 3.2. Vì sao chỉ cần biết ảnh của các vectơ cơ sở?

Giả sử \(T:\mathbb R^n\rightarrow\mathbb R^m\) là ánh xạ tuyến tính. Vì mọi \(\mathbf x\in\mathbb R^n\) là tổ hợp tuyến tính của các vectơ cơ sở chuẩn, tính tuyến tính cho:

\[
\begin{aligned}
T(\mathbf x)
&=T\left(\sum_{j=1}^{n}x_j\mathbf e_j\right)\\
&=\sum_{j=1}^{n}x_jT(\mathbf e_j).
\end{aligned}
\]

Như vậy, biết \(T(\mathbf e_1),\ldots,T(\mathbf e_n)\) là đủ để xác định \(T\) trên mọi vectơ đầu vào. Đây là cơ sở để xây dựng ma trận biểu diễn ánh xạ.

## 4. Xây dựng ma trận biểu diễn

### 4.1. Định nghĩa theo cơ sở chuẩn

Cho ánh xạ tuyến tính \(T:\mathbb R^n\rightarrow\mathbb R^m\). Ma trận biểu diễn \(T\) theo cơ sở chuẩn, ký hiệu \(A\), được tạo bằng cách đặt các ảnh của vectơ cơ sở chuẩn làm các cột:

\[
\boxed{
A=\begin{bmatrix}
T(\mathbf e_1)&T(\mathbf e_2)&\cdots&T(\mathbf e_n)
\end{bmatrix}.
}
\]

Vì mỗi \(T(\mathbf e_j)\) thuộc \(\mathbb R^m\), ma trận \(A\) có \(m\) hàng và \(n\) cột, tức kích thước \(m\times n\).

Với mọi \(\mathbf x\in\mathbb R^n\):

\[
\boxed{T(\mathbf x)=A\mathbf x.}
\]

Ma trận này là duy nhất đối với ánh xạ \(T\) khi đã cố định các cơ sở dùng để biểu diễn.

### 4.2. Chứng minh công thức \(T(\mathbf x)=A\mathbf x\)

Viết \(\mathbf x\) theo cơ sở chuẩn:

\[
\mathbf x=x_1\mathbf e_1+\cdots+x_n\mathbf e_n.
\]

Do \(T\) tuyến tính:

\[
T(\mathbf x)=x_1T(\mathbf e_1)+\cdots+x_nT(\mathbf e_n).
\]

Mặt khác, nhân ma trận \(A\) với vectơ cột \(\mathbf x\) cũng tạo đúng tổ hợp tuyến tính các cột của \(A\), với hệ số \(x_1,\ldots,x_n\):

\[
A\mathbf x
=x_1T(\mathbf e_1)+\cdots+x_nT(\mathbf e_n).
\]

Vậy \(T(\mathbf x)=A\mathbf x\).

### 4.3. Ví dụ xây dựng ma trận từ ánh xạ

Cho \(T:\mathbb R^2\rightarrow\mathbb R^3\):

\[
T(x,y)=(2x-y,\ x+3y,\ 4y).
\]

Cơ sở chuẩn của \(\mathbb R^2\) là

\[
\mathbf e_1=(1,0),\qquad \mathbf e_2=(0,1).
\]

Tính ảnh của từng vectơ:

\[
T(\mathbf e_1)=T(1,0)=(2,1,0),
\]

\[
T(\mathbf e_2)=T(0,1)=(-1,3,4).
\]

Đặt hai ảnh này làm các cột, ta được:

\[
\boxed{
A=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}.
}
\]

Kiểm tra với vectơ \(\mathbf x=(x,y)^T\):

\[
\begin{aligned}
A\mathbf x
&=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}\\
&=
\begin{bmatrix}
2x-y\\
x+3y\\
4y
\end{bmatrix}
=T(x,y).
\end{aligned}
\]

Ma trận có 3 hàng vì đầu ra có 3 thành phần và 2 cột vì đầu vào có 2 thành phần.

## 5. Tính ảnh của một vectơ bằng ma trận

Khi đã có ma trận biểu diễn \(A\), ta tính ảnh của một đầu vào bằng phép nhân \(A\mathbf x\).

Tiếp tục ví dụ trên, với \(\mathbf x=(2,-1)^T\):

\[
\begin{aligned}
T(2,-1)
&=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}
\begin{bmatrix}2\\-1\end{bmatrix}\\
&=
\begin{bmatrix}
2(2)-(-1)\\
2+3(-1)\\
4(-1)
\end{bmatrix}\\
&=\boxed{\begin{bmatrix}5\\-1\\-4\end{bmatrix}}.
\end{aligned}
\]

Có thể kiểm tra trực tiếp từ công thức của \(T\):

\[
T(2,-1)=(4+1,\ 2-3,\ -4)=(5,-1,-4).
\]

Hai cách tính cho cùng kết quả.

### 5.1. Diễn giải theo tổ hợp tuyến tính của các cột

Nếu \(A=[\mathbf a_1\ \mathbf a_2\ \cdots\ \mathbf a_n]\) và \(\mathbf x=(x_1,\ldots,x_n)^T\), thì:

\[
\boxed{A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n.}
\]

Do đó, đầu ra là tổ hợp tuyến tính của các cột ma trận. Mỗi tọa độ đầu vào quyết định trọng số dùng cho cột tương ứng.

Diễn giải này giúp hiểu cả phép nhân ma trận lẫn hệ phương trình tuyến tính: tìm \(\mathbf x\) sao cho \(A\mathbf x=\mathbf b\) chính là tìm các hệ số để biểu diễn \(\mathbf b\) thành tổ hợp tuyến tính của các cột của \(A\).

## 6. Một số phép biến đổi hình học quen thuộc

### 6.1. Co giãn theo từng trục

Phép biến đổi \(T:\mathbb R^2\rightarrow\mathbb R^2\):

\[
T(x,y)=(3x,2y)
\]

có ma trận:

\[
A=\begin{bmatrix}3&0\\0&2\end{bmatrix}.
\]

Tọa độ theo trục hoành được nhân 3, còn tọa độ theo trục tung được nhân 2. Các hướng song song với hai trục vẫn giữ nguyên.

### 6.2. Phép quay trong mặt phẳng

Phép quay quanh gốc tọa độ một góc \(\theta\), theo chiều ngược kim đồng hồ, được biểu diễn bởi:

\[
\boxed{
R_\theta=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
}
\]

Hai cột là ảnh của hai vectơ cơ sở chuẩn:

\[
R_\theta\mathbf e_1=(\cos\theta,\sin\theta)^T,
\]

\[
R_\theta\mathbf e_2=(-\sin\theta,\cos\theta)^T.
\]

Ví dụ, với \(\theta=90^\circ\):

\[
R_{90^\circ}=
\begin{bmatrix}0&-1\\1&0\end{bmatrix}.
\]

Vectơ \((1,0)\) được biến thành \((0,1)\), còn \((0,1)\) được biến thành \((-1,0)\).

### 6.3. Phép chiếu lên trục hoành

Phép chiếu một vectơ \((x,y)\) xuống trục hoành có dạng:

\[
P(x,y)=(x,0),\qquad
P=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix}.
\]

Thành phần theo trục tung bị loại bỏ, còn thành phần theo trục hoành được giữ nguyên. Phép chiếu này tuyến tính vì nó bảo toàn phép cộng và phép nhân vô hướng.

Các ví dụ cho thấy một ma trận không chỉ là bảng số: nó mã hóa cách một phép biến đổi tác động lên mọi vectơ trong không gian.

## 7. Hợp thành các ánh xạ tuyến tính

### 7.1. Ma trận của phép hợp thành

Giả sử có hai ánh xạ tuyến tính:

\[
T:\mathbb R^n\rightarrow\mathbb R^m,\qquad
S:\mathbb R^m\rightarrow\mathbb R^p.
\]

Gọi \(A\) là ma trận biểu diễn \(T\), có kích thước \(m\times n\), và \(B\) là ma trận biểu diễn \(S\), có kích thước \(p\times m\). Khi thực hiện \(T\) trước rồi \(S\), ta có:

\[
(S\circ T)(\mathbf x)=S(T(\mathbf x))
=B(A\mathbf x)=(BA)\mathbf x.
\]

Vì vậy ma trận biểu diễn phép hợp thành \(S\circ T\) là

\[
\boxed{[S\circ T]=BA.}
\]

Thứ tự nhân ma trận đi từ phải sang trái: ma trận \(A\) tác động trước, rồi đến ma trận \(B\). Kích thước cũng khớp: \((p\times m)(m\times n)\) cho ma trận \(p\times n\).

### 7.2. Ví dụ hợp thành

Cho

\[
A=\begin{bmatrix}1&2\\0&1\end{bmatrix},
\qquad
B=\begin{bmatrix}2&0\\-1&3\end{bmatrix}.
\]

Ánh xạ thứ nhất có ma trận \(A\), ánh xạ thứ hai có ma trận \(B\). Ma trận của việc thực hiện ánh xạ \(A\) trước rồi ánh xạ \(B\) là:

\[
\begin{aligned}
BA
&=
\begin{bmatrix}2&0\\-1&3\end{bmatrix}
\begin{bmatrix}1&2\\0&1\end{bmatrix}\\
&=
\boxed{\begin{bmatrix}2&4\\-1&1\end{bmatrix}}.
\end{aligned}
\]

Nếu đổi thứ tự, ta được:

\[
AB=
\begin{bmatrix}0&6\\-1&3\end{bmatrix},
\]

khác \(BA\). Điều này minh họa phép nhân ma trận nói chung không giao hoán, và thứ tự các phép biến đổi có ý nghĩa.

## 8. Ma trận đơn vị và ánh xạ đồng nhất

Ánh xạ đồng nhất trên \(\mathbb R^n\) giữ nguyên mọi vectơ:

\[
I(\mathbf x)=\mathbf x.
\]

Ma trận biểu diễn của nó là ma trận đơn vị:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}.
\]

Với mọi \(\mathbf x\), ta có \(I_n\mathbf x=\mathbf x\). Trong phép hợp thành, ma trận đơn vị đóng vai trò phần tử trung hòa:

\[
AI_n=A,\qquad I_mA=A
\]

khi kích thước phù hợp.

Ánh xạ không đưa mọi vectơ về vectơ không được biểu diễn bởi ma trận không có cùng kích thước \(m\times n\) với ánh xạ \(T:\mathbb R^n\rightarrow\mathbb R^m\).

## 9. Ma trận biểu diễn khi đổi cơ sở

Ma trận biểu diễn phụ thuộc vào cơ sở được chọn ở cả không gian đầu vào và không gian đầu ra. Cùng một ánh xạ tuyến tính có thể có các ma trận khác nhau khi thay đổi cách biểu diễn tọa độ.

Cho cơ sở \(B=(\mathbf b_1,\ldots,\mathbf b_n)\) của không gian đầu vào và cơ sở \(C=(\mathbf c_1,\ldots,\mathbf c_m)\) của không gian đầu ra. Ma trận biểu diễn \(T\) theo hai cơ sở này có cột thứ \(j\) là tọa độ của \(T(\mathbf b_j)\) theo cơ sở \(C\):

\[
\boxed{
[T]_{C\leftarrow B}
=\begin{bmatrix}
[T(\mathbf b_1)]_C&[T(\mathbf b_2)]_C&\cdots&[T(\mathbf b_n)]_C
\end{bmatrix}.
}
\]

Ở đây \([T(\mathbf b_j)]_C\) là vectơ tọa độ của \(T(\mathbf b_j)\) trong cơ sở \(C\). Nếu dùng cơ sở chuẩn ở cả hai phía, công thức trở về ma trận đã xây dựng ở phần 4.

### 9.1. Ví dụ đổi cơ sở ở không gian đầu vào

Xét \(T:\mathbb R^2\rightarrow\mathbb R^2\) có ma trận theo cơ sở chuẩn:

\[
A=\begin{bmatrix}2&0\\0&1\end{bmatrix}.
\]

Chọn cơ sở mới ở đầu vào \(B=(\mathbf b_1,\mathbf b_2)\), với

\[
\mathbf b_1=(1,1),\qquad \mathbf b_2=(1,-1),
\]

và vẫn dùng cơ sở chuẩn ở đầu ra. Ta tính:

\[
T(\mathbf b_1)=(2,1),\qquad
T(\mathbf b_2)=(2,-1).
\]

Do đó ma trận theo cơ sở đầu vào \(B\) và cơ sở chuẩn đầu ra là

\[
[T]_{\mathrm{chuẩn}\leftarrow B}
=\begin{bmatrix}2&2\\1&-1\end{bmatrix}.
\]

Ma trận mới khác \(A\), nhưng mô tả cùng ánh xạ; chỉ có tọa độ đầu vào được biểu diễn theo một cơ sở khác.

## 10. Hạt nhân, ảnh và ý nghĩa của các cột

Với ma trận \(A\) biểu diễn \(T:\mathbb R^n\rightarrow\mathbb R^m\):

- **Hạt nhân** của \(T\) là tập các đầu vào được ánh xạ về vectơ không:

\[
\ker(T)=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf 0\}.
\]

- **Ảnh** của \(T\) là tập các đầu ra có thể đạt được:

\[
\operatorname{Im}(T)=\{A\mathbf x:\mathbf x\in\mathbb R^n\}.
\]

Ảnh của \(T\) chính là không gian sinh bởi các cột của \(A\). Vì vậy, các cột cho biết những hướng đầu ra mà ánh xạ có thể tạo ra; hạt nhân cho biết những đầu vào bị triệt tiêu.

Ví dụ, phép chiếu lên trục hoành có ma trận

\[
P=\begin{bmatrix}1&0\\0&0\end{bmatrix}.
\]

Ta có \(\ker(P)=\{(0,y):y\in\mathbb R\}\), tức trục tung, còn \(\operatorname{Im}(P)=\{(x,0):x\in\mathbb R\}\), tức trục hoành.

Các khái niệm hạt nhân, ảnh, hạng ma trận và số chiều sẽ giúp phân tích nghiệm của hệ tuyến tính ở các phần tiếp theo.

## 11. Quy trình tìm ma trận biểu diễn một ánh xạ

Khi được cho một ánh xạ tuyến tính \(T:\mathbb R^n\rightarrow\mathbb R^m\), hãy thực hiện:

1. Xác định không gian đầu vào và đầu ra để biết kích thước ma trận cần tìm là \(m\times n\).
2. Viết các vectơ cơ sở chuẩn \(\mathbf e_1,\ldots,\mathbf e_n\) của đầu vào.
3. Tính lần lượt \(T(\mathbf e_j)\) cho từng \(j\).
4. Đặt các vectơ ảnh làm cột theo đúng thứ tự cơ sở.
5. Kiểm tra bằng cách nhân ma trận với một vectơ tổng quát \(\mathbf x\) và so sánh với công thức ban đầu của \(T(\mathbf x)\).
6. Nếu đề bài dùng cơ sở khác, tính tọa độ của từng ảnh theo cơ sở đầu ra rồi mới đặt thành cột.
7. Nếu có nhiều ánh xạ liên tiếp, kiểm tra miền và đối miền khớp nhau; nhân ma trận theo thứ tự thực hiện ánh xạ.

## 12. Những lỗi thường gặp

1. **Đặt ảnh của cơ sở thành hàng thay vì cột.** Với quy ước vectơ tọa độ là vectơ cột, ảnh \(T(\mathbf e_j)\) là cột thứ \(j\) của ma trận.
2. **Nhầm số hàng và số cột.** Ánh xạ từ \(\mathbb R^n\) đến \(\mathbb R^m\) có ma trận \(m\times n\).
3. **Cho rằng mọi hàm đều có ma trận biểu diễn tuyến tính.** Chỉ ánh xạ tuyến tính mới có thể biểu diễn bằng phép nhân với một ma trận cố định theo các cơ sở đã chọn.
4. **Bỏ qua cơ sở.** Ma trận là biểu diễn tọa độ của ánh xạ; đổi cơ sở có thể làm các phần tử ma trận thay đổi.
5. **Nhân ma trận hợp thành sai thứ tự.** Thực hiện \(T\) trước rồi \(S\) tương ứng với \(BA\), nếu \(A\) biểu diễn \(T\) và \(B\) biểu diễn \(S\).
6. **Không kiểm tra kích thước.** Tích \(BA\) chỉ xác định khi số cột của \(B\) bằng số hàng của \(A\).
7. **Nhầm ma trận với ánh xạ.** Ma trận mã hóa ánh xạ sau khi chọn cơ sở; ánh xạ là quy tắc biến đổi trừu tượng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Cho \(T:\mathbb R^2\rightarrow\mathbb R^2\), \(T(x,y)=(x+2y,3x-y)\). Tìm ma trận biểu diễn theo cơ sở chuẩn.

Ta có:

\[
T(\mathbf e_1)=T(1,0)=(1,3),\qquad
T(\mathbf e_2)=T(0,1)=(2,-1).
\]

Đặt hai ảnh làm cột:

\[
A=\begin{bmatrix}1&2\\3&-1\end{bmatrix}.
\]

**Bài 2.** Với ma trận ở Bài 1, tính \(T(2,1)\).

\[
A\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}1&2\\3&-1\end{bmatrix}
\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}4\\5\end{bmatrix}.
\]

**Bài 3.** Một ánh xạ \(T:\mathbb R^3\rightarrow\mathbb R^2\) được biểu diễn bởi ma trận có kích thước nào?

Ma trận có 2 hàng và 3 cột, tức kích thước \(2\times3\), vì đầu ra có hai tọa độ và đầu vào có ba tọa độ.

**Bài 4.** Cho \(T(x,y)=(x+1,y)\). Có ma trận \(A\) sao cho \(T(\mathbf x)=A\mathbf x\) với mọi \(\mathbf x\) không?

Không. Vì \(T(0,0)=(1,0)\ne(0,0)\), ánh xạ không tuyến tính; mọi ánh xạ dạng \(\mathbf x\mapsto A\mathbf x\) đều đưa vectơ không về vectơ không.

**Bài 5.** Nếu \(A\) biểu diễn \(T:\mathbb R^2\rightarrow\mathbb R^3\) và \(B\) biểu diễn \(S:\mathbb R^3\rightarrow\mathbb R^4\), ma trận của \(S\circ T\) là tích nào và có kích thước bao nhiêu?

Ma trận của \(T\) có kích thước \(3\times2\), của \(S\) có kích thước \(4\times3\). Thực hiện \(T\) trước rồi \(S\), nên ma trận hợp thành là \(BA\), có kích thước \(4\times2\).

**Bài 6.** Vì sao các cột của ma trận biểu diễn \(T\) sinh ra ảnh của ánh xạ?

Với mọi \(\mathbf x=(x_1,\ldots,x_n)^T\), ta có \(T(\mathbf x)=A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n\), trong đó \(\mathbf a_j\) là cột thứ \(j\) của \(A\). Vì vậy mọi đầu ra là tổ hợp tuyến tính của các cột; ngược lại mọi tổ hợp tuyến tính của các cột đều thu được từ một vectơ hệ số \(\mathbf x\).

Các bài tập kiểm tra cách dựng ma trận từ ảnh cơ sở, phép nhân ma trận với vectơ, kích thước ma trận, điều kiện tuyến tính và thứ tự hợp thành ánh xạ.
