# Ma trận xác định dương và dạng toàn phương

## 1. Đo độ cong và năng lượng bằng dạng toàn phương

Trong nhiều mô hình toán học, một biểu thức bậc hai mô tả năng lượng, chi phí, độ sai lệch hoặc độ cong của một hàm. Ví dụ, bình phương độ dài của vectơ \(\mathbf x\) là \(\mathbf x^T\mathbf x\), còn một hàm chi phí bậc hai thường có dạng \(\mathbf x^TA\mathbf x\). Tính chất của ma trận \(A\) quyết định biểu thức này luôn dương, luôn không âm hay có thể nhận cả giá trị dương lẫn âm.

Ma trận **xác định dương** là trường hợp đặc biệt quan trọng: dạng toàn phương tương ứng luôn dương với mọi vectơ khác không. Khái niệm này liên hệ trực tiếp với trị riêng, phân rã ma trận, hình học ellipsoid và tính lồi nghiêm ngặt trong tối ưu hóa.

Bài học trình bày cách định nghĩa và nhận biết ma trận xác định dương, phân biệt nó với ma trận bán xác định dương và xác định âm, đồng thời giải thích các tiêu chuẩn thường dùng để kiểm tra.

## 2. Dạng toàn phương

### 2.1. Định nghĩa

Cho ma trận thực vuông \(A\in\mathbb R^{n\times n}\) và vectơ \(\mathbf x\in\mathbb R^n\). Biểu thức

\[
\boxed{q(\mathbf x)=\mathbf x^TA\mathbf x}
\]

được gọi là **dạng toàn phương** (*quadratic form*) do \(A\) xác định.

Vì \(\mathbf x^TA\mathbf x\) là tích của một hàng, một ma trận và một cột, kết quả là một số thực. Nếu viết \(A=(a_{ij})\), ta có

\[
q(\mathbf x)=\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}x_ix_j.
\]

Mỗi số hạng có bậc hai theo các tọa độ của \(\mathbf x\). Các số hạng \(x_i^2\) là số hạng bình phương, còn \(x_ix_j\) với \(i\ne j\) là số hạng chéo.

### 2.2. Ví dụ trong hai chiều

Cho

\[
A=\begin{bmatrix}2&1\\1&3\end{bmatrix},
\qquad
\mathbf x=\begin{bmatrix}x\\y\end{bmatrix}.
\]

Khi đó:

\[
\begin{aligned}
q(x,y)
&=\begin{bmatrix}x&y\end{bmatrix}
\begin{bmatrix}2&1\\1&3\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}\\
&=2x^2+2xy+3y^2.
\end{aligned}
\]

Hệ số của \(xy\) là \(2\), vì hai phần tử ngoài đường chéo \(a_{12}\) và \(a_{21}\) cùng đóng góp vào số hạng này.

### 2.3. Chỉ phần đối xứng ảnh hưởng đến dạng toàn phương

Ma trận dùng để biểu diễn một dạng toàn phương không nhất thiết phải đối xứng. Tuy nhiên, mọi ma trận thực \(A\) có thể được thay bằng phần đối xứng

\[
S=\frac{A+A^T}{2}
\]

mà không làm thay đổi giá trị dạng toàn phương:

\[
\boxed{\mathbf x^TA\mathbf x=\mathbf x^TS\mathbf x.}
\]

Để thấy điều này, viết \(A=S+K\), với \(K=(A-A^T)/2\) là ma trận phản đối xứng, tức \(K^T=-K\). Vì \(\mathbf x^TK\mathbf x\) là một số vô hướng:

\[
\mathbf x^TK\mathbf x
=(\mathbf x^TK\mathbf x)^T
=\mathbf x^TK^T\mathbf x
=-\mathbf x^TK\mathbf x.
\]

Suy ra \(\mathbf x^TK\mathbf x=0\). Do đó \(\mathbf x^TA\mathbf x=\mathbf x^TS\mathbf x\).

