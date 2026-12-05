# Ma trận đối xứng và định lý phổ

Ma trận đối xứng xuất hiện trong nhiều mô hình toán học và tính toán: ma trận hiệp phương sai trong thống kê, ma trận kề của đồ thị vô hướng, ma trận Hessian trong tối ưu hóa và các phép đo năng lượng trong vật lý. Điểm đặc biệt của ma trận đối xứng thực là ta luôn có thể chọn một hệ cơ sở trực chuẩn gồm các vector riêng của nó. Trong cơ sở đó, ma trận trở thành ma trận đường chéo.

Kết quả này được gọi là **định lý phổ** (spectral theorem). Nó biến một ma trận có thể chứa nhiều tương tác giữa các tọa độ thành một phép co giãn độc lập theo các hướng riêng. Nhờ vậy, ta có thể phân tích dạng toàn phương, nhận diện ma trận xác định dương, tính lũy thừa ma trận và hiểu các phép biến đổi trong PCA hay đồ thị.

Bài học trình bày định nghĩa ma trận đối xứng, các tính chất của trị riêng và vector riêng, phát biểu và trực giác chứng minh định lý phổ, cách chéo hóa trực giao, ví dụ tính toán, dạng toàn phương và ứng dụng. Phạm vi chính là ma trận vuông đối xứng có phần tử thực.

## 1. Ma trận đối xứng

Ma trận vuông \(A\in\mathbb{R}^{n\times n}\) được gọi là **đối xứng** nếu:

\[
\boxed{A^T=A}
\]

Điều kiện này tương đương với:

\[
a_{ij}=a_{ji}\quad\text{với mọi }i,j
\]

Nói cách khác, hai phần tử nằm ở hai vị trí đối xứng qua đường chéo chính phải bằng nhau.

Ví dụ:

\[
A=
\begin{bmatrix}
2&1&-3\\
1&4&0\\
-3&0&5
\end{bmatrix}
\]

là ma trận đối xứng vì:

- \(a_{12}=a_{21}=1\).
- \(a_{13}=a_{31}=-3\).
- \(a_{23}=a_{32}=0\).

Các phần tử trên đường chéo chính không bị ràng buộc bởi điều kiện đối xứng.

Một ma trận chữ nhật không thể là ma trận đối xứng theo định nghĩa này, vì phép chuyển vị đổi kích thước \(m\times n\) thành \(n\times m\), trong khi đẳng thức \(A^T=A\) yêu cầu hai kích thước trùng nhau.

### Nhận diện nhanh

Cho:

\[
B=
\begin{bmatrix}
3&-2\\
-2&7
\end{bmatrix}
\]

Ta có:

\[
B^T=
\begin{bmatrix}
3&-2\\
-2&7
\end{bmatrix}=B
\]

nên \(B\) đối xứng.

Ngược lại:

\[
C=
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
\]

không đối xứng vì \(c_{12}=2\ne3=c_{21}\).

## 2. Trị riêng và vector riêng

Với ma trận vuông \(A\), một vector khác vector không \(v\) được gọi là **vector riêng** (eigenvector) nếu tồn tại một số \(\lambda\) sao cho:

\[
\boxed{Av=\lambda v}
\]

Số \(\lambda\) được gọi là **trị riêng** (eigenvalue) tương ứng với \(v\).

Phép nhân \(A\) làm vector riêng giữ nguyên phương hoặc đảo chiều, chỉ thay đổi độ lớn theo hệ số \(\lambda\):

- Nếu \(\lambda>1\), vector được kéo dài theo hướng đó.
- Nếu \(0<\lambda<1\), vector bị co lại.
- Nếu \(\lambda<0\), vector bị đảo chiều và co giãn theo \(|\lambda|\).
- Nếu \(\lambda=0\), vector riêng bị ánh xạ về vector không.

Vector riêng luôn phải khác vector không. Vector không thỏa \(Av=\lambda v\) với mọi \(\lambda\), nên không giúp xác định hướng riêng.

### Cách tìm trị riêng

Từ:

\[
Av=\lambda v
\]

ta chuyển vế:

\[
(A-\lambda I)v=0
\]

Để hệ thuần nhất có nghiệm \(v\ne0\), ma trận \(A-\lambda I\) phải suy biến. Vì thế:

\[
\boxed{\det(A-\lambda I)=0}
\]

Phương trình này được gọi là **phương trình đặc trưng**; đa thức \(\det(A-\lambda I)\) là đa thức đặc trưng của \(A\).

Sau khi tìm được các nghiệm \(\lambda\), ta giải:

\[
(A-\lambda I)v=0
\]

để tìm không gian vector riêng tương ứng.

## 3. Những tính chất quan trọng của ma trận đối xứng thực

Ma trận đối xứng thực có cấu trúc phổ rất thuận lợi. Những tính chất dưới đây là nền tảng của định lý phổ.

