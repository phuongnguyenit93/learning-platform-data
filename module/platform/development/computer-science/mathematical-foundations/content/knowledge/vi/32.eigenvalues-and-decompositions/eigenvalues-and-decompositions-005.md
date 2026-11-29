# Ma trận xác định dương và dạng toàn phương

Trong nhiều bài toán tính toán, ta cần biết một biểu thức bậc hai luôn dương, có thể bằng 0 trên một số hướng, hay đổi dấu tùy đầu vào. Câu hỏi đó xuất hiện khi đo độ dài, tìm cực tiểu của hàm, giải bình phương tối thiểu và phân tích độ cong của một mô hình.

**Dạng toàn phương** chuyển câu hỏi về dấu thành một biểu thức ma trận \(\mathbf x^TA\mathbf x\). Với ma trận thực đối xứng, dấu của biểu thức này liên hệ trực tiếp với trị riêng, phân rã trực giao và phân rã Cholesky.

Bài học xét chủ yếu trên số thực. Quy ước xuyên suốt là thuật ngữ **ma trận xác định dương** dùng cho ma trận thực **đối xứng** có dạng toàn phương dương với mọi vectơ khác 0. Phần về ma trận không đối xứng sẽ giải thích vì sao giả thiết này cần được giữ rõ.

## 1. Dạng toàn phương và cách đọc hệ số

Với \(A\in\mathbb R^{n\times n}\), biểu thức:

\[
\boxed{q_A(\mathbf x)=\mathbf x^TA\mathbf x}
\]

được gọi là một dạng toàn phương theo \(\mathbf x\in\mathbb R^n\). Đây là một số thực, không phải một vectơ.

Khai triển theo tọa độ:

\[
q_A(\mathbf x)=\sum_{i=1}^n\sum_{j=1}^n a_{ij}x_ix_j.
\]

Nếu \(A\) đối xứng, tức \(a_{ij}=a_{ji}\), có thể viết:

\[
\boxed{q_A(\mathbf x)=\sum_i a_{ii}x_i^2
+2\sum_{i<j}a_{ij}x_ix_j.}
\]

Hệ số của hạng chéo \(x_ix_j\) là \(2a_{ij}\), vì hai vị trí \((i,j)\) và \((j,i)\) cùng đóng góp.

### Ví dụ lập ma trận từ biểu thức

Cho:

\[
q(x,y)=3x^2+4xy+2y^2.
\]

Ma trận đối xứng biểu diễn nó là:

\[
A=\begin{pmatrix}3&2\\2&2\end{pmatrix},
\]

vì:

\[
\begin{pmatrix}x&y\end{pmatrix}
\begin{pmatrix}3&2\\2&2\end{pmatrix}
\begin{pmatrix}x\\y\end{pmatrix}
=3x^2+4xy+2y^2.
\]

Đặt số 4 ở cả hai vị trí ngoài đường chéo sẽ tạo hạng \(8xy\), sai với biểu thức ban đầu.

Một dạng toàn phương không có hạng tuyến tính hoặc hằng số. Hàm như \(\mathbf x^TA\mathbf x+\mathbf b^T\mathbf x+c\) là hàm bậc hai tổng quát, có phần toàn phương là \(\mathbf x^TA\mathbf x\).

## 2. Phân loại theo dấu

Cho \(A=A^T\). Ta phân loại theo giá trị \(q_A(\mathbf x)\):

| Loại ma trận | Điều kiện |
|---|---|
| Xác định dương | \(\mathbf x^TA\mathbf x>0\) với mọi \(\mathbf x\ne0\) |
| Nửa xác định dương | \(\mathbf x^TA\mathbf x\ge0\) với mọi \(\mathbf x\) |
| Xác định âm | \(\mathbf x^TA\mathbf x<0\) với mọi \(\mathbf x\ne0\) |
| Nửa xác định âm | \(\mathbf x^TA\mathbf x\le0\) với mọi \(\mathbf x\) |
| Không xác định dấu | Có \(\mathbf u,\mathbf v\) sao cho \(q_A(\mathbf u)>0\), \(q_A(\mathbf v)<0\) |

Ký hiệu thường gặp:

\[
A\succ0\quad\text{và}\quad A\succeq0
\]

lần lượt chỉ xác định dương và nửa xác định dương. Trong tiếng Anh, các tên tương ứng là positive definite, positive semidefinite; ma trận đối xứng xác định dương thường viết tắt là SPD.

Các lớp nửa xác định trong định nghĩa trên bao gồm cả lớp xác định tương ứng. Nếu muốn nhấn mạnh có hướng khác 0 cho giá trị bằng 0, có thể nói “nửa xác định dương nhưng không xác định dương”. Ma trận 0 vừa nửa xác định dương vừa nửa xác định âm.

### 2.1. Bốn ví dụ cơ bản

**Xác định dương:**

