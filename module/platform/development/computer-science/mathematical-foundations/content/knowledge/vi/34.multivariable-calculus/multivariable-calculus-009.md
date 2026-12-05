# Ma trận Hessian và thông tin độ cong

Đạo hàm bậc nhất mô tả hướng thay đổi tức thời của một hàm nhiều biến. Để biết hàm cong lên hay cong xuống theo từng hướng, ta cần các đạo hàm bậc hai. Gom tất cả đạo hàm riêng bậc hai vào một ma trận tạo thành **ma trận Hessian**.

Hessian mô tả cấu trúc bậc hai của hàm quanh một điểm. Các giá trị riêng của Hessian cho biết độ cong theo những hướng chính; dấu của chúng giúp phân loại điểm dừng thành cực tiểu, cực đại hoặc điểm yên ngựa. Trong tối ưu hóa, Hessian còn cho biết độ cong của hàm mục tiêu, hỗ trợ kiểm tra tính lồi, đánh giá độ ổn định và xây dựng phương pháp Newton.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối đạo hàm nhiều biến, đại số ma trận và tối ưu hóa. Bài học trình bày định nghĩa Hessian, xấp xỉ Taylor bậc hai, dạng toàn phương, phân tích giá trị riêng, tiêu chuẩn phân loại điểm dừng, điều kiện lồi và cách sử dụng thông tin độ cong trong tính toán.

## 1. Từ gradient đến ma trận Hessian

Cho hàm số:

\[
f:\mathbb R^n\to\mathbb R
\]

với biến đầu vào:

\[
\mathbf x=(x_1,x_2,\ldots,x_n)^T
\]

Nếu các đạo hàm riêng bậc nhất tồn tại, **gradient** của \(f\) là vectơ:

\[
\nabla f(\mathbf x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
\]

Gradient mô tả tốc độ thay đổi bậc nhất theo các hướng tọa độ. Đạo hàm theo hướng của vectơ đơn vị \(\mathbf u\) là:

\[
D_{\mathbf u}f(\mathbf x)
=
\nabla f(\mathbf x)^T\mathbf u
\]

Để mô tả sự thay đổi của gradient khi \(\mathbf x\) thay đổi, ta lấy đạo hàm riêng từng thành phần của gradient.

**Ma trận Hessian** của \(f\), ký hiệu \(H_f(\mathbf x)\) hoặc \(\nabla^2 f(\mathbf x)\), là ma trận \(n\times n\):

\[
\boxed{
H_f(\mathbf x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}
&
\frac{\partial^2f}{\partial x_1\partial x_2}
&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}
\\
\frac{\partial^2f}{\partial x_2\partial x_1}
&
\frac{\partial^2f}{\partial x_2^2}
&\cdots&
\frac{\partial^2f}{\partial x_2\partial x_n}
\\
\vdots&\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}
&
\frac{\partial^2f}{\partial x_n\partial x_2}
&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{bmatrix}
}
\]

Phần tử ở hàng \(i\), cột \(j\) là:

\[
(H_f)_{ij}
=
\frac{\partial^2 f}{\partial x_i\partial x_j}
\]

Tùy quy ước thứ tự lấy đạo hàm, cách ghi chỉ số có thể được trình bày theo thứ tự tương đương; ma trận Hessian luôn chứa tất cả đạo hàm riêng bậc hai.

### 1.1. Hessian là đạo hàm của gradient

Gradient là một hàm nhận đầu vào \(\mathbf x\) và trả về một vectơ. Đạo hàm của ánh xạ gradient chính là Hessian:

\[
\boxed{
H_f(\mathbf x)=D(\nabla f)(\mathbf x)
}
\]

Vì thế, với một thay đổi nhỏ \(\mathbf h\):

\[
\nabla f(\mathbf x+\mathbf h)
\approx
\nabla f(\mathbf x)+H_f(\mathbf x)\mathbf h
\]

Hessian cho biết gradient thay đổi như thế nào khi ta di chuyển trong không gian đầu vào.

### 1.2. Trường hợp hai biến

Với \(f(x,y)\), Hessian là ma trận \(2\times2\):

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
f_{xx}(x,y)&f_{xy}(x,y)\\
f_{yx}(x,y)&f_{yy}(x,y)
\end{bmatrix}
}
\]

Trong đó:

\[
f_{xx}=\frac{\partial^2f}{\partial x^2},\quad
f_{xy}=\frac{\partial^2f}{\partial y\partial x}
\]

\[
f_{yx}=\frac{\partial^2f}{\partial x\partial y},\quad
f_{yy}=\frac{\partial^2f}{\partial y^2}
\]

Nếu các đạo hàm riêng bậc hai liên tục trong một lân cận, định lý Schwarz (Clairaut) cho:

\[
f_{xy}=f_{yx}
\]

Khi đó:

\[
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{bmatrix}
\]

Hessian là ma trận đối xứng. Tính đối xứng này rất quan trọng vì ma trận thực đối xứng có các giá trị riêng thực và có thể chéo hóa bằng một ma trận trực giao.

## 2. Cách tính Hessian

Để tính Hessian, ta thực hiện lần lượt:

1. Tính các đạo hàm riêng bậc nhất, tạo gradient.
2. Lấy đạo hàm riêng của từng thành phần gradient theo từng biến.
3. Đặt các kết quả vào đúng hàng và cột.
4. Nếu hàm đủ trơn, kiểm tra các đạo hàm hỗn hợp đối xứng.

### 2.1. Ví dụ đa thức hai biến

Xét:

\[
f(x,y)=x^2+3xy+2y^2+4x-y
\]

Đạo hàm bậc nhất:

\[
f_x=2x+3y+4
\]

\[
f_y=3x+4y-1
\]

Đạo hàm bậc hai:

\[
f_{xx}=2,\qquad
f_{xy}=3
\]