Vì vậy, khi phân loại một dạng toàn phương thực, ta có thể xét ma trận đối xứng \(S\). Trong phần còn lại, khi nói ma trận xác định dương hoặc bán xác định dương, ta mặc định ma trận thực đối xứng, trừ khi nói rõ đang xét dạng toàn phương của một ma trận bất kỳ.

## 3. Phân loại dạng toàn phương

Với ma trận thực đối xứng \(A\), xét dấu của \(q(\mathbf x)=\mathbf x^TA\mathbf x\) trên các vectơ khác không.

### 3.1. Xác định dương

\(A\) được gọi là **xác định dương** (*positive definite*, viết tắt PD) nếu

\[
\boxed{\mathbf x^TA\mathbf x>0
\quad\text{với mọi }\mathbf x\ne\mathbf 0.}
\]

Ký hiệu thường dùng là \(A\succ0\). Dạng toàn phương luôn dương ngoài gốc tọa độ.

### 3.2. Bán xác định dương

\(A\) được gọi là **bán xác định dương** (*positive semidefinite*, PSD) nếu

\[
\boxed{\mathbf x^TA\mathbf x\ge0
\quad\text{với mọi }\mathbf x.}
\]

Ký hiệu là \(A\succeq0\). Dạng toàn phương có thể bằng 0 tại những vectơ khác không.

### 3.3. Xác định âm và bán xác định âm

\(A\) **xác định âm** (*negative definite*, ND) nếu

\[
\mathbf x^TA\mathbf x<0
\quad\text{với mọi }\mathbf x\ne\mathbf 0.
\]

\(A\) **bán xác định âm** (*negative semidefinite*, NSD) nếu

\[
\mathbf x^TA\mathbf x\le0
\quad\text{với mọi }\mathbf x.
\]

### 3.4. Không xác định

\(A\) là **không xác định** (*indefinite*) nếu tồn tại hai vectơ khác không \(\mathbf u,\mathbf v\) sao cho

\[
\mathbf u^TA\mathbf u>0,\qquad
\mathbf v^TA\mathbf v<0.
\]

Khi đó dạng toàn phương nhận cả giá trị dương lẫn âm.

### 3.5. Bảng phân biệt

| Loại ma trận | Điều kiện với dạng toàn phương |
|---|---|
| Xác định dương (PD) | \(q(\mathbf x)>0\) với mọi \(\mathbf x\ne0\) |
| Bán xác định dương (PSD) | \(q(\mathbf x)\ge0\) với mọi \(\mathbf x\) |
| Xác định âm (ND) | \(q(\mathbf x)<0\) với mọi \(\mathbf x\ne0\) |
| Bán xác định âm (NSD) | \(q(\mathbf x)\le0\) với mọi \(\mathbf x\) |
| Không xác định | \(q\) nhận cả giá trị dương và âm |

Mọi ma trận PD đều PSD, nhưng chiều ngược lại không đúng. Tương tự, ND là NSD nhưng NSD không nhất thiết ND.

## 4. Ví dụ nhận biết qua dạng toàn phương

### 4.1. Xác định dương

Xét

\[
A=\begin{bmatrix}2&0\\0&3\end{bmatrix}.
\]

Ta có

\[
q(x,y)=2x^2+3y^2.
\]

Với mọi \((x,y)\ne(0,0)\), ít nhất một trong hai bình phương dương, nên \(q(x,y)>0\). Do đó \(A\) xác định dương.

### 4.2. Bán xác định dương nhưng không xác định dương

Xét

\[
B=\begin{bmatrix}1&1\\1&1\end{bmatrix}.
\]

Dạng toàn phương là

\[
q(x,y)=x^2+2xy+y^2=(x+y)^2\ge0.
\]

Tuy nhiên, với \((x,y)=(1,-1)\ne(0,0)\), ta có \(q(1,-1)=0\). Vì vậy \(B\) bán xác định dương nhưng không xác định dương.