\[
A=\begin{pmatrix}2&1\\1&2\end{pmatrix},
\qquad q_A(x,y)=2x^2+2xy+2y^2.
\]

Vì:

\[
q_A(x,y)=(x+y)^2+x^2+y^2,
\]

nên \(q_A>0\) khi \((x,y)\ne(0,0)\).

**Nửa xác định dương có hướng bằng 0:**

\[
B=\begin{pmatrix}1&1\\1&1\end{pmatrix},
\qquad q_B(x,y)=(x+y)^2.
\]

Biểu thức luôn không âm, nhưng bằng 0 tại mọi \((t,-t)\), kể cả khi \(t\ne0\). Vì vậy \(B\) không xác định dương.

**Xác định âm:** ma trận \(-I\) cho \(q(\mathbf x)=-\|\mathbf x\|_2^2<0\) với mọi vectơ khác 0.

**Không xác định dấu:**

\[
C=\begin{pmatrix}1&0\\0&-1\end{pmatrix},
\qquad q_C(x,y)=x^2-y^2.
\]

Ta có \(q_C(1,0)=1\), nhưng \(q_C(0,1)=-1\).

### 2.2. Không âm từng phần tử không phải xác định dương

Ma trận \(B\) ở trên có mọi phần tử dương nhưng không xác định dương. Ma trận \(\begin{pmatrix}1&2\\2&1\end{pmatrix}\) cũng có mọi phần tử dương nhưng cho giá trị âm tại \((1,-1)^T\).

Ngược lại, ma trận xác định dương có thể có phần tử ngoài đường chéo âm. Ví dụ \(\begin{pmatrix}2&-1\\-1&2\end{pmatrix}\) có dạng toàn phương \((x-y)^2+x^2+y^2>0\) ngoài gốc.

Tính xác định nói về mọi hướng \(\mathbf x\), không nói về dấu riêng lẻ của mọi phần tử.

## 3. Dạng toàn phương chỉ nhìn phần đối xứng

Với một ma trận thực bất kỳ, đặt:

\[
S=\frac{A+A^T}{2},
\qquad K=\frac{A-A^T}{2}.
\]

Ta có \(A=S+K\), với \(S^T=S\) và \(K^T=-K\). Vì \(\mathbf x^TK\mathbf x\) là một số thực:

\[
\mathbf x^TK\mathbf x
=(\mathbf x^TK\mathbf x)^T
=\mathbf x^TK^T\mathbf x
=-\mathbf x^TK\mathbf x.
\]

Suy ra \(\mathbf x^TK\mathbf x=0\), do đó:

\[
\boxed{\mathbf x^TA\mathbf x
=\mathbf x^T\left(\frac{A+A^T}{2}\right)\mathbf x.}
\]

Vì vậy mọi dạng toàn phương thực đều có một biểu diễn bằng ma trận đối xứng; trong lớp ma trận đối xứng, biểu diễn đó là duy nhất.

Một số tài liệu dùng thuật ngữ xác định dương cho cả ma trận không đối xứng nếu dạng toàn phương của nó luôn dương. Theo cách dùng đó, điều kiện thực chất thuộc phần đối xứng \(S\). Bài này giữ quy ước ma trận đối xứng để các tiêu chuẩn bên dưới được phát biểu thống nhất.

### Phản ví dụ cho việc bỏ giả thiết đối xứng

Xét:

\[
A=\begin{pmatrix}1&4\\0&1\end{pmatrix}.
\]

Hai trị riêng đều bằng 1, nhưng:

\[
q_A(1,-1)=1-4+1=-2.
\]

Phần đối xứng là \(\begin{pmatrix}1&2\\2&1\end{pmatrix}\), có một trị riêng âm. Do đó “mọi trị riêng dương” của ma trận không đối xứng không đủ bảo đảm dạng toàn phương dương.

## 4. Tiêu chuẩn trị riêng nhờ định lý phổ

Với \(A=A^T\in\mathbb R^{n\times n}\), định lý phổ cho phép viết:

\[
A=Q\Lambda Q^T,
\qquad Q^TQ=I,
\qquad\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Các trị riêng \(\lambda_i\) đều thực. Đặt \(\mathbf y=Q^T\mathbf x\), ta được:

\[
\boxed{\mathbf x^TA\mathbf x
=\mathbf y^T\Lambda\mathbf y
=\sum_{i=1}^n\lambda_i y_i^2.}
\]

Vì \(Q\) khả nghịch, \(\mathbf x\ne0\) tương đương \(\mathbf y\ne0\). Vì vậy:

| Dấu của các trị riêng | Phân loại |
|---|---|
| Mọi \(\lambda_i>0\) | Xác định dương |
| Mọi \(\lambda_i\ge0\) | Nửa xác định dương |
| Mọi \(\lambda_i<0\) | Xác định âm |
| Mọi \(\lambda_i\le0\) | Nửa xác định âm |
| Có trị dương và có trị âm | Không xác định dấu |

Nếu có một trị riêng âm, chọn \(\mathbf x\) là vectơ riêng tương ứng thì \(\mathbf x^TA\mathbf x=\lambda\|\mathbf x\|^2<0\). Nếu mọi trị dương, tổng \(\sum_i\lambda_i y_i^2\) dương với mọi \(\mathbf y\ne0\). Đây là hai chiều của tiêu chuẩn xác định dương.

### Ví dụ

Ma trận \(\begin{pmatrix}2&1\\1&2\end{pmatrix}\) có trị riêng 3 và 1, nên xác định dương. Hai hướng riêng trực chuẩn có thể chọn là:

\[
\frac1{\sqrt2}(1,1)^T,
\qquad\frac1{\sqrt2}(1,-1)^T.
\]

Theo các tọa độ mới tương ứng, dạng toàn phương trở thành \(3y_1^2+y_2^2\). Hạng chéo đã biến mất sau phép quay cơ sở.

## 5. Hình học và các chặn theo chuẩn

Với \(A\succ0\), mặt mức:

\[
\mathbf x^TA\mathbf x=1
\]

trở thành:

\[
\lambda_1y_1^2+\cdots+\lambda_ny_n^2=1.
\]

Đây là một ellipsoid có các trục theo hướng vectơ riêng và bán trục dài \(1/\sqrt{\lambda_i}\). Trị riêng lớn tạo bán trục ngắn hơn, vì cùng một giá trị toàn phương đạt được ở khoảng cách nhỏ hơn.

Nếu \(A\succeq0\) có trị riêng 0, biểu thức không thay đổi khi dịch theo hướng thuộc kernel. Chẳng hạn \(x^2+y^2\) trong không gian ba chiều không phụ thuộc tọa độ \(z\); các mặt mức dương là những mặt trụ theo hướng đó.

Nếu dạng toàn phương không xác định dấu, có hướng làm nó tăng và hướng làm nó giảm. Ví dụ \(x^2-y^2\) cho mặt đồ thị dạng yên ngựa khi xem là hàm hai biến.

### 5.1. Trị riêng nhỏ nhất và lớn nhất

Với \(A\) đối xứng, đặt \(\lambda_{\min}\), \(\lambda_{\max}\) là trị riêng nhỏ nhất và lớn nhất. Từ biểu diễn phổ:

\[
\boxed{\lambda_{\min}\|\mathbf x\|_2^2
\le\mathbf x^TA\mathbf x
\le\lambda_{\max}\|\mathbf x\|_2^2.}
\]

Khi \(A\succ0\), \(\lambda_{\min}>0\) cho một mức dương thống nhất theo mọi hướng. Mức nhỏ nhất của \(\mathbf x^TA\mathbf x\) trên mặt cầu \(\|\mathbf x\|_2=1\) chính là \(\lambda_{\min}\); mức lớn nhất là \(\lambda_{\max}\).

Đây là thông tin mạnh hơn việc thử một vài vectơ rồi quan sát giá trị dương.

### 5.2. Giá trị bằng 0 trong trường hợp nửa xác định dương

Nếu \(A\succeq0\), từ \(\sum_i\lambda_i y_i^2=0\) suy ra mọi thành phần theo trị riêng dương đều bằng 0. Vì vậy:

\[
\boxed{\mathbf x^TA\mathbf x=0\iff A\mathbf x=0
\qquad\text{khi }A\succeq0.}
\]

Không áp dụng kết luận này cho ma trận không xác định dấu. Với \(C=\operatorname{diag}(1,-1)\), vectơ \((1,1)^T\) cho dạng toàn phương bằng 0 nhưng \(C(1,1)^T=(1,-1)^T\ne0\).

## 6. Tiêu chuẩn Sylvester cho xác định dương

Với ma trận đối xứng \(A\), ký hiệu \(A_{1:k,1:k}\) là ma trận con gồm \(k\) hàng đầu và \(k\) cột đầu. Đặt:

\[
\Delta_k=\det(A_{1:k,1:k}).
\]

Đây là các **định thức con chính dẫn đầu**. Tiêu chuẩn Sylvester phát biểu:

\[
\boxed{A\succ0\iff\Delta_1>0,\Delta_2>0,\ldots,\Delta_n>0.}
\]

Giả thiết đối xứng là một phần của tiêu chuẩn. Ma trận không đối xứng \(\begin{pmatrix}1&4\\0&1\end{pmatrix}\) có hai định thức dẫn đầu dương nhưng dạng toàn phương vẫn nhận giá trị âm.

### 6.1. Trường hợp hai chiều

Cho:

\[
A=\begin{pmatrix}a&b\\b&c\end{pmatrix}.
\]

Khi đó:

\[
\boxed{A\succ0\iff a>0\text{ và }ac-b^2>0.}
\]

Có thể thấy trực tiếp bằng hoàn thành bình phương khi \(a>0\):

\[
ax^2+2bxy+cy^2
=a\left(x+\frac ba y\right)^2
+\left(c-\frac{b^2}{a}\right)y^2.
\]

Cả hai hệ số bình phương dương đúng khi \(a>0\) và \(ac-b^2>0\).

Với \(\begin{pmatrix}3&2\\2&2\end{pmatrix}\), ta có \(a=3>0\), \(\det A=6-4=2>0\), nên xác định dương mà không cần giải phương trình trị riêng.

### 6.2. Dấu đường chéo và định thức chưa đủ trong nhiều chiều

Nếu \(A\succ0\), mọi phần tử đường chéo đều dương vì \(a_{ii}=\mathbf e_i^TA\mathbf e_i>0\), và \(\det A>0\) vì là tích các trị riêng dương.

Nhưng các điều kiện đó chưa đủ nói chung. Xét:

\[
H=\begin{pmatrix}1&2&2\\2&1&2\\2&2&1\end{pmatrix}.
\]

Mọi phần tử đường chéo bằng 1 và \(\det H=5>0\). Tuy nhiên:

\[
(1,-1,0)H(1,-1,0)^T=-2.
\]

Trong khi đó \((1,1,1)H(1,1,1)^T=15>0\), nên ma trận không xác định dấu. Định thức dẫn đầu cấp 2 bằng \(1-4=-3\), làm tiêu chuẩn Sylvester thất bại.

### 6.3. Không đổi dấu > thành ≥ một cách máy móc

Đối với nửa xác định dương, chỉ yêu cầu các định thức con chính dẫn đầu không âm là chưa đủ. Ví dụ:

\[
A=\begin{pmatrix}0&0\\0&-1\end{pmatrix}
\]

có \(\Delta_1=0\), \(\Delta_2=0\), nhưng \(q_A(0,1)=-1\).

Tiêu chuẩn đúng cho ma trận đối xứng là: **mọi định thức con chính** đều không âm. Ma trận con chính được lấy bằng cùng một tập chỉ số hàng và cột, không chỉ các chỉ số dẫn đầu.

Trong trường hợp \(2\times2\), điều kiện nửa xác định dương là:

\[
\boxed{a\ge0,\qquad c\ge0,\qquad ac-b^2\ge0.}
\]

Với ma trận lớn, kiểm tra mọi định thức con chính có thể rất tốn kém; tiêu chuẩn này có ý nghĩa lý thuyết, còn thuật toán số cần chọn cách phù hợp hơn.

## 7. Phân rã Cholesky và biểu diễn thành tổng bình phương

Một ma trận thực đối xứng xác định dương có phân rã:

\[
\boxed{A=LL^T,}
\]

trong đó \(L\) tam giác dưới với các phần tử đường chéo dương. Với điều kiện đường chéo dương, phân rã này là duy nhất.

Khi đó:

\[
\mathbf x^TA\mathbf x
=\mathbf x^TLL^T\mathbf x
=\|L^T\mathbf x\|_2^2.
\]

Vì \(L\) khả nghịch, \(\mathbf x\ne0\) thì \(L^T\mathbf x\ne0\), nên giá trị luôn dương. Chiều ngược lại cũng là một tiêu chuẩn: nếu có phân rã như trên với \(L\) tam giác khả nghịch, ma trận là xác định dương.

### Ví dụ tính tay

Với:

\[
A=\begin{pmatrix}4&2\\2&3\end{pmatrix},
\]

đặt \(L=\begin{pmatrix}\ell_{11}&0\\\ell_{21}&\ell_{22}\end{pmatrix}\). So sánh \(LL^T=A\):

\[
\ell_{11}=2,\qquad\ell_{21}=1,\qquad\ell_{22}=\sqrt2.
\]

Vì vậy:

\[
L=\begin{pmatrix}2&0\\1&\sqrt2\end{pmatrix},
\qquad q_A(x,y)=(2x+y)^2+2y^2.
\]

Hai bình phương chỉ đồng thời bằng 0 khi \(x=y=0\).

### 7.1. Vì sao phân rã hữu ích trong giải hệ?

Để giải \(A\mathbf x=\mathbf b\), dùng:

\[
L\mathbf y=\mathbf b,
\qquad L^T\mathbf x=\mathbf y.
\]

Hai bước là giải hệ tam giác; không cần lập ma trận nghịch đảo. Với ma trận đặc cấp \(n\), phân rã có chi phí bậc \(O(n^3)\), còn mỗi lần giải sau khi đã có phân rã có chi phí \(O(n^2)\).

Nếu có nhiều vế phải dùng cùng \(A\), việc tái sử dụng phân rã rất có ích.

### 7.2. Trường hợp nửa xác định dương

Nếu \(A\succeq0\), vẫn có biểu diễn dạng \(A=M^TM\), nhưng \(M\) có thể không đủ hạng. Khi ấy \(q_A(\mathbf x)=\|M\mathbf x\|^2\) có thể bằng 0 với \(\mathbf x\ne0\).

Điều này không bảo đảm thuật toán Cholesky chuẩn với mọi chốt dương sẽ thực hiện được như trong trường hợp xác định dương. Chốt bằng 0, suy biến và dung sai số phải được xử lý phù hợp.

## 8. Ma trận Gram và bình phương tối thiểu

Cho \(M\in\mathbb R^{m\times n}\). Ma trận:

\[
G=M^TM
\]

luôn đối xứng và:

\[
\boxed{\mathbf x^TG\mathbf x=\|M\mathbf x\|_2^2\ge0.}
\]

Vì vậy \(M^TM\) luôn nửa xác định dương. Nó xác định dương đúng khi:

\[
M\mathbf x=0\implies\mathbf x=0,
\]

tức các cột của \(M\) độc lập tuyến tính, hay \(M\) có hạng cột đầy đủ.

### Ví dụ thiếu hạng

Nếu \(M=\begin{pmatrix}1&1\\2&2\end{pmatrix}\), hai cột trùng nhau. Vectơ \((1,-1)^T\) thuộc kernel, nên \(M^TM\) không xác định dương dù các phần tử của nó đều dương.

### 8.1. Liên hệ hàm bình phương sai số

Với:

\[
f(\mathbf x)=\frac12\|M\mathbf x-\mathbf y\|_2^2,
\]

ta có:

\[
\nabla f(\mathbf x)=M^T(M\mathbf x-\mathbf y),
\qquad\nabla^2 f=M^TM.
\]

Hessian luôn nửa xác định dương, nên hàm lồi. Khi \(M\) có hạng cột đầy đủ, Hessian xác định dương và nghiệm cực tiểu là duy nhất.

Nếu thêm số hạng:

\[
\frac\mu2\|\mathbf x\|_2^2,
\qquad\mu>0,
\]

Hessian trở thành \(M^TM+\mu I\). Với mọi \(\mathbf x\ne0\):

\[
\mathbf x^T(M^TM+\mu I)\mathbf x
=\|M\mathbf x\|^2+\mu\|\mathbf x\|^2>0.
\]

Như vậy phép cộng này tạo xác định dương ngay cả khi \(M\) thiếu hạng. Trong thuật toán số, việc nhận ra cấu trúc Gram không có nghĩa luôn nên lập \(M^TM\); cách giải trực tiếp bằng phân rã của \(M\) có thể phù hợp hơn về độ chính xác.

## 9. Hàm bậc hai và nghiệm cực tiểu duy nhất

Xét hàm:

\[
f(\mathbf x)=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x+c,
\qquad A=A^T.
\]

Ta có:

\[
\nabla f=A\mathbf x-\mathbf b,
\qquad\nabla^2f=A.
\]

Nếu \(A\succ0\), ma trận khả nghịch và điểm dừng duy nhất là nghiệm của:

\[
A\mathbf x_* =\mathbf b.
\]

Về mặt công thức \(\mathbf x_*=A^{-1}\mathbf b\), nhưng khi tính toán thường giải hệ trực tiếp bằng một phân rã phù hợp.

Đặt \(\mathbf h=\mathbf x-\mathbf x_*\). Khai triển và dùng \(A\mathbf x_* =\mathbf b\) cho:

\[
\boxed{f(\mathbf x)=f(\mathbf x_*)+
\frac12\mathbf h^TA\mathbf h.}
\]

Nếu \(\mathbf x\ne\mathbf x_*\), hạng thêm dương. Vì vậy \(\mathbf x_*\) là cực tiểu toàn cục duy nhất.

Hơn nữa:

\[
f(\mathbf x)-f(\mathbf x_*)
\ge\frac{\lambda_{\min}}2\|\mathbf x-\mathbf x_*\|_2^2.
\]

Cận này định lượng mức độ hàm tăng khi đi xa nghiệm tối ưu.

### 9.1. Khi A chỉ nửa xác định dương

Nếu \(A\succeq0\) và suy biến, cần xét cả \(\mathbf b\):

- Nếu \(\mathbf b\in\operatorname{range}(A)\), hệ \(A\mathbf x=\mathbf b\) có nghiệm. Mọi nghiệm là cực tiểu; cộng thêm một vectơ trong kernel vẫn là nghiệm, nên không duy nhất.
- Nếu \(\mathbf b\notin\operatorname{range}(A)\), hàm không bị chặn dưới.

Để hiểu trường hợp thứ hai, với ma trận đối xứng có \(\operatorname{range}(A)=\ker(A)^\perp\). Khi \(\mathbf b\) không thuộc range, tồn tại \(\mathbf v\in\ker(A)\) với \(\mathbf b^T\mathbf v\ne0\). Dọc \(\mathbf x=t\mathbf v\), phần toàn phương bằng 0 còn hạng tuyến tính là \(-t\mathbf b^T\mathbf v\), có thể đi tới \(-\infty\).

Ví dụ \(A=\operatorname{diag}(1,0)\): hàm \(\frac12x^2-2x\) có mọi điểm \((2,y)\) là cực tiểu. Nhưng hàm \(\frac12x^2-2x-y\) không bị chặn dưới khi \(y\to+\infty\).

Nếu \(A\) có một trị riêng âm, hàm bậc hai trên toàn \(\mathbb R^n\) cũng không bị chặn dưới: dọc hướng riêng âm, hạng bậc hai âm chi phối hạng tuyến tính khi độ lớn tham số tăng.

## 10. Đổi biến và tính xác định

Với phép đổi biến khả nghịch \(\mathbf x=P\mathbf y\):

\[
q_A(\mathbf x)=\mathbf y^T(P^TAP)\mathbf y.
\]

Ma trận mới là \(P^TAP\), được gọi là một phép biến đổi đồng dư. Vì \(P\) khả nghịch, \(\mathbf y\ne0\iff P\mathbf y\ne0\), nên tính xác định dương, nửa xác định và các khả năng dấu được bảo toàn.

Cần phân biệt đồng dư \(P^TAP\) với đồng dạng \(P^{-1}AP\). Đồng dạng giữ trị riêng; đồng dư khả nghịch giữ tính xác định nhưng không nói chung giữ giá trị từng trị riêng.

Ví dụ \(A=I_2\), \(P=\operatorname{diag}(2,1)\) cho \(P^TAP=\operatorname{diag}(4,1)\). Hai ma trận đều xác định dương nhưng có bộ trị riêng khác nhau.

Khi \(P=Q\) trực giao, \(Q^T=Q^{-1}\), nên phép đổi cơ sở trực giao đồng thời có cả hai tính chất. Đây là lý do phân rã phổ đặc biệt thuận tiện cho dạng toàn phương.

## 11. Tiêu chuẩn khối và phần bù Schur

Xét ma trận đối xứng được chia khối:

\[
A=\begin{pmatrix}B&C\\C^T&D\end{pmatrix},
\qquad B\succ0.
\]

Với \(\mathbf x=(\mathbf u,\mathbf v)^T\), hoàn thành bình phương theo khối:

\[
\begin{aligned}
\mathbf x^TA\mathbf x
={}&(\mathbf u+B^{-1}C\mathbf v)^T
B(\mathbf u+B^{-1}C\mathbf v)\\
&+\mathbf v^T(D-C^TB^{-1}C)\mathbf v.
\end{aligned}
\]

Ma trận:

\[
S=D-C^TB^{-1}C
\]

gọi là phần bù Schur của khối \(B\). Từ biểu thức trên:

\[
\boxed{A\succ0\iff S\succ0\qquad\text{khi }B\succ0.}
\]

Nếu \(S\) không dương trên một vectơ \(\mathbf v\ne0\), chọn \(\mathbf u=-B^{-1}C\mathbf v\) để triệt tiêu bình phương đầu; khi đó \(A\) cũng không xác định dương. Nếu cả \(B,S\) đều xác định dương, tổng chỉ bằng 0 khi cả \(\mathbf u,\mathbf v\) bằng 0.

Với ma trận \(2\times2\), chọn \(B=(a)\) thu được điều kiện \(a>0\), \(c-b^2/a>0\) đã gặp. Trong chương trình, ký hiệu \(B^{-1}C\) có thể được thực hiện bằng giải hệ \(BX=C\), tránh lập nghịch đảo tường minh.

## 12. Một số hệ quả dùng thường xuyên

### 12.1. Nghịch đảo và tổng

Nếu \(A\succ0\), các trị riêng của \(A^{-1}\) là \(1/\lambda_i>0\), nên \(A^{-1}\succ0\).

Nếu \(A\succ0\), \(B\succeq0\), thì:

\[
\mathbf x^T(A+B)\mathbf x
=\mathbf x^TA\mathbf x+\mathbf x^TB\mathbf x>0
\]

với \(\mathbf x\ne0\). Vì vậy \(A+B\succ0\). Nhân ma trận xác định dương với một số dương cũng giữ xác định dương.

Không suy ra tích của hai ma trận đối xứng xác định dương luôn đối xứng: thứ tự nhân có thể làm \(AB\ne BA\). Vì vậy cần kiểm tra cấu trúc trước khi áp dụng một tiêu chuẩn dành cho ma trận đối xứng.

### 12.2. Dịch trị riêng bằng bội của I

Với \(A\) đối xứng, các trị riêng của \(A+\mu I\) là \(\lambda_i+\mu\). Do đó:

\[
\boxed{A+\mu I\succ0\iff\mu>-\lambda_{\min}(A).}
\]

Nếu \(A\succeq0\), mọi \(\mu>0\) đều đủ. Nếu \(A\) có trị riêng âm, chọn một số dương bất kỳ chưa chắc đủ lớn.

### 12.3. Tích vô hướng và chuẩn có trọng số

Với \(A\succ0\), biểu thức:

\[
\langle\mathbf x,\mathbf y\rangle_A=\mathbf x^TA\mathbf y
\]

là một tích vô hướng thực. Chuẩn tương ứng là:

\[
\|\mathbf x\|_A=\sqrt{\mathbf x^TA\mathbf x}.
\]

Căn bậc hai là cần thiết: chính dạng toàn phương \(\mathbf x^TA\mathbf x\) tăng theo bình phương hệ số khi nhân vectơ, nên nó là bình phương chuẩn, không là chuẩn.

Nếu \(A\) chỉ nửa xác định dương, biểu thức căn có thể bằng 0 tại vectơ khác 0, nên không tạo một chuẩn trên toàn không gian.

## 13. Kiểm tra trong tính toán

Với dữ liệu chính xác quy mô nhỏ, có thể dùng hoàn thành bình phương, trị riêng hoặc tiêu chuẩn Sylvester. Với ma trận số lớn, nên chọn thuật toán theo cấu trúc bài toán.

Một quy trình thực hành có thể là:

1. Xác nhận ma trận vuông và kiểm tra giả thiết đối xứng theo dữ liệu hoặc dung sai thích hợp.
2. Nếu cần phân tích dạng toàn phương của dữ liệu không đối xứng, xác định rõ đang dùng phần đối xứng.
3. Khi kỳ vọng ma trận xác định dương, thử phân rã Cholesky bằng một thư viện số phù hợp.
4. Khi cần phân biệt nửa xác định, không xác định dấu hoặc gần suy biến, dùng thêm thông tin phổ hoặc một phân rã đối xứng phù hợp với dung sai đã chọn.
5. Với kết quả số, diễn giải trị riêng hoặc chốt rất gần 0 theo thang ma trận và độ chính xác dữ liệu.

```text
input: A, giả thiết về tính đối xứng, dung sai theo thang dữ liệu
kiểm tra A vuông
kiểm tra tính đối xứng
thử phân rã Cholesky theo hợp đồng của thư viện
nếu thành công và kiểm tra phần dư phù hợp:
    dùng phân rã để giải hệ hoặc tính dạng toàn phương
nếu thất bại:
    xác định thêm nguyên nhân bằng thông tin số thích hợp
```

Trong số học chính xác, một ma trận đối xứng xác định dương có Cholesky với chốt dương. Trong tính toán hữu hạn, thất bại hoặc một giá trị âm rất nhỏ cần được diễn giải cùng sai số và độ nhạy; không tự động sửa mọi trị âm thành 0 rồi tuyên bố kết quả chính xác.

Thử ngẫu nhiên một số vectơ và nhận toàn giá trị dương không là chứng minh cho mọi vectơ. Tương tự, tính một định thức dương không kiểm tra được đầy đủ dấu của mọi hướng.

## 14. Những lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Đặt hệ số hạng chéo trực tiếp ở cả hai vị trí đối xứng | Hệ số \(x_ix_j\) bằng \(2a_{ij}\). |
| Mọi phần tử dương thì ma trận xác định dương | Tính xác định được xét qua \(\mathbf x^TA\mathbf x\) trên mọi vectơ. |
| Mọi phần tử đường chéo dương là đủ | Các tương tác ngoài đường chéo có thể tạo hướng âm. |
| Định thức dương là đủ | Nhiều trị riêng âm có thể tạo tích dương. |
| Trị riêng dương bảo đảm dạng toàn phương dương cho mọi ma trận | Tiêu chuẩn này ở đây cần giả thiết thực đối xứng. |
| Nửa xác định dương có nghịch đảo | Có thể có trị riêng 0 và suy biến. |
| Chỉ đổi > thành ≥ trong tiêu chuẩn Sylvester | Với nửa xác định dương cần mọi định thức con chính, không chỉ dẫn đầu. |
| \(\mathbf x^TA\mathbf x=0\) luôn suy ra \(A\mathbf x=0\) | Kết luận đúng với nửa xác định dương, có thể sai với dạng không xác định dấu. |
| Hàm bậc hai có Hessian nửa xác định dương luôn có nghiệm tối ưu | Với Hessian suy biến, hạng tuyến tính có thể làm hàm không bị chặn dưới. |
| \(P^TAP\) giữ nguyên mọi trị riêng | Đồng dư giữ tính xác định; trị riêng chỉ được bảo toàn trong các điều kiện phù hợp như đổi cơ sở trực giao. |
| \(\mathbf x^TA\mathbf x\) là một chuẩn | Nó là bình phương chuẩn khi \(A\succ0\); chuẩn cần lấy căn. |

## 15. Bài tập tự kiểm tra

### Bài 1: Dựng ma trận

Viết ma trận đối xứng của dạng \(q(x,y)=2x^2-6xy+5y^2\), rồi phân loại dấu.

**Đối chiếu:** \(A=\begin{pmatrix}2&-3\\-3&5\end{pmatrix}\). Có \(\Delta_1=2>0\), \(\Delta_2=10-9=1>0\), nên xác định dương.

### Bài 2: Tham số ngoài đường chéo

Với \(A_t=\begin{pmatrix}2&t\\t&2\end{pmatrix}\), tìm các giá trị \(t\) để ma trận xác định dương hoặc nửa xác định dương.

**Đối chiếu:** Các trị riêng là \(2+t,2-t\). Xác định dương khi \(|t|<2\); nửa xác định dương khi \(|t|\le2\). Tại \(t=\pm2\), có một trị riêng 0; khi \(|t|>2\), ma trận không xác định dấu.

### Bài 3: Có hướng bằng 0

Cho \(A=\begin{pmatrix}1&1\\1&1\end{pmatrix}\). Tìm mọi vectơ cho \(\mathbf x^TA\mathbf x=0\).

**Đối chiếu:** Dạng toàn phương là \((x+y)^2\), nên tập cần tìm là \(\operatorname{span}\{(1,-1)^T\}\), cũng là kernel của \(A\).

### Bài 4: Cholesky

Với \(L=\begin{pmatrix}1&0\\2&3\end{pmatrix}\), tính \(A=LL^T\) và viết dạng toàn phương thành tổng bình phương.

**Đối chiếu:** \(A=\begin{pmatrix}1&2\\2&13\end{pmatrix}\), và \(q_A(x,y)=(x+2y)^2+9y^2\). Ma trận xác định dương vì \(L\) khả nghịch.

### Bài 5: Ma trận Gram

Vì sao \(M^TM\) không thể xác định dương nếu \(M\) có hai cột bằng nhau?

**Đối chiếu:** Lấy vectơ có hệ số 1 và \(-1\) ở hai vị trí tương ứng, còn lại bằng 0. Vectơ khác 0 đó thuộc kernel của \(M\), nên dạng toàn phương của \(M^TM\) bằng 0.

### Bài 6: Cực tiểu của hàm bậc hai

Cho \(f(x,y)=x^2+xy+y^2-3x\). Hàm có cực tiểu toàn cục duy nhất không, và ở đâu?

**Đối chiếu:** Viết \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\), \(\mathbf b=(3,0)^T\) trong quy ước \(f=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x\). Ma trận xác định dương; giải \(2x+y=3\), \(x+2y=0\) được \((x,y)=(2,-1)\), là cực tiểu duy nhất.