\[
f_{yx}=3,\qquad
f_{yy}=4
\]

Vậy:

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
2&3\\
3&4
\end{bmatrix}
}
\]

Hessian không phụ thuộc \(x,y\) vì \(f\) là hàm bậc hai. Điều này có nghĩa độ cong bậc hai giống nhau tại mọi điểm.

### 2.2. Ví dụ hàm phi tuyến

Xét:

\[
f(x,y)=e^{xy}+x^2y
\]

Đạo hàm bậc nhất:

\[
f_x=ye^{xy}+2xy
\]

\[
f_y=xe^{xy}+x^2
\]

Đạo hàm bậc hai:

\[
f_{xx}=y^2e^{xy}+2y
\]

\[
f_{xy}=e^{xy}+xye^{xy}+2x
\]

\[
f_{yx}=e^{xy}+xye^{xy}+2x
\]

\[
f_{yy}=x^2e^{xy}
\]

Do đó:

\[
H_f(x,y)=
\begin{bmatrix}
y^2e^{xy}+2y&
(1+xy)e^{xy}+2x\\
(1+xy)e^{xy}+2x&
x^2e^{xy}
\end{bmatrix}
\]

Khác với hàm bậc hai, Hessian ở đây phụ thuộc vào vị trí \((x,y)\). Độ cong có thể thay đổi từ điểm này sang điểm khác.

### 2.3. Ví dụ ba biến

Cho:

\[
f(x,y,z)=x^2+2y^2+3z^2+xy+2xz
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}
2x+y+2z\\
x+4y\\
2x+6z
\end{bmatrix}
\]

Hessian:

\[
\boxed{
H_f=
\begin{bmatrix}
2&1&2\\
1&4&0\\
2&0&6
\end{bmatrix}
}
\]

Các phần tử trên đường chéo là đạo hàm theo cùng một biến hai lần; các phần tử ngoài đường chéo là đạo hàm hỗn hợp.

## 3. Hessian trong xấp xỉ Taylor bậc hai

Hessian có ý nghĩa rõ nhất khi xét cách hàm thay đổi trong một lân cận nhỏ.

Nếu \(f\) có các đạo hàm bậc hai liên tục gần \(\mathbf x\), khai triển Taylor bậc hai là:

\[
\boxed{
f(\mathbf x+\mathbf h)
=
f(\mathbf x)
+\nabla f(\mathbf x)^T\mathbf h
+\frac12\mathbf h^TH_f(\mathbf x)\mathbf h
+o(\|\mathbf h\|^2)
}
\]

Trong đó:

- \(f(\mathbf x)\) là giá trị hiện tại.
- \(\nabla f(\mathbf x)^T\mathbf h\) là phần thay đổi bậc nhất.
- \(\frac12\mathbf h^TH_f(\mathbf x)\mathbf h\) là phần thay đổi bậc hai.
- \(o(\|\mathbf h\|^2)\) là phần dư nhỏ hơn bậc hai khi \(\mathbf h\to0\).

Nếu gradient bằng 0 tại điểm đang xét, thành phần bậc nhất biến mất. Khi đó dấu của dạng toàn phương:

\[
\boxed{
Q(\mathbf h)=\mathbf h^TH_f(\mathbf x)\mathbf h
}
\]

chi phối biến thiên bậc hai của hàm.

Đây là cơ sở của phép thử đạo hàm bậc hai trong tối ưu hóa nhiều biến.

### 3.1. Khai triển hai biến

Với \(f(x,y)\), tại \((a,b)\), đặt \(\Delta x=x-a\), \(\Delta y=y-b\). Khi đó:

\[
\begin{aligned}
f(a+\Delta x,b+\Delta y)
\approx{}&
f(a,b)+f_x\Delta x+f_y\Delta y\\
&+\frac12
\left(
f_{xx}(\Delta x)^2
+2f_{xy}\Delta x\Delta y
+f_{yy}(\Delta y)^2
\right)
\end{aligned}
\]

Các đạo hàm ở vế phải được tính tại \((a,b)\).

Số hạng hỗn hợp \(2f_{xy}\Delta x\Delta y\) cho thấy độ cong theo một hướng có thể phụ thuộc đồng thời vào thay đổi của nhiều biến. Chỉ xem \(f_{xx}\) và \(f_{yy}\) riêng lẻ là chưa đủ để mô tả toàn bộ độ cong.

## 4. Dạng toàn phương và độ cong theo hướng

Với một vectơ hướng đơn vị \(\mathbf u\), xét hàm một biến:

\[
g(t)=f(\mathbf x+t\mathbf u)
\]

Đạo hàm bậc nhất tại \(t=0\):

\[
g'(0)=\nabla f(\mathbf x)^T\mathbf u
\]

Đạo hàm bậc hai:

\[
\boxed{
g''(0)=\mathbf u^TH_f(\mathbf x)\mathbf u
}
\]

Đây là **đạo hàm bậc hai theo hướng** \(\mathbf u\).

Nếu giá trị này dương, hàm cong lên theo hướng đó tại điểm đang xét. Nếu âm, hàm cong xuống theo hướng đó. Nếu bằng 0, thành phần bậc hai theo hướng đó triệt tiêu; các bậc cao hơn có thể quyết định hành vi.

### 4.1. Ví dụ dạng toàn phương hai biến

Với Hessian:

\[
H=
\begin{bmatrix}
a&b\\
b&c
\end{bmatrix}
\]

và hướng \(\mathbf h=(u,v)^T\), ta có:

\[
\boxed{
\mathbf h^TH\mathbf h
=au^2+2buv+cv^2
}
\]

Dấu của biểu thức này trên mọi hướng khác 0 xác định tính xác định của Hessian.

Ví dụ:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

cho:

\[
Q(u,v)=2u^2-2v^2
\]

