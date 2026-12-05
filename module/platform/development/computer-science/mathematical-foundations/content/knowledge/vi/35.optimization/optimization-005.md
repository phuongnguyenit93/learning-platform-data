# Điều kiện bậc nhất và bậc hai cho cực trị

Tối ưu hóa là quá trình tìm giá trị lớn nhất hoặc nhỏ nhất của một hàm mục tiêu. Trong khoa học máy tính, hàm mục tiêu có thể biểu diễn độ trễ, chi phí tính toán, mức tiêu thụ bộ nhớ, sai số dự đoán hoặc mức mất mát của mô hình. Muốn biết một điểm có phải là nghiệm tối ưu hay không, ta cần những điều kiện toán học để nhận diện các điểm ứng viên và phân loại chúng.

Điều kiện **bậc nhất** dựa trên đạo hàm hoặc gradient. Điều kiện **bậc hai** xét độ cong thông qua đạo hàm cấp hai hoặc ma trận Hessian. Điều kiện bậc nhất thường giúp tìm điểm dừng; điều kiện bậc hai giúp phân biệt cực tiểu, cực đại và điểm yên ngựa. Cần phân biệt điều kiện cần với điều kiện đủ: một điểm thỏa điều kiện cần vẫn có thể không phải cực trị.

## 1. Bài toán cực trị và cực trị địa phương

Cho hàm mục tiêu:

\[
f:D\to\mathbb{R},
\]

trong đó \(D\) là miền xác định. Ta muốn tìm điểm làm f đạt giá trị nhỏ nhất hoặc lớn nhất.

Một điểm \(\mathbf{x}^*\in D\) là **cực tiểu địa phương** nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(\mathbf{x}^*)\leq f(\mathbf{x})
\]

với mọi \(\mathbf{x}\in D\) thỏa \(\|\mathbf{x}-\mathbf{x}^*\|<\varepsilon\).

Nếu bất đẳng thức là nghiêm với mọi \(\mathbf{x}\neq\mathbf{x}^*\) đủ gần, ta có cực tiểu địa phương nghiêm ngặt.

Tương tự, \(\mathbf{x}^*\) là **cực đại địa phương** nếu:

\[
f(\mathbf{x}^*)\geq f(\mathbf{x})
\]

trong một lân cận của điểm đó thuộc miền D.

Nếu bất đẳng thức đúng với mọi điểm trong toàn bộ miền D, ta gọi đó là cực tiểu hoặc cực đại toàn cục. Cực trị địa phương chỉ so sánh với các điểm gần nó; cực trị toàn cục so sánh với tất cả điểm khả thi.

### Ví dụ

Xét:

\[
f(x)=x^2.
\]

Điểm \(x=0\) là cực tiểu địa phương nghiêm ngặt và cũng là cực tiểu toàn cục vì \(x^2\geq0\) với mọi x.

Với:

\[
g(x)=-(x-2)^2+5,
\]

điểm \(x=2\) là cực đại địa phương nghiêm ngặt và cực đại toàn cục.

## 2. Điểm tới hạn và điểm dừng

Với hàm một biến khả vi, điểm bên trong miền xác định mà:

\[
f'(x^*)=0
\]

được gọi là **điểm dừng**. Trong nhiều tài liệu, thuật ngữ điểm tới hạn (critical point) được dùng rộng hơn, gồm cả điểm đạo hàm bằng 0 và điểm mà đạo hàm không tồn tại nhưng hàm vẫn xác định.

Với hàm nhiều biến khả vi \(f:\mathbb{R}^n\to\mathbb{R}\), gradient là:

\[
\nabla f(\mathbf{x})=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

Điểm dừng là điểm thỏa:

\[
\boxed{\nabla f(\mathbf{x}^*)=\mathbf{0}}.
\]

Nói cách khác, mọi đạo hàm riêng bậc nhất tại điểm đó đều bằng 0.

Không phải mọi điểm dừng đều là cực trị. Một điểm dừng có thể là cực tiểu, cực đại, điểm yên ngựa hoặc một điểm có dạng phẳng phức tạp hơn.

## 3. Điều kiện bậc nhất trong một biến

Định lý Fermat phát biểu: nếu f có cực trị địa phương tại \(x^*\), \(x^*\) nằm bên trong miền xác định và f khả vi tại đó, thì:

\[
\boxed{f'(x^*)=0}.
\]

Đây là **điều kiện cần bậc nhất**, không phải điều kiện đủ.

### Vì sao đạo hàm phải bằng 0?

Giả sử \(x^*\) là cực tiểu địa phương và f khả vi tại đó. Với h đủ nhỏ:

\[
f(x^*+h)-f(x^*)\geq0.
\]

Nếu \(h>0\), thương sai phân:

\[
\frac{f(x^*+h)-f(x^*)}{h}\geq0.
\]

Nếu \(h<0\), thương sai phân không dương. Khi giới hạn hai phía tồn tại và bằng nhau do f khả vi, đạo hàm vừa không âm vừa không dương, nên:

\[
f'(x^*)=0.
\]

Lập luận tương tự áp dụng cho cực đại địa phương.

### Ví dụ: Điểm dừng chưa chắc là cực trị

Với:

\[
f(x)=x^3,
\qquad f'(x)=3x^2.
\]

Ta có \(f'(0)=0\), nhưng hàm tăng qua điểm 0. Điểm này không phải cực đại hay cực tiểu; nó là điểm uốn có tiếp tuyến nằm ngang.

Một ví dụ khác:

\[
g(x)=|x|.
\]

Hàm đạt cực tiểu tại \(x=0\), nhưng đạo hàm tại đó không tồn tại. Vì vậy, điều kiện \(f'(x^*)=0\) không bao phủ các cực trị tại điểm không khả vi.

## 4. Điều kiện bậc nhất trong nhiều biến

Giả sử f khả vi trên một miền mở chứa \(\mathbf{x}^*\). Nếu f đạt cực tiểu hoặc cực đại địa phương tại \(\mathbf{x}^*\), thì:

\[
\boxed{\nabla f(\mathbf{x}^*)=\mathbf{0}}.
\]

Đây là điều kiện cần bậc nhất cho cực trị bên trong miền.

### Lập luận theo từng hướng

Với một vectơ đơn vị bất kỳ \(\mathbf{u}\), xét hàm một biến:

\[
\phi(t)=f(\mathbf{x}^*+t\mathbf{u}).
\]

Nếu \(\mathbf{x}^*\) là cực tiểu địa phương của f trong miền mở, thì \(t=0\) là cực tiểu địa phương của \(\phi\). Theo định lý Fermat:

\[
\phi'(0)=0.
\]

Theo quy tắc dây chuyền:

\[
\phi'(0)=\nabla f(\mathbf{x}^*)\cdot\mathbf{u}.
\]

Vì điều này đúng với mọi hướng \(\mathbf{u}\), gradient phải là vectơ không.

### Ví dụ

Cho:

\[
f(x,y)=x^2+2xy+3y^2-4x+2y.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+2y-4\\
2x+6y+2
\end{bmatrix}.
\]

Điểm dừng thỏa hệ:

\[
\begin{cases}
2x+2y-4=0,\\
2x+6y+2=0.
\end{cases}
\]

Rút gọn:

\[
\begin{cases}
x+y=2,\\
x+3y=-1.
\end{cases}
\]

Trừ hai phương trình cho \(2y=-3\), nên \(y=-3/2\), \(x=7/2\). Đây là điểm ứng viên cần phân loại bằng điều kiện bậc hai.

## 5. Điều kiện bậc nhất không bảo đảm cực trị

Gradient bằng 0 chỉ cho biết xấp xỉ tuyến tính không có thành phần thay đổi bậc nhất tại điểm đó. Để hiểu hành vi của hàm ở lân cận, cần xét các số hạng bậc cao hơn.

Ba ví dụ trong hai biến:

**Cực tiểu:**

\[
f(x,y)=x^2+y^2.
\]

Gradient bằng 0 tại \((0,0)\), và đây là cực tiểu nghiêm ngặt.

**Cực đại:**

\[
g(x,y)=-x^2-y^2.
\]

Gradient bằng 0 tại \((0,0)\), nhưng đây là cực đại nghiêm ngặt.

**Điểm yên ngựa:**

\[
h(x,y)=x^2-y^2.
\]

Gradient bằng 0 tại \((0,0)\). Trên trục y=0, hàm không âm; trên trục x=0, hàm không dương. Vì hàm nhận cả giá trị dương và âm tùy hướng đi ra khỏi gốc, điểm này không phải cực trị.

Do đó cần thông tin về độ cong để phân loại điểm dừng.

## 6. Đạo hàm bậc hai trong một biến

Đạo hàm cấp hai là đạo hàm của đạo hàm:

\[
f''(x)=\frac{d}{dx}f'(x).
\]

Nó mô tả sự thay đổi của độ dốc. Nếu \(f''(x)>0\) trên một khoảng, đồ thị lõm lên (convex) trên khoảng đó; nếu \(f''(x)<0\), đồ thị lõm xuống (concave).

Tại điểm dừng \(x^*\), nếu f hai lần khả vi trong lân cận:

- Nếu \(f''(x^*)>0\), \(x^*\) là cực tiểu địa phương nghiêm ngặt.
- Nếu \(f''(x^*)<0\), \(x^*\) là cực đại địa phương nghiêm ngặt.
- Nếu \(f''(x^*)=0\), kiểm tra bậc hai không kết luận được.

Điều kiện \(f''(x^*)\geq0\) tại cực tiểu và \(f''(x^*)\leq0\) tại cực đại là các điều kiện cần khi đạo hàm cấp hai tồn tại.

## 7. Kiểm tra đạo hàm bậc hai: ví dụ

### Ví dụ cực tiểu

Cho:

\[
f(x)=x^2-6x+11.
\]

Ta có:

\[
f'(x)=2x-6.
\]

Điểm dừng \(x^*=3\). Đạo hàm cấp hai:

\[
f''(x)=2>0.
\]

Vậy \(x=3\) là cực tiểu địa phương nghiêm ngặt. Vì đây là hàm bậc hai có hệ số \(x^2\) dương, nó cũng là cực tiểu toàn cục.

### Ví dụ cực đại

Cho:

\[
g(x)=-2x^2+8x-1.
\]

Ta có:

\[
g'(x)=-4x+8=0
\quad\Longrightarrow\quad x^*=2.
\]

Vì:

\[
g''(x)=-4<0,
\]

nên \(x=2\) là cực đại địa phương nghiêm ngặt và cũng là cực đại toàn cục.

### Ví dụ kiểm tra không kết luận

Với:

\[
h(x)=x^4,
\]

ta có \(h'(0)=0\) và \(h''(0)=0\). Kiểm tra bậc hai không kết luận, nhưng vì \(x^4\geq0\) và chỉ bằng 0 tại x=0, đây vẫn là cực tiểu nghiêm ngặt.

Với \(q(x)=x^3\), ta cũng có \(q'(0)=q''(0)=0\), nhưng điểm 0 không phải cực trị. Hai ví dụ cho thấy trường hợp đạo hàm cấp hai bằng 0 cần phân tích thêm.

## 8. Ma trận Hessian

Với hàm hai lần khả vi \(f:\mathbb{R}^n\to\mathbb{R}\), **ma trận Hessian** là ma trận các đạo hàm riêng cấp hai:

\[
\boxed{
H_f(\mathbf{x})=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&
\frac{\partial^2 f}{\partial x_1\partial x_2}
&\cdots&
\frac{\partial^2 f}{\partial x_1\partial x_n}\\
\frac{\partial^2 f}{\partial x_2\partial x_1}
&
\frac{\partial^2 f}{\partial x_2^2}
&\cdots&
\frac{\partial^2 f}{\partial x_2\partial x_n}\\
\vdots&\vdots&\ddots&\vdots\\
\frac{\partial^2 f}{\partial x_n\partial x_1}
&
\frac{\partial^2 f}{\partial x_n\partial x_2}
&\cdots&
\frac{\partial^2 f}{\partial x_n^2}
\end{bmatrix}
}.
\]

Nếu các đạo hàm riêng cấp hai liên tục trong một lân cận, các đạo hàm hỗn hợp bằng nhau:

\[
\frac{\partial^2 f}{\partial x_i\partial x_j}
=
\frac{\partial^2 f}{\partial x_j\partial x_i}.
\]

Khi đó Hessian là ma trận đối xứng.

Với hai biến:

\[
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{yx}&f_{yy}
\end{bmatrix}.
\]

Hessian mô tả độ cong theo nhiều hướng, bao gồm cả tương tác giữa các biến. Các phần tử ngoài đường chéo thể hiện ảnh hưởng hỗn hợp khi thay đổi đồng thời hai tọa độ.

## 9. Khai triển Taylor bậc hai và ý nghĩa của Hessian

Gần điểm \(\mathbf{x}^*\), nếu f đủ trơn, khai triển Taylor bậc hai có dạng:

\[
\begin{aligned}
f(\mathbf{x}^*+\mathbf{h})
=&f(\mathbf{x}^*)
+\nabla f(\mathbf{x}^*)^T\mathbf{h}\\
&+\frac12\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
+o(\|\mathbf{h}\|_2^2).
\end{aligned}
\]

Nếu \(\mathbf{x}^*\) là điểm dừng, số hạng tuyến tính bằng 0:

\[
f(\mathbf{x}^*+\mathbf{h})-f(\mathbf{x}^*)
=\frac12\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
+o(\|\mathbf{h}\|_2^2).
\]

Vì vậy, dấu của dạng toàn phương:

\[
Q(\mathbf{h})=\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
\]

cho biết độ cong bậc hai theo hướng \(\mathbf{h}\). Đây là cơ sở của phép kiểm tra cực trị bậc hai.

## 10. Xác định dương, xác định âm và bất định

Với ma trận đối xứng H:

- **Xác định dương (positive definite):**

\[
\mathbf{v}^TH\mathbf{v}>0
\quad\text{với mọi }\mathbf{v}\neq\mathbf{0}.
\]

- **Xác định âm (negative definite):**

\[
\mathbf{v}^TH\mathbf{v}<0
\quad\text{với mọi }\mathbf{v}\neq\mathbf{0}.
\]

- **Bán xác định dương (positive semidefinite):**

\[
\mathbf{v}^TH\mathbf{v}\geq0
\quad\text{với mọi }\mathbf{v}.
\]

- **Bán xác định âm (negative semidefinite):**

\[
\mathbf{v}^TH\mathbf{v}\leq0
\quad\text{với mọi }\mathbf{v}.
\]

- **Bất định (indefinite):** tồn tại các vectơ \(\mathbf{v}\) làm dạng toàn phương dương và các vectơ khác làm nó âm.

Với ma trận đối xứng, các tính chất này tương ứng với dấu của các trị riêng:

| Loại ma trận | Điều kiện theo trị riêng |
|---|---|
| Xác định dương | Mọi trị riêng đều dương |
| Xác định âm | Mọi trị riêng đều âm |
| Bán xác định dương | Mọi trị riêng không âm |
| Bán xác định âm | Mọi trị riêng không dương |
| Bất định | Có cả trị riêng dương và âm |

## 11. Điều kiện bậc hai cho cực trị nhiều biến

Giả sử f hai lần khả vi trong một lân cận của điểm dừng \(\mathbf{x}^*\), và Hessian liên tục đủ để dùng khai triển Taylor bậc hai.

### Cực tiểu địa phương

- Nếu \(\mathbf{x}^*\) là cực tiểu địa phương, Hessian tại đó phải **bán xác định dương**:

\[
H_f(\mathbf{x}^*)\succeq0.
\]

Đây là điều kiện cần bậc hai.

- Nếu Hessian **xác định dương**:

\[
H_f(\mathbf{x}^*)\succ0,
\]

thì \(\mathbf{x}^*\) là cực tiểu địa phương nghiêm ngặt. Đây là điều kiện đủ bậc hai.

### Cực đại địa phương

- Nếu \(\mathbf{x}^*\) là cực đại địa phương, Hessian phải bán xác định âm:

\[
H_f(\mathbf{x}^*)\preceq0.
\]

- Nếu Hessian xác định âm:

\[
H_f(\mathbf{x}^*)\prec0,
\]

thì \(\mathbf{x}^*\) là cực đại địa phương nghiêm ngặt.

### Điểm yên ngựa

Nếu Hessian bất định, tồn tại hướng mà hàm cong lên và hướng khác mà hàm cong xuống. Khi đó điểm dừng là điểm yên ngựa, không phải cực tiểu hay cực đại địa phương.

### Trường hợp bán xác định

Nếu Hessian chỉ bán xác định dương hoặc bán xác định âm, kiểm tra bậc hai nói chung chưa đủ để kết luận. Các số hạng bậc cao hơn có thể quyết định hành vi của hàm.

## 12. Kiểm tra Hessian trong hai biến

Với hàm \(f(x,y)\), Hessian đối xứng có dạng:

\[
H=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{bmatrix}.
\]

Đặt định thức Hessian:

\[
\boxed{D=f_{xx}f_{yy}-f_{xy}^2}.
\]

Tại một điểm dừng:

- Nếu \(D>0\) và \(f_{xx}>0\), điểm đó là cực tiểu địa phương nghiêm ngặt.
- Nếu \(D>0\) và \(f_{xx}<0\), điểm đó là cực đại địa phương nghiêm ngặt.
- Nếu \(D<0\), điểm đó là điểm yên ngựa.
- Nếu \(D=0\), phép kiểm tra không kết luận được.

Đây là dạng rút gọn của kiểm tra xác định của ma trận đối xứng cấp hai. Điều kiện \(D>0\) cho biết hai trị riêng cùng dấu; dấu của \(f_{xx}\) xác định chúng cùng dương hay cùng âm.

Nếu \(D=0\), không được tự kết luận là điểm yên ngựa. Cần xét thêm các hạng tử bậc cao hoặc so sánh trực tiếp giá trị hàm ở lân cận.

## 13. Ví dụ phân loại bằng Hessian

### Ví dụ A: Cực tiểu nghiêm ngặt

Cho:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}2x\\6y\end{bmatrix}.
\]

Điểm dừng duy nhất là \((0,0)\). Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&6
\end{bmatrix}.
\]

Hai trị riêng là 2 và 6, đều dương. Hessian xác định dương nên \((0,0)\) là cực tiểu địa phương nghiêm ngặt. Vì \(f(x,y)\geq0\) với mọi x,y, đây cũng là cực tiểu toàn cục.

### Ví dụ B: Cực đại nghiêm ngặt

Cho:

\[
g(x,y)=-2x^2-y^2.
\]

Điểm dừng là \((0,0)\), Hessian:

\[
H_g=
\begin{bmatrix}
-4&0\\
0&-2
\end{bmatrix}.
\]

Hai trị riêng đều âm. Hessian xác định âm, nên g đạt cực đại địa phương nghiêm ngặt tại gốc. Vì \(g(x,y)\leq0\), đó cũng là cực đại toàn cục.

### Ví dụ C: Điểm yên ngựa

Cho:

\[
h(x,y)=x^2-4y^2.
\]

Gradient bằng 0 tại gốc. Hessian:

\[
H_h=
\begin{bmatrix}
2&0\\
0&-8
\end{bmatrix}.
\]

Một trị riêng dương và một trị riêng âm, nên Hessian bất định. Gốc là điểm yên ngựa.

### Ví dụ D: Kiểm tra bậc hai không kết luận

Cho:

\[
q(x,y)=x^4+y^4.
\]

Gradient bằng 0 tại gốc và Hessian tại gốc là ma trận không. Hessian bán xác định dương nhưng không xác định dương. Dù vậy:

\[
q(x,y)\geq0
\]

và chỉ bằng 0 tại \((0,0)\), nên gốc là cực tiểu nghiêm ngặt. Ta phải xét trực tiếp biểu thức bậc cao hơn để kết luận.

## 14. Tiêu chuẩn Sylvester

Khi Hessian đối xứng, có thể kiểm tra xác định bằng các định thức con chính dẫn đầu, thay vì tính toàn bộ trị riêng.

Gọi \(\Delta_k\) là định thức của ma trận con cấp k ở góc trên bên trái của H.

**Tiêu chuẩn Sylvester cho xác định dương:**

\[
\boxed{
H\succ0
\iff
\Delta_k>0,\quad k=1,\ldots,n.
}
\]

**Tiêu chuẩn cho xác định âm:**

\[
\boxed{
H\prec0
\iff
(-1)^k\Delta_k>0,\quad k=1,\ldots,n.
}
\]

Với ma trận cấp hai:

\[
H=
\begin{bmatrix}a&b\\b&c\end{bmatrix},
\]

ta có \(\Delta_1=a\), \(\Delta_2=ac-b^2\). Vì vậy:

- Xác định dương khi \(a>0\) và \(ac-b^2>0\).
- Xác định âm khi \(a<0\) và \(ac-b^2>0\).

Tiêu chuẩn Sylvester dùng cho ma trận đối xứng. Nếu Hessian không đối xứng do các đạo hàm hỗn hợp không liên tục hoặc không tồn tại, không được áp dụng máy móc tiêu chuẩn này; cần xem xét điều kiện khả vi và cấu trúc của hàm.

## 15. Cực trị toàn cục và tính lồi

Kiểm tra gradient và Hessian tại một điểm chủ yếu cho thông tin địa phương. Để suy ra tối ưu toàn cục, ta cần thêm cấu trúc của hàm và miền.

Một hàm f trên miền lồi được gọi là **lồi** nếu với mọi \(\mathbf{x},\mathbf{y}\) trong miền và \(t\in[0,1]\):

\[
f(t\mathbf{x}+(1-t)\mathbf{y})
\leq tf(\mathbf{x})+(1-t)f(\mathbf{y}).
\]

Nếu f khả vi và miền lồi, mọi điểm dừng của hàm lồi là cực tiểu toàn cục. Nếu f lồi nghiêm ngặt, điểm cực tiểu toàn cục nếu tồn tại là duy nhất.

Với hàm hai lần khả vi trên miền mở lồi:

- Hessian bán xác định dương tại mọi điểm là điều kiện đủ để f lồi.
- Hessian xác định dương tại mọi điểm là điều kiện đủ để f lồi nghiêm ngặt.
- Hessian bán xác định âm tại mọi điểm là điều kiện đủ để f lõm.

Đây là điều kiện trên toàn miền đang xét, mạnh hơn điều kiện Hessian tại một điểm dừng. Hessian xác định dương chỉ tại một điểm đủ cho cực tiểu địa phương nghiêm ngặt, nhưng không tự chứng minh cực tiểu toàn cục.

## 16. Miền có biên và bài toán có ràng buộc

Điều kiện gradient bằng 0 được nêu cho cực trị nằm bên trong miền mở. Nếu nghiệm nằm trên biên, gradient có thể khác 0.

Ví dụ:

\[
f(x)=x,\qquad D=[0,1].
\]

Hàm đạt cực tiểu toàn cục tại \(x=0\), nhưng \(f'(0)=1\neq0\). Điểm 0 là biên trái của miền nên định lý Fermat cho điểm bên trong không áp dụng.

Khi tối ưu trên miền có biên hoặc có ràng buộc, cần xét các hướng khả thi. Với ràng buộc đẳng thức hoặc bất đẳng thức, những công cụ thường dùng gồm:

- Nhân tử Lagrange cho ràng buộc đẳng thức.
- Điều kiện Karush–Kuhn–Tucker (KKT) cho các bài toán có ràng buộc phù hợp.
- Điều kiện bậc hai trên các hướng khả thi hoặc không gian tiếp tuyến.

Không nên giải bài toán có ràng buộc bằng cách chỉ đặt gradient bằng 0 của hàm mục tiêu nếu điểm tối ưu có thể nằm trên biên.

## 17. Quy trình tìm và phân loại điểm cực trị

Với bài toán tối ưu không ràng buộc, hàm đủ trơn:

1. **Xác định miền:** ghi rõ miền xác định và xem xét các điểm biên nếu có.
2. **Tính gradient:** tìm các đạo hàm riêng bậc nhất.
3. **Giải hệ điểm dừng:** giải \(\nabla f(\mathbf{x})=\mathbf{0}\).
4. **Kiểm tra điểm không khả vi:** nếu hàm không khả vi tại một điểm, điểm đó vẫn có thể là ứng viên cực trị.
5. **Tính Hessian:** tính các đạo hàm riêng cấp hai và thay từng điểm dừng vào ma trận.
6. **Phân loại:** xét trị riêng, định thức con chính hoặc tiêu chuẩn cấp hai thích hợp.
7. **Xử lý trường hợp chưa kết luận:** nếu Hessian bán xác định hoặc suy biến, xét hạng tử bậc cao, đường đi thử hoặc định nghĩa cực trị.
8. **So sánh giá trị hàm:** nếu cần cực trị toàn cục trên miền đóng và bị chặn, so sánh các ứng viên bên trong với ứng viên trên biên.
9. **Kiểm tra giả thiết:** xác nhận tính khả vi, tính liên tục của đạo hàm và điều kiện miền trước khi áp dụng định lý.

## 18. Liên hệ với thuật toán tối ưu hóa

### Gradient descent

Với hàm mất mát f, một bước gradient descent là:

\[
\mathbf{x}_{k+1}
=\mathbf{x}_k-\eta\nabla f(\mathbf{x}_k),
\]

trong đó \(\eta>0\) là tốc độ học. Gradient cho hướng giảm cục bộ nhanh nhất theo hình học Euclid, còn điều kiện bậc nhất xác định điểm dừng mà thuật toán có thể hướng tới.

Gradient bằng 0 không bảo đảm thuật toán đã tìm được cực tiểu. Nếu điểm dừng là điểm yên ngựa hoặc cực đại, cần xem xét độ cong và cách thuật toán xử lý.

### Newton cho tối ưu hóa

Khi Hessian khả nghịch, bước Newton cho bài toán không ràng buộc thường có dạng:

\[
\boxed{
\mathbf{x}_{k+1}
=\mathbf{x}_k-H_f(\mathbf{x}_k)^{-1}
\nabla f(\mathbf{x}_k)
}.
\]

Trong triển khai, nên giải hệ tuyến tính:

\[
H_f(\mathbf{x}_k)\mathbf{p}_k
=-\nabla f(\mathbf{x}_k)
\]

để tìm bước \(\mathbf{p}_k\), thay vì tính nghịch đảo tường minh.

Nếu Hessian xác định dương, mô hình bậc hai có độ cong hướng lên và bước Newton có thể là hướng giảm cục bộ gần nghiệm. Nếu Hessian bất định, bước Newton thuần túy không nhất thiết là hướng giảm; các phương pháp thực tế có thể dùng line search, trust region hoặc hiệu chỉnh Hessian.

### Độ cong và điều kiện số

Trị riêng của Hessian mô tả độ cong theo các hướng chính. Nếu trị riêng dương rất nhỏ hoặc tỷ lệ giữa trị riêng lớn nhất và nhỏ nhất rất cao, bài toán có thể bị điều kiện kém. Khi đó thuật toán tối ưu có thể tiến chậm hoặc nhạy với sai số số học.

## 19. Lỗi thường gặp

- **Coi gradient bằng 0 là đủ để kết luận cực tiểu:** đó chỉ là điều kiện cần ở điểm trong miền và hàm khả vi.
- **Nhầm điều kiện cần với điều kiện đủ:** Hessian bán xác định dương là điều kiện cần tại cực tiểu, nhưng chưa đủ để kết luận cực tiểu.
- **Bỏ qua điểm không khả vi:** hàm trị tuyệt đối có cực tiểu tại điểm đạo hàm không tồn tại.
- **Dùng kiểm tra bậc hai khi đạo hàm cấp hai không tồn tại:** phải kiểm tra giả thiết trơn trước.
- **Coi Hessian có định thức dương luôn xác định dương:** với ma trận cấp hai còn phải xét dấu phần tử đường chéo đầu tiên.
- **Kết luận khi định thức Hessian bằng 0:** trường hợp này không kết luận được chỉ bằng kiểm tra bậc hai.
- **Nhầm cực trị địa phương với cực trị toàn cục:** cần thêm tính lồi, miền hoặc phép so sánh toàn cục.
- **Bỏ qua biên của miền:** điểm tối ưu có thể nằm trên biên dù gradient không bằng 0.
- **Tính nghịch đảo Hessian trực tiếp trong số học:** giải hệ tuyến tính thường ổn định và hiệu quả hơn.
- **Coi mọi điểm dừng là điểm mà thuật toán nên dừng:** cần kiểm tra loại điểm và tiêu chí hội tụ phù hợp.

## 20. Bài tập tự kiểm tra

**Bài 1.** Tìm điểm dừng của:

\[
f(x)=x^2-8x+12.
\]

**Đáp án:**

\[
f'(x)=2x-8=0
\quad\Longrightarrow\quad x^*=4.
\]

**Bài 2.** Phân loại điểm dừng của hàm ở Bài 1.

**Đáp án:**

\[
f''(x)=2>0.
\]

Vậy \(x=4\) là cực tiểu địa phương nghiêm ngặt và cũng là cực tiểu toàn cục.

**Bài 3.** Hàm \(f(x)=x^3\) có \(f'(0)=0\). Điểm 0 có phải cực trị không?

**Đáp án:** Không. Hàm tăng qua 0; giá trị âm ở phía trái và dương ở phía phải. Đây là điểm dừng dạng uốn, không phải cực trị.

**Bài 4.** Cho:

\[
f(x,y)=x^2+4y^2.
\]

Tìm điểm dừng và phân loại bằng Hessian.

**Đáp án:**

\[
\nabla f=(2x,8y)^T=\mathbf{0}
\quad\Longrightarrow\quad (x,y)=(0,0).
\]

Hessian:

\[
H=
\begin{bmatrix}2&0\\0&8\end{bmatrix}.
\]

Hai trị riêng dương nên Hessian xác định dương; gốc là cực tiểu nghiêm ngặt.

**Bài 5.** Phân loại điểm dừng của:

\[
g(x,y)=x^2-y^2.
\]

**Đáp án:** Gradient bằng 0 tại gốc. Hessian có hai trị riêng 2 và \(-2\), trái dấu, nên bất định. Gốc là điểm yên ngựa.

**Bài 6.** Với hàm hai biến, tại một điểm dừng có \(f_{xx}=3\), \(f_{yy}=2\), \(f_{xy}=1\). Dùng định thức Hessian để phân loại.

**Đáp án:**

\[
D=f_{xx}f_{yy}-f_{xy}^2
=3\cdot2-1^2=5>0.
\]

Vì \(D>0\) và \(f_{xx}>0\), Hessian xác định dương. Điểm dừng là cực tiểu địa phương nghiêm ngặt.

**Bài 7.** Nếu Hessian tại điểm dừng bán xác định dương nhưng không xác định dương, có thể kết luận điểm đó là cực tiểu không?

**Đáp án:** Chưa thể kết luận chỉ từ điều kiện bậc hai. Ví dụ \(f(x,y)=x^4+y^4\) có Hessian bằng ma trận không tại gốc nhưng gốc vẫn là cực tiểu nghiêm ngặt. Cần xét các hạng tử bậc cao hoặc định nghĩa trực tiếp.

**Bài 8.** Hàm \(f(x)=x\) được tối ưu trên miền \([0,1]\). Vì sao cực tiểu tại \(x=0\) không vi phạm định lý Fermat dù \(f'(0)=1\)?

**Đáp án:** Điểm \(x=0\) nằm trên biên của miền, không phải điểm bên trong một khoảng mở thuộc miền xác định. Điều kiện gradient bằng 0 của định lý Fermat cho cực trị nội tại không áp dụng.

Điều kiện bậc nhất giúp tìm các điểm ứng viên cho cực trị; điều kiện bậc hai dùng độ cong để phân loại những điểm đó. Muốn kết luận tối ưu toàn cục cần xét thêm tính lồi, miền khả thi và biên. Phân biệt đúng các điều kiện cần, điều kiện đủ và trường hợp chưa kết luận là nền tảng để phân tích thuật toán tối ưu hóa một cách chặt chẽ.