### Mọi trị riêng đều là số thực

Nếu \(A\) là ma trận đối xứng thực thì mọi trị riêng của \(A\) đều là số thực, kể cả khi ban đầu ta cho phép xét trị riêng phức.

### Vector riêng ứng với hai trị riêng phân biệt trực giao

Nếu:

\[
Av=\lambda v,\qquad Aw=\mu w
\]

với \(\lambda\ne\mu\), thì:

\[
\boxed{v^Tw=0}
\]

Hai vector riêng tương ứng với hai trị riêng khác nhau vuông góc nhau theo tích vô hướng Euclid.

### Có cơ sở trực chuẩn gồm các vector riêng

Một ma trận đối xứng thực cấp \(n\) có thể chọn đủ \(n\) vector riêng độc lập tuyến tính và trực chuẩn. Nếu một trị riêng lặp, ta có thể chọn một cơ sở trực chuẩn bên trong không gian riêng tương ứng.

Tính chất này mạnh hơn việc chỉ nói ma trận có thể chéo hóa: ma trận có thể được chéo hóa bằng một ma trận trực giao.

## 4. Chứng minh trị riêng của ma trận đối xứng là số thực

Ta có thể chứng minh bằng cách xét vector riêng phức. Gọi \(A\) là ma trận đối xứng thực và:

\[
Av=\lambda v,\qquad v\ne0
\]

trong đó \(v\) có thể có phần tử phức. Ký hiệu \(v^*\) là chuyển vị liên hợp của \(v\).

Nhân bên trái với \(v^*\):

\[
v^*Av=\lambda v^*v
\]

Vì \(A\) thực và đối xứng nên \(A^*=A\). Do đó:

\[
(v^*Av)^*=v^*A^*v=v^*Av
\]

suy ra \(v^*Av\) là số thực.

Mặt khác:

\[
v^*v=\sum_i|v_i|^2>0
\]

vì \(v\ne0\). Vậy:

\[
\lambda=\frac{v^*Av}{v^*v}
\]

là số thực.

Như vậy, mọi trị riêng của ma trận đối xứng thực đều thực.

## 5. Chứng minh các vector riêng ứng với trị riêng phân biệt trực giao

Cho:

\[
Av=\lambda v,\qquad Aw=\mu w
\]

và \(A^T=A\). Ta xét tích vô hướng:

\[
v^TAw
\]

Do \(Aw=\mu w\):

\[
v^TAw=\mu v^Tw
\]

Mặt khác, vì \(A^T=A\):

\[
v^TAw=(Av)^Tw
\]

Thay \(Av=\lambda v\):

\[
(Av)^Tw=\lambda v^Tw
\]

Suy ra:

\[
\mu v^Tw=\lambda v^Tw
\]

hay:

\[
(\mu-\lambda)v^Tw=0
\]

Vì \(\lambda\ne\mu\), ta có:

\[
\boxed{v^Tw=0}
\]

Hai vector riêng trực giao.

Nếu cần vector riêng có độ dài bằng 1, ta chuẩn hóa:

\[
q=\frac{v}{\|v\|_2}
\]

với:

\[
\|v\|_2=\sqrt{v^Tv}
\]

Các vector riêng trực chuẩn tạo thành những cột của ma trận trực giao.

## 6. Định lý phổ cho ma trận đối xứng thực

**Định lý phổ (phiên bản ma trận thực).** Với mọi ma trận đối xứng:

\[
A\in\mathbb{R}^{n\times n},\qquad A^T=A
\]

tồn tại ma trận trực giao \(Q\in\mathbb{R}^{n\times n}\) và ma trận đường chéo thực \(\Lambda\) sao cho:

\[
\boxed{A=Q\Lambda Q^T}
\]

Trong đó:

\[
Q^TQ=QQ^T=I
\]

và:

\[
\Lambda=
\begin{bmatrix}
\lambda_1&0&\cdots&0\\
0&\lambda_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&\lambda_n
\end{bmatrix}
\]

Các cột \(q_1,\ldots,q_n\) của \(Q\) là một hệ cơ sở trực chuẩn gồm các vector riêng của \(A\), còn \(\lambda_1,\ldots,\lambda_n\) là các trị riêng tương ứng.

Ta có:

\[
Aq_i=\lambda_iq_i
\]

và:

\[
Q=
\begin{bmatrix}
|&|&&|\\
q_1&q_2&\cdots&q_n\\
|&|&&|
\end{bmatrix}
\]

### Ý nghĩa của chéo hóa trực giao

Từ:

\[
A=Q\Lambda Q^T
\]

ta có thể diễn giải phép biến đổi theo ba bước:

1. \(Q^T\) chuyển vector sang hệ tọa độ theo các hướng riêng.
2. \(\Lambda\) co giãn từng tọa độ độc lập theo trị riêng tương ứng.
3. \(Q\) chuyển kết quả trở lại hệ tọa độ ban đầu.

Ma trận trực giao bảo toàn độ dài và góc. Vì vậy, thay đổi cơ sở ở đây chỉ là phép quay hoặc phản xạ, không làm méo hình học.

## 7. Trực giác và phác thảo chứng minh định lý phổ

Một cách hiểu định lý phổ là tìm một hướng mà phép biến đổi \(A\) chỉ co giãn vector theo chính hướng đó, rồi lặp lại trên phần không gian vuông góc với hướng vừa tìm.

### Bước 1: Tìm một vector riêng

Xét hàm Rayleigh trên mặt cầu đơn vị:

\[
R(x)=x^TAx,\qquad \|x\|_2=1
\]

Mặt cầu đơn vị trong không gian hữu hạn chiều là tập compact và hàm \(R\) liên tục, nên \(R\) đạt giá trị cực đại tại một vector đơn vị \(q\).

Từ điều kiện cực trị có ràng buộc \(\|q\|_2=1\), ta suy ra:

\[
Aq=\lambda q
\]

với một số thực \(\lambda\). Vậy \(q\) là vector riêng đơn vị.

### Bước 2: Xét không gian vuông góc với vector riêng

Xét không gian:

\[
W=\{x\in\mathbb{R}^n:q^Tx=0\}
\]

Ta chứng minh \(W\) bất biến dưới phép biến đổi \(A\). Với \(x\in W\):

\[
q^T(Ax)=(A^Tq)^Tx
\]

Vì \(A^T=A\) và \(Aq=\lambda q\):

\[
q^TAx=(\lambda q)^Tx
=\lambda q^Tx=0
\]

Do đó \(Ax\in W\).

### Bước 3: Quy nạp theo số chiều

Phép biến đổi thu hẹp của \(A\) trên \(W\) vẫn đối xứng theo tích vô hướng cảm sinh. Không gian \(W\) có số chiều \(n-1\). Theo giả thiết quy nạp, \(W\) có một cơ sở trực chuẩn gồm các vector riêng của phép biến đổi thu hẹp.

Ghép vector \(q\) với cơ sở trực chuẩn đó, ta thu được một cơ sở trực chuẩn của toàn bộ \(\mathbb{R}^n\) gồm các vector riêng của \(A\).

Đặt các vector này làm cột của \(Q\), ta có \(Q^TQ=I\) và:

\[
AQ=Q\Lambda
\]

Nhân bên phải với \(Q^T\):

\[
\boxed{A=Q\Lambda Q^T}
\]

Đây là phác thảo chứng minh bằng quy nạp theo số chiều. Kết quả cho thấy cấu trúc trực giao xuất phát trực tiếp từ tính đối xứng của ma trận.

## 8. Ví dụ chéo hóa một ma trận đối xứng cấp 2

Xét:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

Ma trận này đối xứng vì \(A^T=A\).

### Tìm trị riêng

Phương trình đặc trưng:

\[
\det(A-\lambda I)=0
\]

Ta có:

\[
\begin{aligned}
\det
\begin{bmatrix}
2-\lambda&1\\
1&2-\lambda
\end{bmatrix}
&=(2-\lambda)^2-1\\
&=\lambda^2-4\lambda+3\\
&=(\lambda-1)(\lambda-3)
\end{aligned}
\]

Vậy hai trị riêng là:

\[
\lambda_1=3,\qquad\lambda_2=1
\]

### Tìm vector riêng ứng với \(\lambda_1=3\)

Giải:

\[
(A-3I)v=0
\]

Ta được:

\[
\begin{bmatrix}
-1&1\\
1&-1
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=0
\]

suy ra \(y=x\). Chọn:

\[
v_1=
\begin{bmatrix}
1\\1
\end{bmatrix}
\]

Chuẩn hóa:

\[
q_1=\frac1{\sqrt2}
\begin{bmatrix}
1\\1
\end{bmatrix}
\]

### Tìm vector riêng ứng với \(\lambda_2=1\)

Giải:

\[
(A-I)v=0
\]

Ta có:

\[
\begin{bmatrix}
1&1\\
1&1
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=0
\]

suy ra \(y=-x\). Chọn:

\[
v_2=
\begin{bmatrix}
1\\-1
\end{bmatrix}
\]

Chuẩn hóa:

\[
q_2=\frac1{\sqrt2}
\begin{bmatrix}
1\\-1
\end{bmatrix}
\]

Hai vector trực giao:

\[
q_1^Tq_2
=\frac12(1-1)=0
\]

và đều có độ dài 1.

### Lập ma trận trực giao và ma trận đường chéo

Đặt:

\[
Q=
\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix}
\]

và:

\[
\Lambda=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}
\]

Ta có:

\[
Q^TQ=I
\]

và:

\[
\boxed{A=Q\Lambda Q^T}
\]

Phép chéo hóa đã biểu diễn ma trận ban đầu bằng hai hướng riêng vuông góc, với hệ số co giãn lần lượt là 3 và 1.

## 9. Trị riêng lặp và không gian riêng

Một trị riêng có thể xuất hiện nhiều lần trong đa thức đặc trưng. Bội của nghiệm trong đa thức được gọi là **bội đại số**. Số chiều của không gian nghiệm:

\[
E_\lambda=\{v:Av=\lambda v\}
\]

được gọi là **bội hình học**.

Với ma trận đối xứng thực, bội đại số và bội hình học của mỗi trị riêng bằng nhau. Điều này có nghĩa một trị riêng lặp vẫn cung cấp đủ số vector riêng độc lập để xây dựng cơ sở trực chuẩn.

Ví dụ:

\[
A=
\begin{bmatrix}
4&0\\
0&4
\end{bmatrix}
=4I_2
\]

Trị riêng 4 có bội đại số 2 và không gian riêng là toàn bộ \(\mathbb{R}^2\). Ta có thể chọn bất kỳ cơ sở trực chuẩn nào của \(\mathbb{R}^2\) làm cơ sở vector riêng.

Nếu một trị riêng có bội lớn hơn 1, ma trận \(Q\) trong phân rã phổ không nhất thiết duy nhất. Ta có thể chọn nhiều cơ sở trực chuẩn khác nhau bên trong cùng không gian riêng mà vẫn nhận được một phân rã hợp lệ.

## 10. Phân rã phổ dạng tổng các ma trận hạng một

Từ:

\[
A=Q\Lambda Q^T
\]

với các cột của \(Q\) là \(q_i\), ta có thể viết:

\[
\boxed{
A=\sum_{i=1}^{n}\lambda_iq_iq_i^T
}
\]

Mỗi ma trận \(q_iq_i^T\) là ma trận hạng một nếu \(q_i\ne0\). Nó chiếu vector lên hướng \(q_i\).

Phân rã này gọi là **phân rã phổ**. Nó cho thấy ma trận đối xứng là tổng có trọng số của các phép chiếu trực giao lên những hướng riêng.

### Kiểm tra kích thước

Nếu \(q_i\in\mathbb{R}^{n\times1}\), thì:

\[
q_iq_i^T\in\mathbb{R}^{n\times n}
\]

Do đó mỗi số hạng \(\lambda_iq_iq_i^T\) có cùng kích thước với \(A\), và tổng có nghĩa.

### Ma trận chiếu

Với vector đơn vị \(q\), ma trận:

\[
P=qq^T
\]

là ma trận chiếu trực giao lên đường thẳng sinh bởi \(q\). Ta có:

\[
P^T=P,\qquad P^2=P
\]

Tính chất \(P^2=P\) thể hiện rằng chiếu một lần nữa lên cùng không gian không làm thay đổi kết quả.

## 11. Hàm Rayleigh và giới hạn trị riêng

Với ma trận đối xứng thực \(A\), hàm Rayleigh được định nghĩa cho \(x\ne0\):

\[
\boxed{
R_A(x)=\frac{x^TAx}{x^Tx}
}
\]

Nếu \(x\) là vector riêng ứng với trị riêng \(\lambda\), thì:

\[
R_A(x)=\frac{x^T(\lambda x)}{x^Tx}
=\lambda
\]

Nhờ định lý phổ, mọi vector \(x\) có thể biểu diễn theo cơ sở trực chuẩn các vector riêng:

\[
x=\sum_i c_iq_i
\]

Khi đó:

\[
x^TAx=\sum_i\lambda_i c_i^2,\qquad
x^Tx=\sum_i c_i^2
\]

Suy ra:

\[
R_A(x)=
\frac{\sum_i\lambda_i c_i^2}{\sum_i c_i^2}
\]

Đây là trung bình có trọng số của các trị riêng, với trọng số không âm. Do đó:

\[
\boxed{
\lambda_{\min}\le R_A(x)\le\lambda_{\max}
}
\]

với mọi \(x\ne0\).

Giá trị nhỏ nhất và lớn nhất đạt được lần lượt tại các vector riêng ứng với trị riêng nhỏ nhất và lớn nhất.

Kết quả này được dùng trong tối ưu hóa, phân tích ổn định và các thuật toán tìm trị riêng cực trị.

## 12. Dạng toàn phương

Với ma trận đối xứng \(A\), biểu thức:

\[
\boxed{q(x)=x^TAx}
\]

được gọi là **dạng toàn phương**.

Nếu:

\[
A=Q\Lambda Q^T
\]

và đặt \(y=Q^Tx\), thì:

\[
x^TAx
=x^TQ\Lambda Q^Tx
=y^T\Lambda y
\]

Vì \(\Lambda\) là ma trận đường chéo:

\[
\boxed{
q(x)=\sum_{i=1}^{n}\lambda_i y_i^2
}
\]

Như vậy, đổi sang hệ tọa độ riêng làm cho dạng toàn phương không còn các số hạng tích chéo \(y_iy_j\).

### Ví dụ

Với:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

dạng toàn phương là:

\[
q(x)=2x_1^2+2x_1x_2+2x_2^2
\]

Trong hệ tọa độ riêng của ví dụ trước, ta có:

\[
q(x)=3y_1^2+y_2^2
\]

với:

\[
y=Q^Tx
\]

Hai biểu thức mô tả cùng một hàm, nhưng biểu thức thứ hai tách riêng đóng góp theo hai hướng trực giao.

## 13. Ma trận xác định dương, bán xác định dương và âm

Định lý phổ giúp phân loại ma trận đối xứng bằng dấu của các trị riêng.

### Xác định dương

Ma trận đối xứng \(A\) được gọi là xác định dương (positive definite), ký hiệu \(A\succ0\), nếu:

\[
x^TAx>0\quad\text{với mọi }x\ne0
\]

Điều này tương đương với mọi trị riêng đều dương:

\[
\boxed{\lambda_i>0\quad\forall i}
\]

### Bán xác định dương

Ma trận \(A\) bán xác định dương (positive semidefinite), ký hiệu \(A\succeq0\), nếu:

\[
x^TAx\ge0\quad\text{với mọi }x
\]

Tương đương:

\[
\boxed{\lambda_i\ge0\quad\forall i}
\]

### Xác định âm và bán xác định âm

Tương tự:

- \(A\prec0\) nếu mọi trị riêng đều âm.
- \(A\preceq0\) nếu mọi trị riêng đều không dương.

Nếu có cả trị riêng dương và âm, dạng toàn phương nhận cả giá trị dương lẫn âm; ma trận được gọi là bất định (indefinite).

### Bảng phân loại

| Loại ma trận đối xứng | Điều kiện trị riêng | Điều kiện dạng toàn phương |
|---|---|---|
| Xác định dương | Tất cả \(\lambda_i>0\) | \(x^TAx>0\) với \(x\ne0\) |
| Bán xác định dương | Tất cả \(\lambda_i\ge0\) | \(x^TAx\ge0\) |
| Xác định âm | Tất cả \(\lambda_i<0\) | \(x^TAx<0\) với \(x\ne0\) |
| Bán xác định âm | Tất cả \(\lambda_i\le0\) | \(x^TAx\le0\) |
| Bất định | Có trị riêng trái dấu | Dạng toàn phương nhận cả dấu dương và âm |

Ma trận xác định dương có tất cả trị riêng khác 0 nên khả nghịch. Ma trận bán xác định dương có thể suy biến nếu tồn tại trị riêng bằng 0.

## 14. Ví dụ phân loại bằng trị riêng

Xét ba ma trận đối xứng:

\[
A=
\begin{bmatrix}
2&0\\
0&5
\end{bmatrix},
\quad
B=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\quad
C=
\begin{bmatrix}
2&0\\
0&-3
\end{bmatrix}
\]

- Với \(A\), trị riêng là 2 và 5, đều dương. Vì vậy \(A\) xác định dương.
- Với \(B\), trị riêng là 1 và 0, đều không âm. Vì vậy \(B\) bán xác định dương nhưng không xác định dương.
- Với \(C\), trị riêng là 2 và -3 trái dấu. Vì vậy \(C\) bất định.

Ta cũng có thể kiểm tra trực tiếp:

\[
x^TAx=2x_1^2+5x_2^2>0
\]

với mọi \(x\ne0\), còn:

\[
x^TBx=x_1^2\ge0
\]

và:

\[
x^TCx=2x_1^2-3x_2^2
\]

có thể dương hoặc âm tùy vector \(x\).

## 15. Ma trận hiệp phương sai và tính bán xác định dương

Ma trận hiệp phương sai là một ví dụ quan trọng của ma trận đối xứng bán xác định dương.

Với vector ngẫu nhiên \(X\in\mathbb{R}^n\), ma trận hiệp phương sai:

\[
\Sigma=E[(X-\mu)(X-\mu)^T]
\]

là đối xứng vì:

\[
\Sigma^T=\Sigma
\]

Với mọi vector \(a\):

\[
\begin{aligned}
a^T\Sigma a
&=a^TE[(X-\mu)(X-\mu)^T]a\\
&=E[a^T(X-\mu)(X-\mu)^Ta]\\
&=E[((X-\mu)^Ta)^2]\\
&\ge0
\end{aligned}
\]

Do đó:

\[
\boxed{\Sigma\succeq0}
\]

Tất cả trị riêng của ma trận hiệp phương sai đều không âm. Trị riêng bằng 0 có thể xuất hiện nếu có một tổ hợp tuyến tính của các biến không có phương sai, chẳng hạn do quan hệ tuyến tính chính xác giữa các thuộc tính.

## 16. Ứng dụng trong PCA

Phân tích thành phần chính (Principal Component Analysis, PCA) tìm những hướng mà dữ liệu biến thiên nhiều nhất.

Giả sử dữ liệu đã được trừ trung bình và ma trận hiệp phương sai là \(\Sigma\). Vì \(\Sigma\) đối xứng bán xác định dương, định lý phổ cho:

\[
\Sigma=Q\Lambda Q^T
\]

Các cột \(q_i\) của \(Q\) là những hướng chính (principal directions), còn trị riêng \(\lambda_i\) cho biết phương sai dữ liệu theo hướng tương ứng.

Nếu sắp xếp:

\[
\lambda_1\ge\lambda_2\ge\cdots\ge\lambda_n\ge0
\]

thì thành phần chính đầu tiên là hướng có phương sai lớn nhất. Giữ lại \(k\) vector riêng đầu tiên giúp biểu diễn dữ liệu trong không gian con \(k\) chiều.

Tỷ lệ phương sai được giải thích bởi \(k\) thành phần đầu là:

\[
\boxed{
\frac{\lambda_1+\cdots+\lambda_k}
{\lambda_1+\cdots+\lambda_n}
}
\]

PCA dùng tính trực giao để tạo các trục tọa độ không tương quan tuyến tính trong dữ liệu đã được xử lý theo giả thiết phù hợp.

## 17. Ứng dụng với đồ thị vô hướng

Ma trận kề của một đồ thị vô hướng không có trọng số là ma trận đối xứng:

\[
A_{ij}=A_{ji}
\]

vì cạnh nối đỉnh \(i\) với \(j\) cũng nối đỉnh \(j\) với \(i\).

Phổ của ma trận kề chứa thông tin về cấu trúc đồ thị, chẳng hạn số thành phần liên thông, tính chất mở rộng và các cấu trúc con trong những điều kiện cụ thể.

Một ma trận quan trọng khác là **Laplacian đồ thị**:

\[
L=D-A
\]

Trong đó \(D\) là ma trận đường chéo chứa bậc của từng đỉnh, còn \(A\) là ma trận kề. Với đồ thị vô hướng, \(L\) đối xứng và bán xác định dương.

Với vector \(x\) gán một giá trị cho mỗi đỉnh:

\[
\boxed{
x^TLx=\sum_{\{i,j\}\in E}(x_i-x_j)^2
}
\]

cho đồ thị vô hướng không trọng số. Biểu thức này không âm, nên mọi trị riêng của \(L\) không âm.

Số trị riêng bằng 0 của Laplacian bằng số thành phần liên thông của đồ thị. Đây là một ví dụ cho thấy trị riêng có thể phản ánh cấu trúc tổ hợp của một mạng.

## 18. Tính lũy thừa và hàm của ma trận đối xứng

Nếu:

\[
A=Q\Lambda Q^T
\]

thì với số nguyên không âm \(k\):

\[
\boxed{A^k=Q\Lambda^kQ^T}
\]

vì \(Q^TQ=I\). Ma trận \(\Lambda^k\) vẫn là ma trận đường chéo, có các phần tử \(\lambda_i^k\).

Nếu mọi trị riêng đều dương, ta có thể định nghĩa căn bậc hai ma trận đối xứng:

\[
A^{1/2}=Q\Lambda^{1/2}Q^T
\]

với:

\[
\Lambda^{1/2}
=\operatorname{diag}(\sqrt{\lambda_1},\ldots,\sqrt{\lambda_n})
\]

Tương tự, với hàm thích hợp \(f\), có thể định nghĩa:

\[
f(A)=Qf(\Lambda)Q^T
\]

trong đó:

\[
f(\Lambda)=
\operatorname{diag}(f(\lambda_1),\ldots,f(\lambda_n))
\]

Ví dụ, nếu \(A\) xác định dương thì có thể định nghĩa logarit ma trận thực đối xứng:

\[
\log(A)=Q\operatorname{diag}(\log\lambda_i)Q^T
\]

Các phép toán này được dùng trong thống kê, xử lý tín hiệu, tối ưu hóa và tính toán khoa học.

## 19. Tính duy nhất và lựa chọn vector riêng

Phân rã phổ \(A=Q\Lambda Q^T\) không luôn duy nhất theo từng vector riêng.