Theo hướng trục \(u\), giá trị dương; theo hướng trục \(v\), giá trị âm. Vì vậy Hessian có độ cong trái dấu theo hai hướng.

## 5. Ma trận xác định dương, xác định âm và không xác định

Với ma trận Hessian đối xứng \(H\), ta phân loại dạng toàn phương \(\mathbf h^TH\mathbf h\) trên mọi vectơ \(\mathbf h\ne\mathbf0\).

### 5.1. Xác định dương

\(H\) **xác định dương** (positive definite, PD) nếu:

\[
\boxed{
\mathbf h^TH\mathbf h>0
\quad\forall\mathbf h\ne\mathbf0
}
\]

Hàm có độ cong dương theo mọi hướng. Tại một điểm dừng, điều này dẫn đến cực tiểu địa phương nghiêm ngặt nếu các giả thiết khả vi bậc hai được thỏa.

### 5.2. Xác định âm

\(H\) **xác định âm** (negative definite, ND) nếu:

\[
\boxed{
\mathbf h^TH\mathbf h<0
\quad\forall\mathbf h\ne\mathbf0
}
\]

Hàm có độ cong âm theo mọi hướng. Tại điểm dừng, đây là điều kiện đủ cho cực đại địa phương nghiêm ngặt.

### 5.3. Bán xác định dương

\(H\) **bán xác định dương** (positive semidefinite, PSD) nếu:

\[
\boxed{
\mathbf h^TH\mathbf h\ge0
\quad\forall\mathbf h
}
\]

Có thể tồn tại hướng khác 0 mà dạng toàn phương bằng 0. Hessian PSD thể hiện độ cong không âm, nhưng chưa đủ để kết luận một điểm dừng là cực tiểu nghiêm ngặt.

### 5.4. Bán xác định âm

\(H\) **bán xác định âm** (negative semidefinite, NSD) nếu:

\[
\boxed{
\mathbf h^TH\mathbf h\le0
\quad\forall\mathbf h
}
\]

Tương tự, Hessian NSD tại điểm dừng là điều kiện cần cho cực đại địa phương của hàm đủ trơn, nhưng nói chung chưa đủ để kết luận cực đại.

### 5.5. Không xác định

\(H\) **không xác định** (indefinite) nếu tồn tại hai hướng \(\mathbf u,\mathbf v\) sao cho:

\[
\mathbf u^TH\mathbf u>0,\qquad
\mathbf v^TH\mathbf v<0
\]

Hàm cong lên theo một số hướng và cong xuống theo hướng khác. Nếu Hessian không xác định tại điểm dừng, điểm đó là điểm yên ngựa.

## 6. Giá trị riêng cho biết các hướng cong chính

Vì Hessian của hàm \(C^2\) là ma trận đối xứng thực, ta có thể phân rã trực giao:

\[
\boxed{
H=Q\Lambda Q^T
}
\]

Trong đó:

- \(Q\) là ma trận trực giao, các cột là vectơ riêng trực chuẩn.
- \(\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n)\).
- \(\lambda_i\) là các giá trị riêng thực của \(H\).

Đặt tọa độ theo các hướng riêng:

\[
\mathbf z=Q^T\mathbf h
\]

Khi đó:

\[
\begin{aligned}
\mathbf h^TH\mathbf h
&=\mathbf h^TQ\Lambda Q^T\mathbf h\\
&=\mathbf z^T\Lambda\mathbf z\\
&=\sum_{i=1}^{n}\lambda_i z_i^2
\end{aligned}
\]

Dạng toàn phương được tách thành tổng các thành phần độc lập theo những hướng riêng.

### 6.1. Phân loại bằng dấu giá trị riêng

Đối với Hessian đối xứng:

| Dấu của các giá trị riêng | Loại Hessian |
|---|---|
| Tất cả \(\lambda_i>0\) | Xác định dương |
| Tất cả \(\lambda_i<0\) | Xác định âm |
| Tất cả \(\lambda_i\ge0\), có ít nhất một bằng 0 | Bán xác định dương |
| Tất cả \(\lambda_i\le0\), có ít nhất một bằng 0 | Bán xác định âm |
| Có cả giá trị riêng dương và âm | Không xác định |

Các vectơ riêng chỉ ra những hướng chính của độ cong. Giá trị riêng lớn dương biểu thị độ cong lên mạnh theo hướng tương ứng; giá trị riêng âm biểu thị độ cong xuống.

### 6.2. Ví dụ

Xét:

\[
H=
\begin{bmatrix}
4&0\\
0&1
\end{bmatrix}
\]

Hai vectơ riêng là các trục tọa độ và các giá trị riêng là 4, 1. Hessian xác định dương. Độ cong theo trục thứ nhất lớn gấp bốn lần độ cong theo trục thứ hai.

Với:

\[
H=
\begin{bmatrix}
2&0\\
0&-3
\end{bmatrix}
\]

có một giá trị riêng dương và một giá trị riêng âm, nên Hessian không xác định.

## 7. Kiểm tra xác định bằng định thức và các định thức con

Trong trường hợp ma trận \(2\times2\):

\[
H=
\begin{bmatrix}
a&b\\
b&c
\end{bmatrix}
\]

đặt:

\[
D=\det(H)=ac-b^2
\]

Ta có:

- \(D>0\) và \(a>0\): xác định dương.
- \(D>0\) và \(a<0\): xác định âm.
- \(D<0\): không xác định.
- \(D=0\): phép thử này không kết luận được xác định dương hay âm.

Đây là cách kiểm tra nhanh trong bài toán hai biến.

### 7.1. Ví dụ với hai biến

Xét:

\[
H=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

Ta có:

\[
D=2\cdot2-1^2=3>0
\]

và \(a=2>0\), nên \(H\) xác định dương.

Xét:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

Ta có:

\[
D=-4<0
\]

nên \(H\) không xác định.

### 7.2. Tiêu chuẩn Sylvester

Với ma trận đối xứng \(H\in\mathbb R^{n\times n}\), gọi \(\Delta_k\) là định thức của ma trận con chính ở góc trên bên trái cấp \(k\).

Theo tiêu chuẩn Sylvester:

- \(H\) xác định dương khi và chỉ khi:

\[
\boxed{\Delta_k>0,\quad k=1,\ldots,n}
\]

- \(H\) xác định âm khi và chỉ khi:

\[
\boxed{(-1)^k\Delta_k>0,\quad k=1,\ldots,n}
\]

Đối với bán xác định dương, cần mọi định thức con chính (không chỉ các định thức con đầu) đều không âm. Điều kiện tương ứng cho bán xác định âm có thể kiểm tra qua \(-H\) là bán xác định dương.

Với ma trận lớn, phân rã trị riêng hoặc phân rã Cholesky thường thuận tiện hơn việc tính tất cả định thức con.

## 8. Phép thử đạo hàm bậc hai để phân loại điểm dừng

Một điểm \(\mathbf x^*\) là **điểm dừng** nếu:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0}
\]

Nếu \(f\) có đạo hàm bậc hai liên tục gần \(\mathbf x^*\), ta xét Hessian tại điểm đó.

### 8.1. Hessian xác định dương

Nếu:

\[
H_f(\mathbf x^*)\succ0
\]

thì:

\[
f(\mathbf x^*+\mathbf h)-f(\mathbf x^*)
=
\frac12\mathbf h^TH_f(\mathbf x^*)\mathbf h
+o(\|\mathbf h\|^2)
\]

dương với mọi \(\mathbf h\ne0\) đủ nhỏ. Vì vậy \(\mathbf x^*\) là cực tiểu địa phương nghiêm ngặt.

### 8.2. Hessian xác định âm

Nếu:

\[
H_f(\mathbf x^*)\prec0
\]

thì phần bậc hai âm theo mọi hướng. Điểm \(\mathbf x^*\) là cực đại địa phương nghiêm ngặt.

### 8.3. Hessian không xác định

Nếu Hessian có cả giá trị riêng dương và âm, có các hướng mà hàm tăng và các hướng mà hàm giảm khi đi ra khỏi điểm dừng. Vì vậy \(\mathbf x^*\) là điểm yên ngựa.

### 8.4. Hessian bán xác định

Nếu Hessian chỉ bán xác định dương hoặc bán xác định âm, phép thử bậc hai không đủ để kết luận. Cần xem các số hạng bậc cao hơn hoặc phân tích trực tiếp hàm.

Tóm tắt:

| Hessian tại điểm dừng | Kết luận |
|---|---|
| Xác định dương | Cực tiểu địa phương nghiêm ngặt |
| Xác định âm | Cực đại địa phương nghiêm ngặt |
| Không xác định | Điểm yên ngựa |
| Bán xác định dương | Chưa kết luận |
| Bán xác định âm | Chưa kết luận |
| Hessian bằng 0 hoặc suy biến | Thường cần xét bậc cao hơn |

## 9. Tiêu chuẩn hai biến

Với \(f(x,y)\), một điểm dừng \((a,b)\) thỏa:

\[
f_x(a,b)=0,\qquad f_y(a,b)=0
\]

Đặt:

\[
D=f_{xx}(a,b)f_{yy}(a,b)-f_{xy}(a,b)^2
\]

Nếu các đạo hàm bậc hai liên tục, phép thử đạo hàm bậc hai cho:

- \(D>0\) và \(f_{xx}(a,b)>0\): cực tiểu địa phương.
- \(D>0\) và \(f_{xx}(a,b)<0\): cực đại địa phương.
- \(D<0\): điểm yên ngựa.
- \(D=0\): không kết luận.

### 9.1. Ví dụ cực tiểu

Xét:

\[
f(x,y)=x^2+xy+y^2
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}
2x+y\\
x+2y
\end{bmatrix}
\]

Điểm dừng là \((0,0)\). Hessian:

\[
H=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

Ta có \(D=3>0\), \(f_{xx}=2>0\), nên gốc tọa độ là cực tiểu địa phương nghiêm ngặt. Thực tế:

\[
x^2+xy+y^2
=
\frac12(x+y)^2+\frac12(x^2+y^2)\ge0
\]

và chỉ bằng 0 tại gốc.

### 9.2. Ví dụ cực đại

Xét:

\[
f(x,y)=-x^2-y^2
\]

Gradient bằng 0 tại gốc. Hessian:

\[
H=
\begin{bmatrix}
-2&0\\
0&-2
\end{bmatrix}
\]

Có hai giá trị riêng âm, nên gốc là cực đại địa phương nghiêm ngặt. Đồng thời đây cũng là cực đại toàn cục.

### 9.3. Ví dụ điểm yên ngựa

Xét:

\[
f(x,y)=x^2-y^2
\]

Gốc là điểm dừng và:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

Theo trục \(x\), hàm tăng khỏi gốc; theo trục \(y\), hàm giảm. Vì vậy gốc là điểm yên ngựa.

### 9.4. Ví dụ phép thử không kết luận

Xét:

\[
f(x,y)=x^2-y^4
\]

Tại gốc, gradient bằng 0 và Hessian:

\[
H_f(0,0)=
\begin{bmatrix}
2&0\\
0&0
\end{bmatrix}
\]

Hessian bán xác định dương. Nhưng:

- Trên đường \(y=0\), \(f(x,0)=x^2\ge0\).
- Trên đường \(x=0\), \(f(0,y)=-y^4\le0\).

Có giá trị dương và âm tùy hướng, nên gốc là điểm yên ngựa. Hessian bậc hai không phát hiện được điều này vì cần xét số hạng bậc bốn theo \(y\).

## 10. Hessian và tính lồi của hàm

Một hàm \(f\) trên tập lồi \(C\) được gọi là **lồi** nếu với mọi \(\mathbf x,\mathbf y\in C\) và \(t\in[0,1]\):

\[
f(t\mathbf x+(1-t)\mathbf y)
\le
tf(\mathbf x)+(1-t)f(\mathbf y)
\]

Nếu \(f\) hai lần khả vi trên miền mở lồi, ta có tiêu chuẩn Hessian:

\[
\boxed{
f\text{ lồi}
\iff
H_f(\mathbf x)\succeq0
\text{ tại mọi }\mathbf x\text{ trong miền}
}
\]

Nếu Hessian xác định dương tại mọi điểm trong miền, \(f\) là hàm lồi nghiêm ngặt. Đây là điều kiện đủ mạnh; hàm lồi nghiêm ngặt không nhất thiết phải có Hessian xác định dương tại mọi điểm.

Tương tự:

\[
H_f(\mathbf x)\preceq0
\quad\forall\mathbf x
\]

là tiêu chuẩn cho tính lõm của hàm hai lần khả vi.

### 10.1. Ví dụ hàm lồi

Xét:

\[
f(x,y)=x^2+2y^2
\]

Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&4
\end{bmatrix}
\]