### 4.3. Xác định âm

Với \(C=-I_2\):

\[
q(x,y)=-x^2-y^2<0
\]

cho mọi \((x,y)\ne(0,0)\). Do đó \(C\) xác định âm.

### 4.4. Không xác định

Xét

\[
D=\begin{bmatrix}1&0\\0&-1\end{bmatrix}.
\]

Ta có

\[
q(x,y)=x^2-y^2.
\]

Tại \((1,0)\), giá trị bằng 1; tại \((0,1)\), giá trị bằng \(-1\). Dạng toàn phương nhận cả dấu dương và âm, nên \(D\) không xác định.

## 5. Tiêu chuẩn trị riêng

### 5.1. Định lý phổ cho ma trận đối xứng

Mọi ma trận thực đối xứng \(A\in\mathbb R^{n\times n}\) đều có thể được phân rã trực giao:

\[
\boxed{A=Q\Lambda Q^T,}
\]

trong đó \(Q\) là ma trận trực giao (\(Q^TQ=I\)) và \(\Lambda\) là ma trận đường chéo chứa các trị riêng thực của \(A\):

\[
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Đặt \(\mathbf y=Q^T\mathbf x\). Vì \(Q\) khả nghịch và trực giao, \(\mathbf x\ne0\) khi và chỉ khi \(\mathbf y\ne0\). Khi đó:

\[
\begin{aligned}
\mathbf x^TA\mathbf x
&=\mathbf x^TQ\Lambda Q^T\mathbf x\\
&=\mathbf y^T\Lambda\mathbf y\\
&=\sum_{i=1}^{n}\lambda_i y_i^2.
\end{aligned}
\]

Biểu thức được tách thành tổng các bình phương có trọng số là các trị riêng.

### 5.2. Tiêu chuẩn trị riêng

Với ma trận thực đối xứng \(A\):

- \(A\) xác định dương khi và chỉ khi mọi trị riêng đều dương: \(\lambda_i>0\).
- \(A\) bán xác định dương khi và chỉ khi mọi trị riêng đều không âm: \(\lambda_i\ge0\).
- \(A\) xác định âm khi và chỉ khi mọi trị riêng đều âm: \(\lambda_i<0\).
- \(A\) bán xác định âm khi và chỉ khi mọi trị riêng đều không dương: \(\lambda_i\le0\).
- \(A\) không xác định khi có ít nhất một trị riêng dương và một trị riêng âm.

Điều kiện này là hệ quả trực tiếp của dạng đường chéo \(\sum_i\lambda_i y_i^2\). Nó cũng cho thấy trị riêng bằng 0 là nguyên nhân khiến một ma trận PSD không còn PD.

### 5.3. Ví dụ dùng trị riêng

Cho

\[
A=\begin{bmatrix}4&0\\0&2\end{bmatrix}.
\]

Các trị riêng là 4 và 2, đều dương. Do đó \(A\) xác định dương.

Với

\[
B=\begin{bmatrix}1&2\\2&1\end{bmatrix},
\]

đa thức đặc trưng là

\[
\det(B-\lambda I)
=(1-\lambda)^2-4
=\lambda^2-2\lambda-3.
\]

Hai nghiệm là \(\lambda_1=3\), \(\lambda_2=-1\). Một trị riêng dương và một trị riêng âm, nên \(B\) không xác định.

## 6. Tiêu chuẩn Sylvester bằng định thức con chính đầu

### 6.1. Các định thức con chính đầu

Với ma trận vuông \(A\in\mathbb R^{n\times n}\), định thức con chính đầu cấp \(k\) là định thức của ma trận con ở góc trên bên trái, lấy \(k\) hàng và \(k\) cột đầu tiên. Ký hiệu:

\[
\Delta_k=\det(A_{1:k,1:k}).
\]

Đặt \(\Delta_0=1\) theo quy ước.

### 6.2. Định lý Sylvester

**Tiêu chuẩn Sylvester.** Một ma trận thực đối xứng \(A\) xác định dương khi và chỉ khi tất cả các định thức con chính đầu đều dương:

\[
\boxed{\Delta_1>0,\ \Delta_2>0,\ \ldots,\ \Delta_n>0.}
\]

Đây là tiêu chuẩn đặc biệt hữu ích khi ma trận có kích thước nhỏ hoặc khi các định thức có thể tính chính xác bằng đại số.

Với ma trận \(2\times2\):

\[
A=\begin{bmatrix}a&b\\b&c\end{bmatrix},
\]

điều kiện PD tương đương:

\[
\boxed{a>0,\qquad ac-b^2>0.}
\]

Với ma trận \(3\times3\), cần kiểm tra:

\[
a_{11}>0,\qquad
\det\begin{bmatrix}a_{11}&a_{12}\\a_{21}&a_{22}\end{bmatrix}>0,
\qquad \det(A)>0.
\]

Điều kiện đối xứng là thiết yếu. Không được áp dụng tiêu chuẩn Sylvester cho ma trận không đối xứng như thể nó là một ma trận PD đối xứng.

### 6.3. Ví dụ

Xét

\[
A=\begin{bmatrix}4&2\\2&3\end{bmatrix}.
\]

Ta có:

\[
\Delta_1=4>0,\qquad
\Delta_2=\det(A)=4\cdot3-2\cdot2=8>0.
\]

Vì \(A\) đối xứng và các định thức con chính đầu đều dương, \(A\) xác định dương.

Ngược lại, với

\[
B=\begin{bmatrix}1&2\\2&1\end{bmatrix},
\]

ta có \(\Delta_1=1>0\) nhưng \(\Delta_2=1-4=-3<0\). Vì vậy \(B\) không xác định dương.

### 6.4. Không nhầm định thức con chính đầu với mọi định thức con chính

Đối với ma trận đối xứng, tiêu chuẩn PD của Sylvester chỉ yêu cầu các định thức con chính đầu theo thứ tự đã cho đều dương. Với PSD, điều kiện tương ứng là **mọi định thức con chính** đều không âm, không chỉ các định thức con chính đầu.

Ví dụ ma trận

\[
C=\begin{bmatrix}0&0\\0&1\end{bmatrix}
\]

là PSD nhưng không PD. Định thức con chính đầu cấp 1 bằng 0, vì vậy tiêu chuẩn PD không được thỏa mãn. Khi kiểm tra PSD tổng quát, cần xét điều kiện phù hợp thay vì chỉ kiểm tra các định thức con chính đầu không âm.

## 7. Phân rã Cholesky

### 7.1. Định lý Cholesky

Một ma trận thực đối xứng xác định dương có phân rã Cholesky:

\[
\boxed{A=LL^T,}
\]

trong đó \(L\) là ma trận tam giác dưới có các phần tử trên đường chéo dương. Phân rã này là duy nhất nếu yêu cầu các phần tử đường chéo của \(L\) dương.

Ngược lại, nếu \(A=LL^T\) với \(L\) khả nghịch thì \(A\) xác định dương, bởi:

\[
\mathbf x^TA\mathbf x
=\mathbf x^TLL^T\mathbf x
=\|L^T\mathbf x\|_2^2>0
\]

với mọi \(\mathbf x\ne0\).

### 7.2. Ví dụ phân rã

Với

\[
A=\begin{bmatrix}4&2\\2&3\end{bmatrix},
\]

ta có thể chọn

\[
L=\begin{bmatrix}2&0\\1&\sqrt2\end{bmatrix}.
\]

Thật vậy:

\[
LL^T
=\begin{bmatrix}2&0\\1&\sqrt2\end{bmatrix}
\begin{bmatrix}2&1\\0&\sqrt2\end{bmatrix}
=\begin{bmatrix}4&2\\2&3\end{bmatrix}.
\]

Do đó \(A\) xác định dương.

### 7.3. Vì sao Cholesky hữu ích?

Trong tính toán số, phân rã Cholesky thường hiệu quả hơn phân rã trị riêng tổng quát khi mục tiêu là giải hệ \(A\mathbf x=\mathbf b\) với \(A\) đối xứng xác định dương. Ta giải lần lượt:

\[
L\mathbf y=\mathbf b,\qquad L^T\mathbf x=\mathbf y.
\]

Hai hệ tam giác có thể giải bằng thế tiến và thế lùi. Cách làm này tránh phải tính nghịch đảo ma trận một cách tường minh.

Nếu thuật toán Cholesky chuẩn thất bại do phần tử dưới căn âm hoặc bằng 0 ở vị trí cần pivot dương, ma trận có thể không xác định dương hoặc dữ liệu số bị ảnh hưởng bởi sai số làm tròn. Trong tính toán thực tế cần xét dung sai và độ ổn định số.

## 8. Đưa dạng toàn phương về dạng đường chéo

### 8.1. Phép đổi tọa độ trực giao

Với ma trận đối xứng \(A=Q\Lambda Q^T\), đặt \(\mathbf x=Q\mathbf y\). Khi đó:

\[
\boxed{
q(\mathbf x)=\mathbf x^TA\mathbf x
=\mathbf y^T\Lambda\mathbf y
=\sum_{i=1}^{n}\lambda_i y_i^2.
}
\]

Các số hạng chéo biến mất trong hệ tọa độ theo các vectơ riêng. Dấu của từng trị riêng cho biết dạng toàn phương cong lên, cong xuống hay phẳng theo hướng tương ứng.

### 8.2. Ví dụ hoàn thành bình phương

Xét

\[
q(x,y)=4x^2+4xy+3y^2.
\]

Ta có thể biến đổi:

\[
\begin{aligned}
q(x,y)
&=(2x+y)^2+2y^2.
\end{aligned}
\]

Hai số hạng là bình phương với hệ số dương, và chúng chỉ đồng thời bằng 0 khi \(x=y=0\). Vì vậy dạng toàn phương xác định dương.

Đây là một cách kiểm tra trực tiếp trong một số bài toán hai biến. Với nhiều biến, việc hoàn thành bình phương liên tiếp liên hệ với phép khử đối xứng và phân rã Cholesky.

## 9. Hình học của ma trận xác định dương

Nếu \(A\) xác định dương, tập mức

\[
\mathcal E=\{\mathbf x\in\mathbb R^n:
\mathbf x^TA\mathbf x\le1\}
\]

là một ellipsoid đóng, bị chặn và có tâm tại gốc tọa độ.

Theo phân rã \(A=Q\Lambda Q^T\), với các trị riêng \(\lambda_i>0\), trong hệ tọa độ riêng, điều kiện trở thành

\[
\lambda_1y_1^2+\cdots+\lambda_ny_n^2\le1.
\]

Độ dài bán trục theo hướng riêng thứ \(i\) là \(1/\sqrt{\lambda_i}\). Trị riêng càng lớn thì ellipsoid càng hẹp theo hướng vectơ riêng tương ứng; trị riêng càng nhỏ thì ellipsoid càng rộng theo hướng đó.

Nếu \(A\) chỉ PSD và có trị riêng bằng 0, tập mức \(\mathbf x^TA\mathbf x\le1\) có thể kéo dài vô hạn theo những hướng thuộc hạt nhân, nên không còn là ellipsoid bị chặn.

## 10. Liên hệ với hàm lồi và tối ưu hóa

### 10.1. Hessian của hàm bậc hai

Xét hàm:

\[
f(\mathbf x)=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x+c,
\]

trong đó \(A\) đối xứng. Gradient và ma trận Hessian là:

\[
\nabla f(\mathbf x)=A\mathbf x-\mathbf b,
\qquad
\nabla^2f(\mathbf x)=A.
\]

Nếu \(A\) xác định dương thì Hessian xác định dương tại mọi điểm, và \(f\) là hàm lồi nghiêm ngặt. Nếu \(A\) PSD, hàm lồi nhưng có thể không lồi nghiêm ngặt.

### 10.2. Điểm cực tiểu duy nhất

Khi \(A\) xác định dương, \(A\) khả nghịch. Điều kiện gradient bằng 0 cho:

\[
A\mathbf x-\mathbf b=\mathbf0
\quad\Longrightarrow\quad
\boxed{\mathbf x^*=A^{-1}\mathbf b.}
\]

Vì hàm lồi nghiêm ngặt, \(\mathbf x^*\) là điểm cực tiểu toàn cục duy nhất.

Nếu \(A\) chỉ PSD, hàm vẫn lồi nhưng có thể có nhiều điểm cực tiểu hoặc không có điểm cực tiểu nếu hàm giảm vô hạn theo một hướng. Vì vậy PSD bảo đảm tính lồi, còn PD bảo đảm tính lồi nghiêm ngặt cho hàm bậc hai có Hessian cố định.

### 10.3. Ví dụ tối ưu

Xét

\[
f(x,y)=2x^2+2xy+2y^2-2x-4y.
\]

Phần bậc hai có ma trận Hessian:

\[
A=\begin{bmatrix}4&2\\2&4\end{bmatrix}.
\]

Ma trận này có các trị riêng 6 và 2, đều dương, nên hàm lồi nghiêm ngặt. Gradient bằng 0 cho hệ:

\[
\begin{cases}
4x+2y=2,\\
2x+4y=4.
\end{cases}
\]

Giải hệ được \(x=0,\ y=1\). Đây là điểm cực tiểu toàn cục duy nhất.

## 11. Các tính chất quan trọng

Với ma trận thực đối xứng \(A\):

1. Nếu \(A\) PD thì \(A\) khả nghịch và \(\det(A)>0\). Chiều ngược lại không đúng: định thức dương riêng lẻ chưa đủ kết luận PD.
2. Nếu \(A\) PD thì mọi trị riêng đều dương; trị riêng nhỏ nhất \(\lambda_{\min}>0\).
3. Nếu \(A\) PD và \(P\) khả nghịch, thì \(P^TAP\) cũng PD. Đây là phép biến đổi đồng dư khả nghịch.
4. Nếu \(A\) PD, mọi ma trận con chính của \(A\) cũng PD và có định thức dương.
5. Tổng của hai ma trận PD cùng kích thước là PD.
6. Nếu \(A\) PD và \(c>0\), thì \(cA\) PD.
7. Nếu \(A\) PD thì tồn tại \(m>0\) sao cho \(\mathbf x^TA\mathbf x\ge m\|\mathbf x\|_2^2\) với mọi \(\mathbf x\). Có thể chọn \(m=\lambda_{\min}(A)\).

Các tính chất này hữu ích khi chứng minh một ma trận mới xác định dương mà không cần tính lại toàn bộ trị riêng hoặc định thức.

## 12. Kiểm tra xác định dương trong tính toán

Tùy kích thước ma trận và yêu cầu độ chính xác, có thể chọn cách kiểm tra khác nhau:

| Phương pháp | Ý tưởng | Khi phù hợp |
|---|---|---|
| Dạng toàn phương | Kiểm tra trực tiếp \(\mathbf x^TA\mathbf x>0\) cho mọi \(\mathbf x\ne0\) | Chứng minh lý thuyết hoặc ma trận nhỏ có dạng dễ phân tích |
| Trị riêng | Tính các trị riêng và kiểm tra trị nhỏ nhất dương | Phân tích phổ, cần biết hướng và mức độ xác định |
| Sylvester | Kiểm tra tất cả định thức con chính đầu dương | Ma trận nhỏ, biểu thức chính xác |
| Cholesky | Tìm \(L\) sao cho \(A=LL^T\) với đường chéo \(L\) dương | Giải hệ và kiểm tra số trong thực hành |

Mã giả kiểm tra bằng Cholesky:

~~~text
isPositiveDefinite(A):
    if A is not symmetric:
        return false

    try:
        L = cholesky(A)   # A = L * transpose(L)
        return every diagonal entry of L is positive
    catch factorization_failure:
        return false
~~~

Trong số học dấu phẩy động, ma trận đo được có thể chỉ gần đối xứng do sai số tính toán. Cần xác định dung sai đối xứng và dung sai dương phù hợp với quy mô dữ liệu; không nên dùng so sánh số thực tuyệt đối một cách máy móc.

Nếu bài toán yêu cầu kiểm tra PSD, Cholesky chuẩn với đường chéo dương không phải tiêu chuẩn đầy đủ vì ma trận PSD có thể suy biến. Khi đó có thể kiểm tra trị riêng nhỏ nhất với dung sai hoặc dùng một thuật toán phân rã phù hợp với ma trận bán xác định dương.

## 13. Ứng dụng trong khoa học máy tính

### 13.1. Hàm mất mát và tối ưu hóa

Nhiều hàm mất mát bậc hai có dạng \(\mathbf x^TA\mathbf x\). Nếu \(A\) PD, hàm có độ cong dương theo mọi hướng và không có hướng phẳng. Điều này giúp bảo đảm nghiệm tối ưu duy nhất trong các bài toán bậc hai không ràng buộc phù hợp.

### 13.2. Ma trận hiệp phương sai

Ma trận hiệp phương sai luôn PSD trong mô hình có phương sai hữu hạn, vì với mọi vectơ \(\mathbf a\):

\[
\mathbf a^T\Sigma\mathbf a
=\operatorname{Var}(\mathbf a^T\mathbf X)\ge0.
\]

Ma trận hiệp phương sai chỉ PD khi không có tổ hợp tuyến tính khác không của các thành phần có phương sai bằng 0. Nếu một đặc trưng là tổ hợp tuyến tính chính xác của các đặc trưng khác, ma trận có thể suy biến và chỉ PSD.

### 13.3. Khoảng cách có trọng số

Với \(A\) PD, biểu thức

\[
d_A(\mathbf x,\mathbf y)
=\sqrt{(\mathbf x-\mathbf y)^TA(\mathbf x-\mathbf y)}
\]

là một chuẩn có trọng số, tạo ra khoảng cách Mahalanobis khi \(A\) được chọn phù hợp, chẳng hạn là nghịch đảo của ma trận hiệp phương sai khả nghịch. Ma trận \(A\) điều chỉnh mức độ quan trọng của các hướng trong không gian.

### 13.4. Độ ổn định và điều kiện số

Trị riêng nhỏ nhất của ma trận PD cho biết độ cong nhỏ nhất của dạng toàn phương. Nếu trị riêng nhỏ nhất rất gần 0 so với trị riêng lớn nhất, ma trận vẫn PD về mặt toán học nhưng có thể kém điều kiện về số. Khi giải hệ hoặc tối ưu hóa, sai số nhỏ trong dữ liệu có thể gây thay đổi đáng kể trong nghiệm.

## 14. Quy trình giải bài toán ma trận xác định dương

Khi gặp một bài toán, hãy làm theo trình tự:

1. Kiểm tra ma trận có vuông và đối xứng hay không. Nếu ma trận không đối xứng nhưng đề bài xét dạng toàn phương, thay bằng phần đối xứng \((A+A^T)/2\).
2. Xác định yêu cầu là PD, PSD, ND, NSD hay không xác định.
3. Với ma trận nhỏ, thử viết dạng toàn phương và hoàn thành bình phương.
4. Nếu biết trị riêng, xét dấu của tất cả trị riêng.
5. Nếu cần kiểm tra PD bằng định thức, áp dụng tiêu chuẩn Sylvester cho ma trận đối xứng.
6. Nếu cần tính toán số hoặc giải hệ, xem xét phân rã Cholesky.
7. Khi phân tích hàm bậc hai, dùng dấu của Hessian để kết luận về tính lồi và tính duy nhất của nghiệm cực tiểu.
8. Kiểm tra kết luận với một số vectơ thử chỉ để phát hiện lỗi tính toán; thử hữu hạn vectơ không đủ chứng minh tính xác định dương.

## 15. Bài tập tự kiểm tra

**Bài 1.** Xét

\[
A=\begin{bmatrix}3&0\\0&5\end{bmatrix}.
\]

Ma trận \(A\) thuộc loại nào?

Ta có \(q(x,y)=3x^2+5y^2>0\) với mọi \((x,y)\ne(0,0)\). Do đó \(A\) xác định dương.

**Bài 2.** Xét

\[
B=\begin{bmatrix}1&1\\1&1\end{bmatrix}.
\]

Phân loại \(B\).

\[
q(x,y)=(x+y)^2\ge0.
\]

Với \((1,-1)\ne(0,0)\), \(q=0\). Vì vậy \(B\) bán xác định dương nhưng không xác định dương.

**Bài 3.** Dùng tiêu chuẩn Sylvester để kiểm tra

\[
C=\begin{bmatrix}4&1\\1&2\end{bmatrix}.
\]

Ta có \(\Delta_1=4>0\) và

\[
\Delta_2=\det(C)=4\cdot2-1=7>0.
\]

Ma trận đối xứng và cả hai định thức con chính đầu đều dương, nên \(C\) xác định dương.

**Bài 4.** Ma trận

\[
D=\begin{bmatrix}1&2\\2&1\end{bmatrix}
\]

có xác định dương không?

Đa thức đặc trưng là \(\lambda^2-2\lambda-3\), có trị riêng 3 và \(-1\). Vì có một trị riêng âm, \(D\) không xác định dương; thực tế nó không xác định.

**Bài 5.** Cho \(A\) đối xứng xác định dương. Chứng minh \(A^{-1}\) cũng xác định dương.

Vì \(A\) PD nên \(A\) khả nghịch và có phân rã \(A=Q\Lambda Q^T\), với mọi phần tử đường chéo \(\lambda_i>0\). Khi đó

\[
A^{-1}=Q\Lambda^{-1}Q^T,
\]

trong đó các trị riêng của \(A^{-1}\) là \(1/\lambda_i>0\). Do đó \(A^{-1}\) xác định dương.

**Bài 6.** Vì sao ma trận hiệp phương sai luôn bán xác định dương?

Với mọi vectơ hằng \(\mathbf a\), ta có

\[
\mathbf a^T\Sigma\mathbf a
=\operatorname{Var}(\mathbf a^T\mathbf X)\ge0.
\]

Vì phương sai không âm với mọi tổ hợp tuyến tính, \(\Sigma\) là PSD. Nó không nhất thiết PD vì có thể tồn tại tổ hợp tuyến tính có phương sai bằng 0.

**Bài 7.** Hàm \(f(\mathbf x)=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x+c\) có \(A\) đối xứng PSD. Có thể kết luận gì?

Hessian của hàm là \(A\), nên hàm lồi. Nếu \(A\) chỉ PSD, chưa thể kết luận hàm lồi nghiêm ngặt hoặc có nghiệm cực tiểu duy nhất; cần xét thêm hạt nhân, vectơ \(\mathbf b\) và miền xác định.

Các bài tập kiểm tra phân loại dạng toàn phương, tiêu chuẩn Sylvester, trị riêng, tính chất ma trận nghịch đảo, ma trận hiệp phương sai và ứng dụng vào tối ưu hóa.