- Nếu mọi trị riêng phân biệt, mỗi không gian riêng một chiều; vector riêng đơn vị vẫn có thể đổi dấu.
- Nếu có trị riêng lặp, ta có thể chọn nhiều cơ sở trực chuẩn khác nhau bên trong không gian riêng đó.
- Thứ tự các cột của \(Q\) có thể thay đổi nếu thứ tự các phần tử tương ứng trong \(\Lambda\) được thay đổi đồng bộ.

Dù \(Q\) có thể không duy nhất, các trị riêng cùng bội của chúng là bất biến của ma trận. Các không gian riêng cũng được xác định bởi ma trận, dù cơ sở trực chuẩn bên trong mỗi không gian riêng có thể khác nhau.

Trong PCA, nếu hai trị riêng liên tiếp bằng nhau, các hướng thành phần chính bên trong không gian riêng tương ứng không có lựa chọn duy nhất. Không gian con mà chúng sinh ra mới là đối tượng ổn định.

## 20. Ma trận đối xứng và ma trận chéo hóa được

Không phải mọi ma trận chéo hóa được đều đối xứng. Ví dụ:

\[
B=
\begin{bmatrix}
1&0\\
0&2
\end{bmatrix}
\]

là đối xứng, nhưng:

\[
C=
\begin{bmatrix}
1&1\\
0&2
\end{bmatrix}
\]

không đối xứng dù có hai trị riêng phân biệt và chéo hóa được.

Điểm đặc biệt của ma trận đối xứng thực là có thể chéo hóa bằng **ma trận trực giao**. Với ma trận tổng quát, nếu chéo hóa được thì thường có dạng:

\[
A=PDP^{-1}
\]

nhưng \(P\) không nhất thiết trực giao, trị riêng có thể phức và vector riêng không nhất thiết trực giao.

Do đó, định lý phổ là kết quả mạnh hơn việc chỉ biết một ma trận có thể chéo hóa.

## 21. Tính toán số và lưu ý thực hành

Trong tính toán số, trị riêng của ma trận đối xứng thực thường được tính bằng các thuật toán chuyên dụng khai thác cấu trúc đối xứng, chẳng hạn phương pháp QR đối xứng hoặc phép quay Jacobi cho các bài toán thích hợp.

Một số lưu ý thực tế:

- Ma trận đầu vào có thể đối xứng chỉ đến sai số làm tròn. Có thể kiểm tra độ lệch \(\|A-A^T\|\) trước khi dùng thuật toán đối xứng.
- Nếu dữ liệu lý thuyết đối xứng nhưng sai số nhỏ xuất hiện, một cách tiền xử lý thường dùng là \((A+A^T)/2\). Chỉ nên làm vậy khi sai khác được xem là nhiễu số, không phải thông tin thực.
- Vector riêng số thường chỉ trực giao gần đúng trong giới hạn dung sai.
- Với trị riêng gần nhau, vector riêng riêng lẻ có thể nhạy với nhiễu; không gian con riêng có thể ổn định hơn.
- Khi kiểm tra kết quả, đánh giá phần dư:
  
  \[
  \|AQ-Q\Lambda\|
  \]
  
  và độ lệch trực giao:
  
  \[
  \|Q^TQ-I\|
  \]

Hai đại lượng nhỏ cho thấy kết quả chéo hóa gần thỏa các quan hệ lý thuyết, theo chuẩn và dung sai đã chọn.

## 22. Quy trình giải bài toán ma trận đối xứng

Khi được giao một bài toán về ma trận đối xứng và định lý phổ, có thể làm theo quy trình:

1. **Kiểm tra kích thước:** ma trận phải vuông.
2. **Kiểm tra đối xứng:** xác nhận \(A^T=A\).
3. **Lập phương trình đặc trưng:** giải \(\det(A-\lambda I)=0\).
4. **Tìm không gian riêng:** giải \((A-\lambda I)v=0\) cho từng trị riêng.
5. **Chuẩn hóa vector riêng:** chia mỗi vector cho độ dài Euclid.
6. **Kiểm tra trực giao:** vector riêng của các trị riêng phân biệt phải trực giao; với trị riêng lặp, trực chuẩn hóa cơ sở trong không gian riêng.
7. **Lập \(Q,\Lambda\):** đặt các vector riêng trực chuẩn làm cột của \(Q\), các trị riêng tương ứng lên đường chéo của \(\Lambda\).
8. **Kiểm tra phân rã:** xác nhận \(Q^TQ=I\) và \(A=Q\Lambda Q^T\).
9. **Diễn giải:** dùng dấu và độ lớn trị riêng để phân tích dạng toàn phương hoặc ứng dụng.
10. **Nếu tính bằng máy:** kiểm tra phần dư và độ lệch trực giao thay vì chỉ tin vào đầu ra.

## 23. Những lỗi thường gặp