là xác định dương tại mọi điểm. Do đó \(f\) lồi nghiêm ngặt và có cực tiểu toàn cục duy nhất tại \((0,0)\).

### 10.2. Ví dụ hàm không lồi trên toàn miền

Xét:

\[
f(x,y)=x^2-y^2
\]

Hessian có một giá trị riêng dương và một giá trị riêng âm tại mọi điểm. Hàm không lồi cũng không lõm trên \(\mathbb R^2\).

### 10.3. Lồi mạnh

Nếu tồn tại hằng số \(m>0\) sao cho:

\[
\boxed{
H_f(\mathbf x)\succeq mI
}
\]

với mọi \(\mathbf x\) trong miền lồi, thì \(f\) là **lồi mạnh** với tham số \(m\).

Điều kiện này cho một cận dưới đồng đều về độ cong. Nó bảo đảm nghiệm tối ưu nếu tồn tại là duy nhất và thường giúp chứng minh tốc độ hội tụ của thuật toán tối ưu.

Nếu đồng thời:

\[
H_f(\mathbf x)\preceq LI
\]

thì độ cong được chặn trên bởi \(L\). Cặp điều kiện này thường được dùng để phân tích gradient descent.

## 11. Hessian trong phương pháp Newton

Với bài toán tối thiểu hóa:

\[
\min_{\mathbf x}f(\mathbf x)
\]

gradient descent cập nhật theo hướng ngược gradient. Phương pháp Newton sử dụng thêm Hessian để điều chỉnh bước theo độ cong.

Khai triển Taylor bậc hai quanh \(\mathbf x\):

\[
m(\mathbf p)
=
f(\mathbf x)
+\nabla f(\mathbf x)^T\mathbf p
+\frac12\mathbf p^TH_f(\mathbf x)\mathbf p
\]

Ta tìm \(\mathbf p\) làm cực tiểu mô hình bậc hai. Nếu Hessian khả nghịch và xác định dương, điều kiện đạo hàm theo \(\mathbf p\) bằng 0 cho:

\[
\nabla f(\mathbf x)+H_f(\mathbf x)\mathbf p=\mathbf0
\]

Suy ra bước Newton:

\[
\boxed{
\mathbf p_N=-H_f(\mathbf x)^{-1}\nabla f(\mathbf x)
}
\]

Cập nhật:

\[
\boxed{
\mathbf x_{new}
=
\mathbf x-H_f(\mathbf x)^{-1}\nabla f(\mathbf x)
}
\]

Trong triển khai, ta thường giải hệ:

\[
H_f(\mathbf x)\mathbf p=-\nabla f(\mathbf x)
\]

thay vì tính nghịch đảo tường minh.

### 11.1. Ví dụ Newton cho hàm bậc hai

Xét:

\[
f(\mathbf x)=\frac12\mathbf x^TQ\mathbf x-\mathbf b^T\mathbf x
\]

với \(Q\) đối xứng xác định dương. Khi đó:

\[
\nabla f(\mathbf x)=Q\mathbf x-\mathbf b,\qquad
H_f(\mathbf x)=Q
\]

Bước Newton giải:

\[
Q\mathbf p=-(Q\mathbf x-\mathbf b)
\]

nên:

\[
\mathbf x+\mathbf p=Q^{-1}\mathbf b
\]

Newton đi thẳng đến nghiệm tối ưu trong một bước đối với hàm bậc hai này nếu giải hệ chính xác.

### 11.2. Vì sao Newton cần thông tin độ cong?

Nếu một hướng có độ cong lớn, cùng một bước theo hướng đó có thể làm hàm thay đổi rất mạnh. Nếu độ cong nhỏ, cần bước khác để đạt tiến triển phù hợp.

Hessian điều chỉnh bước theo các hướng riêng:

- Hướng có giá trị riêng lớn được điều chỉnh mạnh hơn.
- Hướng có giá trị riêng nhỏ có thể tạo bước lớn.
- Nếu Hessian có giá trị riêng âm, mô hình bậc hai không lồi và bước Newton chuẩn có thể không phải hướng giảm.

Trong bài toán không lồi, người ta thường dùng Newton có điều chỉnh, trust region, damping hoặc line search để kiểm soát bước.

## 12. Hessian và số điều kiện

Nếu Hessian xác định dương, số điều kiện theo chuẩn phổ là:

\[
\boxed{
\kappa(H)=
\frac{\lambda_{\max}(H)}
{\lambda_{\min}(H)}
}
\]