### Bài 7: Dịch ma trận

Một ma trận đối xứng có trị riêng nhỏ nhất bằng \(-3\). Điều kiện nào trên \(\mu\) bảo đảm \(A+\mu I\succ0\)?

**Đối chiếu:** Cần và đủ \(\mu>3\). Với \(\mu=3\), ma trận mới chỉ nửa xác định dương và có trị riêng 0.

### Bài 8: Kiểm tra giả thiết

Ma trận \(A=\begin{pmatrix}1&4\\0&1\end{pmatrix}\) có hai trị riêng dương. Có thể dùng kết quả đó để kết luận \(\mathbf x^TA\mathbf x>0\) với mọi \(\mathbf x\ne0\) không?

**Đối chiếu:** Không, vì \(A\) không đối xứng và tại \(\mathbf x=(1,-1)^T\) giá trị bằng \(-2\). Muốn phân tích dạng toàn phương, xét phần đối xứng \((A+A^T)/2\).

## 16. Những điều cần nắm vững

Dạng toàn phương \(\mathbf x^TA\mathbf x\) cho phép phân tích dấu và độ cong của một biểu thức bậc hai. Nó chỉ phụ thuộc phần đối xứng của ma trận; với biểu diễn đối xứng, mỗi hệ số ngoài đường chéo đóng góp hai lần vào hạng chéo.

Với ma trận thực đối xứng, xác định dương tương đương mọi trị riêng dương, mọi định thức con chính dẫn đầu dương, và tồn tại Cholesky với đường chéo dương. Nửa xác định dương cho phép hướng bằng 0, nên cần phân biệt rõ với trường hợp xác định dương và không áp dụng máy móc cùng một phép thử.

Các tiêu chuẩn này giúp nhận diện một chuẩn có trọng số, một hệ tuyến tính có cấu trúc thuận lợi và một hàm bậc hai có cực tiểu duy nhất. Khi chuyển sang tính toán số, vẫn cần giữ rõ giả thiết đối xứng, mức sai số và sự khác nhau giữa dương chính xác với gần suy biến.