- **Cho rằng mọi ma trận vuông đều đối xứng:** phải kiểm tra \(A^T=A\).
- **Nhầm vector riêng với vector không:** vector riêng phải khác vector không.
- **Quên giải phương trình đặc trưng:** trị riêng phải thỏa \(\det(A-\lambda I)=0\).
- **Cho rằng trị riêng của mọi ma trận đều thực:** điều này được bảo đảm cho ma trận đối xứng thực, không đúng với ma trận tổng quát.
- **Cho rằng mọi vector riêng luôn trực giao:** tính trực giao tự động được bảo đảm cho các trị riêng phân biệt của ma trận đối xứng; trong cùng không gian riêng lặp, cần chọn cơ sở trực chuẩn.
- **Không chuẩn hóa vector riêng:** để lập ma trận trực giao \(Q\), các cột phải có độ dài 1.
- **Nhầm \(Q^{-1}\) với \(Q^T\) cho mọi ma trận:** chỉ với ma trận trực giao mới có \(Q^{-1}=Q^T\).
- **Đảo thứ tự phân rã:** dạng đúng là \(A=Q\Lambda Q^T\), với cột của \(Q\) khớp thứ tự trị riêng trong \(\Lambda\).
- **Nhầm bội đại số và bội hình học ở ma trận tổng quát:** chúng bằng nhau với ma trận đối xứng thực, nhưng không nhất thiết bằng nhau với mọi ma trận.
- **Cho rằng \(R_A(x)\) có thể vượt trị riêng nhỏ nhất hoặc lớn nhất:** với ma trận đối xứng, Rayleigh quotient nằm giữa hai trị riêng cực trị.
- **Suy ra xác định dương chỉ từ đường chéo dương:** đường chéo dương riêng lẻ không đủ; cần xét trị riêng hoặc tiêu chuẩn tương đương phù hợp.
- **Coi ma trận hiệp phương sai luôn xác định dương:** nó luôn bán xác định dương, nhưng có thể suy biến.
- **Bỏ qua sai số số học:** kết quả tính toán nên được kiểm tra bằng phần dư và tính trực giao.

## 24. Tự kiểm tra

**Bài 1.** Điều kiện nào xác định một ma trận vuông thực \(A\) là đối xứng?

\[
A^T=A
\]

Tương đương \(a_{ij}=a_{ji}\) với mọi cặp chỉ số.

**Bài 2.** Nếu \(A\) đối xứng thực, trị riêng của \(A\) có thể là số phức không?

Không. Định lý phổ bảo đảm mọi trị riêng của ma trận đối xứng thực đều là số thực.

**Bài 3.** Hai vector riêng của ma trận đối xứng ứng với hai trị riêng phân biệt có quan hệ gì?

Chúng trực giao:

\[
v^Tw=0
\]

**Bài 4.** Phát biểu định lý phổ cho ma trận đối xứng thực.

Tồn tại ma trận trực giao \(Q\) và ma trận đường chéo thực \(\Lambda\) sao cho:

\[
A=Q\Lambda Q^T
\]

**Bài 5.** Cho:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

Các trị riêng là bao nhiêu?

\[
\det(A-\lambda I)
=(2-\lambda)^2-1
=(\lambda-1)(\lambda-3)
\]

Vậy trị riêng là 1 và 3.

**Bài 6.** Một ma trận đối xứng có các trị riêng \(2,0,5\). Ma trận thuộc loại nào?

Mọi trị riêng không âm và có một trị riêng bằng 0, nên ma trận bán xác định dương nhưng không xác định dương.

**Bài 7.** Ma trận hiệp phương sai có thể có trị riêng âm không trong số học chính xác?

Không. Ma trận hiệp phương sai bán xác định dương nên tất cả trị riêng không âm. Trị riêng âm nhỏ trong tính toán thực tế có thể là sai số số học hoặc dấu hiệu dữ liệu/triển khai có vấn đề.

**Bài 8.** Vì sao phân rã phổ hữu ích trong PCA?

Các vector riêng của ma trận hiệp phương sai cho những hướng chính trực giao; trị riêng cho biết phương sai theo từng hướng. Ta có thể giữ các hướng có trị riêng lớn để giảm số chiều trong khi giữ lại phần lớn phương sai.

Ma trận đối xứng thực có cấu trúc đặc biệt: trị riêng đều thực, các không gian riêng ứng với trị riêng phân biệt trực giao và tồn tại một cơ sở trực chuẩn gồm vector riêng. Định lý phổ biểu diễn ma trận dưới dạng \(A=Q\Lambda Q^T\), biến phép biến đổi thành các phép co giãn độc lập theo những hướng trực giao. Từ phân rã này, ta có thể phân tích dạng toàn phương, tính chất xác định, ma trận hiệp phương sai, PCA và phổ đồ thị; đồng thời cần kiểm tra giả thiết đối xứng và sai số số học khi áp dụng vào dữ liệu thực.