với \(\lambda_{\min}>0\).

Số điều kiện lớn cho biết độ cong theo các hướng khác nhau chênh lệch nhiều. Các đường đồng mức có thể rất dẹt và kéo dài, làm gradient descent dạng bước cố định tiến chậm hoặc dao động.

Nếu Hessian gần suy biến, giá trị riêng nhỏ nhất gần 0 và số điều kiện lớn. Bước Newton có thể rất lớn theo hướng tương ứng, đồng thời nhạy với sai số tính toán.

### 12.1. Ví dụ hình học

Xét hàm bậc hai:

\[
f(x,y)=100x^2+y^2
\]

Hessian:

\[
H=
\begin{bmatrix}
200&0\\
0&2
\end{bmatrix}
\]

Các giá trị riêng là 200 và 2, nên:

\[
\kappa(H)=100
\]

Đường đồng mức là các ellipse kéo dài theo trục \(y\). Gradient descent có thể zigzag giữa hai phía của thung lũng nếu bước học không được chọn phù hợp.

## 13. Hessian trong bài toán bình phương tối thiểu

Xét hàm mất mát bình phương:

\[
f(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|_2^2
\]

Khai triển:

\[
f(\mathbf x)
=
\frac12(A\mathbf x-\mathbf b)^T(A\mathbf x-\mathbf b)
\]

Gradient:

\[
\boxed{
\nabla f(\mathbf x)=A^T(A\mathbf x-\mathbf b)
}
\]

Hessian:

\[
\boxed{
H_f(\mathbf x)=A^TA
}
\]

Hessian không phụ thuộc \(\mathbf x\) và luôn bán xác định dương vì:

\[
\mathbf h^TA^TA\mathbf h
=
\|A\mathbf h\|_2^2\ge0
\]

Nếu các cột của \(A\) độc lập tuyến tính, \(A^TA\) xác định dương. Khi đó hàm mất mát có cực tiểu duy nhất. Nếu các cột phụ thuộc, Hessian suy biến và nghiệm tối ưu có thể không duy nhất.

Đây là mối liên hệ trực tiếp giữa Hessian, hạng ma trận và tính duy nhất của nghiệm bình phương tối thiểu.

## 14. Hessian-vector product

Với số biến rất lớn, lưu toàn bộ Hessian tốn \(O(n^2)\) bộ nhớ. Tuy nhiên, một số thuật toán chỉ cần tích:

\[
H_f(\mathbf x)\mathbf v
\]

với một vectơ \(\mathbf v\), gọi là **Hessian-vector product** (HVP).

HVP có thể được tính bằng đạo hàm tự động mà không cần tạo toàn bộ ma trận Hessian. Một cách nhìn là:

\[
H_f(\mathbf x)\mathbf v
=
\nabla\left(
\nabla f(\mathbf x)^T\mathbf v
\right)
\]

khi \(\mathbf v\) được xem là cố định trong phép lấy gradient.

HVP hữu ích trong:

- Newton-CG và các phương pháp Krylov.
- Tối ưu hóa mạng nơ-ron với số tham số lớn.
- Tìm hướng cong âm.
- Ước lượng trị riêng lớn nhất hoặc nhỏ nhất.
- Phân tích độ nhạy bậc hai.

Phương pháp này giảm nhu cầu lưu trữ \(n\times n\), dù chi phí tính toán vẫn phụ thuộc mô hình và phương pháp đạo hàm.

## 15. Tính Hessian bằng sai phân hữu hạn và đạo hàm tự động

### 15.1. Sai phân hữu hạn

Có thể xấp xỉ đạo hàm bậc hai bằng sai phân hữu hạn. Với bước nhỏ \(h\):

\[
\frac{\partial^2f}{\partial x_i^2}
\approx
\frac{
f(\mathbf x+h\mathbf e_i)
-2f(\mathbf x)
+f(\mathbf x-h\mathbf e_i)
}{h^2}
\]

Đạo hàm hỗn hợp có thể xấp xỉ:

\[
\begin{aligned}
\frac{\partial^2f}{\partial x_i\partial x_j}
\approx\frac{1}{4h_ih_j}\big[&
f(\mathbf x+h_i\mathbf e_i+h_j\mathbf e_j)\\
-&f(\mathbf x+h_i\mathbf e_i-h_j\mathbf e_j)\\
-&f(\mathbf x-h_i\mathbf e_i+h_j\mathbf e_j)\\
+&f(\mathbf x-h_i\mathbf e_i-h_j\mathbf e_j)
\big]
\end{aligned}
\]

Sai phân hữu hạn dễ triển khai nhưng có sai số cắt cụt và sai số làm tròn. Chọn bước quá lớn làm xấp xỉ kém chính xác; chọn quá nhỏ có thể khiến phép trừ các số gần nhau khuếch đại sai số dấu phẩy động.

### 15.2. Đạo hàm tự động

Đạo hàm tự động (automatic differentiation, AD) áp dụng quy tắc dây chuyền trên đồ thị tính toán để tính đạo hàm với độ chính xác số học của các phép toán cơ bản.

Có thể tính:

- Gradient bằng reverse mode hoặc forward mode.
- Hessian bằng cách đạo hàm gradient.
- HVP bằng kết hợp forward và reverse mode mà không lưu toàn bộ Hessian.

AD khác với sai phân hữu hạn: nó không xấp xỉ đạo hàm bằng cách lấy hiệu các giá trị hàm tại các điểm gần nhau. Tuy nhiên, nó vẫn chịu ảnh hưởng của độ chính xác dấu phẩy động và chi phí của đồ thị tính toán.

### 15.3. Độ phức tạp

Hessian đầy đủ có \(n^2\) phần tử. Tùy cấu trúc và thuật toán:

- Lưu trữ dày cần \(O(n^2)\) bộ nhớ.
- Phân rã ma trận dày thường có chi phí bậc \(O(n^3)\).
- Tính tất cả đạo hàm bậc hai có thể đắt hơn nhiều so với chỉ tính gradient.
- HVP có thể tránh lưu toàn bộ Hessian và phù hợp với bài toán lớn.

Nếu Hessian thưa, cần khai thác cấu trúc thưa để giảm bộ nhớ và thời gian.

## 16. Biến đổi tuyến tính và Hessian

Xét phép đổi biến tuyến tính:

\[
\mathbf x=A\mathbf z+\mathbf b
\]

và hàm hợp:

\[
g(\mathbf z)=f(A\mathbf z+\mathbf b)
\]

Gradient:

\[
\nabla g(\mathbf z)=A^T\nabla f(A\mathbf z+\mathbf b)
\]

Hessian:

\[
\boxed{
H_g(\mathbf z)=A^TH_f(A\mathbf z+\mathbf b)A
}
\]

Công thức này cho thấy Hessian thay đổi theo cách tọa độ được biến đổi. Nếu \(A\) khả nghịch, tính xác định dương, xác định âm và quán tính (số giá trị riêng dương, âm, bằng 0) của dạng toàn phương được bảo toàn theo định luật quán tính Sylvester.

Với phép đổi biến phi tuyến, Hessian nói chung còn có các số hạng chứa gradient và đạo hàm bậc hai của phép biến đổi. Không thể áp dụng công thức \(A^THA\) một cách máy móc cho mọi phép đổi tọa độ phi tuyến.

## 17. Phân biệt Hessian với độ cong hình học của mặt

Hessian mô tả đạo hàm bậc hai của một hàm theo tọa độ đầu vào. Nó thường được gọi là thông tin độ cong trong tối ưu hóa, nhưng không phải lúc nào các giá trị riêng của Hessian cũng chính là độ cong chính theo nghĩa hình học vi phân của mặt đồ thị.

Với mặt đồ thị:

\[
z=f(x,y)
\]

độ cong hình học còn phụ thuộc gradient và metric của mặt. Tại điểm mà:

\[
\nabla f(x,y)=\mathbf0
\]

mặt phẳng tiếp tuyến nằm ngang; tại điểm đó, các giá trị riêng Hessian tương ứng với độ cong chính có dấu, theo lựa chọn hướng pháp tuyến. Ở điểm tổng quát, cần chuẩn hóa theo dạng cơ bản thứ nhất để tính độ cong chính.

Trong tối ưu hóa, khi nói Hessian cho biết độ cong, ta đang xét đạo hàm bậc hai theo các hướng trong không gian tham số. Đây là thông tin phù hợp để phân tích biến thiên của hàm mục tiêu.

## 18. Quy trình phân tích Hessian

Khi được cho hàm nhiều biến và yêu cầu phân loại điểm dừng hoặc đánh giá độ cong, hãy thực hiện:

1. **Xác định miền và tính trơn:** kiểm tra hàm có đạo hàm riêng bậc hai trong miền đang xét không.
2. **Tính gradient:** giải hệ \(\nabla f(\mathbf x)=\mathbf0\) để tìm các điểm dừng bên trong miền.
3. **Tính Hessian tổng quát:** lấy tất cả đạo hàm riêng bậc hai.
4. **Thay từng điểm dừng:** tính ma trận Hessian tại từng điểm.
5. **Kiểm tra tính đối xứng:** nếu hàm \(C^2\), các đạo hàm hỗn hợp phải bằng nhau.
6. **Phân loại ma trận:** dùng giá trị riêng, định thức con chính, tiêu chuẩn Sylvester hoặc dạng toàn phương.
7. **Kết luận:** xác định cực tiểu, cực đại, yên ngựa hoặc trường hợp chưa kết luận.
8. **Nếu bán xác định:** xét số hạng bậc cao hơn hoặc kiểm tra trực tiếp hàm theo các hướng.
9. **Nếu xét tính lồi:** kiểm tra Hessian trên toàn miền lồi, không chỉ tại một điểm dừng.
10. **Nếu tính số:** xem xét độ điều kiện, pivoting, độ thưa và sai số đạo hàm.
11. **Diễn giải ứng dụng:** liên hệ dấu và độ lớn giá trị riêng với độ cong, độ nhạy và bước tối ưu.

### 18.1. Bảng chọn phép kiểm tra

| Mục tiêu | Phương pháp |
|---|---|
| Tính đạo hàm bậc hai | Đạo hàm giải tích hoặc AD |
| Phân loại Hessian \(2\times2\) | Định thức \(D\) và \(f_{xx}\) |
| Phân loại Hessian tổng quát | Dấu các giá trị riêng |
| Kiểm tra xác định dương/âm | Sylvester hoặc phân rã Cholesky |
| Đánh giá độ cong theo một hướng | \(\mathbf u^TH\mathbf u\) |
| Phân tích lồi trên miền | Kiểm tra Hessian PSD tại mọi điểm |
| Tối ưu hóa bậc hai | Giải \(H\mathbf p=-\nabla f\) |
| Bài toán rất lớn | HVP, Newton-CG hoặc phương pháp ma trận thưa |

## 19. Những lỗi thường gặp

1. **Nhầm Hessian với gradient:** gradient là vectơ đạo hàm bậc nhất; Hessian là ma trận đạo hàm bậc hai.
2. **Bỏ sót đạo hàm hỗn hợp:** Hessian phải có cả \(f_{xy}\) và \(f_{yx}\).
3. **Đảo chỉ số đạo hàm mà không nhất quán:** cần ghi rõ phần tử hàng \(i\), cột \(j\) là đạo hàm theo \(x_i,x_j\).
4. **Cho rằng Hessian luôn đối xứng:** tính đối xứng cần các điều kiện trơn thích hợp, chẳng hạn đạo hàm bậc hai liên tục.
5. **Phân loại điểm khi chưa kiểm tra gradient bằng 0:** phép thử cực trị bậc hai tại điểm dừng yêu cầu \(\nabla f=0\) đối với điểm nội miền.
6. **Chỉ xét \(f_{xx}\) và \(f_{yy}\):** đạo hàm hỗn hợp có thể làm thay đổi dấu dạng toàn phương.
7. **Kết luận từ định thức \(D=0\):** trường hợp này không kết luận; cần xét bậc cao hơn.
8. **Nhầm PSD với PD:** bán xác định cho phép hướng có độ cong bằng 0; không bảo đảm cực trị nghiêm ngặt.
9. **Dùng Hessian tại một điểm để kết luận hàm lồi toàn miền:** tính lồi cần điều kiện Hessian PSD trên toàn miền lồi.
10. **Coi giá trị riêng Hessian luôn là độ cong hình học chính của mặt:** điều này chỉ trực tiếp đúng trong trường hợp thích hợp như điểm có gradient bằng 0 của mặt đồ thị.
11. **Tính nghịch đảo Hessian một cách không cần thiết:** để tìm bước Newton, nên giải hệ tuyến tính thay vì tính nghịch đảo tường minh.
12. **Bỏ qua Hessian kém điều kiện:** giá trị riêng rất nhỏ làm bước Newton nhạy với nhiễu.
13. **Dùng sai phân hữu hạn với bước tùy tiện:** bước quá lớn hoặc quá nhỏ đều có thể làm đạo hàm xấp xỉ kém chính xác.
14. **Lưu Hessian dày cho mô hình rất lớn:** nên cân nhắc Hessian-vector product và cấu trúc thưa.

## 20. Bài tập tự kiểm tra

**Bài 1.** Định nghĩa ma trận Hessian của \(f:\mathbb R^n\to\mathbb R\).

**Đáp án:** Hessian là ma trận \(n\times n\) chứa mọi đạo hàm riêng bậc hai:

\[
(H_f)_{ij}=\frac{\partial^2f}{\partial x_i\partial x_j}
\]

**Bài 2.** Tính Hessian của:

\[
f(x,y)=x^2+3xy+2y^2
\]

**Đáp án:**

\[
H_f=
\begin{bmatrix}
2&3\\
3&4
\end{bmatrix}
\]

**Bài 3.** Đạo hàm bậc hai theo hướng đơn vị \(\mathbf u\) được tính như thế nào?

**Đáp án:**

\[
D_{\mathbf u}^2f(\mathbf x)=
\mathbf u^TH_f(\mathbf x)\mathbf u
\]

**Bài 4.** Hessian đối xứng có tất cả giá trị riêng dương thuộc loại nào?

**Đáp án:** Xác định dương.

**Bài 5.** Tại điểm dừng, Hessian xác định âm cho kết luận gì?

**Đáp án:** Điểm đó là cực đại địa phương nghiêm ngặt nếu hàm đủ trơn.

**Bài 6.** Với Hessian hai biến, nếu \(D=f_{xx}f_{yy}-f_{xy}^2<0\), điểm dừng là gì?

**Đáp án:** Điểm yên ngựa.

**Bài 7.** Nếu Hessian tại điểm dừng bán xác định dương, có thể kết luận cực tiểu nghiêm ngặt không?

**Đáp án:** Không. Phép thử bậc hai chưa kết luận; cần xét các bậc cao hơn hoặc phân tích trực tiếp.

**Bài 8.** Điều kiện Hessian để một hàm hai lần khả vi là lồi trên miền lồi là gì?

**Đáp án:** Hessian phải bán xác định dương tại mọi điểm trong miền.

**Bài 9.** Viết bước Newton cho bài toán tối thiểu hóa hàm khả vi hai lần.

**Đáp án:** Giải hệ:

\[
H_f(\mathbf x)\mathbf p=-\nabla f(\mathbf x)
\]

rồi cập nhật \(\mathbf x_{new}=\mathbf x+\mathbf p\), nếu bước được chấp nhận.

**Bài 10.** Với \(f(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|^2\), Hessian là gì?

**Đáp án:**

\[
H_f=A^TA
\]

và luôn bán xác định dương.

**Bài 11.** Vì sao HVP hữu ích trong bài toán nhiều tham số?

**Đáp án:** Nó tính \(H\mathbf v\) mà không cần lưu toàn bộ ma trận Hessian, giảm yêu cầu bộ nhớ cho các phương pháp tối ưu bậc hai.

## Kết luận

Ma trận Hessian tập hợp các đạo hàm riêng bậc hai và mô tả biến thiên bậc hai của hàm nhiều biến. Qua xấp xỉ Taylor, dạng toàn phương \(\mathbf h^TH\mathbf h\) cho biết độ cong theo từng hướng. Với Hessian đối xứng, các giá trị riêng xác định những hướng cong chính và dấu của chúng phân loại ma trận thành xác định dương, xác định âm, bán xác định hoặc không xác định.

Tại điểm dừng, Hessian xác định dương cho cực tiểu địa phương nghiêm ngặt, xác định âm cho cực đại địa phương nghiêm ngặt, còn không xác định cho điểm yên ngựa. Trường hợp bán xác định cần phân tích thêm. Trên toàn miền lồi, Hessian bán xác định dương là tiêu chuẩn cho tính lồi của hàm hai lần khả vi.

Hessian là nền tảng của phương pháp Newton, phân tích độ điều kiện, bình phương tối thiểu và tối ưu hóa quy mô lớn. Khi áp dụng, cần kiểm tra điểm dừng, tính đúng đạo hàm hỗn hợp, phân biệt độ cong theo tọa độ với độ cong hình học của mặt, và cân nhắc chi phí tính toán cũng như sai số số học.
